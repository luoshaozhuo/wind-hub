"""Collector bounded in-memory observability; no historical persistence."""

from __future__ import annotations

import asyncio
import math
import time
import uuid
from array import array
from bisect import bisect_left, bisect_right, insort
from collections import deque
from dataclasses import dataclass
from datetime import UTC, datetime


@dataclass(frozen=True, slots=True)
class RuntimeEvent:
    event_id: str
    timestamp: datetime
    severity: str
    source: str
    error_code: str
    message: str


class _Durations:
    """交替存储单调时刻和毫秒值。按需增长，达到一万条后覆盖最旧记录。"""

    __slots__ = ("data", "expired", "offset", "ordered")

    def __init__(self) -> None:
        self.data = array("d")
        self.offset = 0
        self.expired = -math.inf
        self.ordered: dict[int, array[float] | None] = {}

    def needs_rebuild(self, seconds: int, now: float) -> bool:
        values = self.ordered.get(seconds)
        if values is None:
            return True
        # 长时间停采后不在首帧逐个搬移大量过期值，留到下次查询分段重建。
        return (
            len(values) > 64
            and self.data[(self.offset - 2 * (len(values) - 64)) % 20_000] <= now - seconds
        )

    def trim(self, values: array[float], cutoff: float, *, inserting: bool = False) -> None:
        # 一个窗口内的观测总是环形缓冲区的连续后缀，长度即有效样本数。
        if values and self.data[self.offset - 2] <= cutoff:
            del values[:]
        while values:
            first = (self.offset - 2 * len(values)) % 20_000
            if self.data[first] > cutoff and (not inserting or len(values) < 10_000):
                break
            values.pop(bisect_left(values, self.data[first + 1]))

    def prepare(self, seconds: int, now: float) -> array[float]:
        cutoff = max(now - seconds, self.expired)
        values = array(
            "d",
            sorted(self.data[i + 1] for i in range(0, len(self.data), 2) if self.data[i] > cutoff),
        )

        self.ordered[seconds] = values
        return values

    def append(self, now: float, value: float, horizon: int) -> None:
        for seconds, values in self.ordered.items():
            if values is None:
                continue
            if self.needs_rebuild(seconds, now):
                self.ordered[seconds] = None
                continue
            self.trim(values, now - seconds, inserting=True)
            insort(values, value)
        if self.offset == len(self.data):
            self.data.append(now)
            self.data.append(value)
        else:
            self.data[self.offset] = now
            self.data[self.offset + 1] = value
        self.offset = (self.offset + 2) % 20_000
        # 热更新扩大窗口时，不能重新计入短窗口期间已淘汰的样本。
        self.expired = max(self.expired, now - horizon)


