"""Bounded UTC-window Collector metrics publisher, independent of sampling I/O."""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import time
import uuid
from collections import deque
from typing import Any

import nats
from nats.aio.client import Client

from collector.application.telemetry import CollectorTelemetry
from contracts.sample_batch import validate_subject_token

_LOG = logging.getLogger(__name__)
_SCHEMA_VERSION = 1


class CollectorMetricsPublisher:
    """Keep metrics publication failures isolated from acquisition and Outbox."""

    def __init__(
        self,
        *,
        servers: list[str],
        collector_id: str,
        site_id: str,
        telemetry: CollectorTelemetry,
        delivery_mode: str,
    ) -> None:
        if not servers or not collector_id:
            raise ValueError("metrics transport requires servers and collector identity")
        self._servers = list(servers)
        if delivery_mode not in {"realtime", "reliable", "unified"}:
            raise ValueError("unknown Collector metrics delivery mode")
        self._delivery_mode = delivery_mode
        self._collector_id = validate_subject_token(collector_id)
        self._site_id = validate_subject_token(site_id)
        self._telemetry = telemetry
        self.boot_id = uuid.uuid4().hex
        self._pending: deque[tuple[float, str, bytes]] = deque()
        self._task: asyncio.Task[None] | None = None
        self._closed = asyncio.Event()
        self._changed = asyncio.Event()
        self._last_closed = 0
        self._connection: Client | None = None
        self._subject = f"windhub.metrics.{self._site_id}.{self._collector_id}"

    def update_site(self, site_id: str) -> None:
        self._site_id = validate_subject_token(site_id)
        self._subject = f"windhub.metrics.{self._site_id}.{self._collector_id}"

    @property
    def pending_count(self) -> int:
        return len(self._pending)

    def _enqueue(self, end: int, period: int) -> None:
        start = end - period
        counters = self._telemetry.fixed_window(start, end)
        if not counters:
            return
        denominators: dict[str, int] = {}
        numerators: dict[str, int] = {}
        for numerator, denominator in (
            ("collector.poll.success", "collector.poll.executions"),
            ("collector.publisher.pubacked", "collector.publisher.attempted"),
        ):
            if (
                denominator in counters
                and counters[denominator] > 0
                and (
                    numerator != "collector.publisher.pubacked" or self._delivery_mode == "reliable"
                )
            ):
                numerators[numerator] = counters.get(numerator, 0)
                denominators[denominator] = counters[denominator]
        payload: dict[str, Any] = {
            "schema_version": _SCHEMA_VERSION,
            "collector_id": self._collector_id,
            "site_id": self._site_id,
            "boot_id": self.boot_id,
            "delivery_mode": self._delivery_mode,
            "window_id": f"{self.boot_id}:{start}:{end}",
            "window_start_epoch_s": start,
            "window_end_epoch_s": end,
            "counters": counters,
            # Numerators/denominators are explicit raw counters when observed.
            # No synthesized zero or averaged percentile enters a fixed window.
            "numerators": numerators,
            "denominators": denominators,
        }
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        capacity = self._telemetry.pending_capacity
        while len(self._pending) >= capacity:
            self._pending.popleft()
            self._telemetry.increment("collector.metrics.pending_dropped")
        self._pending.append((time.monotonic(), self._subject, encoded))

    def _collect(self) -> None:
        if not self._telemetry.enabled:
            self._pending.clear()
            # Never publish stale data collected before metrics are re-enabled.
            base_window = min(self._telemetry.windows_seconds)
            self._last_closed = int(time.time()) // base_window * base_window
            return
        base_window = min(self._telemetry.windows_seconds)
        closed = int(time.time()) // base_window * base_window
        if self._last_closed == 0:
            self._last_closed = max(0, closed - base_window)
        # A bounded in-memory horizon; older windows are deliberately lost.
        horizon = max(self._telemetry.windows_seconds)
        start = max(self._last_closed, closed - horizon)
        start = ((start + base_window - 1) // base_window) * base_window
        for end in range(start + base_window, closed + 1, base_window):
            self._enqueue(end, base_window)
        self._last_closed = closed
        while len(self._pending) > self._telemetry.pending_capacity:
            self._pending.popleft()
            self._telemetry.increment("collector.metrics.pending_dropped")
        expiry = time.monotonic() - self._telemetry.max_staleness_s
        while self._pending and self._pending[0][0] < expiry:
            self._pending.popleft()
            self._telemetry.increment("collector.metrics.pending_expired")

    async def _flush(self) -> None:
        if not self._pending:
            return
        if self._connection is None or not self._connection.is_connected:
            if self._connection is not None:
                try:
                    await asyncio.wait_for(self._connection.close(), timeout=2)
                except Exception:
                    _LOG.warning("Collector metrics stale NATS connection close failed")
                finally:
                    self._connection = None
            self._connection = await asyncio.wait_for(
                nats.connect(servers=self._servers, connect_timeout=2, max_reconnect_attempts=0),
                timeout=3,
            )
        if self._pending and self._connection is not None:
            _, subject, payload = self._pending[0]
            await asyncio.wait_for(self._connection.publish(subject, payload), timeout=2)
            await asyncio.wait_for(self._connection.flush(timeout=2), timeout=3)
            self._pending.popleft()

    async def _run(self) -> None:
        try:
            while not self._closed.is_set():
                self._collect()
                try:
                    await self._flush()
                except Exception as exc:
                    _LOG.warning("Collector metrics delivery unavailable: %s", exc)
                    self._telemetry.increment("collector.metrics.publish_errors")
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(
                        self._changed.wait(), timeout=max(0.1, self._telemetry.publish_interval_s)
                    )
                self._changed.clear()
        finally:
            if self._connection is not None:
                try:
                    await asyncio.wait_for(self._connection.close(), timeout=3)
                except Exception:
                    _LOG.warning("Collector metrics connection failed to close")

    async def start(self) -> None:
        if self._task is not None:
            raise RuntimeError("Collector metrics publisher already started")
        self._task = asyncio.create_task(self._run(), name="collector-metrics")

    def refresh(self) -> None:
        """Apply an updated interval/capacity without waiting for an old timer."""
        self._changed.set()

    async def stop(self) -> None:
        self._closed.set()
        self._changed.set()
        if self._task is not None:
            await self._task
            self._task = None
