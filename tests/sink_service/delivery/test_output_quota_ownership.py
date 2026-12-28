"""OutputQuota 物理端点所有权矩阵（任务书 §5）。

对真实 OutputQuota 逐项裁决配额所有权：确定性失败与原生 UNKNOWN 的区分、
异常/取消/超时不提前释放、共享端点整体隔离、STOP/require_safe_shutdown
不得绕过未决 I/O。故障注入直接落在配额契约层，不以虚构成功回调自证。
"""

from __future__ import annotations

import asyncio

import pytest

from sink_service.application.output_quota import OutputQuota
from sink_service.domain.value_objects.outcome import BatchOutcome

pytestmark = [pytest.mark.module, pytest.mark.reliability]


def _quota(
    *, global_capacity: int = 4, sink_capacity: int = 2, shared: bool = False
) -> OutputQuota:
    sinks = {"sink-a": sink_capacity}
    endpoints = {"sink-a": "redis.local:6379"}
    if shared:
        sinks["sink-b"] = sink_capacity
        endpoints["sink-b"] = "redis.local:6379"
    return OutputQuota(global_capacity=global_capacity, sink_capacities=sinks, endpoints=endpoints)


async def _unknown_outcome() -> BatchOutcome:
    return BatchOutcome((), (), error="lost ACK", failed_attempts=1, native_unknown=True)


async def _deterministic_failure() -> BatchOutcome:
    return BatchOutcome((), (), error="PERMANENT_KAFKA_RECORD_TOO_LARGE", failed_attempts=1)


async def test_success_releases_permit() -> None:
    quota = _quota()

    async def write() -> BatchOutcome:
        return BatchOutcome((0,), (0,), successful_attempts=1)

    result = await quota.run("sink-a", write)
    assert result.delivered == (0,)
    assert quota.in_flight == 0
    assert not quota.quarantined_endpoints
    await quota.require_safe_shutdown()


async def test_deterministic_failure_releases_permit() -> None:
    """确定性业务拒绝（可证明未写入）必须放行配额，不得永久隔离端点。"""
    quota = _quota()
    outcome = await quota.run("sink-a", _deterministic_failure)
    assert outcome.error == "PERMANENT_KAFKA_RECORD_TOO_LARGE"
    assert not outcome.native_unknown
    assert quota.in_flight == 0
    assert not quota.quarantined_endpoints
    await quota.require_safe_shutdown()


async def test_native_unknown_quarantines_endpoint_and_retains_permit() -> None:
    quota = _quota()
    await quota.run("sink-a", _unknown_outcome)
    assert "redis.local:6379" in quota.quarantined_endpoints
    assert quota.in_flight == 1  # 未终局不释放
    with pytest.raises(RuntimeError, match="remains quarantined"):
        await quota.require_safe_shutdown()
    with pytest.raises(RuntimeError, match="UNKNOWN native I/O"):
        await quota.run("sink-a", _deterministic_failure)


async def test_normal_return_outcome_cannot_mask_unknown() -> None:
    """带 delivered 的正常返回若 native_unknown=True 仍须隔离（§5.9）。"""
    quota = _quota()

    async def masked() -> BatchOutcome:
        return BatchOutcome((0,), (0,), error="?", native_unknown=True)

    await quota.run("sink-a", masked)
    assert "redis.local:6379" in quota.quarantined_endpoints


@pytest.mark.parametrize("error", [OSError("reset"), TimeoutError("drain"), RuntimeError("x")])
async def test_exceptional_native_completion_quarantines(error: Exception) -> None:
    quota = _quota()

    async def boom() -> BatchOutcome:
        raise error

    with pytest.raises(type(error)):
        await quota.run("sink-a", boom)
    assert "redis.local:6379" in quota.quarantined_endpoints
    assert quota.in_flight == 1


async def test_cancelled_native_task_quarantines() -> None:
    quota = _quota()

    async def cancelled_write() -> BatchOutcome:
        raise asyncio.CancelledError

    with pytest.raises(asyncio.CancelledError):
        await quota.run("sink-a", cancelled_write)
    assert "redis.local:6379" in quota.quarantined_endpoints


async def test_shared_endpoint_isolates_every_sink_id() -> None:
    """一个 Sink ID 的 UNKNOWN 冻结共享该物理端点的全部 Sink ID（§5.7）。"""
    quota = _quota(shared=True)
    await quota.run("sink-a", _unknown_outcome)
    with pytest.raises(RuntimeError, match="UNKNOWN native I/O"):
        await quota.run("sink-b", _deterministic_failure)
    assert quota.unsettled_for_sink("sink-b")


async def test_queued_admission_wakes_into_quarantine_not_io() -> None:
    """准入排队期间端点被隔离：唤醒后必须拒绝，而不是进入原生 I/O。"""
    quota = _quota(global_capacity=1, sink_capacity=1, shared=True)
    release = asyncio.Event()
    entered = asyncio.Event()

    async def slow_unknown() -> BatchOutcome:
        entered.set()
        await release.wait()
        return await _unknown_outcome()

    first = asyncio.create_task(quota.run("sink-a", slow_unknown))
    await entered.wait()
    second = asyncio.create_task(quota.run("sink-b", _deterministic_failure))
    await asyncio.sleep(0)
    release.set()
    await first
    with pytest.raises(RuntimeError, match="UNKNOWN native I/O"):
        await second


