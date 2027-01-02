"""QueuedExecutor 组件测试：真实 SQLite 决策落盘 + 受控伪会话现场 I/O。

覆盖：FIFO、全局门、批量合并、排队超时、写前过期、连接失败、写超时 UNKNOWN、
设备拒绝、取消、幂等重放、阻塞隔离、关闭边界。
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from commander.application.queued_executor import QueuedExecutor
from commander.domain.command import (
    AcceptedCommand,
    CommandOutcome,
    CommandResult,
    CommandState,
)
from core.application.protocol_contract import (
    ProtocolCapability,
    ProtocolWrite,
    ProtocolWriteResult,
    WriteOutcome,
)
from tests.commander.component_helpers import (
    FakeSession,
    build_executor,
    make_spec,
    wait_for_result,
)

pytestmark = pytest.mark.module


async def _drain(
    executor: QueuedExecutor,
    accepted: tuple[AcceptedCommand, ...],
    *,
    timeout: float = 2.0,
) -> list[CommandResult]:
    return [await wait_for_result(executor, command, timeout=timeout) for command in accepted]


async def test_happy_path_persists_all_boundaries_and_writes_one(control) -> None:
    session = FakeSession()
    executor = build_executor(control, {"WT01": session})
    accepted = await executor.accept(
        [make_spec()], request_id=f"req-qe-{uuid4().hex}", caller_id="op-1"
    )
    try:
        results = await _drain(executor, accepted)
    finally:
        assert await executor.close() == frozenset()
    assert results[0].state is CommandState.SUCCEEDED
    assert results[0].outcome is CommandOutcome.CONFIRMED_SUCCESS
    assert session.connects == 1
    assert session.one_calls == ["setpoint"]
    assert session.closes == 1


async def test_fifo_order_within_one_device_and_parallel_devices(control) -> None:
    """同设备严格 FIFO；不同设备可并行，慢设备不阻塞快设备。"""
    order: list[str] = []

    class OrderSession(FakeSession):
        def __init__(self, tag: str, delay: float) -> None:
            super().__init__(write_delay=delay)
            self._tag = tag

        async def write_one(self, write: ProtocolWrite) -> ProtocolWriteResult:
            order.append(f"start:{self._tag}:{write.point}")
            try:
                return await super().write_one(write)
            finally:
                order.append(f"end:{self._tag}:{write.point}")

    sessions = {"slow": OrderSession("slow", 0.15), "fast": OrderSession("fast", 0.0)}
    executor = build_executor(control, sessions, global_capacity=8)
    a = await executor.accept(
        [make_spec("p1", device="slow")], request_id=f"req-qe-{uuid4().hex}", caller_id="op"
    )
    b = await executor.accept(
        [make_spec("p2", device="slow")], request_id=f"req-qe-{uuid4().hex}", caller_id="op"
    )
    accept_fast = await executor.accept(
        [make_spec("p3", device="fast")], request_id=f"req-qe-{uuid4().hex}", caller_id="op"
    )
    try:
        fast_result = await wait_for_result(executor, accept_fast[0], timeout=1.0)
        # fast 在 slow 第一拍尚未结束时完成：设备间未被 FIFO 串行化。
        assert fast_result.state is CommandState.SUCCEEDED
        assert order[0].startswith("start:slow:p1")
        assert order[1] == "start:fast:p3"
        results = await _drain(executor, a + b)
        assert [r.state for r in results] == [CommandState.SUCCEEDED, CommandState.SUCCEEDED]
        # slow 内部 p1 完全结束后 p2 才开始。
        assert order.index("end:slow:p1") < order.index("start:slow:p2")
    finally:
        await executor.close()


async def test_batch_points_coalesce_into_single_write_many(control) -> None:
    session = FakeSession(
        capabilities=frozenset(
            {ProtocolCapability.READ, ProtocolCapability.WRITE, ProtocolCapability.WRITE_MANY}
        )
    )
    executor = build_executor(control, {"WT01": session}, max_batch_points=10)
    # 同一次请求的多个点必须合并为一次原生多写。
    accepted = await executor.accept(
        [make_spec("p1"), make_spec("p2"), make_spec("p3")],
        request_id=f"req-qe-{uuid4().hex}",
        caller_id="op",
    )
    try:
        results = await _drain(executor, accepted)
    finally:
        await executor.close()
    assert session.many_calls == [("p1", "p2", "p3")]
    assert session.one_calls == []
    assert all(r.state is CommandState.SUCCEEDED for r in results)


async def test_driver_without_write_many_falls_back_to_write_one(control) -> None:
    # Modbus 驱动只声明 WRITE：合并必须被能力门禁用。
    session = FakeSession()  # 默认无 WRITE_MANY
    executor = build_executor(control, {"WT01": session})
    accepted = await executor.accept(
        [make_spec("p1"), make_spec("p2")], request_id=f"req-qe-{uuid4().hex}", caller_id="op"
    )
    try:
        await _drain(executor, accepted)
    finally:
        await executor.close()
    assert session.one_calls == ["p1", "p2"]
    assert session.many_calls == []


async def test_batch_over_limit_rejected_before_persistence(
    control, repository, sqlite_writer
) -> None:
    session = FakeSession()
    executor = build_executor(control, {"WT01": session}, max_batch_points=2)
    with pytest.raises(OverflowError):
        await executor.accept(
            [make_spec("p1"), make_spec("p2"), make_spec("p3")],
            request_id=f"req-qe-{uuid4().hex}",
            caller_id="op",
        )
    await executor.close()
    assert (
        sqlite_writer.submit(
            lambda: repository._db.execute("SELECT count(*) FROM " + "pending_io").fetchone()[0]
        ).result()
        == 0
    )


async def test_queue_timeout_expires_waiter_without_field_write(control) -> None:
    gate_blocker = asyncio.Event()

    class HangingSession(FakeSession):
        async def write_one(self, write):
            await gate_blocker.wait()
            return ProtocolWriteResult(write.point, WriteOutcome.CONFIRMED_SUCCESS)

    sessions = {"d1": HangingSession(), "d2": FakeSession()}
    executor = build_executor(
        control,
        sessions,
        global_capacity=1,
        queue_timeout=0.1,
        connect_timeout=1.0,
        write_timeout=5.0,
    )
    await executor.accept(
        [make_spec("p1", device="d1")], request_id=f"req-qe-{uuid4().hex}", caller_id="op"
    )
    # 让第一拍拿到唯一许可并挂在原生写中。
    await asyncio.sleep(0.05)
    second = await executor.accept(
        [make_spec("p2", device="d2")], request_id=f"req-qe-{uuid4().hex}", caller_id="op"
    )
    try:
        result = await wait_for_result(executor, second[0], timeout=2.0)
        assert result.state is CommandState.EXPIRED
        assert result.outcome is CommandOutcome.NOT_SENT
        assert result.error_code == "QUEUE_TIMEOUT"
        assert sessions["d2"].connects == 0
    finally:
        gate_blocker.set()
        blocked = await executor.close(grace_seconds=3.0)
        # d1 挂起写入在关闭窗口内完成则正常关闭；超时则如实报告 blocked。
        assert isinstance(blocked, frozenset)


async def test_expired_before_t2_when_connect_outlasts_deadline(control) -> None:
    future = datetime.now(UTC) + timedelta(milliseconds=200)
    session = FakeSession(connect_delay=0.4)
    executor = build_executor(control, {"WT01": session}, connect_timeout=2.0, write_timeout=2.0)
    spec = make_spec()
    object.__setattr__(spec, "expires_at", future)
    accepted = await executor.accept([spec], request_id=f"req-qe-{uuid4().hex}", caller_id="op")
    try:
        result = await wait_for_result(executor, accepted[0], timeout=3.0)
    finally:
        await executor.close()
    assert result.state is CommandState.EXPIRED
    assert result.outcome is CommandOutcome.NOT_SENT
    assert result.error_code == "EXPIRED"
    # 绝不允许在过期后落 T2/发生现场写。
    assert session.one_calls == []


async def test_connect_failure_confirmed_not_sent_and_session_removed(control) -> None:
    session = FakeSession(connect_error=ConnectionRefusedError("unreachable"))
    executor = build_executor(control, {"WT01": session})
    accepted = await executor.accept(
        [make_spec()], request_id=f"req-qe-{uuid4().hex}", caller_id="op"
    )
    try:
        result = await _drain(executor, accepted)
        assert result[0].state is CommandState.INTERRUPTED
        assert result[0].outcome is CommandOutcome.NOT_SENT
        assert result[0].error_code == "CONNECT_FAILED"
        assert not session.one_calls and not session.many_calls
        # 连接失败后会话被关闭移除；后续命令重建会话再试。
        session._connect_error = None
        second = await executor.accept(
            [make_spec()], request_id=f"req-qe-{uuid4().hex}", caller_id="op"
        )
        results2 = await _drain(executor, second)
        assert results2[0].state is CommandState.SUCCEEDED
        assert session.connects == 2
    finally:
        await executor.close()


async def test_write_timeout_marks_unknown_blocks_device_and_retains_permit(
    control,
) -> None:
    session = FakeSession(write_delay=0.3)
    executor = build_executor(
        control,
        {"WT01": session},
        global_capacity=2,
        connect_timeout=1.0,
        write_timeout=0.05,
    )
    accepted = await executor.accept(
        [make_spec()], request_id=f"req-qe-{uuid4().hex}", caller_id="op"
    )
    result = await wait_for_result(executor, accepted[0], timeout=2.0)
    assert result.state is CommandState.UNKNOWN
    assert result.outcome is CommandOutcome.UNKNOWN
    assert result.error_code == "WRITE_TIMEOUT"
    assert "WT01" in executor.blocked_devices()
    assert executor.in_flight_native() >= 1
    # 阻塞期间新命令 fail-fast，不得进入现场。
    with pytest.raises(RuntimeError):
        await executor.accept([make_spec()], request_id=f"req-qe-{uuid4().hex}", caller_id="op")
    # 原生任务结束 + 物理 close 成功后自动隔离：解除阻塞、释放许可。
    await asyncio.sleep(0.5)
    assert executor.blocked_devices() == frozenset()
    assert executor.in_flight_native() == 0
    assert session.closes >= 1
    blocked = await executor.close()
    assert blocked == frozenset()


async def test_write_exception_blocks_device_and_unknown_outcome(control) -> None:
    # 物理 close 同样失败时，设备必须保持阻塞，许可不得归还。
    session = FakeSession(write_error=OSError("link reset"), close_error=OSError("socket gone"))
    executor = build_executor(control, {"WT01": session}, write_timeout=1.0, connect_timeout=1.0)
    accepted = await executor.accept(
        [make_spec()], request_id=f"req-qe-{uuid4().hex}", caller_id="op"
    )
    result = await wait_for_result(executor, accepted[0], timeout=2.0)
    assert result.state is CommandState.UNKNOWN
    assert result.error_code == "OSError"
    await asyncio.sleep(0.05)  # 等自动隔离尝试落定。
    assert "WT01" in executor.blocked_devices()
    assert executor.in_flight_native() >= 1
    blocked = await executor.close()
    assert "WT01" in blocked


async def test_device_rejection_is_confirmed_failure_not_unknown(control) -> None:
    session = FakeSession(outcome=WriteOutcome.CONFIRMED_FAILURE)
    executor = build_executor(control, {"WT01": session})
    accepted = await executor.accept(
        [make_spec()], request_id=f"req-qe-{uuid4().hex}", caller_id="op"
    )
    try:
        result = (await _drain(executor, accepted))[0]
    finally:
        await executor.close()
    assert result.state is CommandState.FAILED
    assert result.outcome is CommandOutcome.CONFIRMED_FAILURE
    assert result.error_code == "DEVICE_REJECTED"
    # 明确拒绝不阻塞设备。
    assert executor.blocked_devices() == frozenset()


async def test_admission_cancel_after_t1_settles_interrupted_without_field_write(
    repository, sqlite_writer, buffer
) -> None:
    """调用方在内存 T1 落定前取消受理：取消窗口内命令仍须终结，绝不发现场。

    write-behind 后 T1 为 loop 内同步内存操作，无 writer 阻塞窗口；用
    受理门把 control.accept 挡在 T1 记录之前，取消必落在 shield 窗口内：
    shield 保护的内存受理在门放行后落定，执行器把命令落
    INTERRUPTED / NOT_SENT / ADMISSION_CANCELLED，现场零写入。
    """
    from commander.application.control import CommandControl

    class GatedControl(CommandControl):
        def __init__(self, *args, **kwargs) -> None:
            super().__init__(*args, **kwargs)
            self.admit = asyncio.Event()
            self.entered = 0

        async def accept(self, commands, *, caller_id, **kwargs):
            self.entered += 1
            await self.admit.wait()
            return await super().accept(commands, caller_id=caller_id, **kwargs)

    gate = asyncio.Event()

    class OrderedSession(FakeSession):
        async def write_one(self, write):
            gate.set()
            return await super().write_one(write)

    gated = GatedControl(repository, sqlite_writer, buffer)
    sessions = {"WT01": OrderedSession()}
    executor = build_executor(gated, sessions, global_capacity=1)

    task = asyncio.create_task(
        executor.accept([make_spec("p9")], request_id=f"req-qe-{uuid4().hex}", caller_id="op")
    )
    # 等执行器进入受理门（已持受理锁、T1 尚未记录）。
    for _ in range(200):
        if gated.entered:
            break
        await asyncio.sleep(0.005)
    assert gated.entered == 1
    task.cancel()
    # 先让取消送达执行器：shield 外层进入 CancelledError 善后并等待 admission；
    # 然后才放行受理门，shield 保护的内存 T1 落定，善后终结 INTERRUPTED 后重抛。
    # 顺序颠倒（先 await task 后 set 门）会与善后互相等待死锁。
    await asyncio.sleep(0.05)
    gated.admit.set()
    with pytest.raises(asyncio.CancelledError):
        await task
    for _ in range(200):
        await asyncio.sleep(0.01)
        if executor.pending_commands() == 0:
            break
    try:
        assert executor.pending_commands() == 0
        assert sessions["WT01"].one_calls == []
        assert gate.is_set() is False
    finally:
        await executor.close()


async def test_repeated_submission_executes_twice_per_rr02(control) -> None:
    """RR-02（v1_68 裁定语义）：不同 request_id 的重复提交是独立请求，现场执行两次。

    同 caller_id+request_id 且内容相同的重试按幂等身份返回已受理结果、不二次执行；
    内容不同必须冲突拒绝——见下方同身份用例。
    """
    session = FakeSession()
    executor = build_executor(control, {"WT01": session})
    specs = [make_spec()]
    first = await executor.accept(specs, request_id=f"req-qe-{uuid4().hex}", caller_id="op")
    replay = await executor.accept(specs, request_id=f"req-qe-{uuid4().hex}", caller_id="op")
    try:
        await _drain(executor, first + replay)
    finally:
        await executor.close()
    assert first[0].request_id != replay[0].request_id
    assert tuple(c.command_id for c in replay) != tuple(c.command_id for c in first)
    assert session.one_calls == ["setpoint", "setpoint"]


async def test_same_caller_request_id_retry_returns_accepted_without_second_execution(
    control,
) -> None:
    """同 caller_id+request_id 且内容相同的重试幂等返回已受理命令，不二次现场执行。"""
    session = FakeSession()
    executor = build_executor(control, {"WT01": session})
    request_id = f"req-qe-{uuid4().hex}"
    specs = [make_spec()]
    first = await executor.accept(specs, request_id=request_id, caller_id="op")
    replay = await executor.accept(specs, request_id=request_id, caller_id="op")
    try:
        await _drain(executor, first)
    finally:
        await executor.close()
    assert tuple(c.command_id for c in replay) == tuple(c.command_id for c in first)
    assert replay[0].request_id == first[0].request_id
    assert session.one_calls == ["setpoint"]


@pytest.mark.parametrize("completed", [False, True])
async def test_same_request_id_with_different_content_is_conflict(control, completed: bool) -> None:
    """明确控制首条命令所处阶段，冲突请求不得产生第二次发送。"""
    connected = asyncio.Event()

    class Session(FakeSession):
        async def connect(self) -> None:
            await connected.wait()
            await super().connect()

    session = Session()
    executor = build_executor(control, {"WT01": session})
    request_id = f"req-qe-{uuid4().hex}"
    try:
        (accepted,) = await executor.accept(
            [make_spec("p1")], request_id=request_id, caller_id="op"
        )
        if completed:
            connected.set()
            assert (await wait_for_result(executor, accepted)).state is CommandState.SUCCEEDED
        with pytest.raises(
            FileExistsError,
            match="request_id already belongs to different commands",
        ):
            await executor.accept([make_spec("p2")], request_id=request_id, caller_id="op")
    finally:
        connected.set()
        await executor.close()
    assert session.one_calls == (["p1"] if completed else [])


async def test_close_keeps_hanging_native_workers_blocked(control) -> None:
    gate = asyncio.Event()

    class HangingSession(FakeSession):
        async def write_one(self, write):
            await gate.wait()
            return ProtocolWriteResult(write.point, WriteOutcome.CONFIRMED_SUCCESS)

    session = HangingSession()
    executor = build_executor(
        control,
        {"WT01": session},
        global_capacity=2,
        write_timeout=30.0,
        connect_timeout=1.0,
    )
    await executor.accept([make_spec()], request_id=f"req-qe-{uuid4().hex}", caller_id="op")
    await asyncio.sleep(0.05)
    blocked = await executor.close(grace_seconds=0.1)
    assert "WT01" in blocked
    assert executor.operational is False
    gate.set()
    await asyncio.sleep(0.05)


async def test_accept_after_close_is_rejected(control) -> None:
    session = FakeSession()
    executor = build_executor(control, {"WT01": session})
    await executor.close()
    with pytest.raises(RuntimeError):
        await executor.accept([make_spec()], request_id=f"req-qe-{uuid4().hex}", caller_id="op")


async def test_connect_timeout_is_not_sent_but_retains_resources(control) -> None:
    release = asyncio.Event()

    class SlowConnect(FakeSession):
        async def connect(self) -> None:
            self.connects += 1
            await release.wait()

    session = SlowConnect()
    executor = build_executor(control, {"WT01": session}, connect_timeout=0.05, write_timeout=1.0)
    accepted = await executor.accept(
        [make_spec()], request_id=f"req-qe-{uuid4().hex}", caller_id="op"
    )
    result = await wait_for_result(executor, accepted[0], timeout=2.0)
    assert result.state is CommandState.INTERRUPTED
    assert result.outcome is CommandOutcome.NOT_SENT
    assert result.error_code == "CONNECT_TIMEOUT"
    assert not executor.io_settled(accepted[0].command_id, result.state, result.error_code)
    assert not session.one_calls and not session.many_calls
    blocked = await executor.close(grace_seconds=0.2)
    assert "WT01" in blocked
    release.set()
    await asyncio.sleep(0.02)


async def test_quiesce_drains_device_then_rejects_with_reloading_error(control, caplog) -> None:
    gate = asyncio.Event()
    release = asyncio.Event()

    class SerialSession(FakeSession):
        async def write_one(self, write: ProtocolWrite) -> ProtocolWriteResult:
            gate.set()
            await asyncio.wait_for(release.wait(), 3)
            return await super().write_one(write)

    session = SerialSession()
    executor = build_executor(control, {"WT01": session}, write_timeout=2.0, connect_timeout=1.0)
    first = await executor.accept(
        [make_spec("p1")], request_id=f"req-qe-{uuid4().hex}", caller_id="op"
    )
    await gate.wait()
    quiesce = asyncio.create_task(executor.quiesce_devices(frozenset({"WT01"})))
    await asyncio.sleep(0)
    assert not quiesce.done()
    # quiesce 期间新受理直接失败（fail-fast，不入队）。
    with pytest.raises(RuntimeError):
        await executor.accept([make_spec("p2")], request_id=f"req-qe-{uuid4().hex}", caller_id="op")
    assert "blocked=False reloading=True" in caplog.text
    assert "request_sha256=" in caplog.text and "device_sha256=" in caplog.text
    release.set()
    assert await asyncio.wait_for(quiesce, timeout=2.0) == frozenset()
    result = await wait_for_result(executor, first[0], timeout=2.0)
    assert result.state is CommandState.SUCCEEDED
    # quiesce 返回后设备可重新受理（配合 reload 热替换场景）。
    again = await executor.accept(
        [make_spec("p3")], request_id=f"req-qe-{uuid4().hex}", caller_id="op"
    )
    results = await _drain(executor, again)
    assert results[0].state is CommandState.SUCCEEDED
    await executor.close()


async def test_same_request_id_across_callers_are_independent(control) -> None:
    session = FakeSession()
    executor = build_executor(control, {"WT01": session})
    try:
        first = await executor.accept(
            [make_spec("p1")], request_id="shared-req", caller_id="caller-a"
        )
        second = await executor.accept(
            [make_spec("p2")], request_id="shared-req", caller_id="caller-b"
        )
        results = await _drain(executor, first + second)
    finally:
        await executor.close()
    # Distinct callers reusing the same request_id are independent requests,
    # never merged, deduplicated or rejected as a duplicate.
    assert [r.state for r in results] == [CommandState.SUCCEEDED, CommandState.SUCCEEDED]
    assert sorted(session.one_calls) == ["p1", "p2"]


async def test_global_pending_distinguishes_callers_with_same_request_id(control) -> None:
    sessions = {
        "WT01": FakeSession(write_delay=0.3),
        "WT02": FakeSession(write_delay=0.3),
        "WT03": FakeSession(write_delay=0.3),
    }
    executor = build_executor(control, sessions, max_queued_batches_global=2)
    try:
        await executor.accept(
            [make_spec("p1", device="WT01")], request_id="shared-req", caller_id="caller-a"
        )
        await executor.accept(
            [make_spec("p2", device="WT02")], request_id="shared-req", caller_id="caller-b"
        )
        # A third distinct (caller, request) must exhaust the global budget even
        # though it reuses the same request_id string.
        with pytest.raises(OverflowError):
            await executor.accept(
                [make_spec("p3", device="WT03")], request_id="shared-req", caller_id="caller-c"
            )
    finally:
        await executor.close()


async def test_pending_continuous_setpoint_supersedes_only_unsent_single(control) -> None:
    session = FakeSession(write_delay=0.08)
    executor = build_executor(
        control, {"WT01": session}, continuous_outputs=frozenset({("WT01", "setpoint")})
    )
    try:
        first = await executor.accept([make_spec("pulse")], request_id="first", caller_id="em")
        old = await executor.accept([make_spec()], request_id="old", caller_id="em")
        new = await executor.accept([make_spec()], request_id="new", caller_id="em")
        results = await _drain(executor, first + old + new)
        assert results[1].state is CommandState.INTERRUPTED
        assert results[1].outcome is CommandOutcome.NOT_SENT
        assert session.one_calls == ["pulse", "setpoint"]
    finally:
        await executor.close()


async def test_two_serial_transactions_have_separate_write_budgets(control) -> None:
    session = FakeSession(write_delay=0.085)
    executor = build_executor(control, {"WT01": session}, write_timeout=0.14)
    try:
        accepted = await executor.accept(
            [make_spec("p"), make_spec("q")], request_id="pair", caller_id="em"
        )
        results = await _drain(executor, accepted)
        assert session.one_calls == ["p", "q"]
        assert all(result.state is CommandState.SUCCEEDED for result in results)
    finally:
        await executor.close()


async def test_replace_whole_queued_pair_without_touching_active_write(control) -> None:
    session = FakeSession(write_delay=0.1)
    executor = build_executor(
        control, {"WT01": session}, continuous_outputs=frozenset({("WT01", "p"), ("WT01", "q")})
    )
    try:
        active = await executor.accept([make_spec("enable")], request_id="first", caller_id="em")
        old = await executor.accept(
            [make_spec("p"), make_spec("q")], request_id="old", caller_id="em"
        )
        new = await executor.accept(
            [make_spec("p", value=1), make_spec("q", value=2)], request_id="new", caller_id="em"
        )
        assert all(r.outcome is CommandOutcome.NOT_SENT for r in await _drain(executor, old))
        assert all(r.state is CommandState.SUCCEEDED for r in await _drain(executor, active + new))
        assert session.one_calls == ["enable", "p", "q"]
    finally:
        await executor.close()


async def test_uncontended_permit_and_cancelled_waiter() -> None:
    import time

    from commander.application.device_queue import QueueEntry
    from commander.application.io_ownership import Permits

    def entry() -> QueueEntry:
        command = AcceptedCommand("c", "r", "operator", make_spec(), datetime.now(UTC), 1)
        return QueueEntry(
            command,
            ProtocolWrite("setpoint", 12.5),
            time.monotonic() + 5,
            asyncio.get_running_loop().create_future(),
        )

    permits = Permits(1)
    first = entry()
    assert await permits.acquire(first)
    assert first.wakeup is None
    waiting = entry()
    task = asyncio.create_task(permits.acquire(waiting))
    await asyncio.sleep(0)
    assert waiting.wakeup is not None
    waiting.terminal_in_queue = True
    waiting.wakeup.set()
    assert not await task
    permits.release()
    assert await permits.acquire(entry())
    # 许可已唤醒队首而协程尚未恢复，此时取消必须交还给下一位。
    head = asyncio.create_task(permits.acquire(entry()))
    next_waiter = asyncio.create_task(permits.acquire(entry()))
    await asyncio.sleep(0)
    permits.release()
    head.cancel()
    with pytest.raises(asyncio.CancelledError):
        await head
    assert await asyncio.wait_for(next_waiter, 1)
    permits.release()
    with pytest.raises(ValueError, match="重复归还"):
        permits.release()


async def test_continuous_batch_reuses_worker_during_sqlite_stall(control, repository, monkeypatch):
    import threading
    from dataclasses import replace
    from time import time_ns

    from commander.application.admission import AdmissionUnavailableError

    gate = threading.Event()
    started = threading.Event()
    append = repository.save

    def stall(events):
        started.set()
        if not gate.wait(5):
            raise TimeoutError
        append(events)

    monkeypatch.setattr(repository, "save", stall)
    session = FakeSession()
    executor = build_executor(
        control, {"WT01": session}, continuous_outputs=frozenset({("WT01", "p")})
    )
    spec = replace(make_spec("p"), expires_at=datetime.now(UTC) + timedelta(seconds=2))

    async def send(key, value=spec):
        return await executor.accept([value], caller_id="energy_manager", request_id=key)

    try:
        key = f"cycle-{time_ns()}-{uuid4().hex}"
        first = await asyncio.wait_for(send(key), 1)
        await _drain(executor, first)
        assert not started.is_set()
        worker = executor._workers["WT01"]
        slot = executor._slots["WT01", "p"]
        assert slot is not None and slot.done
        assert await send(key) == first
        with pytest.raises(FileExistsError):
            await send(key, replace(spec, value=8.0))
        with pytest.raises(AdmissionUnavailableError):
            await send(f"cycle-{time_ns()}-{uuid4().hex}", replace(spec, point_id="pulse"))
        with pytest.raises(AdmissionUnavailableError):
            await send(f"cycle-1-{uuid4().hex}")
        second = await asyncio.wait_for(
            send(f"cycle-{time_ns()}-{uuid4().hex}", replace(spec, value=8.0)), 1
        )
        await _drain(executor, second)
        assert executor._workers["WT01"] is worker
        assert executor._slots["WT01", "p"] is slot
        assert session.one_calls == ["p", "p"]
        assert (await control.get_request(key, "energy_manager"))[0].state == CommandState.SUCCEEDED
    finally:
        gate.set()
        await executor.close()


def test_control_counts_preserve_batch_weight_and_exact_window(monkeypatch):
    from commander.application import metrics

    now = 10.0
    monkeypatch.setattr(metrics, "monotonic", lambda: now)
    monkeypatch.setattr(metrics, "_MAX_SAMPLES", 3)
    report = metrics.CommandMetrics()
    for n in [200, 180, 200, 180]:
        report.accepted(n)
        report.completed("CONFIRMED_SUCCESS")
        now += 1
    counts = report.counters(2000)
    assert counts["control_accepted_total"] == 380
    assert counts["control_completed_total"] == 2
    assert report.counters(0)["control_accepted_total"] == 760
    with pytest.raises(RuntimeError, match="retained"):
        report.counters(4000)


async def test_cycle_receipt_precedes_device_work_and_capacity_releases(control):
    from dataclasses import replace
    from time import time_ns

    from commander.application.admission import AdmissionFullError

    sessions = {d: FakeSession() for d in ("WT01", "WT02")}
    outputs = frozenset((d, p) for d in sessions for p in ("p", "q"))
    executor = build_executor(
        control,
        sessions,
        continuous_outputs=outputs,
        max_queued_batches_global=1,
        max_queued_batches_per_device=1,
    )

    async def submit():
        expiry = datetime.now(UTC) + timedelta(seconds=5)
        return await executor.accept(
            [replace(make_spec(p, device=d), expires_at=expiry) for d, p in sorted(outputs)],
            caller_id="energy_manager",
            request_id=f"cycle-{time_ns()}-{uuid4().hex}",
        )

    try:
        for iteration in range(2):
            batch = await submit()
            assert all(len(session.one_calls) == iteration * 2 for session in sessions.values())
            assert len(executor._occupancy.global_batches) == 1
            assert all(len(b) == 1 for b in executor._occupancy.by_device.values())
            with pytest.raises(AdmissionFullError):
                await submit()
            assert all(x.state is CommandState.SUCCEEDED for x in await _drain(executor, batch))
            assert not executor._occupancy.global_batches
            assert not any(executor._occupancy.by_device.values())
    finally:
        await executor.close()


async def test_item_deadline_frees_queue_before_unrelated_timeout(control) -> None:
    from dataclasses import replace

    gate = asyncio.Event()
    entered = asyncio.Event()

    class Hanging(FakeSession):
        async def write_one(self, write):
            entered.set()
            await gate.wait()
            return ProtocolWriteResult(write.point, WriteOutcome.CONFIRMED_SUCCESS)

    other = FakeSession()
    executor = build_executor(
        control, {"a": Hanging(), "b": other}, global_capacity=1, queue_timeout=5, write_timeout=5
    )
    try:
        await executor.accept([make_spec("p", device="a")], request_id="head", caller_id="op")
        await asyncio.wait_for(entered.wait(), 2)
        due = datetime.now(UTC) + timedelta(milliseconds=150)
        early = replace(make_spec("p", device="b"), expires_at=due)
        valid = replace(make_spec("q", device="b"), expires_at=due + timedelta(seconds=3))
        a, b = await executor.accept([early, valid], request_id="mixed", caller_id="op")
        result = await wait_for_result(executor, a, timeout=1)
        assert result.state is CommandState.EXPIRED and result.outcome is CommandOutcome.NOT_SENT
        assert other.connects == 0
        gate.set()
        assert (await wait_for_result(executor, b, timeout=2)).state is CommandState.SUCCEEDED
        assert other.one_calls == ["q"]
    finally:
        gate.set()
        await executor.close()


async def test_slow_active_power_reply_never_releases_expired_reactive_write(control):
    """同设备 P 应答跨期后拒发旧 Q，下一周期的两个轴仍可写。"""
    from dataclasses import replace
    from time import time_ns

    session = FakeSession(write_delay=0.35)
    executor = build_executor(
        control,
        {"wt": session},
        continuous_outputs=frozenset({("wt", "p"), ("wt", "q")}),
        write_timeout=1,
    )

    async def cycle(seconds: float) -> list[CommandResult]:
        expiry = datetime.now(UTC) + timedelta(seconds=seconds)
        commands = await executor.accept(
            [replace(make_spec(p, device="wt"), expires_at=expiry) for p in ("p", "q")],
            caller_id="energy_manager",
            request_id=f"cycle-{time_ns()}-{uuid4().hex}",
        )
        return await _drain(executor, commands)

    try:
        p, q = await cycle(0.2)
        assert p.state is CommandState.SUCCEEDED and q.state is CommandState.EXPIRED
        assert session.one_calls == ["p"]
        assert all(result.state is CommandState.SUCCEEDED for result in await cycle(2))
        assert session.one_calls == ["p", "p", "q"]
    finally:
        await executor.close()