class CollectorTelemetry:
    """Bounded event journal and monotonic-time counters."""

    def __init__(
        self,
        *,
        event_limit: int = 1024,
        windows_seconds: tuple[int, ...] = (60, 300, 3600),
        enabled: bool = True,
        publish_interval_s: float = 60.0,
        max_staleness_s: float = 300.0,
        pending_capacity: int = 120,
    ) -> None:
        if event_limit < 1:
            raise ValueError("event_limit must be positive")
        self.started = time.monotonic()
        self.gc_elapsed_ns = 0
        self._gc_start_ns = 0
        if not windows_seconds or any(value <= 0 for value in windows_seconds):
            raise ValueError("metrics window lengths must be positive")
        self.windows_seconds = frozenset(windows_seconds)
        self._bucket_limit = max(windows_seconds) + 1
        self._counter_times: list[int] = []
        self._baselines: list[dict[str, int]] = []
        self._last_seen: dict[str, int] = {}
        self._utc_buckets: dict[int, dict[str, int]] = {}
        self._seconds: tuple[int, int] | None = None
        self._durations: dict[str, _Durations] = {}
        self._events: deque[RuntimeEvent] = deque(maxlen=event_limit)
        self._counters: dict[str, int] = {}
        self._gauges: dict[str, tuple[float, float]] = {}
        self.enabled = enabled
        self.publish_interval_s = publish_interval_s
        self.max_staleness_s = max_staleness_s
        self.pending_capacity = pending_capacity
        self.validate_policy(
            event_limit=event_limit,
            windows_seconds=windows_seconds,
            publish_interval_s=publish_interval_s,
            max_staleness_s=max_staleness_s,
            pending_capacity=pending_capacity,
        )

    @staticmethod
    def validate_policy(
        *,
        event_limit: int,
        windows_seconds: tuple[int, ...],
        publish_interval_s: float,
        max_staleness_s: float,
        pending_capacity: int,
    ) -> None:
        if event_limit <= 0 or pending_capacity <= 0:
            raise ValueError("Collector metrics capacities must be positive")
        if not windows_seconds or any(
            not isinstance(value, int) or value <= 0 for value in windows_seconds
        ):
            raise ValueError("invalid Collector metric windows")
        if not all(
            isinstance(value, int | float) and math.isfinite(value) and value > 0
            for value in (publish_interval_s, max_staleness_s)
        ):
            raise ValueError("Collector metric publication timing must be finite and positive")

    def reconfigure(
        self,
        *,
        enabled: bool,
        event_limit: int,
        windows_seconds: tuple[int, ...],
        publish_interval_s: float,
        max_staleness_s: float,
        pending_capacity: int,
    ) -> None:
        self.validate_policy(
            event_limit=event_limit,
            windows_seconds=windows_seconds,
            publish_interval_s=publish_interval_s,
            max_staleness_s=max_staleness_s,
            pending_capacity=pending_capacity,
        )
        self._seconds = None
        self._events = deque(self._events, maxlen=event_limit)
        self.windows_seconds = frozenset(windows_seconds)
        self._bucket_limit = max(windows_seconds) + 1
        for series in self._durations.values():
            for seconds in series.ordered.keys() - self.windows_seconds:
                del series.ordered[seconds]
        self.enabled = enabled
        self.publish_interval_s = publish_interval_s
        self.max_staleness_s = max_staleness_s
        self.pending_capacity = pending_capacity

    def observe_gc(self, phase: str, info: dict[str, int]) -> None:
        """只累计回收墙钟时间，避免在 GC 回调内做日志和 I/O。"""
        if phase == "start":
            self._gc_start_ns = time.monotonic_ns()
        elif phase == "stop" and self._gc_start_ns:
            self.gc_elapsed_ns += time.monotonic_ns() - self._gc_start_ns
            self._gc_start_ns = 0

    def gauge(self, name: str, value: float) -> None:
        """Keep only measurements actually observed in the current process."""
        self._gauges[name] = (float(value), time.monotonic())

    def increment(self, name: str, amount: int = 1) -> None:
        if amount < 0:
            raise ValueError("counter increment cannot be negative")
        now = int(time.monotonic())
        utc = int(time.time())
        if self._seconds is None or now != self._seconds[0] or utc != self._seconds[1]:
            self._seconds = now, utc
            # 仅在有计数的秒保存一次秒初累计值，窗口查询直接相减。
            if not self._counter_times or self._counter_times[-1] != now:
                self._counter_times.append(now)
                self._baselines.append(self._counters.copy())
            expired = bisect_right(self._counter_times, now - self._bucket_limit)
            if expired:
                del self._counter_times[:expired]
                del self._baselines[:expired]
            for key in [key for key in self._utc_buckets if key <= utc - self._bucket_limit]:
                del self._utc_buckets[key]
            self._utc_buckets.setdefault(utc, {})
        self._last_seen[name] = now
        self._counters[name] = self._counters.get(name, 0) + amount
        wall_bucket = self._utc_buckets[utc]
        wall_bucket[name] = wall_bucket.get(name, 0) + amount

    def observe_milliseconds(self, name: str, duration_ms: float) -> None:
        """Keep a bounded latency distribution with a monotonic timestamp."""
        if not math.isfinite(duration_ms) or duration_ms < 0:
            raise ValueError("latency must be finite and nonnegative")
        observations = self._durations.get(name)
        if observations is None:
            observations = self._durations[name] = _Durations()
        observations.append(time.monotonic(), duration_ms, self._bucket_limit)

    def event(self, severity: str, source: str, error_code: str, message: str) -> None:
        self._events.append(
            RuntimeEvent(
                uuid.uuid4().hex,
                datetime.now(UTC),
                severity,
                source,
                error_code,
                message,
            )
        )

    def metrics(self) -> dict[str, float]:
        if not self.enabled:
            return {}
        now = time.monotonic()
        values = {
            "collector.uptime_seconds": max(0.0, now - self.started),
            **{name: float(value) for name, value in self._counters.items()},
        }
        values.update(
            (name, value)
            for name, (value, sampled) in self._gauges.items()
            if now - sampled <= self.max_staleness_s
        )
        return values

    async def window_metrics(self, window_seconds: int, prefix: str = "") -> dict[str, float]:
        """按同一时刻的计数和耗时快照分段计算，让轮询可在查询期间继续。"""
        if not self.enabled:
            return {}
        if window_seconds not in self.windows_seconds:
            raise ValueError("unsupported metrics window")
        # 只为实际请求的窗口建索引，冷启动时拆开各序列的排序。
        prepared = False
        start = time.monotonic()
        for name, series in tuple(self._durations.items()):
            if name.startswith(prefix) and series.needs_rebuild(window_seconds, start):
                if prepared:
                    await asyncio.sleep(0)
                    if not self.enabled:
                        return {}
                    if window_seconds not in self.windows_seconds:
                        raise ValueError("unsupported metrics window")
                series.prepare(window_seconds, time.monotonic())
                prepared = True
        now = time.monotonic()
        cutoff = int(now) - window_seconds
        first = bisect_right(self._counter_times, cutoff)
        result: dict[str, float] = {}
        if first < len(self._baselines):
            baseline = self._baselines[first]
            for name, count in self._counters.items():
                if name.startswith(prefix) and self._last_seen[name] > cutoff:
                    result[name] = float(count - baseline.get(name, 0))
        for name, series in self._durations.items():
            if not name.startswith(prefix):
                continue
            values = series.ordered.get(window_seconds)
            if values is None:
                values = series.prepare(window_seconds, now)
            else:
                series.trim(values, now - window_seconds)
            if not values:
                continue
            for fraction, label in ((0.95, "p95"), (0.99, "p99")):
                index = max(0, int(len(values) * fraction + 0.999999) - 1)
                result[f"{name}.{label}"] = values[index]
        await asyncio.sleep(0)
        return result

    def fixed_window(self, start_epoch: int, end_epoch: int) -> dict[str, int]:
        """Return UTC-aligned count deltas without substituting missing data."""
        if end_epoch <= start_epoch:
            raise ValueError("invalid fixed window boundaries")
        result: dict[str, int] = {}
        for second, counts in self._utc_buckets.items():
            if start_epoch <= second < end_epoch:
                for name, value in counts.items():
                    result[name] = result.get(name, 0) + value
        return result

    def events(
        self,
        *,
        since: datetime | None = None,
        until: datetime | None = None,
        filter_text: str = "",
    ) -> tuple[RuntimeEvent, ...]:
        return tuple(
            event
            for event in self._events
            if (since is None or event.timestamp >= since)
            and (until is None or event.timestamp <= until)
            and (
                not filter_text
                or filter_text in event.source
                or filter_text in event.error_code
                or filter_text in event.message
            )
        )
