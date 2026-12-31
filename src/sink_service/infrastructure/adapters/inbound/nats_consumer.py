"""NATS Core ingress adapter for Sink realtime deliveries."""

from __future__ import annotations

import asyncio
import logging
from collections import OrderedDict
from collections.abc import Mapping
from datetime import UTC, datetime

import nats
from nats.aio.client import Client
from nats.aio.msg import Msg
from nats.aio.subscription import Subscription

from contracts import acquisition_frame as frame
from sink_service.application.delivery_point import DeliveryPoint
from sink_service.application.realtime import RealtimeEngine, SharedProjection

logger = logging.getLogger(__name__)
_INGRESS_SLICE_S = 0.003
_INGRESS_BURST = 48


class NatsRealtimeIngress:
    """One NATS Core subscriber for all running realtime Deliveries in a process."""

    def __init__(
        self,
        *,
        servers: list[str],
        subject_prefix: str,
        max_samples: int,
        max_bytes: int,
        identities: Mapping[str, tuple[str, str]],
        layouts: dict[str, frame.Layout] | None = None,
        tasks: dict[str, str] | None = None,
    ) -> None:
        self._servers = servers
        self._burst = 0
        self._yield_at = 0.0
        self._plans: dict[
            str, tuple[frame.Layout, tuple[tuple[int, tuple[RealtimeEngine, ...]], ...]]
        ] = {}
        self._subject_prefix = subject_prefix.rstrip(".")
        self._max_samples = max_samples
        self._max_bytes = max_bytes
        self._identities = dict(identities)
        self._layouts = layouts if layouts is not None else {}
        self._tasks = tasks or {}
        self._latest: dict[str, datetime] = {}
        self._client: Client | None = None
        self._subscriptions: dict[tuple[str, str], Subscription] = {}
        self._engines: dict[str, RealtimeEngine] = {}
        self._routes: dict[tuple[str, str], dict[str, RealtimeEngine]] = {}
        self._target_cache: OrderedDict[
            tuple[str, str, str, str, str], tuple[RealtimeEngine, ...]
        ] = OrderedDict()
        self._lock = asyncio.Lock()
        self.last_error = ""
        self.received_batches_total = 0
        self.received_values_total = 0
        self.rejected_batches_total = 0
        self.routed_values_total = 0

    def counters(self) -> dict[str, float]:
        """Return process-local ingress counts, not Delivery fan-out counts."""
        return {
            "input_batches_total": float(self.received_batches_total),
            "input_values_total": float(self.received_values_total),
            "rejected_batches_total": float(self.rejected_batches_total),
            "routed_values_total": float(self.routed_values_total),
        }

    @property
    def connected(self) -> bool:
        return self._client is not None and self._client.is_connected

    async def add(self, delivery_id: str, engine: RealtimeEngine) -> None:
        async with self._lock:
            if delivery_id in self._engines:
                raise ValueError(f"duplicate NATS subscriber: {delivery_id}")
            if self._client is None:
                client = await nats.connect(
                    servers=self._servers,
                    allow_reconnect=True,
                    max_reconnect_attempts=-1,
                    connect_timeout=2,
                    reconnect_time_wait=1,
                    pending_size=1024 * 1024,
                )
                self._client = client
            source = engine.source_identity
            if source not in self._subscriptions:
                assert self._client is not None
                subject = f"{self._subject_prefix}.{source[0]}.{source[1]}.>"
                try:
                    subscription = await self._client.subscribe(
                        subject,
                        cb=self._on_message,
                        pending_msgs_limit=8192,
                        pending_bytes_limit=4 * 1024 * 1024,
                    )
                except BaseException:
                    if not self._engines:
                        orphan, self._client = self._client, None
                        if orphan is not None:
                            await orphan.close()
                    raise
                self._subscriptions[source] = subscription
            self._engines[delivery_id] = engine
            self._routes.setdefault(engine.source_identity, {})[delivery_id] = engine
            self._target_cache.clear()
            self._plans.clear()

    async def remove(self, delivery_id: str) -> None:
        async with self._lock:
            engine = self._engines.pop(delivery_id, None)
            if engine is not None:
                route = self._routes[engine.source_identity]
                route.pop(delivery_id)
                if not route:
                    del self._routes[engine.source_identity]
                    subscription = self._subscriptions.pop(engine.source_identity)
                    await subscription.unsubscribe()
                self._target_cache.clear()
            self._plans.clear()
            if self._engines:
                return
            client, self._client = self._client, None
            if client is not None:
                try:
                    await asyncio.wait_for(client.drain(), timeout=3)
                finally:
                    await client.close()

    async def _on_message(self, msg: Msg) -> None:
        """Decode one source batch, then route only matching measurement points."""
        self._dispatch(msg)
        self._burst += 1
        now = asyncio.get_running_loop().time()
        # 首帧或空闲后的首帧及时唤醒就绪出口，连续积压时限制回调占用。
        if self._burst >= _INGRESS_BURST or now >= self._yield_at:
            self._burst = 0
            self._yield_at = now + _INGRESS_SLICE_S
            await asyncio.sleep(0)

    def _dispatch(self, msg: Msg) -> None:
        try:
            layout = (self._layouts or {}).get(msg.subject)
            if layout is None:
                return
            batch = frame.decode_columns(
                msg.subject,
                msg.data,
                layout,
                mode="realtime",
                max_samples=self._max_samples,
                max_bytes=self._max_bytes,
            )
            if msg.subject in self._latest and batch.sample_time <= self._latest[msg.subject]:
                return
        except (ValueError, UnicodeError) as exc:
            self.last_error = str(exc)
            self.rejected_batches_total += 1
            logger.warning("Sink realtime batch rejected: %s", exc)
            return

        expected = self._identities.get(batch.device_id)
        if expected is None or (batch.device_config_id, batch.point_table_id) != expected:
            self.rejected_batches_total += 1
            self.last_error = "unrecognized or stale Device/PointTable semantic identity"
            return
        # 只有通过设备及点表身份校验的批次才能推进源时标。
        self._latest[msg.subject] = batch.sample_time
        self.received_batches_total += 1
        self.received_values_total += len(layout.names)
        source = (batch.wind_farm_id, batch.collector_id)
        routes = self._routes.get(source)
        if not routes:
            return
        now = datetime.now(UTC)
        plan = self._plans.get(msg.subject)
        if plan is None or plan[0] is not layout:
            plan = (layout, self._compile(batch, layout, routes))
            self._plans[msg.subject] = plan
        for index, targets in plan[1]:
            item = batch.item(index)
            if len(targets) == 1:
                if targets[0].offer_routed_item(batch, item, now):
                    self.routed_values_total += 1
            elif targets:
                sample = DeliveryPoint.from_batch(batch, item)
                shared = SharedProjection(sample)
                for engine in targets:
                    if engine.offer(sample, now=now, routed=True, shared=shared):
                        self.routed_values_total += 1

    def _compile(
        self, batch: frame.DeviceColumns, layout: frame.Layout, routes: dict[str, RealtimeEngine]
    ) -> tuple[tuple[int, tuple[RealtimeEngine, ...]], ...]:
        """按分发身份和整帧点序定位，拓扑切换时失效。"""
        cache_limit = max(16384, len(self._engines) * 4096)
        selected = []
        for index, name in enumerate(layout.names):
            identity = (
                batch.wind_farm_id,
                batch.collector_id,
                batch.task_id,
                batch.device_id,
                name,
            )
            targets = self._target_cache.get(identity)
            if targets is None:
                targets = tuple(
                    engine
                    for key, engine in routes.items()
                    if not self._tasks.get(key) or self._tasks[key] == batch.task_id
                    if engine.accepts(batch.device_id, name)
                )
                if len(self._target_cache) >= cache_limit:
                    self._target_cache.popitem(last=False)
                self._target_cache[identity] = targets
            else:
                self._target_cache.move_to_end(identity)
            if targets:
                selected.append((index, targets))
        return tuple(selected)
