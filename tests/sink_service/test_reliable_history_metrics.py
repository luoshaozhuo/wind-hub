"""Durable history diagnostics distinguish successful delivery and terminal DLQ."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from sink_service.application.latency_window import LatencyWindow
from sink_service.application.metrics_snapshot import DeliveryMetricSampler

pytestmark = [pytest.mark.unit, pytest.mark.functional]


def test_reliable_metrics_expose_invalid_batch_dlq_and_filtered_ack() -> None:
    engine = SimpleNamespace(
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
    assert snapshot[prefix + "received_total"]["value"] == 2475
    assert snapshot[prefix + "delivered_total"]["value"] == 0
    assert snapshot[prefix + "dead_letter_total"]["value"] == 1
    assert snapshot[prefix + "invalid_batch_dlq_total"]["value"] == 1
    assert snapshot[prefix + "filtered_ack_batches_total"]["value"] == 2
    assert snapshot[prefix + "filtered_ack_values_total"]["value"] == 7
    assert snapshot[prefix + "rejected_batches_total"]["value"] == 1
