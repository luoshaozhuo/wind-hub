"""Current Collector observability retains only actual bounded measurements."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from collector.application.telemetry import CollectorTelemetry

pytestmark = [pytest.mark.unit, pytest.mark.functional]


async def test_fixed_window_reports_only_observed_counts() -> None:
    telemetry = CollectorTelemetry(windows_seconds=(60, 300))
    now = int(datetime.now(UTC).timestamp())
    assert telemetry.fixed_window(now - 1, now + 2) == {}

    telemetry.increment("collector.points.collected", 4)
    telemetry.increment("collector.points.bad", 1)
    assert telemetry.fixed_window(now - 1, now + 2) == {
        "collector.points.collected": 4,
        "collector.points.bad": 1,
    }
    assert (await telemetry.window_metrics(60))["collector.points.collected"] == 4.0
    assert telemetry.metrics()["collector.points.bad"] == 1.0


def test_runtime_events_drop_oldest_at_capacity() -> None:
    telemetry = CollectorTelemetry(event_limit=2)
    telemetry.event("INFO", "device-a", "FIRST", "created")
    telemetry.event("INFO", "device-b", "SECOND", "updated")
    telemetry.event("WARNING", "device-c", "THIRD", "failed")
    assert [item.error_code for item in telemetry.events()] == ["SECOND", "THIRD"]


def test_invalid_telemetry_limits_are_rejected() -> None:
    with pytest.raises(ValueError, match="event_limit"):
        CollectorTelemetry(event_limit=0)
    with pytest.raises(ValueError, match="window"):
        CollectorTelemetry(windows_seconds=(0,))
    with pytest.raises(ValueError, match="negative"):
        CollectorTelemetry().increment("bad", -1)
    with pytest.raises(ValueError, match="boundaries"):
        CollectorTelemetry().fixed_window(2, 1)
