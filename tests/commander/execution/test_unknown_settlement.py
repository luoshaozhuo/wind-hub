"""设备旧写入收敛、结果独立性及缓存淘汰。"""

from __future__ import annotations

import pytest

from commander.domain.command import CommandOutcome, CommandState
from tests.commander.component_helpers import FakeSession, build_executor, make_spec

pytestmark = pytest.mark.module


async def test_settled_evidence_eviction_is_conservative(control) -> None:
    """100k 落定证据窗口淘汰后回退为未落定，绝不凭淘汰宣称落定。"""
    executor = build_executor(control, {"WT01": FakeSession()})
    for index in range(100_001):
        executor._record_io_settled(f"cmd-{index}")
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
    executor._record_io_settled("cmd-1")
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
    await control.complete_many(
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
    assert not await control.has_settlement(ids[0])
    session.confirmed.add(ids[1])
    assert await executor.isolate_device("WT01")
    for ident in ids:
        assert await control.has_settlement(ident)
        assert executor.io_settled(ident, CommandState.UNKNOWN, None)
        assert (await control.get_command(ident)).state == CommandState.UNKNOWN
    assert not session.one_calls and not session.many_calls
    assert not await executor.isolate_device("WT01")
    assert not await executor.close()


async def test_blocked_recovered_device_rejects_new_control_until_released(control) -> None:
    ids = await _unfinished(control)
    session = _QuerySession()
    executor = build_executor(
        control, {"WT01": session, "WT02": FakeSession()}, initially_blocked=frozenset({"WT01"})
    )
    with pytest.raises(RuntimeError, match="device unavailable"):
        await executor.accept([make_spec()], request_id="conflict", caller_id="op")
    (other,) = await executor.accept([make_spec(device="WT02")], request_id="other", caller_id="op")
    assert (await executor.wait(other.command_id)).state == CommandState.SUCCEEDED
    assert not await executor.isolate_device("WT01")
    session.confirmed.update(ids)
    assert await executor.isolate_device("WT01")
    old = await executor.accept([make_spec(), make_spec("q")], request_id="old", caller_id="op")
    assert tuple(c.command_id for c in old) == ids
    (new,) = await executor.accept([make_spec()], request_id="new", caller_id="op")
    assert (await executor.wait(new.command_id)).state == CommandState.SUCCEEDED
    assert session.one_calls == ["setpoint"]
    assert not await executor.close()


async def test_no_session_evidence_keeps_block(control) -> None:
    await _unfinished(control)
    executor = build_executor(
        control, {"WT01": FakeSession()}, initially_blocked=frozenset({"WT01"})
    )
    assert not await executor.isolate_device("WT01")
    assert await executor.close() == {"WT01"}
