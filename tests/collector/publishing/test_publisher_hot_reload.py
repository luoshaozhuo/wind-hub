"""CollectorPublisher resource-policy hot reload.

Design table 9-3 classifies publisher capacity/TTL and metrics tuning as safe
Reload. These cases assert the running mechanism actually changes, not merely
the stored field, and that a shrink which would strand already accepted
immutable batches is refused with the old policy still in force.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from collector.application.batch_builder import BatchBuilder
from collector.infrastructure.adapters.outbound.publisher import (
    CollectorPublisher,
    _ResizableBatchQueue,
)
from core.application import ProtocolSample
from core.application.runtime_reload import RestartRequiredError
from tests.support.frame import unpack
from tests.support.semantic_identity import synthetic_device_config_id

pytestmark = [pytest.mark.module, pytest.mark.mock_service]

POINT_TABLE = "pt_" + "b" * 64
DEVICE_CONFIG = synthetic_device_config_id("device-1")


def _sample(point_id: str = "power", *, age_ms: int = 0) -> ProtocolSample:
    return ProtocolSample(
        point_id=point_id,
        value=1.0,
        timestamp=datetime.now(UTC) - timedelta(milliseconds=age_ms),
    )


def _publisher(**kwargs: object) -> CollectorPublisher:
    options: dict[str, object] = {
        "servers": ["nats://127.0.0.1:4222"],
        "site_id": "farm-a",
        "collector_id": "collector-1",
        "delivery": "realtime",
        "capacity": 4,
    }
    options.update(kwargs)
    return CollectorPublisher(**options)  # type: ignore[arg-type]


async def _publish(
    publisher: CollectorPublisher,
    points: tuple[str, ...],
    *,
    sample_time: datetime | None = None,
) -> None:
    await publisher.publish(
        "device-1",
        tuple(_sample(name) for name in points),
        device_type="wind_turbine",
        point_table_id=POINT_TABLE,
        task_id="task-a",
        device_config_id=DEVICE_CONFIG,
        sample_time=sample_time or datetime.now(UTC),
        expected_point_ids=points,
    )


async def test_capacity_growth_admits_more_batches_without_restart() -> None:
    publisher = _publisher(capacity=1)
    try:
        await _publish(publisher, ("power",))
        assert publisher._queue.qsize() == 1
        publisher.reconfigure(
            max_staleness_ms=500,
            capacity=3,
            max_samples_per_batch=500,
            max_batch_bytes=1_048_576,
            enqueue_timeout_s=5.0,
        )
        assert publisher._queue.maxsize == 3
        await _publish(publisher, ("power",))
        assert publisher._queue.qsize() == 2
    finally:
        await publisher.stop()


async def test_shrink_below_queued_batches_is_rejected_and_keeps_old_policy() -> None:
    """Already admitted batches must never be invalidated by a shrink."""
    publisher = _publisher(capacity=4)
    try:
        await _publish(publisher, ("power",))
        await _publish(publisher, ("power",))
        assert publisher._queue.qsize() == 2
        with pytest.raises(RestartRequiredError, match="capacity"):
            publisher.reconfigure(
                max_staleness_ms=500,
                capacity=1,
                max_samples_per_batch=500,
                max_batch_bytes=1_048_576,
                enqueue_timeout_s=5.0,
            )
        # Old policy is still in force: the bound is unchanged and the
        # admitted batches are still queued under their original identity.
        assert publisher._queue.maxsize == 4
        assert publisher._queue.qsize() == 2
        pending = publisher._queue.pending()
        assert [batch.layout.point_table_id for batch in pending] == [POINT_TABLE] * 2
    finally:
        await publisher.stop()


async def test_shrink_below_pending_transport_limits_is_rejected() -> None:
    """A queued immutable batch must still encode under the new limits."""
    publisher = _publisher(capacity=4, max_samples_per_batch=4)
    try:
        await _publish(publisher, ("a", "b", "c", "d"))
        assert publisher._queue.qsize() == 1
        with pytest.raises(RestartRequiredError, match="transport limits"):
            publisher.reconfigure(
                max_staleness_ms=500,
                capacity=4,
                max_samples_per_batch=2,
                max_batch_bytes=1_048_576,
                enqueue_timeout_s=5.0,
            )
        assert publisher._queue.qsize() == 1
    finally:
        await publisher.stop()


async def test_sample_limit_change_takes_effect_on_new_batches() -> None:
    """A hot-applied limit must change the running admission, not just a field.

    Realtime splits an oversized source event (design table 4-4); reliable
    refuses it because a wide history row must not be split. Both behaviours
    must follow the *new* limit after a Reload.
    """
    realtime = _publisher(capacity=8, max_samples_per_batch=10)
    try:
        realtime.reconfigure(
            max_staleness_ms=500,
            capacity=8,
            max_samples_per_batch=2,
            max_batch_bytes=1_048_576,
            enqueue_timeout_s=5.0,
        )
        with pytest.raises(ValueError, match="max_samples"):
            await _publish(realtime, ("a", "b", "c"))
        await _publish(realtime, ("a", "b"))
        assert [len(batch.layout.names) for batch in realtime._queue.pending()] == [2]
    finally:
        await realtime.stop()

    reliable = _publisher(
        delivery="reliable", capacity=8, max_samples_per_batch=10, max_staleness_ms=500
    )
    try:
        reliable.reconfigure(
            max_staleness_ms=500,
            capacity=8,
            max_samples_per_batch=2,
            max_batch_bytes=1_048_576,
            enqueue_timeout_s=5.0,
        )
        with pytest.raises(ValueError, match="max_samples"):
            await _publish(reliable, ("a", "b", "c"))
    finally:
        await reliable.stop()


async def test_staleness_change_takes_effect_on_new_batches() -> None:
    """max_staleness_ms is per-item realtime TTL; the new value must reach items."""
    publisher = _publisher(capacity=8, max_staleness_ms=10_000)
    try:
        publisher.reconfigure(
            max_staleness_ms=7,
            capacity=8,
            max_samples_per_batch=500,
            max_batch_bytes=1_048_576,
            enqueue_timeout_s=5.0,
        )
        await _publish(publisher, ("power",))
        batch = publisher._queue.pending()[0]
        assert [item.max_staleness_ms for item in unpack(batch).samples] == [7]
    finally:
        await publisher.stop()


async def test_shrink_preserves_accepted_full_cycle_and_rejects_after_close() -> None:
    publisher = _publisher(delivery="reliable", capacity=2)
    await _publish(publisher, ("first", "second"))
    publisher.reconfigure(
        max_staleness_ms=500,
        capacity=1,
        max_samples_per_batch=2,
        max_batch_bytes=65536,
        enqueue_timeout_s=0.05,
    )
    await _publish(publisher, ("third", "fourth"))
    assert publisher.dropped == 1
    assert [item.point_id for item in unpack(publisher._queue.pending()[0]).samples] == [
        "first",
        "second",
    ]
    await publisher.stop()
    with pytest.raises(RuntimeError, match="stopping"):
        await _publish(publisher, ("first",))


async def test_pending_mirror_preserves_queue_join_accounting() -> None:
    """Reading the pending view must not disturb task_done()/join() balance."""
    queue: _ResizableBatchQueue = _ResizableBatchQueue(maxsize=4)
    builder = BatchBuilder(
        delivery="realtime",
        site_id="farm-a",
        collector_id="collector-1",
        max_staleness_ms=500,
        max_samples_per_batch=500,
        max_batch_bytes=1_048_576,
    )
    batch = builder.pack(
        device_id="device-1",
        samples=(_sample(),),
        device_type="wind_turbine",
        point_table_id=POINT_TABLE,
        task_id="task-a",
        device_config_id=DEVICE_CONFIG,
        sample_time=datetime.now(UTC),
        expected_point_ids=("power",),
    )[0]
    queue.put_nowait(batch)
    # Snapshotting must not book phantom work: join() would hang otherwise.
    assert [item.batch_id for item in queue.pending()] == [batch.batch_id]
    assert queue.qsize() == 1

    async def _consume_and_settle() -> None:
        item = await queue.get()
        assert item.batch_id == batch.batch_id
        queue.task_done()

    consumer = asyncio.create_task(_consume_and_settle())
    await asyncio.wait_for(queue.join(), timeout=1.0)
    await consumer
    assert queue.pending() == []
    assert queue.qsize() == 0
