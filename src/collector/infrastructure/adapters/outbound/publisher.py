"""Bounded Collector publisher using one immutable batch per device and channel."""

from __future__ import annotations

import asyncio
import logging
import os
import time
from collections import deque
from datetime import UTC, datetime
from typing import Literal

import nats
from nats.aio.client import Client

from collector.application.acquisition import event_timing, read_timing
from collector.application.batch_builder import BatchBuilder
from collector.application.telemetry import CollectorTelemetry
from contracts import acquisition_frame as frame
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

    Admission is atomic on the publisher event loop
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
        self._timing: ControlArchive | None = None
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
        self._trace_ack = os.getenv("WIND_HUB_TRACE_LOG_ACK") == "1"
        self._max_samples = max_samples_per_batch
        self._max_bytes = max_batch_bytes
        self._enqueue_timeout_s = enqueue_timeout_s
        self._queue: _ResizableBatchQueue = _ResizableBatchQueue(maxsize=capacity)
        self._active_batch: SampleBatch | None = None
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
        if self._queue.qsize() > capacity:
            raise RestartRequiredError("queued source batches exceed new capacity")
        pending = self._queue.pending()
        if self._active_batch is not None:
            pending.append(self._active_batch)
        for batch in {item.batch_id: item for item in pending}.values():
            try:
                if batch._frame:
                    if (
                        len(batch.samples) > max_samples_per_batch
                        or len(batch._frame) > max_batch_bytes
                    ):
                        raise ValueError("待发送帧超出新配置")
                else:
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
        self._queue.resize(capacity)
        self._max_samples = max_samples_per_batch
        self._max_bytes = max_batch_bytes
        self._enqueue_timeout_s = enqueue_timeout_s

    async def start(self) -> None:
        """Launch exactly one ordered publisher loop."""
        if self._task is None:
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
        if self._closing:
            raise RuntimeError("Collector publisher is stopping")
        for batch in batches:
            # 单个事件循环中无等待地替换最旧待发送帧，绝不操作在途帧。
            if self._queue.full():
                self._queue.get_nowait()
                self._queue.task_done()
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

    def _needs_ack(self, batch: SampleBatch) -> bool:
        if self._confirmed_tasks is None:
            return self._delivery == "reliable"
        return batch.task_id in self._confirmed_tasks

    def _mark_publish(self, batch: SampleBatch, sent_ns: int) -> None:
        """T05 是调用传输的时刻，返回时间单独保留。"""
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

    async def _send(self, batch: SampleBatch) -> None:
        connection = await self._connect()
        payload = batch._frame or batch.encode(
            max_samples=self._max_samples, max_bytes=self._max_bytes
        )
        subject = (
            frame.subject(batch.wind_farm_id, batch.collector_id, batch.task_id, batch.device_id)
            if batch._frame
            else batch.subject()
        )
        self.attempted += 1
        self.attempted_samples += len(batch.samples)
        if self._telemetry is not None:
            self._telemetry.increment("collector.publisher.attempted")
            self._telemetry.increment("collector.publisher.samples_attempted", len(batch.samples))
        if not self._needs_ack(batch):
            sent_ns = time.time_ns()
            await connection.publish(subject, payload)
            self._mark_publish(batch, sent_ns)
            self.client_submitted += 1
            if self._telemetry is not None:
                self._telemetry.increment("collector.publisher.client_submitted")
        else:
            # Retries, if initiated by the broker or an operator, retain the
            # original batch_id. PubAck is the only publication confirmation.
            started = time.monotonic()
            stream = connection.jetstream()
            sent_ns = time.time_ns()
            receipt = await stream.publish(
                subject,
                payload,
                timeout=2,
                headers={"Nats-Msg-Id": batch.batch_id},
            )
            # 统一主题的实时消费者也使用此次调用，不能用 PubAck 时间代替 T05。
            if batch._frame:
                self._mark_publish(batch, sent_ns)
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

    async def _run(self) -> None:
        while True:
            batch = await self._queue.get()
            self._active_batch = batch
            # One source acquisition event remains one transport batch (or
            # capacity-limited fragments). Stamp once at first send attempt;
            # JetStream retries preserve exactly this identity and timestamp.
            if not batch._frame:
                batch = batch.model_copy(update={"publish_time": datetime.now(UTC)})
            try:
                delay = 0.2
                while True:
                    if not self._needs_ack(batch) and not batch._frame:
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
                        if not self._needs_ack(batch):
                            self.dropped += 1
                            if self._telemetry is not None:
                                self._telemetry.increment("collector.publisher.dropped")
                            break
                        # Reliable: retain the SAME batch and source identities
                        # until PubAck or an explicit process shutdown.
                        await asyncio.sleep(delay)
                        delay = min(30.0, delay * 2)
            finally:
                self._active_batch = None
                self._queue.task_done()

    async def stop(self) -> None:
        """Drain queued batches and close the transport with finite deadlines."""
        self._closing = True
        timed_out = False
        if self._task is not None:
            try:
                await asyncio.wait_for(self._queue.join(), timeout=2)
            except TimeoutError:
                timed_out = True
                while not self._queue.empty():
                    self._queue.get_nowait()
                    self._queue.task_done()
                    self.dropped += 1
                    self.not_attempted += 1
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
        if self._timing:
            await self._timing.close()
            self._timing = None
        if timed_out:
            raise RuntimeError("Collector shutdown exceeded publication deadline")
