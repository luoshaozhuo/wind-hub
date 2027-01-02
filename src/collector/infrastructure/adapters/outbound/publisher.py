"""Bounded Collector publisher using one immutable batch per device and channel."""

from __future__ import annotations

import asyncio
import logging
import time
from collections import deque
from collections.abc import Container
from datetime import UTC, datetime
from heapq import merge
from typing import TYPE_CHECKING, Any, Literal

import nats
from nats.aio.client import Client

from collector.application.batch_builder import BatchBuilder, PackedFrame
from collector.application.telemetry import CollectorTelemetry
from contracts.sample_batch import (
    DEFAULT_MAX_BATCH_BYTES,
    DEFAULT_MAX_SAMPLES_PER_BATCH,
)
from core.application import ProtocolSample
from core.application.runtime_reload import RestartRequiredError
from core.application.sample_columns import SampleBatchInput, SampleColumns

from .dispatch import Limits, ReliableSender

if TYPE_CHECKING:
    from .redis_sender import RedisSender

logger = logging.getLogger(__name__)
_DEFAULT_LIMITS = Limits()


class _ResizableBatchQueue:
    """即时与可靠帧独立准入，可靠在途在收到确认后才结算。"""

    def __init__(self, maxsize: int) -> None:
        self.maxsize = maxsize
        self._lanes: tuple[deque[tuple[int, PackedFrame]], ...] = (deque(), deque())
        self._ready = (asyncio.Event(), asyncio.Event())
        self._sequence = 0
        self._unfinished = 0
        self._done = asyncio.Event()
        self._done.set()

    @property
    def sequence(self) -> int:
        return self._sequence

    @property
    def reliable_depth(self) -> int:
        return len(self._lanes[1])

    def peek(self, end: int) -> PackedFrame | None:
        lane = self._lanes[1]
        return lane[0][1] if lane and lane[0][0] <= end else None

    def take_reliable(
        self,
        end: int,
        busy: set[str],
        pending: Container[str],
        available: int,
        scan_limit: int,
    ) -> PackedFrame | None:
        """仅跳过等待确认的主题。限制单次扫描，保持同主题、轮次和字节边界。"""
        lane = self._lanes[1]
        for index, (sequence, frame) in enumerate(lane):
            if sequence > end or index >= scan_limit:
                break
            if frame.route in busy:
                continue
            if frame.batch_id in pending or len(frame.payload) > available:
                break
            del lane[index]
            return frame
        return None

    def discard_live(self) -> None:
        self._lanes[0].popleft()
        self.task_done()

    def qsize(self) -> int:
        return len(self._lanes[0]) + len(self._lanes[1])

    def empty(self) -> bool:
        return self.qsize() == 0

    def full(self) -> bool:
        return self.qsize() >= self.maxsize

    def resize(self, capacity: int) -> None:
        if capacity <= 0 or len(self._lanes[0]) > capacity:
            raise RestartRequiredError("queued batches exceed new Collector capacity")
        self.maxsize = capacity

    def pending(self) -> list[PackedFrame]:
        return [frame for _, frame in merge(*self._lanes, key=lambda entry: entry[0])]

    def put_nowait(self, item: PackedFrame, confirmed: bool = False) -> None:
        if not confirmed and len(self._lanes[0]) >= self.maxsize:
            raise asyncio.QueueFull
        self._sequence += 1
        self._lanes[confirmed].append((self._sequence, item))
        self._unfinished += 1
        self._done.clear()
        self._ready[confirmed].set()

    def get_nowait(self) -> PackedFrame:
        """只移除两个队首中最早的一条待发帧。"""
        if self.empty():
            raise asyncio.QueueEmpty
        live, reliable = self._lanes
        confirmed = not live or bool(reliable and reliable[0][0] < live[0][0])
        return self._lanes[confirmed].popleft()[1]

    async def get(self, confirmed: bool = False) -> PackedFrame:
        lane = self._lanes[confirmed]
        while not lane:
            self._ready[confirmed].clear()
            await self._ready[confirmed].wait()
        return lane.popleft()[1]

    def task_done(self) -> None:
        if not self._unfinished:
            raise ValueError("unbalanced publication completion")
        self._unfinished -= 1
        if not self._unfinished:
            self._done.set()

    async def join(self) -> None:
        await self._done.wait()


