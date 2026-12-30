"""R1-F1 Commander 控制安全专项复测（M-P1-01/02/03）。

全部用例使用真实 SQLite（共享 fixtures）+ 受控会话；执行顺序由
asyncio.Event / 受控时钟偏移决定，不依赖 sleep 碰运气。小轮询仅用于
等待"无论如何都会发生"的收敛，不断言特定调度次序。

覆盖：
  S1 串行批写：内部截止时间（超时回调延迟）、调用方/调度取消、原生异常、
     WRITE_MANY 超时、迟到返回不覆盖终态、后缀零现场写入。
  S2 停机：悬挂 FIFO 队首 + 后续排队、T1 受理与停机竞态、admission lock
     超时、停机与队列过期竞态、多设备并存。
  S3 恢复：initially_blocked 拒绝新控制；无本地 Session 的 isolate_device
     证据缺口复现（F1-GAP-01，整改前记录真实行为，非认可其安全性）。
"""

from __future__ import annotations

import asyncio
import time
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest

from commander.application.control import CommandControl
from commander.domain.command import CommandOutcome, CommandState
from core.application.protocol_contract import (
    ProtocolCapability,
    ProtocolWrite,
    ProtocolWriteResult,
    WriteOutcome,
)
from tests.commander.component_helpers import FakeSession, build_executor, make_spec

from ..conftest import flush_buffer

pytestmark = pytest.mark.module


def _states(buffer: Any, accepted: Any) -> dict[str, CommandState]:
    return {c.spec.point_id: buffer.get_cached(c.command_id).state for c in accepted}