async def test_require_safe_shutdown_refuses_while_in_flight() -> None:
    quota = _quota()
    release = asyncio.Event()

    async def pending() -> BatchOutcome:
        await release.wait()
        return BatchOutcome((0,), (0,))

    task = asyncio.create_task(quota.run("sink-a", pending))
    await asyncio.sleep(0)
    with pytest.raises(RuntimeError, match="permits remain in flight"):
        await quota.require_safe_shutdown()
    release.set()
    await task
    await quota.require_safe_shutdown()


async def test_non_batch_result_still_releases_permit() -> None:
    quota = OutputQuota(
        global_capacity=2, sink_capacities={"sink-a": 2}, endpoints={"sink-a": "ep"}
    )
    marker = object()

    async def generic() -> object:
        return marker

    assert await quota.run("sink-a", generic) is marker
    assert quota.in_flight == 0


async def test_shutdown_drains_completed_release_before_discard_callback() -> None:
    """已完成任务的回调尚未执行时，停机不能同步空转。"""
    quota = _quota()
    await quota._acquire("sink-a")
    release = asyncio.create_task(quota._release("sink-a"))
    await release
    quota._release_tasks.add(release)
    release.add_done_callback(quota._release_tasks.discard)
    await quota.require_safe_shutdown()
    assert not quota._release_tasks
    assert quota.in_flight == 0


async def test_shared_endpoint_waits_for_authoritative_fence() -> None:
    quota = _quota(shared=True)
    started = asyncio.Event()
    resume = asyncio.Event()

    async def fence() -> None:
        started.set()
        await resume.wait()

    owner = asyncio.create_task(quota.run("sink-a", _unknown_outcome, fence_unknown=fence))
    await asyncio.wait_for(started.wait(), 1)
    sibling = asyncio.create_task(quota.run("sink-b", _deterministic_failure))
    await asyncio.sleep(0)
    assert quota.in_flight == 1 and not sibling.done()
    with pytest.raises(RuntimeError, match="in flight"):
        await quota.require_safe_shutdown()
    resume.set()
    assert (await owner).native_unknown
    await asyncio.wait_for(sibling, 1)
    await quota.require_safe_shutdown()


async def test_failed_fence_preserves_quarantine() -> None:
    quota = _quota(shared=True)

    async def fence() -> None:
        raise ValueError("no fence")

    with pytest.raises(ValueError, match="no fence"):
        await quota.run("sink-a", _unknown_outcome, fence_unknown=fence)
    with pytest.raises(RuntimeError, match="UNKNOWN"):
        await quota.run("sink-b", _deterministic_failure)
    assert quota.in_flight == 1


@pytest.mark.asyncio
async def test_terminal_unknown_isolates_target_not_shared_source() -> None:
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from sink_service.infrastructure.reliable_runtime import CurrentReliableDeliveryRuntime

    quota = _quota(shared=True)

    async def unknown() -> BatchOutcome:
        return BatchOutcome((), (), "native confirmation lost", native_unknown=True)

    await quota.run("sink-a", unknown)
    runtime = object.__new__(CurrentReliableDeliveryRuntime)
    runtime._stop = asyncio.Event()
    runtime._subscription = SimpleNamespace(fetch=AsyncMock())
    runtime._definition = SimpleNamespace(sink_id="sink-b")
    runtime.output_quota = quota
    runtime._subscription.fetch.return_value = []
    assert await asyncio.wait_for(runtime._fetch_messages(), 1) == []
    runtime._subscription.fetch.assert_awaited_once()
    with pytest.raises(RuntimeError, match="quarantined"):
        await quota.require_safe_shutdown()


async def test_frozen_quota_returns_thirteen_unsent_without_abandoning_four_writes():
    import time
    from unittest.mock import AsyncMock

    from sink_service.infrastructure.adapters.outbound.kafka_pool import SharedKafkaOutput

    quota = _quota(sink_capacity=4)
    arrived = asyncio.Event()
    resume = asyncio.Event()
    calls = set()

    async def send(payloads, *, key, stripe):
        calls.add(key)
        if len(calls) == 4:
            arrived.set()
        await resume.wait()
        return BatchOutcome((0,), (0,))

    writer = AsyncMock()
    writer.write_encoded_batch.side_effect = send
    shared = SharedKafkaOutput(writer, quota=quota, sink_id="sink-a")
    await shared.acquire()
    tasks = [
        asyncio.create_task(shared.write_encoded_batch((b"data",), key=bytes([n]), stripe=n))
        for n in range(17)
    ]
    try:
        await asyncio.wait_for(arrived.wait(), 2)
        quota.freeze_submissions("sink-a", time.monotonic() + 0.03)
        done, pending = await asyncio.wait(tasks, timeout=0.3)
        assert (len(done), len(pending), len(calls), quota.in_flight) == (13, 4, 4, 4)
        assert all(
            t.result().error and not t.result().native_unknown and not t.result().delivered
            for t in done
        )
        with pytest.raises(RuntimeError):
            await quota.require_safe_shutdown()
    finally:
        resume.set()
        results = await asyncio.gather(*tasks)
        await shared.release()
    assert sum(bool(r.delivered) for r in results) == 4
    assert len(calls) == 4
    await quota.require_safe_shutdown()
