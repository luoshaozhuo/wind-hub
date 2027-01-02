"""Bounded, per-Delivery Sink metric snapshots; no transport dependencies."""

from __future__ import annotations

import math
import time
from collections import deque
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any


@dataclass(frozen=True, slots=True)
class MetricValue:
    value: float
    unit: str
    window_ms: int
    sampled_at: float

    def as_wire(self) -> dict[str, float | int | str]:
        return {
            "value": self.value,
            "unit": self.unit,
            "window_ms": self.window_ms,
            "sampled_at": self.sampled_at,
        }


class DeliveryMetricSampler:
    """Publish the latest completed periodic measurement, never fabricate data."""

    _COUNTERS = ("received_total", "delivered_total", "failed_total")

    def __init__(self, *, window_ms: int, period_ms: int = 1000) -> None:
        if not 1000 <= window_ms <= 3_600_000 or not 100 <= period_ms <= 60_000:
            raise ValueError("Sink metric window or period invalid")
        if window_ms < period_ms:
            raise ValueError("Sink metrics window must cover its update period")
        self.window_ms = window_ms
        self.period_ms = period_ms
        self._started = time.monotonic()
        self._samples: dict[str, deque[tuple[float, dict[str, int]]]] = {}
        self._snapshot: dict[str, MetricValue] = {}
        self._ready = False

    def capture(
        self, engines: dict[str, Any], *, reliable: bool, observed_backlogs: set[str] | None = None
    ) -> None:
        now = time.monotonic()
        utc = datetime.now(UTC)
        timestamp = utc.timestamp()
        covered_s = min(self.window_ms / 1000, max(0.0, now - self._started))
        cutoff = now - self.window_ms / 1000
        result: dict[str, MetricValue] = {}

        def record(name: str, value: float, unit: str, window: int = 0) -> None:
            if not math.isfinite(value):
                raise ValueError("nonfinite Sink metric evidence")
            result[name] = MetricValue(value, unit, window, timestamp)

        for delivery_id, engine in engines.items():
            prefix = f"delivery.{delivery_id}."
            totals: dict[str, int] = {name: int(getattr(engine, name)) for name in self._COUNTERS}
            totals["write_success_total"] = int(engine.write_success_total)
            if reliable:
                totals["dead_letter_total"] = int(
                    engine.dlq_total + engine.dlq_invalid_batches_total
                )
            else:
                totals["dropped_total"] = int(engine.dropped_total)
            history = self._samples.setdefault(delivery_id, deque())
            if not history:
                history.append((self._started, dict.fromkeys(totals, 0)))
            history.append((now, totals))
            while len(history) > 2 and history[1][0] <= cutoff:
                history.popleft()
            # A bounded periodic counter history. Select the earliest available
            # observation in the active window; do not invent a missing epoch.
            first = history[0][1]
            for name in ("received_total", "delivered_total", "failed_total"):
                record(prefix + name, float(totals[name]), "count")
            extra = "dead_letter_total" if reliable else "dropped_total"
            record(prefix + extra, float(totals[extra]), "count")
            if reliable:
                for name, value in (
                    ("duplicate_projection_total", engine.buffer.duplicate_hits),
                    ("projection_conflict_total", engine.buffer.identity_conflicts),
                    ("projection_eviction_total", engine.buffer.evictions),
                ):
                    record(prefix + name, float(value), "count")
                record(
                    prefix + "filtered_ack_batches_total",
                    float(engine.filtered_ack_batches_total),
                    "count",
                )
                record(
                    prefix + "filtered_ack_values_total",
                    float(engine.filtered_ack_values_total),
                    "count",
                )
                record(
                    prefix + "rejected_batches_total",
                    float(engine.rejected_batches_total),
                    "count",
                )
                record(
                    prefix + "invalid_batch_dlq_total",
                    float(engine.dlq_invalid_batches_total),
                    "count",
                )
            if covered_s > 0:
                delivered = max(0, totals["delivered_total"] - first["delivered_total"])
                record(
                    prefix + "delivered_rate_per_second",
                    delivered / covered_s,
                    "count/s",
                    self.window_ms,
                )
            succeeded = max(0, totals["write_success_total"] - first["write_success_total"])
            failed = max(0, totals["failed_total"] - first["failed_total"])
            if succeeded + failed:
                record(
                    prefix + "write_success_ratio",
                    succeeded / (succeeded + failed),
                    "ratio",
                    self.window_ms,
                )
            p99 = engine.latency_window.current_p99(now=utc, window_ms=self.window_ms)
            if p99 is not None:
                record(prefix + "write_latency_ms_p99", p99, "ms", self.window_ms)
            if reliable:
                # Broker visibility is required. UNKNOWN is omission, not zero.
                if (
                    (observed_backlogs is None or delivery_id in observed_backlogs)
                    and engine._backlog is not None
                    and engine._client is not None
                    and engine._client.is_connected
                ):
                    record(prefix + "backlog_messages", float(engine._backlog), "count")
                record(prefix + "io_inflight", float(engine.io_inflight), "count")
            else:
                # Retry intent is not a native I/O in flight. The serialized
                # target owns the actual task and its admission lock.
                writer = engine._writer
                unresolved = writer._unsettled is not None and not writer._unsettled.done()
                record(
                    prefix + "io_inflight",
                    float(unresolved or writer._lock.locked()),
                    "count",
                )

        record("metrics_snapshot_ready", 1.0, "boolean")
        record("metrics_covered_ms", covered_s * 1000, "ms")
        self._snapshot = result
        self._ready = True

    def snapshot(self) -> dict[str, dict[str, float | int | str]]:
        if not self._ready:
            now = datetime.now(UTC).timestamp()
            return {"metrics_snapshot_ready": MetricValue(0.0, "boolean", 0, now).as_wire()}
        return {name: value.as_wire() for name, value in self._snapshot.items()}