class CollectorPublisher:
    """Publish bounded immutable batches to Core NATS or JetStream."""

    # publish 内禁止等待传输或可靠确认，允许设备轮询直接接纳。
    inline_admission = True

    def __init__(
        self,
        *,
        servers: list[str],
        site_id: str,
        collector_id: str,
        delivery: str,
        max_staleness_ms: int = 500,
        capacity: int = 2048,
        max_samples_per_batch: int = DEFAULT_MAX_SAMPLES_PER_BATCH,
        max_batch_bytes: int = DEFAULT_MAX_BATCH_BYTES,
        enqueue_timeout_s: float = 2.0,
        limits: Limits = _DEFAULT_LIMITS,
        stream: str = "WH_HISTORY",
        reliable_capacity: int | None = None,
        live_tasks: frozenset[str] | None = None,
        redis_senders: tuple[RedisSender, ...] = (),
        shutdown_timeout_s: float = 10,
        telemetry: CollectorTelemetry | None = None,
        confirmed_tasks: frozenset[str] | None = None,
    ) -> None:
        if delivery not in {"realtime", "reliable"}:
            raise ValueError("unsupported delivery mode")
        if not servers or capacity <= 0:
            raise ValueError("NATS servers and positive queue capacity required")
        if not 0 < max_samples_per_batch <= 100_000 or max_batch_bytes <= 0:
            raise ValueError("invalid batch limits")
        if not 0 < enqueue_timeout_s <= 300:
            raise ValueError("enqueue_timeout_s must be in (0, 300]")
        if delivery == "realtime" and max_staleness_ms <= 0:
            raise ValueError("realtime max_staleness_ms must be positive")
        self._farm = site_id
        self._servers = list(servers)
        self._delivery: Literal["realtime", "reliable"] = (
            "realtime" if delivery == "realtime" else "reliable"
        )
        self._confirmed_tasks = confirmed_tasks
        self._telemetry = telemetry
        self._closing = False
        self._builder = BatchBuilder(
            site_id=site_id,
            collector_id=collector_id,
            delivery=self._delivery,
            confirmed_tasks=confirmed_tasks,
            max_staleness_ms=max_staleness_ms,
            max_samples_per_batch=max_samples_per_batch,
            max_batch_bytes=max_batch_bytes,
        )
        self._max_samples = max_samples_per_batch
        self._max_bytes = max_batch_bytes
        self._enqueue_timeout_s = enqueue_timeout_s
        self._queue: _ResizableBatchQueue = _ResizableBatchQueue(maxsize=capacity)
        self._fixed_capacity = reliable_capacity
        self._live_tasks = live_tasks
        self._redis = redis_senders
        self._shutdown = shutdown_timeout_s
        self.reliable_rejected = 0
        self._reliable = ReliableSender(self, limits, stream)
        if (
            max_batch_bytes > limits.max_inflight_bytes
            or reliable_capacity is not None
            and reliable_capacity <= 0
        ):
            raise ValueError("invalid reliable capacity")
        self._active: dict[bool, PackedFrame] = {}
        self._connecting = asyncio.Lock()
        self._connection: Client | None = None
        self._task: asyncio.Task[None] | None = None
        self.last_error = ""
        self.attempted = 0
        self.published = 0
        self.failed = 0
        self.backpressure = 0
        self.expired = 0
        self.unconfirmed = 0
        self.not_attempted = 0
        self.connection_failed = 0
        self.dropped = 0
        self.client_submitted = 0
        self.pubacked = 0
        self.attempted_samples = 0
        self.published_samples = 0
        self.pubacked_samples = 0

    def transport_status(self) -> dict[str, Any]:
        """按当前队列和连接快照返回状态，时间从最老样本起算。"""
        sender = self._reliable
        first = self._queue.peek(self._queue.sequence)
        pending = next(iter(sender.pending.values()), None)
        oldest = pending.frame if pending else first
        counts: dict[str, int] = {}
        for channel in self._redis:
            for key, n in channel.counts.items():
                counts[key] = counts.get(key, 0) + n
        return {
            "reliable_queued": self._queue.reliable_depth,
            "reliable_capacity": self._fixed_capacity or self._queue.maxsize,
            "reliable_inflight": len(sender.pending),
            "reliable_inflight_bytes": sender.used,
            "pubacked": self.pubacked,
            "retries": sender.retries,
            "invalid_ack": sender.invalid,
            "oldest_unconfirmed_s": max(
                0.0, (datetime.now(UTC) - oldest.sample_time).total_seconds()
            )
            if oldest
            else 0.0,
            "redis_ready": sum(c.live for c in self._redis if not c.revoked),
            "redis_inflight": sum(c.inflight for c in self._redis),
            "redis_inflight_bytes": sum(c.used for c in self._redis),
            "redis_revoked_targets": sum(c.revoked for c in self._redis),
            "redis_counts": counts,
        }

    @property
    def redis_health(self) -> tuple[tuple[str, bool], ...]:
        return tuple((s.host, s.connected and not s.revoked) for s in self._redis)

    @property
    def connected(self) -> bool:
        return bool(self._connection and self._connection.is_connected)

    @property
    def delivery_mode(self) -> str:
        return self._delivery

    @property
    def collector_id(self) -> str:
        """Return stable producer identity."""
        return self._builder.collector_id

    def update_site(self, site_id: str) -> None:
        """Change the site identity for subsequent batches only."""
        self._builder.update_site(site_id)

    def reconfigure(
        self,
        *,
        max_staleness_ms: int,
        capacity: int,
        max_samples_per_batch: int,
        max_batch_bytes: int,
        enqueue_timeout_s: float,
    ) -> None:
        """Validate outstanding immutable batches before changing admission."""
        if capacity <= 0 or max_samples_per_batch <= 0 or max_batch_bytes <= 0:
            raise ValueError("publisher limits must be positive")
        if not 0 < enqueue_timeout_s <= 300:
            raise ValueError("invalid enqueue timeout")
        if self._delivery == "realtime" and max_staleness_ms <= 0:
            raise ValueError("realtime staleness must be positive")
        if (
            self._queue.qsize() - self._queue.reliable_depth > capacity
            or self._fixed_capacity is None
            and self._queue.reliable_depth + len(self._reliable.pending) > capacity
            or max_batch_bytes > self._reliable.limits.max_inflight_bytes
        ):
            raise RestartRequiredError("queued source batches exceed new capacity")
        if self._redis and max_staleness_ms != 500:
            raise ValueError("实时输入有效期必须为500ms")
        pending = (
            self._queue.pending()
            if max_samples_per_batch < self._max_samples or max_batch_bytes < self._max_bytes
            else []
        )
        pending.extend(self._active.values())
        pending.extend(i.frame for i in self._reliable.pending.values())
        for batch in pending:
            try:
                if (
                    not batch.payload
                    or len(batch.layout.names) > max_samples_per_batch
                    or len(batch.payload) > max_batch_bytes
                ):
                    raise ValueError("待发送帧缺失或超出新配置")
            except ValueError as exc:
                raise RestartRequiredError(
                    "pending immutable batch exceeds new transport limits"
                ) from exc
        # A synchronous, no-await commit. The event loop cannot interleave
        # new admissions between checks and the policy replacement.
        self._builder.reconfigure(
            max_staleness_ms=max_staleness_ms,
            max_samples_per_batch=max_samples_per_batch,
            max_batch_bytes=max_batch_bytes,
        )
        self._queue.resize(capacity)
        self._max_samples = max_samples_per_batch
        self._max_bytes = max_batch_bytes
        self._enqueue_timeout_s = enqueue_timeout_s

    async def start(self) -> None:
        """启动同一客户端上的有序发布任务。"""
        if self._task is None:
            self._closing = False
            self._task = asyncio.create_task(self._run())

    def validate_encoding(
        self,
        device_id: str,
        sample: ProtocolSample,
        *,
        device_type: str,
        point_table_id: str,
        task_id: str,
        device_config_id: str,
        sample_time: datetime,
        expected_point_ids: tuple[str, ...],
    ) -> None:
        """Validate the actual transport schema without sending it."""
        self._builder.pack(
            device_id,
            (sample,),
            device_type=device_type,
            point_table_id=point_table_id,
            task_id=task_id,
            device_config_id=device_config_id,
            sample_time=sample_time,
            expected_point_ids=expected_point_ids,
        )

    async def publish(
        self,
        device_id: str,
        samples: SampleBatchInput,
        *,
        device_type: str,
        point_table_id: str,
        task_id: str,
        device_config_id: str,
        sample_time: datetime,
        expected_point_ids: tuple[str, ...],
    ) -> None:
        """Queue each complete source batch; reject invalid or duplicate points."""
        packed_at = time.monotonic()
        try:
            if self._redis and not isinstance(samples, SampleColumns) and expected_point_ids:
                samples = self._builder.columns(expected_point_ids, samples)
            batches = self._builder.pack(
                device_id,
                samples,
                device_type=device_type,
                point_table_id=point_table_id,
                task_id=task_id,
                device_config_id=device_config_id,
                sample_time=sample_time,
                expected_point_ids=expected_point_ids,
            )
        except (ValueError, TypeError) as exc:
            self.last_error = str(exc)
            self.failed += 1
            self.not_attempted += 1
            if self._telemetry is not None:
                self._telemetry.increment("collector.publisher.failed")
            # Invalid samples must not be reported as an accepted acquisition
            # batch. The owning task reports the failure and can recover.
            raise ValueError(f"acquisition batch rejected: {exc}") from exc
        queued_at = time.monotonic()
        prefix = f"collector.device.{device_id}.publisher."
        if self._telemetry is not None:
            self._telemetry.observe_milliseconds(prefix + "pack_ms", (queued_at - packed_at) * 1000)
        if self._closing:
            raise RuntimeError("Collector publisher is stopping")
        for batch in batches:
            for sender in self._redis:
                try:
                    assert isinstance(samples, SampleColumns)
                    sender.offer(batch, samples)
                except (ValueError, OverflowError, TypeError) as exc:
                    self.last_error = type(exc).__name__
                    self.failed += 1
            ack = self._needs_ack(batch)
            live = not ack if self._live_tasks is None else batch.task_id in self._live_tasks
            if live:
                if self._queue.qsize() - self._queue.reliable_depth >= self._queue.maxsize:
                    self._queue.discard_live()
                    self._overflow("live")
                self._queue.put_nowait(batch)
            if ack:
                if self._queue.reliable_depth + len(self._reliable.pending) >= (
                    self._fixed_capacity or self._queue.maxsize
                ):
                    self._overflow("reliable")
                else:
                    self._queue.put_nowait(batch, True)

    def _overflow(self, lane: str) -> None:
        if lane == "reliable":
            self.reliable_rejected += 1
        self.last_error = lane + " queue capacity exhausted"
        self.backpressure += 1
        self.not_attempted += 1
        self.dropped += 1
        if self._telemetry:
            self._telemetry.increment("collector.publisher.backpressure")
            self._telemetry.increment("collector.publisher.dropped")
            self._telemetry.event("ERROR", "nats", "BACKPRESSURE", self.last_error)

    async def _connect(self) -> Client:
        if self._connection is not None and self._connection.is_connected:
            return self._connection
        async with self._connecting:
            if self._connection is not None and self._connection.is_connected:
                return self._connection
            if self._connection is not None:
                await self._connection.close()
            self._connection = await nats.connect(
                servers=self._servers,
                connect_timeout=2,
                max_reconnect_attempts=3,
            )
            return self._connection

    def _needs_ack(self, batch: PackedFrame) -> bool:
        return self._builder.requires_ack(batch.task_id)

    def _expired(self, batch: PackedFrame) -> bool:
        if (datetime.now(UTC) - batch.sample_time).total_seconds() * 1000 >= (
            batch.max_staleness_ms or 500
        ):
            self.expired += 1
            self.dropped += 1
            if self._telemetry:
                self._telemetry.increment("collector.publisher.expired")
            return True
        return False

    def _attempt(self, batch: PackedFrame) -> None:
        self.attempted += 1
        self.attempted_samples += len(batch.layout.names)
        if self._telemetry:
            self._telemetry.increment("collector.publisher.attempted")
            self._telemetry.increment(
                "collector.publisher.samples_attempted", len(batch.layout.names)
            )

    def _confirmed(self, batch: PackedFrame, seconds: float) -> None:
        self.pubacked += 1
        self.pubacked_samples += len(batch.layout.names)
        if self._telemetry:
            self._telemetry.increment("collector.publisher.pubacked")
            self._telemetry.increment(
                "collector.publisher.samples_pubacked", len(batch.layout.names)
            )
            self._telemetry.observe_milliseconds("collector.publisher.puback_ms", seconds * 1000)
            self._telemetry.observe_milliseconds(
                f"collector.device.{batch.device_id}.publisher.puback_ms", seconds * 1000
            )
        self._published(batch)
        self._queue.task_done()

    def _published(self, batch: PackedFrame) -> None:
        self.published += 1
        self.published_samples += len(batch.layout.names)
        if self._telemetry:
            self._telemetry.increment(
                "collector.publisher.samples_published", len(batch.layout.names)
            )
            self._telemetry.observe_milliseconds(
                "collector.publisher.latency_ms",
                max(0.0, (datetime.now(UTC) - batch.received).total_seconds() * 1000),
            )

    async def _run(self) -> None:
        async with asyncio.TaskGroup() as group:
            for sender in self._redis:
                group.create_task(sender.run())
            if self._delivery == "reliable" or self._confirmed_tasks:
                group.create_task(self._reliable.run())
            if self._live_tasks is None or self._live_tasks:
                group.create_task(self._publish_live())

    async def _send_live(self, batch: PackedFrame) -> None:
        if self._expired(batch):
            return
        client = await self._connect()
        if self._expired(batch):
            return
        self._attempt(batch)
        await client.publish(
            batch.route.replace("wh.hist.batch.", "wh.live.batch.", 1), batch.payload
        )
        self.client_submitted += 1
        self._published(batch)

    async def _publish_live(self) -> None:
        while True:
            batch = await self._queue.get()
            self._active[False] = batch
            try:
                async with asyncio.timeout(self._enqueue_timeout_s):
                    await self._send_live(batch)
            except Exception as exc:
                self.last_error = type(exc).__name__
                self.dropped += 1
            finally:
                del self._active[False]
                self._queue.task_done()

    async def stop(self) -> None:
        """关闭准入。未确认的可靠帧继续由当前发布器持有，恢复后完成停机。"""
        self._closing = True
        self._reliable.wake.set()
        if self._task is not None:
            try:
                async with asyncio.timeout(self._shutdown):
                    await self._queue.join()
                    for sender in self._redis:
                        await sender.drain()
            except TimeoutError as exc:
                if not self._queue.reliable_depth and not self._reliable.pending:
                    raise RuntimeError("Collector shutdown exceeded publication deadline") from exc
                logger.error("Collector shutdown deadline exceeded, draining reliable frames")
                self.last_error = "ReliableDrainTimeout"
                await self._queue.join()
                for sender in self._redis:
                    await sender.drain()
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
            self._task = None
        if self._connection is not None:
            try:
                await asyncio.wait_for(self._connection.drain(), timeout=2)
            except Exception:
                logger.warning("Collector NATS drain was not confirmed")
            finally:
                try:
                    await asyncio.wait_for(self._connection.close(), timeout=2)
                except TimeoutError as exc:
                    # An unresolved transport remains owned; do not report a
                    # clean shutdown or discard the only handle to it.
                    logger.error("Collector NATS close exceeded deadline")
                    raise RuntimeError("Collector NATS connection did not close") from exc
                else:
                    self._connection = None
