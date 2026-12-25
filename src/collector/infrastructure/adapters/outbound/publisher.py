"""Bounded Collector publisher using one immutable batch per device and channel."""

from __future__ import annotations

import asyncio
import logging
import os
import time
from collections import deque
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

import nats
from nats.aio.client import Client

from collector.application.acquisition import event_timing, read_timing
from collector.application.batch_builder import BatchBuilder
from collector.application.telemetry import CollectorTelemetry
from collector.infrastructure.adapters.outbound.reliable_outbox import ReliableOutbox
from contracts.sample_batch import (
    DEFAULT_MAX_BATCH_BYTES,
    DEFAULT_MAX_SAMPLES_PER_BATCH,
    SampleBatch,
)
from core.application import ProtocolSample
from core.application.runtime_reload import RestartRequiredError
from core.infrastructure.control_archive import ControlArchive, start_timing

logger = logging.getLogger(__name__)


class _ResizableBatchQueue(asyncio.Queue[SampleBatch]):
    """A bounded async queue with a checked runtime capacity.

    Admission is decided by CollectorPublisher under its admission lock and
    never by a blocking put, so a resize only has to retune the bound: there is
    never a producer parked in put() waiting to be woken. A private mirror of
    the pending batches keeps Reload validation able to inspect them without
    reaching into asyncio.Queue internals.
    """

    def __init__(self, maxsize: int = 0) -> None:
        super().__init__(maxsize=maxsize)
        self._pending: deque[SampleBatch] = deque()

    def resize(self, capacity: int) -> None:
        if capacity <= 0 or self.qsize() > capacity:
            raise RestartRequiredError("queued batches exceed new Collector capacity")
        self._maxsize = capacity

    def pending(self) -> list[SampleBatch]:
        """Return the batches still queued, in queue order."""
        return list(self._pending)

    def put_nowait(self, item: SampleBatch) -> None:
        super().put_nowait(item)
        self._pending.append(item)

    def get_nowait(self) -> SampleBatch:
        # asyncio.Queue.get() delegates to get_nowait(), so this covers both
        # the blocking and the non-blocking consumer.
        item = super().get_nowait()
        self._pending.popleft()
        return item


