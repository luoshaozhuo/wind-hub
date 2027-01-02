"""设备旧写入收敛、结果独立性及缓存淘汰。"""

from __future__ import annotations

import pytest

from commander.domain.command import CommandOutcome, CommandState
from tests.commander.component_helpers import (
    FakeSession,
    build_executor,
    make_spec,
    wait_for_result,
)

pytestmark = pytest.mark.module


async def test_settled_evidence_eviction_is_conservative(control) -> None:
    """100k 落定证据窗口淘汰后回退为未落定，绝不凭淘汰宣称落定。"""
    executor = build_executor(control, {"WT01": FakeSession()})
    for index in range(100_001):
        executor._evidence.record(f"cmd-{index}")
    # 淘汰窗口=100_000：最旧的证据丢失 → 重新报告未落定（保守方向）。
    assert executor.io_settled("cmd-0", CommandState.UNKNOWN, None) is False
    # 未淘汰的证据保持落定。
    assert executor.io_settled("cmd-100000", CommandState.UNKNOWN, None) is True
    assert executor.io_settled("cmd-50000", CommandState.UNKNOWN, None) is True
    # 明确终态不受淘汰影响。
    assert executor.io_settled("cmd-0", CommandState.SUCCEEDED, None) is True
    assert executor.io_settled("cmd-0", CommandState.FAILED, "X") is True


async def test_connect_uncertainty_requires_settled_evidence(control) -> None:
    """CONNECT_* 不确定错误码与 UNKNOWN 同等：无证据即不落定。"""
    executor = build_executor(control, {"WT01": FakeSession()})
    assert executor.io_settled("cmd-1", CommandState.FAILED, "CONNECT_TIMEOUT") is False
    assert executor.io_settled("cmd-1", CommandState.FAILED, "CONNECT_FAILED") is False
    executor._evidence.record("cmd-1")
    assert executor.io_settled("cmd-1", CommandState.FAILED, "CONNECT_TIMEOUT") is True
    assert executor.io_settled("cmd-1", CommandState.FAILED, "CONNECT_FAILED") is True
    # 其他失败错误码默认按终态处理。
    assert executor.io_settled("cmd-2", CommandState.FAILED, "WRITE_ERROR") is True


class _QuerySession(FakeSession):
    def __init__(self) -> None:
        super().__init__()
        self.confirmed: set[str] = set()
        self.queries: list[str] = []

    async def write_settled(self, command_id: str) -> bool:
        self.queries.append(command_id)
        return command_id in self.confirmed


async def _unfinished(control):
    commands = await control.accept([make_spec(), make_spec("q")], caller_id="op", request_id="old")
    ids = tuple(command.command_id for command in commands)
    control.complete_many(
        tuple((ident, CommandState.UNKNOWN, CommandOutcome.UNKNOWN, None) for ident in ids)
    )
    await control._buffer.wait_persisted(ids)
    return ids


async def test_recovered_unknown_becomes_io_settled_only_after_release(control) -> None:
    ids = await _unfinished(control)
    session = _QuerySession()
    executor = build_executor(control, {"WT01": session}, initially_blocked=frozenset({"WT01"}))
    session.confirmed.add(ids[0])
    assert not await executor.isolate_device("WT01")
    assert not any(await control.pending_unknown("WT02"))
    assert not executor.io_settled(ids[0], CommandState.UNKNOWN, None)
    session.confirmed.add(ids[1])
    assert await executor.isolate_device("WT01")
    for ident in ids:
        assert executor.io_settled(ident, CommandState.UNKNOWN, None)
        assert not await control.pending_unknown("WT01")
        assert (await control.get_command(ident)).state == CommandState.UNKNOWN
    assert not session.one_calls and not session.many_calls
    assert not await executor.isolate_device("WT01")
    assert not await executor.close()


async def test_blocked_recovered_device_rejects_new_control_until_released(control, caplog) -> None:
    ids = await _unfinished(control)
    session = _QuerySession()
    executor = build_executor(
        control, {"WT01": session, "WT02": FakeSession()}, initially_blocked=frozenset({"WT01"})
    )
    with pytest.raises(RuntimeError, match="device unavailable"):
        await executor.accept([make_spec()], request_id="conflict", caller_id="op")
    assert "blocked=True reloading=False recovered=True" in caplog.text
    assert "conflict" not in caplog.text
    (other,) = await executor.accept([make_spec(device="WT02")], request_id="other", caller_id="op")
    assert (await wait_for_result(executor, other)).state == CommandState.SUCCEEDED
    assert not await executor.isolate_device("WT01")
    session.confirmed.update(ids)
    assert await executor.isolate_device("WT01")
    old = await executor.accept([make_spec(), make_spec("q")], request_id="old", caller_id="op")
    assert tuple(c.command_id for c in old) == ids
    (new,) = await executor.accept([make_spec()], request_id="new", caller_id="op")
    assert (await wait_for_result(executor, new)).state == CommandState.SUCCEEDED
    assert session.one_calls == ["setpoint"]
    assert not await executor.close()


