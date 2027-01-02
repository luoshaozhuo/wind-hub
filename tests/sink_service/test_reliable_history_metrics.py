"""Durable history diagnostics distinguish successful delivery and terminal DLQ."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from sink_service.application.latency_window import LatencyWindow
from sink_service.application.metrics_snapshot import DeliveryMetricSampler

pytestmark = [pytest.mark.unit, pytest.mark.functional]


def test_reliable_metrics_expose_invalid_batch_dlq_and_filtered_ack() -> None:
    engine = SimpleNamespace(
        buffer=SimpleNamespace(duplicate_hits=5, identity_conflicts=2, evictions=12),
        received_total=2475,
        delivered_total=0,
        failed_total=0,
        write_success_total=0,
        dlq_total=0,
        dlq_invalid_batches_total=1,
        filtered_ack_batches_total=2,
        filtered_ack_values_total=7,
        rejected_batches_total=1,
        latency_window=LatencyWindow(),
        _backlog=0,
        _client=None,
        io_inflight=False,
    )
    metrics = DeliveryMetricSampler(window_ms=1000)
    metrics.capture({"int_i104_history": engine}, reliable=True)
    snapshot = metrics.snapshot()
    prefix = "delivery.int_i104_history."
    assert snapshot[prefix + "duplicate_projection_total"]["value"] == 5
    assert snapshot[prefix + "projection_conflict_total"]["value"] == 2
    assert snapshot[prefix + "projection_eviction_total"]["value"] == 12
    assert snapshot[prefix + "received_total"]["value"] == 2475
    assert snapshot[prefix + "delivered_total"]["value"] == 0
    assert snapshot[prefix + "dead_letter_total"]["value"] == 1
    assert snapshot[prefix + "invalid_batch_dlq_total"]["value"] == 1
    assert snapshot[prefix + "filtered_ack_batches_total"]["value"] == 2
    assert snapshot[prefix + "filtered_ack_values_total"]["value"] == 7
    assert snapshot[prefix + "rejected_batches_total"]["value"] == 1


def test_online_latency_matches_snapshot_after_rollover_and_merge() -> None:
    from datetime import UTC, datetime, timedelta

    start = datetime(2026, 1, 1, tzinfo=UTC)
    window = LatencyWindow(window_ms=2000)
    old = LatencyWindow(window_ms=2000)
    old.add(start, 80, count=4)
    for i in range(36):
        now = start + timedelta(milliseconds=125 * i)
        window.add(now, 4_000_000.0 if i == 12 else float(i % 9), count=i + 1)
        if i == 4:
            window.absorb(old)
        for dt in (-500, 0, 250, 3000):
            at = now + timedelta(milliseconds=dt)
            ref = LatencyWindow.percentile((window.snapshot(),), now=at, window_ms=2000)
            assert window.current_p99(now=at, window_ms=2000) == ref


async def test_partial_metric_refresh_does_not_publish_a_torn_snapshot() -> None:
    from unittest.mock import AsyncMock

    from sink_service.infrastructure.runtime import SinkRuntime

    old = {"old": {"value": 1}}
    child = SimpleNamespace(generation="a", metrics=old)
    first = {"metrics": {"a": {"value": 2}}, "next_offset": 1}
    last = {"metrics": {"b": {"value": 3}}, "next_offset": 0}
    runtime = object.__new__(SinkRuntime)
    runtime._call = AsyncMock(side_effect=[first, TimeoutError(), first, last])
    with pytest.raises(TimeoutError):
        await runtime._refresh_metrics(child)
    assert child.metrics == {"old": {"value": 1}}
    await runtime._refresh_metrics(child)
    assert child.metrics == {"a": {"value": 2}, "b": {"value": 3}}