class CollectorPublisher:
    """Publish bounded immutable batches to Core NATS or JetStream."""

    # Keep a short per-(device, point) history of transport-confirmed samples
    # instead of a global tail. A global tail rotates a Sink-subscribed point
    # out under wide point fan-out, and a single latest entry loses the race
    # against the next batch; bounded per-point history keeps correlation
    # provable while the diagnostic payload stays small.
    _EVIDENCE_HISTORY = 8
    _EVIDENCE_MAX_KEYS = 256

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
        telemetry: CollectorTelemetry | None = None,
        reliable_spool: Path | None = None,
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
        self._timing: ControlArchive | None = None
        self._farm = site_id
        self._servers = list(servers)
        self._delivery: Literal["realtime", "reliable"] = (
            "realtime" if delivery == "realtime" else "reliable"
        )
        self._telemetry = telemetry
        self._outbox = (
            ReliableOutbox(reliable_spool, capacity=capacity)
            if self._delivery == "reliable" and reliable_spool is not None
            else None
        )
        self._closing = False
        self._builder = BatchBuilder(
            site_id=site_id,
            collector_id=collector_id,
            delivery=self._delivery,
            max_staleness_ms=max_staleness_ms,
            max_samples_per_batch=max_samples_per_batch,
            max_batch_bytes=max_batch_bytes,
        )
        self._trace_ack = os.getenv("WIND_HUB_TRACE_LOG_ACK") == "1"
        self._max_samples = max_samples_per_batch
        self._max_bytes = max_batch_bytes
        self._enqueue_timeout_s = enqueue_timeout_s
        self._queue: _ResizableBatchQueue = _ResizableBatchQueue(maxsize=capacity)
        self._active_batch: SampleBatch | None = None
        self._confirmed: dict[str, None] = {}
        self._admission_lock = asyncio.Lock()
        self._wave: list[SampleBatch] = []
        self._commit: asyncio.Task[None] | None = None
        self._queue_space = asyncio.Event()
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
        self._evidence: dict[tuple[str, str], deque[dict[str, str]]] = {}
        self._persisting = False

    @property
    def last_sample_evidence(self) -> tuple[dict[str, str], ...]:
        """返回按设备可过滤的有界传输确认证据，而非全局匿名 ID。"""
        return tuple(entry.copy() for history in self._evidence.values() for entry in history)

    @property
    def last_sample_ids(self) -> tuple[str, ...]:
        """Return identities for existing metrics consumers."""
        return tuple(item["sample_id"] for history in self._evidence.values() for item in history)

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
        if self._persisting:
            raise RestartRequiredError("reliable admission is committing")
        if self._queue.qsize() > capacity:
            raise RestartRequiredError("queued source batches exceed new capacity")
        pending = self._queue.pending()
        if self._active_batch is not None:
            pending.append(self._active_batch)
        if self._outbox is not None:
            pending.extend(self._outbox.recover())
            self._outbox.validate_capacity(capacity)
        for batch in {item.batch_id: item for item in pending}.values():
            try:
                batch.encode(max_samples=max_samples_per_batch, max_bytes=max_batch_bytes)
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
        if self._outbox is not None:
            self._outbox.set_capacity(capacity)
        self._queue.resize(capacity)
        self._max_samples = max_samples_per_batch
        self._max_bytes = max_batch_bytes
        self._enqueue_timeout_s = enqueue_timeout_s

    async def start(self) -> None:
        """Launch exactly one ordered publisher loop."""
        if self._task is None:
            if self._outbox is not None:
                if not self._queue.empty():
                    raise RuntimeError("Reliable queue must be empty before outbox recovery")
                for batch in self._outbox.recover():
                    self._queue.put_nowait(batch)
            self._timing = start_timing("COLLECTOR", self._farm)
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
        """Validate the actual v3 transport schema without sending it."""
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
        samples: tuple[ProtocolSample, ...],
        *,
        device_type: str,
        point_table_id: str,
        task_id: str,
        device_config_id: str,
        sample_time: datetime,
        expected_point_ids: tuple[str, ...],
    ) -> None:
        """Queue each complete source batch; reject invalid or duplicate points."""
        # Reliable empty cycles must be packed as full NOT_COLLECTED rows.
        # Realtime empty cycles carry no latest-value update.
        if not samples and self._delivery == "realtime":
            return
        packed_at = time.monotonic()
        try:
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
        if self._timing and (entered := event_timing.get()):
            end = time.time_ns()
            for batch in batches:
                if batch.wind_farm_id == self._timing.farm:
                    self._timing.timing(
                        device=device_id,
                        signal="event",
                        at=entered,
                        cycle=batch.batch_id,
                        revision=device_config_id,
                        verbose=True,
                        detail={
                            "callback_ns": str(entered),
                            "T04": str(end),
                            "mode": self._delivery,
                            "count": len(batch.samples),
                        },
                    )
        elif self._timing and (clock := read_timing.get()):
            end = time.time_ns()
            for batch in batches:
                if batch.wind_farm_id == self._timing.farm:
                    self._timing.timing(
                        device=device_id,
                        signal="read",
                        at=clock[0],
                        cycle=batch.batch_id,
                        revision=device_config_id,
                        verbose=True,
                        abnormal=bool(clock[3] or not samples),
                        detail={
                            "T02": str(clock[0]),
                            "T03": str(clock[1]),
                            "T04": str(end),
                            "duration_ns": clock[2],
                            "skipped": clock[3],
                            "wake_ns": clock[4],
                            "count": len(samples),
                            "mode": self._delivery,
                        },
                    )
        queued_at = time.monotonic()
        prefix = f"collector.device.{device_id}.publisher."
        if self._telemetry is not None:
            self._telemetry.observe_milliseconds(prefix + "pack_ms", (queued_at - packed_at) * 1000)
        if self._delivery == "reliable":
            if self._outbox is None or not batches:
                await self._admit(list(batches), queued_at)
                return
            if self._closing:
                raise RuntimeError("Reliable publisher is stopping")
            # 一个事务至多合并 32 个批次，整事件不拆分。接纳成功须等 FULL 提交和入队。
            if self._commit is None or len(self._wave) + len(batches) > min(
                32, self._queue.maxsize
            ):
                self._wave = list(batches)
                self._commit = asyncio.create_task(self._admit(self._wave, queued_at))
            else:
                self._wave.extend(batches)
            owner = self._commit
            try:
                await asyncio.shield(owner)
            except asyncio.CancelledError:
                await asyncio.shield(owner)
                raise
            return
        for batch in batches:
            try:
                self._queue.put_nowait(batch)
            except asyncio.QueueFull:
                self.last_error = "batch queue capacity exhausted"
                self.backpressure += 1
                self.not_attempted += 1
                self.dropped += 1
                if self._telemetry is not None:
                    self._telemetry.increment("collector.publisher.backpressure")
                    self._telemetry.increment("collector.publisher.dropped")
                    self._telemetry.event(
                        "WARNING",
                        "nats",
                        "BACKPRESSURE",
                        f"batch queue full for {device_id}",
                    )

    async def _admit(self, batches: list[SampleBatch], queued_at: float) -> None:
        """串行封口、重验当前界限并原子接纳，不合并设备身份或消息。"""
        # Never publish an accepted prefix of an event later reported as
        # rejected. Queue admission is all-or-nothing for its fragments.
        async with self._admission_lock:
            if batches is self._wave:
                # 只合并已并发到达的完整事件。锁内封口，后续调用另起事务。
                await asyncio.sleep(min(0.003, self._enqueue_timeout_s / 10))
                if batches is self._wave:
                    self._wave = []
                    self._commit = None
            if self._closing:
                raise RuntimeError("Reliable publisher is stopping")
            if len(batches) > self._queue.maxsize:
                self.not_attempted += len(batches)
                self.failed += 1
                raise RuntimeError("reliable acquisition event exceeds bounded queue capacity")
            loop = asyncio.get_running_loop()
            deadline = queued_at + self._enqueue_timeout_s
            while self._queue.qsize() + len(batches) > self._queue.maxsize:
                self._queue_space.clear()
                remaining = deadline - loop.time()
                if remaining <= 0:
                    self.last_error = "reliable event admission timed out"
                    self.backpressure += 1
                    self.not_attempted += len(batches)
                    self.failed += 1
                    raise RuntimeError("reliable event enqueue timed out; publication not accepted")
                try:
                    await asyncio.wait_for(self._queue_space.wait(), remaining)
                except TimeoutError as exc:
                    self.last_error = "reliable event admission timed out"
                    self.backpressure += 1
                    self.not_attempted += len(batches)
                    self.failed += 1
                    raise RuntimeError(
                        "reliable event enqueue timed out; publication not accepted"
                    ) from exc
            if self._telemetry is not None:
                for device in {b.device_id for b in batches}:
                    self._telemetry.observe_milliseconds(
                        f"collector.device.{device}.publisher.admission_wait_ms",
                        (time.monotonic() - queued_at) * 1000,
                    )
            if self._outbox is not None:
                batches = [
                    batch.model_copy(update={"publish_time": datetime.now(UTC)})
                    for batch in batches
                ]
                # The admission wait above is a real suspension point, so a
                # Reload may have retuned the transport bounds after these
                # batches were packed. Re-check before the event becomes a
                # durable responsibility: a batch that can no longer be
                # encoded must be rejected whole, never persisted and later
                # stranded without a PubAck.
                for batch in batches:
                    try:
                        batch.encode(max_samples=self._max_samples, max_bytes=self._max_bytes)
                    except ValueError as exc:
                        self.last_error = "reliable event exceeds retuned transport limits"
                        self.not_attempted += len(batches)
                        self.failed += 1
                        raise RuntimeError(
                            "reliable event exceeds retuned transport limits; "
                            "publication not accepted"
                        ) from exc
                # FULL 同步不占用协议事件循环。取消时先结算持久化及入队，避免孤立已接纳的批次。
                self._persisting = True
                started = time.monotonic()
                try:
                    write = asyncio.create_task(self._outbox.persist(tuple(batches)))
                    try:
                        await asyncio.shield(write)
                    except asyncio.CancelledError:
                        await write
                        for batch in batches:
                            self._queue.put_nowait(batch)
                        raise
                finally:
                    self._persisting = False
                    elapsed = (time.monotonic() - started) * 1000
                    if elapsed >= 50 or started - queued_at >= 0.05:
                        logger.warning(
                            "Collector admission batches=%d wait_ms=%.3f persist_ms=%.3f depth=%d",
                            len(batches),
                            (started - queued_at) * 1000,
                            elapsed,
                            self._queue.qsize(),
                        )
                    if self._telemetry is not None:
                        self._telemetry.observe_milliseconds(
                            "collector.publisher.persist_ms", elapsed
                        )
                        self._telemetry.increment("collector.publisher.commit_attempts")
                        for device in {b.device_id for b in batches}:
                            self._telemetry.observe_milliseconds(
                                f"collector.device.{device}.publisher.persist_ms", elapsed
                            )
            for batch in batches:
                self._queue.put_nowait(batch)

    async def _connect(self) -> Client:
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

    async def _send(self, batch: SampleBatch) -> None:
        connection = await self._connect()
        payload = batch.encode(max_samples=self._max_samples, max_bytes=self._max_bytes)
        subject = batch.subject()
        self.attempted += 1
        self.attempted_samples += len(batch.samples)
        if self._telemetry is not None:
            self._telemetry.increment("collector.publisher.attempted")
            self._telemetry.increment("collector.publisher.samples_attempted", len(batch.samples))
        if self._delivery == "realtime":
            sent_ns = time.time_ns()
            await connection.publish(subject, payload)
            if self._timing and self._timing.farm == batch.wind_farm_id:
                self._timing.timing(
                    device=batch.device_id,
                    signal="publish",
                    at=sent_ns,
                    cycle=batch.batch_id,
                    revision=batch.device_config_id,
                    verbose=True,
                    detail={"T05": str(sent_ns), "returned_ns": str(time.time_ns())},
                )
            self.client_submitted += 1
            if self._telemetry is not None:
                self._telemetry.increment("collector.publisher.client_submitted")
        else:
            # Retries, if initiated by the broker or an operator, retain the
            # original batch_id. PubAck is the only publication confirmation.
            started = time.monotonic()
            receipt = await connection.jetstream().publish(
                subject,
                payload,
                timeout=2,
                headers={"Nats-Msg-Id": batch.batch_id},
            )
            if self._trace_ack:
                logger.info(
                    "Collector PubAck batch=%s stream=%s seq=%s duplicate=%s",
                    batch.batch_id,
                    getattr(receipt, "stream", None),
                    getattr(receipt, "seq", None),
                    getattr(receipt, "duplicate", None),
                )
            if self._telemetry is not None:
                elapsed = (time.monotonic() - started) * 1000
                self._telemetry.observe_milliseconds("collector.publisher.puback_ms", elapsed)
                self._telemetry.observe_milliseconds(
                    f"collector.device.{batch.device_id}.publisher.puback_ms", elapsed
                )
            if self._outbox is not None:
                # 只合并已逐条收到 PubAck 的本地删除，不累计确认消息。
                # 空队列立即结算，意外退出时至多回放一个未清理的小批。
                self._confirmed[batch.batch_id] = None
                if self._queue.empty() or len(self._confirmed) >= min(16, self._queue.maxsize):
                    await self._retire_confirmed()
            self.pubacked += 1
            self.pubacked_samples += len(batch.samples)
            if self._telemetry is not None:
                self._telemetry.increment("collector.publisher.pubacked")
                self._telemetry.increment(
                    "collector.publisher.samples_pubacked", len(batch.samples)
                )
        self.published += 1
        self.published_samples += len(batch.samples)
        confirmed_at = datetime.now(UTC).isoformat()
        evidence = self._evidence
        for sample in batch.samples:
            key = (batch.device_id, sample.point_id)
            history = evidence.get(key)
            if history is None:
                history = deque(maxlen=self._EVIDENCE_HISTORY)
                evidence[key] = history
            history.append(
                {
                    "device_id": batch.device_id,
                    "point_id": sample.point_id,
                    "sample_id": sample.sample_id,
                    "confirmed_at": confirmed_at,
                }
            )
        overflow = len(evidence) - self._EVIDENCE_MAX_KEYS
        if overflow > 0:
            for stale_key in tuple(evidence)[:overflow]:
                del evidence[stale_key]
        if self._telemetry is not None:
            self._telemetry.increment("collector.publisher.samples_published", len(batch.samples))
            received = min(
                (item.receive_time or item.sample_time for item in batch.samples),
            )
            self._telemetry.observe_milliseconds(
                "collector.publisher.latency_ms",
                max(0.0, (datetime.now(UTC) - received).total_seconds() * 1000),
            )

    async def _retire_confirmed(self) -> None:
        if self._outbox is not None and self._confirmed:
            await self._outbox.retire(tuple(self._confirmed))
            self._confirmed.clear()

    async def _run(self) -> None:
        while True:
            batch = await self._queue.get()
            self._active_batch = batch
            self._queue_space.set()
            # One source acquisition event remains one transport batch (or
            # capacity-limited fragments). Stamp once at first send attempt;
            # JetStream retries preserve exactly this identity and timestamp.
            if self._outbox is None:
                batch = batch.model_copy(update={"publish_time": datetime.now(UTC)})
            try:
                delay = 0.2
                while True:
                    if self._delivery == "realtime":
                        now = datetime.now(UTC)
                        if all(
                            (now - sample.sample_time).total_seconds() * 1000
                            > (sample.max_staleness_ms or 0)
                            for sample in batch.samples
                        ):
                            self.expired += 1
                            self.dropped += 1
                            self.not_attempted += 1
                            if self._telemetry is not None:
                                self._telemetry.increment("collector.publisher.expired")
                                self._telemetry.increment("collector.publisher.dropped")
                            break
                    attempts_before = self.attempted
                    try:
                        await self._send(batch)
                        self.last_error = ""
                        break
                    except asyncio.CancelledError:
                        if self.attempted > attempts_before:
                            self.unconfirmed += 1
                            if self._telemetry is not None:
                                self._telemetry.increment("collector.publisher.unconfirmed")
                        raise
                    except (TypeError, ValueError) as exc:
                        self.last_error = str(exc)
                        self.failed += 1
                        self.not_attempted += 1
                        if self._telemetry is not None:
                            self._telemetry.increment("collector.publisher.failed")
                            self._telemetry.event(
                                "ERROR",
                                "nats",
                                "BATCH_NOT_TRANSMITTABLE",
                                str(exc),
                            )
                        # A durable batch that can no longer be encoded is not
                        # retired silently: its Outbox row is deliberately left
                        # in place so the responsibility stays visible instead
                        # of being reported as delivered.
                        break
                    except Exception as exc:
                        self.last_error = str(exc)
                        if self.attempted > attempts_before:
                            self.unconfirmed += 1
                            if self._telemetry is not None:
                                self._telemetry.increment("collector.publisher.unconfirmed")
                        else:
                            self.connection_failed += 1
                            if self._telemetry is not None:
                                self._telemetry.increment("collector.publisher.connection_failed")
                        logger.warning("Batch publication not confirmed: %s", exc)
                        if self._delivery == "realtime":
                            self.dropped += 1
                            if self._telemetry is not None:
                                self._telemetry.increment("collector.publisher.dropped")
                            break
                        # 下一个批次失败时也不能让前面有 PubAck 的记录长期占用容量。
                        if self._confirmed and batch.batch_id not in self._confirmed:
                            try:
                                await self._retire_confirmed()
                            except Exception:
                                logger.exception("Reliable confirmed batch cleanup failed")
                        # Reliable: retain the SAME batch and source identities
                        # until PubAck or an explicit process shutdown.
                        await asyncio.sleep(delay)
                        delay = min(30.0, delay * 2)
            finally:
                self._active_batch = None
                self._queue.task_done()

    async def stop(self) -> None:
        """Drain queued batches and close the transport with finite deadlines."""
        async with self._admission_lock:
            self._closing = True
        if self._task is not None:
            try:
                await asyncio.wait_for(self._queue.join(), timeout=2)
            except TimeoutError as exc:
                if self._delivery == "reliable" and self._outbox is None:
                    # Do not cancel and silently discard accepted data without
                    # a durable recovery source; keep the transport owned.
                    raise RuntimeError(
                        "Reliable publisher has unresolved unpersisted batches"
                    ) from exc
                while True:
                    try:
                        self._queue.get_nowait()
                    except asyncio.QueueEmpty:
                        break
                    self._queue.task_done()
                    if self._delivery == "realtime":
                        self.dropped += 1
                        self.not_attempted += 1
                if self._delivery == "reliable":
                    logger.warning("Reliable batches retained in durable outbox for restart")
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
        if self._outbox is not None:
            # Outbox is closed only after the sender has stopped and transport
            # ownership has settled; committed unacked batches remain on disk.
            self._outbox.close()
        if self._timing:
            await self._timing.close()
            self._timing = None
