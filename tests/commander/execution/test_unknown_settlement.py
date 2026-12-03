"""D6-R3 §5 UNKNOWN 落定语义缺口：正向 io_settled 证据与淘汰保守性。

UNKNOWN/不确定连接的 I/O 只有在外部 fencing 证明 + 持久化恢复审计之后才算
落定；落定淘汰（100k 窗口）只能丢失证据（重新变为未落定），绝不能凭淘汰
伪造落定成功。
"""

from __future__ import annotations

import pytest

from commander.domain.command import CommandState

from tests.commander.component_helpers import FakeSession, build_executor, make_spec

pytestmark = pytest.mark.module


async def test_recovered_unknown_becomes_io_settled_only_after_release(control) -> None:
    """注册恢复 UNKNOWN 不等于落定；释放（fencing+审计后）才 io_settled=True。"""
    executor = build_executor(
        control, {"WT01": FakeSession()}, initially_blocked=frozenset({"WT01"})
    )
    executor.register_recovered_unknown("WT01", ("cmd-1", "cmd-2"))
    # 注册阶段：业务状态 UNKNOWN 但 I/O 未落定，绝不伪造成功。
    assert executor.io_settled("cmd-1", CommandState.UNKNOWN, None) is False
    assert executor.io_settled("cmd-2", CommandState.UNKNOWN, None) is False
    # 未注册的历史 UNKNOWN 同样不落定。
    assert executor.io_settled("cmd-3", CommandState.UNKNOWN, None) is False
    executor.release_recovered_device("WT01")
    # 释放后：正隔离证据成立，UNKNOWN 的 I/O 判定为已落定。
    assert executor.io_settled("cmd-1", CommandState.UNKNOWN, None) is True
    assert executor.io_settled("cmd-2", CommandState.UNKNOWN, None) is True
    assert executor.io_settled("cmd-3", CommandState.UNKNOWN, None) is False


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


async def test_release_requires_registered_and_blocked_device(control) -> None:
    """无外部 fencing 恢复登记的设备禁止释放（防止绕过证明清封锁）。"""
    executor = build_executor(
        control, {"WT01": FakeSession()}, initially_blocked=frozenset({"WT01"})
    )
    with pytest.raises(RuntimeError, match="external fencing required"):
        executor.register_recovered_unknown("WT02", ("cmd-1",))
    executor.register_recovered_unknown("WT01", ("cmd-1",))
    executor.release_recovered_device("WT01")
    with pytest.raises(RuntimeError, match="not safe to release"):
        executor.release_recovered_device("WT01")
    assert executor.io_settled("cmd-1", CommandState.UNKNOWN, None) is True


async def test_blocked_recovered_device_rejects_new_control_until_released(control) -> None:
    """已恢复封锁设备在释放前拒绝新控制；释放后恢复正常受理。"""
    session = FakeSession()
    executor = build_executor(control, {"WT01": session}, initially_blocked=frozenset({"WT01"}))
    executor.register_recovered_unknown("WT01", ("cmd-old",))
    with pytest.raises(RuntimeError, match="device unavailable"):
        await executor.accept([make_spec()], request_id="req-unknown-1", caller_id="op")
    executor.release_recovered_device("WT01")
    accepted = await executor.accept([make_spec()], request_id="req-unknown-2", caller_id="op")
    try:
        assert accepted
    finally:
        await executor.close()
    assert executor.io_settled("cmd-old", CommandState.UNKNOWN, None) is True
