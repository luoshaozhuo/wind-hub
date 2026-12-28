"""Bounded Collector in-memory metrics and event journal tests."""

from __future__ import annotations

import asyncio
import time
from datetime import UTC, datetime, timedelta

import pytest

from collector.application.telemetry import CollectorTelemetry

pytestmark = [pytest.mark.unit, pytest.mark.functional]


async def test_cumulative_and_observed_window_are_distinct(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = [1000.0]
    monkeypatch.setattr(time, "monotonic", lambda: now[0])
    telemetry = CollectorTelemetry(windows_seconds=(60, 300))
    telemetry.increment("points.good", 3)
    now[0] = 1070
    assert telemetry.metrics()["points.good"] == 3
    assert "points.good" not in (await telemetry.window_metrics(60))
    assert (await telemetry.window_metrics(300))["points.good"] == 3
    telemetry.increment("points.bad")
    assert (await telemetry.window_metrics(60)) == {"points.bad": 1}
    with pytest.raises(ValueError, match="unsupported"):
        await telemetry.window_metrics(15)


async def test_empty_window_omits_unobserved_metrics() -> None:
    telemetry = CollectorTelemetry()
    assert (await telemetry.window_metrics(60)) == {}


def test_event_capacity_and_time_filter() -> None:
    telemetry = CollectorTelemetry(event_limit=2)
    telemetry.event("INFO", "device-a", "STARTED", "first")
    telemetry.event("WARNING", "device-b", "READ_FAILED", "second")
    telemetry.event("ERROR", "device-c", "LINK_LOST", "third")
    events = telemetry.events()
    assert len(events) == 2
    assert events[0].error_code == "READ_FAILED"
    assert len({entry.event_id for entry in events}) == 2
    assert len(telemetry.events(filter_text="device-b")) == 1
    assert telemetry.events(since=datetime.now(UTC) + timedelta(days=1)) == ()


def test_rejects_negative_counter_and_invalid_capacity() -> None:
    telemetry = CollectorTelemetry()
    with pytest.raises(ValueError):
        telemetry.increment("points.bad", -1)
    with pytest.raises(ValueError):
        CollectorTelemetry(event_limit=0)


def _policy(**overrides: object) -> dict[str, object]:
    values: dict[str, object] = {
        "enabled": True,
        "event_limit": 1000,
        "windows_seconds": (60,),
        "publish_interval_s": 60.0,
        "max_staleness_s": 300.0,
        "pending_capacity": 120,
    }
    values.update(overrides)
    return values


async def test_metrics_enabled_gates_window_metrics_too() -> None:
    """Disabling metrics must silence every GetMetrics source, not just the counters."""
    telemetry = CollectorTelemetry(windows_seconds=(60,), enabled=True)
    telemetry.increment("points.collected", 3)
    assert telemetry.metrics()
    assert await telemetry.window_metrics(60)

    telemetry.reconfigure(**_policy(enabled=False))  # type: ignore[arg-type]
    assert telemetry.metrics() == {}
    assert (await telemetry.window_metrics(60)) == {}


def test_gauge_freshness_uses_the_configured_staleness_bound(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """max_staleness_s is a live bound, not a stored field (design table 9-3)."""
    now = [1000.0]
    monkeypatch.setattr(time, "monotonic", lambda: now[0])
    telemetry = CollectorTelemetry(max_staleness_s=5.0)
    telemetry.gauge("collector.queue.depth", 1.0)
    assert "collector.queue.depth" in telemetry.metrics()
    now[0] += 6.0
    assert "collector.queue.depth" not in telemetry.metrics()


def test_reconfigure_retunes_gauge_staleness_without_restart(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = [1000.0]
    monkeypatch.setattr(time, "monotonic", lambda: now[0])
    telemetry = CollectorTelemetry(max_staleness_s=60.0)
    telemetry.gauge("collector.queue.depth", 1.0)
    telemetry.reconfigure(**_policy(max_staleness_s=1.0))  # type: ignore[arg-type]
    now[0] += 2.0
    assert "collector.queue.depth" not in telemetry.metrics()


async def test_counter_rollover_reconfigure_and_wall_clock_rollback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mono = [100]
    wall = [500]
    monkeypatch.setattr(time, "monotonic", lambda: mono[0])
    monkeypatch.setattr(time, "time", lambda: wall[0])
    meter = CollectorTelemetry(windows_seconds=(60,))
    meter.increment("p", 2)
    meter.increment("p", 3)
    wall[0] -= 1
    meter.increment("p", 4)
    assert meter.fixed_window(499, 500) == {"p": 4}
    assert meter.fixed_window(500, 501) == {"p": 5}
    mono[0] += 10
    wall[0] += 11
    meter.increment("p")
    meter.reconfigure(**_policy(windows_seconds=(5,)))
    meter.increment("p")
    assert (await meter.window_metrics(5)) == {"p": 2}
    assert meter.fixed_window(499, 511) == {"p": 2}
    assert meter.metrics()["p"] == 11


async def test_window_query_yields_without_mixing_later_samples() -> None:
    meter = CollectorTelemetry()
    prefix = "collector.device.d1."
    meter.increment(prefix + "points", 3)
    meter.increment("collector.device.d10.points", 7)
    for i in range(1, 101):
        meter.observe_milliseconds(prefix + "read", i)
        meter.observe_milliseconds("collector.device.d10.read", 400)
    query = asyncio.create_task(meter.window_metrics(60, prefix))
    await asyncio.sleep(0)
    assert not query.done()
    meter.increment(prefix + "points")
    for _ in range(100):
        meter.observe_milliseconds(prefix + "read", 500)
    assert await query == {
        prefix + "points": 3,
        prefix + "read.p95": 95,
        prefix + "read.p99": 99,
    }
    assert (await meter.window_metrics(60, prefix))[prefix + "read.p99"] == 500


async def test_duration_wrap_and_expiration_survive_window_changes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    meter = CollectorTelemetry(windows_seconds=(5,))
    for i in range(10_001):
        meter.observe_milliseconds("x", i)
    assert await meter.window_metrics(5) == {"x.p95": 9500, "x.p99": 9900}
    now = time.monotonic()
    with monkeypatch.context() as scoped:
        scoped.setattr(time, "monotonic", lambda: now + 10)
        meter.observe_milliseconds("x", 2)
    meter.reconfigure(**_policy(windows_seconds=(60,)))
    assert await meter.window_metrics(60) == {"x.p95": 2, "x.p99": 2}


async def test_online_rank_matches_sorted_reference_on_expiry_and_wrap(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from types import SimpleNamespace

    from collector.application import telemetry

    clock = [1000.0]
    monkeypatch.setattr(
        telemetry, "time", SimpleNamespace(monotonic=lambda: clock[0], time=lambda: clock[0])
    )
    meter = CollectorTelemetry(windows_seconds=(2, 30))
    history: list[tuple[float, int]] = []
    for i in range(10200):
        clock[0] = 1000.0 + i / 1000
        value = (i * 31) % 117
        meter.observe_milliseconds("read", value)
        meter.increment("points", i % 3)
        history.append((clock[0], value))
        if i in (0, 1999, 2000, 4001, 9999, 10000, 10199):
            for seconds in (2, 30):
                observed = await meter.window_metrics(seconds)
                values = sorted(v for at, v in history[-10000:] if at > clock[0] - seconds)
                assert observed["points"] == sum(
                    j % 3 for j, (at, _) in enumerate(history) if int(at) > int(clock[0]) - seconds
                )
                for p in (95, 99):
                    assert observed[f"read.p{p}"] == values[(len(values) * p + 99) // 100 - 1]
    clock[0] += 35
    assert await meter.window_metrics(30) == {}
    meter.increment("points", 0)
    assert await meter.window_metrics(2) == {"points": 0.0}


async def test_resume_after_gap_rebuilds_only_requested_window(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from types import SimpleNamespace

    from collector.application import telemetry

    clock = [1000.0]
    monkeypatch.setattr(telemetry, "time", SimpleNamespace(monotonic=lambda: clock[0]))
    meter = CollectorTelemetry(windows_seconds=(10, 30))
    for i in range(10000):
        clock[0] = 1000 + i / 1000
        meter.observe_milliseconds("x", i)
    await meter.window_metrics(10)
    clock[0] = 1019.9
    meter.observe_milliseconds("x", 10000)
    assert meter._durations["x"].ordered == {10: None}
    # 窗口左开，保留 9901 到 10000，P99 为第 99 个值。
    assert (await meter.window_metrics(10))["x.p99"] == 9999
    assert (await meter.window_metrics(30))["x.p99"] == 9900
    meter.reconfigure(**_policy(windows_seconds=(30,)))
    assert set(meter._durations["x"].ordered) == {30}