async def test_no_session_evidence_keeps_block(control) -> None:
    await _unfinished(control)
    executor = build_executor(
        control, {"WT01": FakeSession()}, initially_blocked=frozenset({"WT01"})
    )
    assert not await executor.isolate_device("WT01")
    assert await executor.close() == {"WT01"}


@pytest.mark.parametrize(
    "mode",
    [
        "late_ack",
        "ads",
        "iec104",
        "lost",
        "wrong_point",
        "no_dispatch",
        "close_failed",
        "stale",
        "naive",
    ],
)
async def test_late_original_protocol_response_isolation(control, mode):
    import asyncio
    from datetime import UTC, datetime

    from commander.infrastructure.adapters.outbound.protocol import ProtocolSession
    from core.application.protocol_contract import ProtocolWriteResult, WriteOutcome

    entered = asyncio.Event()
    release = asyncio.Event()

    class Driver(FakeSession):
        async def write_one(self, write):
            self.one_calls.append(write.point)
            stamp = datetime.now(UTC)
            if mode == "stale":
                stamp = stamp.replace(year=2000)
            if mode == "naive":
                stamp = stamp.replace(tzinfo=None)
            if len(self.one_calls) == 1:
                entered.set()
                await release.wait()
            return ProtocolWriteResult(
                "other" if mode == "wrong_point" else write.point,
                WriteOutcome.UNKNOWN if mode == "lost" else WriteOutcome.CONFIRMED_SUCCESS,
                dispatched_at=None if mode == "no_dispatch" else stamp,
            )

    raw = Driver(close_error=RuntimeError("close failed") if mode == "close_failed" else None)
    target = ProtocolSession("WT01", raw, protocol=mode if mode in {"ads", "iec104"} else "modbus")
    peer = FakeSession()
    executor = build_executor(control, {"WT01": target, "WT02": peer}, write_timeout=0.05)
    try:
        (first,) = await executor.accept([make_spec()], caller_id="gateway", request_id="old")
        await asyncio.wait_for(entered.wait(), 2)
        old = await wait_for_result(executor, first)
        assert old.state is CommandState.UNKNOWN
        assert executor.blocked_devices() == {"WT01"}
        (other,) = await executor.accept(
            [make_spec(device="WT02")], caller_id="gateway", request_id="unrelated"
        )
        assert (await wait_for_result(executor, other)).state is CommandState.SUCCEEDED
        assert not executor.io_settled(first.command_id, CommandState.UNKNOWN, None)
        release.set()
        async with asyncio.timeout(2):
            while not raw.closes or executor._auto_recovery:
                await asyncio.sleep(0.005)
        assert executor.io_settled(first.command_id, CommandState.UNKNOWN, None) == (
            mode in {"late_ack", "ads"}
        )
        assert (await control.get_command(first.command_id)).state is CommandState.UNKNOWN
        assert raw.one_calls == ["setpoint"]
        if mode in {"late_ack", "ads"}:
            assert not executor.blocked_devices()
            (new,) = await executor.accept([make_spec()], caller_id="gateway", request_id="fresh")
            assert (await wait_for_result(executor, new)).state is CommandState.SUCCEEDED
            assert raw.one_calls == ["setpoint", "setpoint"]
        else:
            assert executor.blocked_devices() == {"WT01"}
    finally:
        release.set()
        await executor.close(grace_seconds=0.2)


async def test_prepared_write_reused_without_replaying_request(control):
    from commander.application.queued_executor import QueuedExecutor
    from commander.infrastructure.adapters.outbound.protocol import ProtocolSession
    from tests.commander.component_helpers import prepare_write

    prepared = []
    sent = []

    def prepare(spec):
        write = prepare_write(spec)
        prepared.append(write)
        return write

    class Driver(FakeSession):
        async def write_one(self, write):
            sent.append(write)
            return await super().write_one(write)

    session = ProtocolSession("WT01", Driver(), protocol="modbus")
    executor = QueuedExecutor(control, lambda _: session, lambda _: True, prepare)
    try:
        specs = (make_spec("P"), make_spec("Q", value=-2.0))
        commands = await executor.accept(specs, caller_id="energy_manager", request_id="pq")
        for command in commands:
            assert (await wait_for_result(executor, command)).state is CommandState.SUCCEEDED
        replay = await executor.accept(specs, caller_id="energy_manager", request_id="pq")
        assert replay == commands
        assert len(prepared) == len(sent) == 2
        assert sent[0] is prepared[0] and sent[1] is prepared[1]
    finally:
        await executor.close()
