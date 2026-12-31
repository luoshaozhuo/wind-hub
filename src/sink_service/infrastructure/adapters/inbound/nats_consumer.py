"""NATS Core ingress adapter for Sink realtime deliveries."""

from __future__ import annotations

import asyncio
import logging
from collections import OrderedDict, deque
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import blake2b

import nats
from nats.aio.client import Client
from nats.aio.msg import Msg
from nats.aio.subscription import Subscription

from contracts import acquisition_frame as frame
from sink_service.application.delivery_point import DeliveryPoint
from sink_service.application.realtime import RealtimeEngine, SharedProjection

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class Shard:
    """同一风场、同一设备在全部采集和分发任务中具有唯一归属。"""

    index: int
    count: int

    def __post_init__(self) -> None:
        if not 0 <= self.index < self.count <= 256:
            raise ValueError("无效分片")

    def owns(self, farm: str, device: str) -> bool:
        digest = blake2b(f"{farm}\0{device}".encode(), digest_size=8).digest()
        return int.from_bytes(digest, "big") % self.count == self.index


class Inbox:
    """单源单消费者。生产者不等待业务计算，退出时明确结算尚未派发的数量。"""

    def __init__(self, parent: NatsRealtimeIngress, limit: int, capacity: int):
        self.owner = parent
        self.limit = limit
        self.capacity = capacity
        self.queue: deque[Msg] = deque()
        self.ready = asyncio.Event()
        self.size = 0
        self.active = True
        self.worker = asyncio.create_task(self.consume(), name="sink-ingress")
        self.subs: list[Subscription] = []

    async def receive(self, msg: Msg) -> None:
        n = len(msg.data)
        if not self.active or len(self.queue) >= self.limit or self.size + n > self.capacity:
            self.owner.rejected_batches_total += 1
            self.owner.overflows += int(self.active)
            self.owner.retired += int(not self.active)
            self.owner.last_error = "INGRESS_FULL" if self.active else "INGRESS_STOPPED"
            return
        if not self.queue:
            self.ready.set()
        self.queue.append(msg)
        self.size += n
        self.owner.peak = max(self.owner.peak, len(self.queue))

    async def consume(self) -> None:
        loop = asyncio.get_running_loop()
        while self.active:
            if not self.queue:
                self.ready.clear()
                await self.ready.wait()
            until = loop.time() + 0.002
            count = 0
            while self.queue and count < 32:
                msg = self.queue.popleft()
                self.size -= len(msg.data)
                try:
                    self.owner._dispatch(msg)
                except Exception as exc:
                    self.owner.rejected_batches_total += 1
                    self.owner.last_error = str(exc)
                    logger.exception("设备帧派发失败")
                count += 1
                if loop.time() >= until:
                    break
            self.owner.batches[count] += 1
            if self.queue:
                await asyncio.sleep(0)

    async def close(self) -> None:
        self.active = False
        self.worker.cancel()
        await asyncio.gather(self.worker, return_exceptions=True)
        self.owner.retired += len(self.queue)
        self.owner.rejected_batches_total += len(self.queue)
        self.queue.clear()
        self.size = 0
        results = await asyncio.gather(
            *(s.unsubscribe() for s in self.subs), return_exceptions=True
        )
        for err in results:
            if isinstance(err, BaseException):
                raise err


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
        shard: Shard = Shard(0, 1),
    ) -> None:
        self._servers = servers
        self.shard = shard
        self.inboxes: dict[tuple[str, str], Inbox] = {}
        self.peak = self.overflows = self.retired = 0
        self.batches = [0] * 33
        self._plans: dict[
            str,
            tuple[
                frame.Layout,
                tuple[tuple[int, tuple[RealtimeEngine, ...]], ...],
                tuple[tuple[RealtimeEngine, tuple[int, ...]], ...],
            ],
        ] = {}
        self._subject_prefix = subject_prefix.rstrip(".")
        self._max_samples = max_samples
        self._max_bytes = max_bytes
        self._identities = dict(identities)
        self._layouts = layouts if layouts is not None else {}
        self._tasks = tasks or {}
        self._latest: dict[str, datetime] = {}
        self._client: Client | None = None
        self._subscriptions: dict[str, Subscription] = {}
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
        return (
            self._client is not None
            and self._client.is_connected
            and all(not b.worker.done() for b in self.inboxes.values())
        )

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
            self._engines[delivery_id] = engine
            self._routes.setdefault(source, {})[delivery_id] = engine
            box = None
            try:
                self._compile_routes()
                if source in self.inboxes:
                    return
                prefix = f"{self._subject_prefix}.{source[0]}.{source[1]}."
                subjects = (
                    [prefix + ">"]
                    if self.shard.count == 1
                    else [
                        topic
                        for topic in self._layouts
                        if topic.startswith(prefix)
                        and self.shard.owns(source[0], topic.rsplit(".", 1)[1])
                    ]
                )
                if not subjects:
                    raise ValueError("空分片不得启动")
                limit = max(1, 8192 // self.shard.count)
                capacity = max(self._max_bytes, 4194304 // self.shard.count)
                box = Inbox(self, limit, capacity)
                for topic in subjects:
                    sub = await self._client.subscribe(
                        topic.replace("wh.hist.batch.", "wh.live.batch.", 1),
                        cb=box.receive,
                        pending_msgs_limit=max(2, limit // len(subjects)),
                        pending_bytes_limit=max(self._max_bytes, capacity // len(subjects)),
                    )
                    box.subs.append(sub)
                    self._subscriptions[sub.subject] = sub
                await self._client.flush(timeout=2)
                self.inboxes[source] = box
            except BaseException:
                self._engines.pop(delivery_id, None)
                self._routes[source].pop(delivery_id, None)
                self._plans.clear()
                self._target_cache.clear()
                if not self._routes[source]:
                    del self._routes[source]
                try:
                    if box:
                        for sub in box.subs:
                            self._subscriptions.pop(sub.subject, None)
                        await box.close()
                finally:
                    if not self._engines:
                        orphan, self._client = self._client, None
                        if orphan:
                            await orphan.close()
                raise

    def _compile_routes(self) -> None:
        self._target_cache.clear()
        self._plans.clear()
        for route, layout in self._layouts.items():
            farm, col, task, device = route.rsplit(".", 4)[1:]
            active = self._routes.get((farm, col), {})
            if not active or not all(e.whole_device for e in active.values()):
                continue
            groups = []
            for ident, e in active.items():
                if self._tasks.get(ident) and self._tasks[ident] != task:
                    continue
                cols = tuple(i for i, n in enumerate(layout.names) if e.accepts(device, n))
                if cols:
                    e.prepare_device(layout.point_table_id, layout.names, cols)
                    groups.append((e, cols))
            self._plans[route] = (layout, (), tuple(groups))

    async def remove(self, delivery_id: str) -> None:
        async with self._lock:
            engine = self._engines.pop(delivery_id, None)
            if engine is None:
                return
            source = engine.source_identity
            routes = self._routes[source]
            del routes[delivery_id]
            self._target_cache.clear()
            self._plans.clear()
            try:
                if not routes:
                    del self._routes[source]
                    box = self.inboxes.pop(source)
                    for sub in box.subs:
                        self._subscriptions.pop(sub.subject, None)
                    await box.close()
            finally:
                if not self._engines:
                    client, self._client = self._client, None
                    if client:
                        try:
                            await asyncio.wait_for(client.drain(), timeout=3)
                        finally:
                            await client.close()

    def _dispatch(self, msg: Msg) -> None:
        topic = msg.subject.replace("wh.live.batch.", "wh.hist.batch.", 1)
        try:
            layout = (self._layouts or {}).get(topic)
            if layout is None:
                return
            batch = frame.decode_columns(
                topic,
                msg.data,
                layout,
                mode="realtime",
                max_samples=self._max_samples,
                max_bytes=self._max_bytes,
            )
            if topic in self._latest and batch.sample_time <= self._latest[topic]:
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
        self._latest[topic] = batch.sample_time
        self.received_batches_total += 1
        self.received_values_total += len(layout.names)
        source = (batch.wind_farm_id, batch.collector_id)
        routes = self._routes.get(source)
        if not routes:
            return
        now = datetime.now(UTC)
        plan = self._plans.get(topic)
        if plan is None or plan[0] is not layout:
            points = []
            groups: dict[RealtimeEngine, list[int]] = {}
            for offset, matched in self._compile(batch, layout, routes):
                individual = []
                for engine in matched:
                    if engine.whole_device:
                        groups.setdefault(engine, []).append(offset)
                    else:
                        individual.append(engine)
                if individual:
                    points.append((offset, tuple(individual)))
            plan = (layout, tuple(points), tuple((e, tuple(cols)) for e, cols in groups.items()))
            self._plans[topic] = plan
        for engine, indices in plan[2]:
            if engine.offer_device(batch, indices, now):
                self.routed_values_total += len(indices)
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