async def _poll(predicate, *, timeout: float = 3.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        await asyncio.sleep(0.005)
    raise AssertionError("condition did not converge within timeout")


class GatedSession(FakeSession):
    """按点脚本化：p0 立即成功；p1 挂起直到 resume；其后点记录即可。"""

    def __init__(self, *, hang_point: str = "p1", **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.hang_point = hang_point
        self.resume = asyncio.Event()
        self.hang_started = asyncio.Event()

    async def write_one(self, write: ProtocolWrite) -> ProtocolWriteResult:
        self.one_calls.append(write.point)
        if write.point == self.hang_point:
            self.hang_started.set()
            await self.resume.wait()
        return ProtocolWriteResult(write.point, WriteOutcome.CONFIRMED_SUCCESS)


# ---------------------------------------------------------------- S1 M-P1-01


async def test_internal_deadline_stops_suffix_when_timeout_callback_delayed(
    control, buffer, monkeypatch
) -> None:
    """S1-2：事件循环尚未调度超时回调时，内部截止时间已禁止后缀。

    受控时钟 = 真实单调时钟 + 偏移。首点放行前把偏移推到写超时之外，
    write_group 内部检查必须先于定时回调触发 SerialWriteError；
    p1/p2 均为 NOT_SENT（而非 UNKNOWN），现场只写 p0。
    """
    import commander.application.queued_executor as qe

    offset = 0.0
    real_monotonic = time.monotonic
    monkeypatch.setattr(qe, "time", SimpleNamespace(monotonic=lambda: real_monotonic() + offset))

    release_first = asyncio.Event()
    first_started = asyncio.Event()

    class FirstGateSession(FakeSession):
        async def write_one(self, write: ProtocolWrite) -> ProtocolWriteResult:
            self.one_calls.append(write.point)
            if write.point == "p0":
                first_started.set()
                await release_first.wait()
            return ProtocolWriteResult(write.point, WriteOutcome.CONFIRMED_SUCCESS)

    session = FirstGateSession()
    # 实际定时器超时 30s，远大于本用例耗时：若后缀被终止，只能来自内部检查。
    executor = build_executor(control, {"WT01": session}, max_batch_points=10, write_timeout=30.0)
    accepted = await executor.accept(
        [make_spec("p0"), make_spec("p1"), make_spec("p2")],
        request_id=f"req-f1-{uuid4().hex}",
        caller_id="op",
    )
    try:
        await asyncio.wait_for(first_started.wait(), timeout=2.0)
        offset = 60.0  # 受控时钟越过 write_deadline；实际定时器超时远未到期
        release_first.set()
        await _poll(
            lambda: all(
                buffer.get_cached(c.command_id).state
                in {
                    CommandState.SUCCEEDED,
                    CommandState.UNKNOWN,
                    CommandState.INTERRUPTED,
                }
                for c in accepted
            )
        )
        assert _states(buffer, accepted) == {
            "p0": CommandState.SUCCEEDED,
            "p1": CommandState.INTERRUPTED,
            "p2": CommandState.INTERRUPTED,
        }
        for c in accepted[1:]:
            result = buffer.get_cached(c.command_id)
            assert result.outcome is CommandOutcome.NOT_SENT
            assert result.error_code == "BATCH_ABORTED_NOT_SENT"
        assert session.one_calls == ["p0"]
        # 内部 SerialWriteError 路径保守阻断设备，物理隔离（close）后解除。
        await _poll(lambda: not executor.blocked_devices())
        assert session.closes >= 1
    finally:
        await executor.close(grace_seconds=5.0)


async def test_dispatcher_cancel_during_inflight_write_suffix_never_sent(control, buffer) -> None:
    """S1-4：执行被取消（CancelledError 分支）后在途 UNKNOWN、后缀 NOT_SENT。

    原生 I/O 迟到返回不得覆盖终态，也不得补发后缀。
    """
    session = GatedSession()
    executor = build_executor(control, {"WT01": session}, max_batch_points=10, write_timeout=30.0)
    accepted = await executor.accept(
        [make_spec("p0"), make_spec("p1"), make_spec("p2")],
        request_id=f"req-f1-{uuid4().hex}",
        caller_id="op",
    )
    try:
        await asyncio.wait_for(session.hang_started.wait(), timeout=2.0)
        worker = executor._workers["WT01"]  # noqa: SLF001
        worker.cancel()
        await _poll(
            lambda: buffer.get_cached(accepted[2].command_id).state is CommandState.INTERRUPTED
        )
        assert _states(buffer, accepted) == {
            "p0": CommandState.SUCCEEDED,
            "p1": CommandState.UNKNOWN,
            "p2": CommandState.INTERRUPTED,
        }
        session.resume.set()
        await _poll(lambda: not executor.blocked_devices())
        assert session.one_calls == ["p0", "p1"]
        assert _states(buffer, accepted)["p1"] is CommandState.UNKNOWN
    finally:
        await executor.close(grace_seconds=5.0)


async def test_native_write_exception_marks_current_unknown_suffix_not_sent(
    control, buffer
) -> None:
    """S1-5：原生写入异常：当前点保守 UNKNOWN，未开始后缀 NOT_SENT。"""
    session = GatedSession()

    async def fail_p1(write: ProtocolWrite) -> ProtocolWriteResult:
        session.one_calls.append(write.point)
        if write.point == "p1":
            raise ConnectionError("native link lost")
        return ProtocolWriteResult(write.point, WriteOutcome.CONFIRMED_SUCCESS)

    session.write_one = fail_p1  # type: ignore[method-assign]
    executor = build_executor(control, {"WT01": session}, max_batch_points=10, write_timeout=5.0)
    accepted = await executor.accept(
        [make_spec("p0"), make_spec("p1"), make_spec("p2")],
        request_id=f"req-f1-{uuid4().hex}",
        caller_id="op",
    )
    try:
        await _poll(
            lambda: buffer.get_cached(accepted[2].command_id).state is CommandState.INTERRUPTED
        )
        assert _states(buffer, accepted) == {
            "p0": CommandState.SUCCEEDED,
            "p1": CommandState.UNKNOWN,
            "p2": CommandState.INTERRUPTED,
        }
        current = buffer.get_cached(accepted[1].command_id)
        assert current.outcome is CommandOutcome.UNKNOWN
        assert current.error_code == "ConnectionError"
        assert buffer.get_cached(accepted[2].command_id).outcome is CommandOutcome.NOT_SENT
        assert session.one_calls == ["p0", "p1"]
    finally:
        await executor.close(grace_seconds=5.0)


async def test_write_many_timeout_marks_whole_batch_unknown_without_resend(control, buffer) -> None:
    """S1-6：WRITE_MANY 单原生调用超时：整批 UNKNOWN，不存在 NOT_SENT 后缀。

    批调用可能已部分生效，不能证明任何点未发送；迟到返回不得覆盖终态，
    且 write_many 只调用一次（不自动重发）。
    """

    class ManyHangSession(FakeSession):
        def __init__(self) -> None:
            super().__init__(
                capabilities=frozenset(
                    {
                        ProtocolCapability.READ,
                        ProtocolCapability.WRITE,
                        ProtocolCapability.WRITE_MANY,
                    }
                )
            )
            self.resume = asyncio.Event()
            self.started = asyncio.Event()

        async def write_many(self, writes):  # noqa: ANN001, ANN202
            points = tuple(w.point for w in writes)
            self.many_calls.append(points)
            self.started.set()
            await self.resume.wait()
            return tuple(ProtocolWriteResult(p, WriteOutcome.CONFIRMED_SUCCESS) for p in points)

    session = ManyHangSession()
    executor = build_executor(control, {"WT01": session}, max_batch_points=10, write_timeout=0.2)
    accepted = await executor.accept(
        [make_spec("p0"), make_spec("p1"), make_spec("p2")],
        request_id=f"req-f1-{uuid4().hex}",
        caller_id="op",
    )
    try:
        await asyncio.wait_for(session.started.wait(), timeout=2.0)
        await _poll(
            lambda: all(
                buffer.get_cached(c.command_id).state is CommandState.UNKNOWN for c in accepted
            )
        )
        session.resume.set()
        await _poll(lambda: not executor.blocked_devices())
        assert len(session.many_calls) == 1
        assert session.one_calls == []
        assert all(buffer.get_cached(c.command_id).state is CommandState.UNKNOWN for c in accepted)
    finally:
        await executor.close(grace_seconds=5.0)


# ---------------------------------------------------------------- S2 M-P1-02


async def test_close_with_hung_fifo_head_terminalizes_all_queued_followers(
    control, buffer, repository, sqlite_writer, persistence
) -> None:
    """S2-1/S2-6：悬挂队首不得使后续未开始命令永久 ACCEPTED。

    后续命令（不同 request_id、跨设备）全部 INTERRUPTED/NOT_SENT；
    停机显式报告残留阻断设备；在途 I/O 所有权不被逻辑终态提前释放。
    """
    session = GatedSession(hang_point="head")
    other = FakeSession()
    executor = build_executor(
        control,
        {"WT01": session, "WT02": other},
        max_batch_points=1,
        write_timeout=30.0,
        global_capacity=4,
    )
    head = await executor.accept(
        [make_spec("head")], request_id=f"req-f1-{uuid4().hex}", caller_id="op"
    )
    await asyncio.wait_for(session.hang_started.wait(), timeout=2.0)
    from commander.domain.command import AcceptedCommand

    followers: list[AcceptedCommand] = []
    for point in ("f1", "f2"):
        followers += await executor.accept(
            [make_spec(point)], request_id=f"req-f1-{uuid4().hex}", caller_id="op"
        )
    # 另一台正常设备的命令在停机前正常完成，证明跨设备不受悬挂队首牵连。
    normal = await executor.accept(
        [make_spec("ok", device="WT02")], request_id=f"req-f1-{uuid4().hex}", caller_id="op"
    )
    await _poll(lambda: buffer.get_cached(normal[0].command_id).state is CommandState.SUCCEEDED)

    residual = await executor.close(grace_seconds=0.2)
    assert "WT01" in residual  # 停机失败显式报告，不伪装 STOPPED
    for c in followers:
        result = buffer.get_cached(c.command_id)
        assert result.state is CommandState.INTERRUPTED
        assert result.outcome is CommandOutcome.NOT_SENT
        assert result.error_code == "SERVICE_STOPPING"
    assert buffer.get_cached(normal[0].command_id).state is CommandState.SUCCEEDED
    # 队首原生 I/O 仍在途：不得被伪造成已终结（UNKNOWN 只能由写超时/恢复裁决）。
    head_result = buffer.get_cached(head[0].command_id)
    assert head_result.state in {CommandState.ACCEPTED, CommandState.EXECUTING}
    assert session.open  # 未安全收敛的 I/O 不释放会话所有权
    # 落盘后终态事件不重复：每个 follower 恰好一条 COMPLETED。
    await flush_buffer(buffer, persistence)
    for follower in followers:
        saved = sqlite_writer.submit(repository.get, follower.command_id).result()
        assert saved.state is CommandState.INTERRUPTED and saved.outcome is CommandOutcome.NOT_SENT
    session.resume.set()


async def test_close_during_durable_admission_terminalizes_accepted_commands(
    repository, sqlite_writer, buffer, persistence
) -> None:
    """S2-2：T1 受理挂起期间开始停机：T1 落定后立即终结，绝不入队执行。"""
    entered = asyncio.Event()
    release = asyncio.Event()

    class GatedControl(CommandControl):
        async def accept(self, commands, *, caller_id, **kwargs):  # noqa: ANN001, ANN202
            entered.set()
            await release.wait()
            return await super().accept(commands, caller_id=caller_id, **kwargs)

    gated = GatedControl(repository, sqlite_writer, buffer)
    session = FakeSession()
    executor = build_executor(gated, {"WT01": session})
    accept_task = asyncio.create_task(
        executor.accept([make_spec("p0")], request_id=f"req-f1-{uuid4().hex}", caller_id="op")
    )
    await asyncio.wait_for(entered.wait(), timeout=2.0)
    close_task = asyncio.create_task(executor.close(grace_seconds=0.2))
    # 停机先开始（admission lock 被受理持有 → close 记录 __admission__ 失败标记）。
    residual = await asyncio.wait_for(close_task, timeout=3.0)
    assert "__admission__" in residual
    release.set()
    accepted = await asyncio.wait_for(accept_task, timeout=2.0)
    result = buffer.get_cached(accepted[0].command_id)
    assert result.state is CommandState.INTERRUPTED
    assert result.outcome is CommandOutcome.NOT_SENT
    assert result.error_code == "SERVICE_STOPPING"
    assert session.one_calls == []
    assert executor.pending_commands() == 0


async def test_close_admission_lock_timeout_still_terminalizes_queue_and_reports_failure(
    control, buffer
) -> None:
    """S2-3：admission lock 超时：仍终结排队命令，返回值显式携带 __admission__。"""
    session = GatedSession(hang_point="head")
    executor = build_executor(control, {"WT01": session}, max_batch_points=1, write_timeout=30.0)
    await executor.accept([make_spec("head")], request_id=f"req-f1-{uuid4().hex}", caller_id="op")
    await asyncio.wait_for(session.hang_started.wait(), timeout=2.0)
    follower = await executor.accept(
        [make_spec("f1")], request_id=f"req-f1-{uuid4().hex}", caller_id="op"
    )
    # 人为持有受理锁，模拟另一条受理路径在停机期间迟迟不释放。
    await executor._admission_lock.acquire()  # noqa: SLF001
    try:
        residual = await executor.close(grace_seconds=0.2)
    finally:
        executor._admission_lock.release()  # noqa: SLF001
    assert "__admission__" in residual
    assert "WT01" in residual
    result = buffer.get_cached(follower[0].command_id)
    assert result.state is CommandState.INTERRUPTED
    assert result.outcome is CommandOutcome.NOT_SENT
    session.resume.set()


async def test_close_racing_queue_expiry_produces_exactly_one_terminal_outcome(
    control, buffer, monkeypatch
) -> None:
    """S2-4/S2-5：停机与队列过期/等待取消竞态：终态唯一，不重复产生终态事件。

    两种合法终态（EXPIRED 或 INTERRUPTED）均可接受，但 control.complete
    对同一命令的终态转移必须恰好一次。
    """
    session = GatedSession(hang_point="head")
    executor = build_executor(
        control,
        {"WT01": session},
        max_batch_points=1,
        write_timeout=30.0,
        queue_timeout=0.15,
    )
    terminal_calls: list[str] = []
    original = control.complete

    async def spy(*args, **kwargs):  # noqa: ANN002, ANN003, ANN202
        terminal_calls.append(args[0])
        return await original(*args, **kwargs)

    monkeypatch.setattr(control, "complete", spy)
    await executor.accept([make_spec("head")], request_id=f"req-f1-{uuid4().hex}", caller_id="op")
    await asyncio.wait_for(session.hang_started.wait(), timeout=2.0)
    follower = await executor.accept(
        [make_spec("f1")], request_id=f"req-f1-{uuid4().hex}", caller_id="op"
    )
    waiter = asyncio.create_task(executor.wait(follower[0].command_id))
    await asyncio.sleep(0.05)  # 让过期与停机窗口重叠；两种次序都合法
    residual = await executor.close(grace_seconds=0.5)
    assert "WT01" in residual
    await asyncio.wait_for(waiter, timeout=2.0)
    result = buffer.get_cached(follower[0].command_id)
    assert result.state in {CommandState.EXPIRED, CommandState.INTERRUPTED}
    assert result.outcome is CommandOutcome.NOT_SENT
    assert terminal_calls.count(follower[0].command_id) == 1
    session.resume.set()


# ---------------------------------------------------------------- S3 M-P1-03


async def test_recovered_blocked_device_rejects_new_control_at_admission(control) -> None:
    """S3：恢复的不确定设备在受理阶段即拒绝新冲突命令，不产生任何现场 I/O。"""
    session = FakeSession()
    executor = build_executor(
        control, {"WT01": session, "WT02": FakeSession()}, initially_blocked=frozenset({"WT01"})
    )
    with pytest.raises(RuntimeError, match="device unavailable"):
        await executor.accept([make_spec("p0")], request_id=f"req-f1-{uuid4().hex}", caller_id="op")
    assert session.one_calls == [] and session.many_calls == []
    # 恢复设备与其他正常设备并存：阻断集合精确到设备，不波及其他设备。
    assert executor.blocked_devices() == frozenset({"WT01"})
    await executor.close(grace_seconds=1.0)


async def test_isolate_without_local_session_fails_closed_and_keeps_block(control) -> None:
    """S3-5 F1-GAP-01 复测：无本地 Session=无可信证据，isolate 必须失败关闭。

    断言：返回 False；设备保持 BLOCKED；保留额度不释放；UNKNOWN 不被判定
    io_settled；新冲突命令仍被拒绝；并发/重复解除均安全失败。
    """
    session = FakeSession()
    executor = build_executor(control, {"WT01": session}, initially_blocked=frozenset({"WT01"}))
    assert executor._pool.active == {}  # noqa: SLF001  # 旧进程 I/O 无本地句柄
    retained_before = dict(executor._permits.retained)  # noqa: SLF001
    settled_before = set(executor._evidence.settled)  # noqa: SLF001
    # 并发解除与重复解除：全部返回 False，且无任何副作用。
    results = await asyncio.gather(executor.isolate_device("WT01"), executor.isolate_device("WT01"))
    assert list(results) == [False, False]
    assert await executor.isolate_device("WT01") is False
    assert executor.blocked_devices() == frozenset({"WT01"})
    assert dict(executor._permits.retained) == retained_before  # noqa: SLF001
    assert set(executor._evidence.settled) == settled_before  # noqa: SLF001
    assert session.closes == 0  # 不得"新建 Session 后立即关闭"伪造证据
    assert session.connects == 0
    with pytest.raises(RuntimeError, match="device unavailable"):
        await executor.accept([make_spec("p0")], request_id=f"req-f1-{uuid4().hex}", caller_id="op")
    assert session.one_calls == [] and session.many_calls == []
    await executor.close(grace_seconds=1.0)


async def test_isolate_with_local_session_closes_and_unblocks_without_regression(
    control,
) -> None:
    """F1-GAP-01 不得退化正常路径：有本地 Session 时物理关闭后才解除阻断。

    关闭成功 → True 且解除；重复解除幂等返回 False（已非 BLOCKED）；
    解除后设备可安全接受新命令。
    """
    session = FakeSession()
    executor = build_executor(control, {"WT01": session})
    # 这是运行期本地阻断，不是崩溃恢复 UNKNOWN；本地物理关闭路径仍适用。
    vars(executor)["_blocked"].add("WT01")
    # 模拟旧配置会话仍存在（例如热重载/运行期阻断），会话物理关闭即证据。
    vars(executor)["_pool"].active["WT01"] = session
    session.open = True
    cleared = await executor.isolate_device("WT01")
    assert cleared is True
    assert session.closes == 1
    assert session.open is False
    assert executor.blocked_devices() == frozenset()
    assert await executor.isolate_device("WT01") is False  # 重复解除安全幂等
    accepted = await executor.accept(
        [make_spec("p0")], request_id=f"req-f1-{uuid4().hex}", caller_id="op"
    )
    await asyncio.gather(executor.wait(accepted[0].command_id))
    assert session.one_calls == ["p0"]  # 解除后可安全接受新命令
    await executor.close(grace_seconds=1.0)


async def test_isolate_session_close_failure_keeps_block_and_allows_retry(control) -> None:
    """隔离失败（物理 close 异常）：保持 BLOCKED，隔离任务句柄清理后可重试。"""
    session = FakeSession(close_error=ConnectionError("close failed"))
    executor = build_executor(control, {"WT01": session})
    vars(executor)["_blocked"].add("WT01")
    vars(executor)["_pool"].active["WT01"] = session
    session.open = True
    assert await executor.isolate_device("WT01") is False
    assert executor.blocked_devices() == frozenset({"WT01"})
    assert session.open is True  # 未物理关闭，不得放行
    # 并发解除共用同一隔离任务；失败后清理句柄，恢复 close 后可成功重试。
    session._close_error = None  # noqa: SLF001
    results = await asyncio.gather(executor.isolate_device("WT01"), executor.isolate_device("WT01"))
    assert list(results) == [True, True]
    assert session.closes == 2  # 首次失败 + 重试成功（并发共享同一次重试）
    assert executor.blocked_devices() == frozenset()
    await executor.close(grace_seconds=1.0)


@pytest.mark.parametrize("late_error", [False, True])
async def test_resident_write_timeout_does_not_hold_healthy_device(control, late_error):
    entered = asyncio.Event()
    release = asyncio.Event()
    owners: dict[str, asyncio.Task[object]] = {}

    class Recording(FakeSession):
        def __init__(self, device):
            super().__init__()
            self.device = device

        async def write_one(self, write):
            owner = asyncio.current_task()
            assert owner is executor._workers[self.device]
            assert owner is owners.setdefault(self.device, owner)
            self.one_calls.append(write.point)
            if self.device == "slow" and write.point == "q":
                entered.set()
                await release.wait()
                if late_error:
                    raise OSError("late failure")
            return ProtocolWriteResult(write.point, WriteOutcome.CONFIRMED_SUCCESS)

    sessions = {key: Recording(key) for key in ("slow", "fast")}
    executor = build_executor(control, sessions, global_capacity=2, write_timeout=0.08)
    try:
        batch = await executor.accept(
            [make_spec(p, device="slow") for p in ("p", "q", "suffix")],
            caller_id="op",
            request_id="slow",
        )
        await asyncio.wait_for(entered.wait(), 2)
        async with asyncio.timeout(2):
            results = [await executor.wait(c.command_id) for c in batch]
            assert all(r is not None for r in results)
            assert [r.outcome for r in results if r is not None] == [
                CommandOutcome.CONFIRMED_SUCCESS,
                CommandOutcome.UNKNOWN,
                CommandOutcome.NOT_SENT,
            ]
            assert executor.blocked_devices() == {"slow"}
            for i in range(3):
                (other,) = await executor.accept(
                    [make_spec("p", device="fast")], caller_id="op", request_id=f"fast-{i}"
                )
                other_result = await executor.wait(other.command_id)
                assert other_result and other_result.state is CommandState.SUCCEEDED
            assert not owners["slow"].done() and not sessions["slow"].closes
            assert not await executor.isolate_device("slow")
            release.set()
            await _poll(lambda: bool(sessions["slow"].closes))
            assert sessions["slow"].one_calls == ["p", "q"]
            assert sessions["fast"].one_calls == ["p"] * 3
            assert (await control.get_command(batch[1].command_id)).state is CommandState.UNKNOWN
    finally:
        release.set()
        await executor.close()
