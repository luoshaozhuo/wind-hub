"""Device-scoped acquisition runtime; protocol drivers are injected at assembly."""

from __future__ import annotations

import asyncio
import contextlib
import inspect
import logging
import math
import time
from collections.abc import Awaitable, Callable
from contextvars import ContextVar
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from typing import Any, TypeVar

from collector.domain.value_objects.plan import AcquisitionPlan as AcquisitionPlan
from collector.domain.value_objects.plan import DevicePlan as DevicePlan
from collector.domain.value_objects.plan import apply_intent
from core.application import (
    InterrogationRequest,
    ListenHandle,
    ProtocolCapability,
    ProtocolPort,
    ProtocolSample,
    Quality,
    SubscriptionHandle,
    validate_read_many_results,
)
from core.application.cadence import first_tick_delay
from core.domain import Device, PointAccess, PointTable

from .ports.acquisition import MetricsSubjectPort, SampleSink
from .telemetry import CollectorTelemetry

T = TypeVar("T")

logger = logging.getLogger(__name__)
event_timing: ContextVar[int | None] = ContextVar("event_timing", default=None)
read_timing: ContextVar[tuple[int, int, int, int, int] | None] = ContextVar(
    "read_timing", default=None
)


DriverFactory = Callable[[Device, PointTable], ProtocolPort]


@dataclass(slots=True)
class DeviceWorker:
    plan: DevicePlan
    driver: ProtocolPort
    sink: SampleSink
    timeout: float
    connect_timeout: float
    watchdog_interval: float
    health_timeout: float = 1.0
    permitted: bool = False
    desired_state: str = "STOP"
    actual_state: str = "STOPPED"
    last_error: str = ""
    applied_revision: str = ""
    last_samples: tuple[ProtocolSample, ...] = ()
    telemetry: CollectorTelemetry | None = None
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    _monitor: asyncio.Task[None] | None = None
    _good_until: float = field(default=0.0, init=False)
    _poll: asyncio.Task[None] | None = None
    _subscription: SubscriptionHandle | None = None
    _listener: ListenHandle | None = None
    _inflight: asyncio.Future[Any] | None = None
    _operations: set[asyncio.Task[Any]] = field(default_factory=set)
    _closed: bool = False
    _wake: asyncio.Event = field(default_factory=asyncio.Event)
    _needs_reconnect: bool = False
    _recovery_started: float | None = None

    def __post_init__(self) -> None:
        self.permitted = self.plan.desired_state == "START"
        self.desired_state = self.plan.desired_state

    async def _bounded(self, work: Awaitable[T], timeout: float) -> T:
        """Do not relinquish I/O ownership on a timeout."""
        if self._inflight is not None and not self._inflight.done():
            if inspect.iscoroutine(work):
                work.close()
            raise TimeoutError("device I/O is still unsettled")
        task = asyncio.ensure_future(work)
        self._inflight = task
        try:
            return await asyncio.wait_for(asyncio.shield(task), timeout=timeout)
        finally:
            if task.done():
                self._inflight = None

    async def _settle(self) -> None:
        task = self._inflight
        if task is not None:
            try:
                await asyncio.shield(task)
            except asyncio.CancelledError:
                if not task.done():
                    raise
            except Exception:
                pass
            finally:
                if task.done():
                    self._inflight = None

    async def start(self) -> None:
        if self._monitor is None:
            self._closed = False
            self._monitor = asyncio.create_task(self._supervise())

    async def _supervise(self) -> None:
        while not self._closed:
            try:
                if self.desired_state == "START":
                    if self._needs_reconnect:
                        await self._recover()
                    # Queue health checks behind a bounded read. Sampling _inflight
                    # before acquiring the lock can starve a watchdog at the poll rate.
                    if not self._needs_reconnect:
                        if (
                            self.driver.is_open()
                            and not (
                                self.plan.mode == "poll"
                                and self._poll is not None
                                and not self._poll.done()
                                and time.monotonic() < self._good_until
                            )
                            and not await self._check_health()
                        ):
                            await self._recover()
                        if (
                            self._inflight is not None and not self._inflight.done()
                        ) or self._needs_reconnect:
                            self.actual_state = "ISOLATED"
                        else:
                            if not self.driver.is_open() and not self._closed:
                                async with self._lock:
                                    self.actual_state = "CONNECTING"
                                    await self._bounded(self.driver.connect(), self.connect_timeout)
                                    if self.telemetry is not None:
                                        self.telemetry.increment(
                                            "collector.device."
                                            f"{self.plan.device.device_id}.connections"
                                        )
                            if self._poll is not None and self._poll.done():
                                await self._recover()
                            if (
                                self.driver.is_open()
                                and not self._needs_reconnect
                                and self._poll is None
                                and self._subscription is None
                                and self._listener is None
                                and not self._closed
                            ):
                                async with self._lock:
                                    await self._start_collection()
                else:
                    # A manual STOP must also retire native notifications and
                    # polling handles; otherwise the device can keep producing.
                    if (
                        self._inflight is not None
                        and not self._inflight.done()
                        or any(not task.done() for task in self._operations)
                    ):
                        self.actual_state = "ISOLATED"
                    elif self.driver.is_open() or any(
                        handle is not None
                        for handle in (self._poll, self._subscription, self._listener)
                    ):
                        self.actual_state = "STOPPING"
                        await self._release_handle()
                        async with self._lock:
                            await self.driver.close()
                        self.actual_state = "STOPPED"
                    else:
                        self.actual_state = "STOPPED"
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                # A failed read is BAD, distinct from a point never acquired.
                # Emit one complete failed logical device cycle before recovery.
                cycle_time = datetime.now(UTC)
                point_ids = tuple(
                    point.point_id
                    for point in self.plan.point_table.points.values()
                    if point.access in (PointAccess.READ, PointAccess.READ_WRITE)
                )
                failed = tuple(
                    ProtocolSample(
                        point_id=point_id, value=None, timestamp=cycle_time, quality=Quality.BAD
                    )
                    for point_id in point_ids
                )
                try:
                    await self._on_samples(failed, sample_time=cycle_time)
                except Exception:
                    logger.warning("cannot publish failed device cycle", exc_info=True)
                self.actual_state = "FAULTED"
                self.last_error = str(exc)
                if self.telemetry is not None:
                    self.telemetry.event(
                        "ERROR",
                        str(self.plan.device.device_id),
                        "DEVICE_RUNTIME_FAILED",
                        str(exc),
                    )
                if self._subscription is not None or self._listener is not None:
                    try:
                        await self._recover()
                    except Exception:
                        logger.exception("failed to release damaged acquisition handle")
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._wake.wait(), timeout=self.watchdog_interval)
            self._wake.clear()

    async def _recover(self) -> None:
        self._good_until = 0.0
        """Release the old acquisition handle before reconnecting."""
        self.actual_state = "RECOVERING"
        if self._recovery_started is None:
            self._recovery_started = time.monotonic()
        if self.telemetry is not None:
            self.telemetry.increment(
                f"collector.device.{self.plan.device.device_id}.disconnections"
            )
        self._needs_reconnect = True
        if any(not task.done() for task in self._operations) or (
            self._inflight is not None and not self._inflight.done()
        ):
            self.actual_state = "ISOLATED"
            return
        await self._release_handle()
        async with self._lock:
            if any(not task.done() for task in self._operations) or (
                self._inflight is not None and not self._inflight.done()
            ):
                self.actual_state = "ISOLATED"
                return
            await self.driver.close()
            self._needs_reconnect = False

    async def _release_handle(self) -> None:
        if self._poll is not None:
            self._poll.cancel()
            await asyncio.gather(self._poll, return_exceptions=True)
            self._poll = None
        # Keep ownership until each native handle confirms its close.
        # A failed close must not permit a replacement session.
        if self._subscription is not None:
            await self._subscription.stop()
            self._subscription = None
        if self._listener is not None:
            await self._listener.close()
            self._listener = None

    async def _check_health(self) -> bool:
        async with self._lock:
            if self._inflight is not None and not self._inflight.done():
                self.actual_state = "ISOLATED"
                return False
            if not self.driver.is_open():
                return False
            try:
                result = await self._bounded(self.driver.health(), self.health_timeout)
                if not result.healthy:
                    self.last_error = result.message or "device health check failed"
                return bool(result.healthy)
            except Exception as exc:
                self.last_error = str(exc)
                return False

    async def probe_health(self) -> bool:
        """Perform a serialized protocol health probe without reconnecting."""
        return await self._check_health()

    async def _start_collection(self) -> None:
        point_ids = tuple(
            point.point_id
            for point in self.plan.point_table.points.values()
            if point.access in (PointAccess.READ, PointAccess.READ_WRITE)
        )
        mode = self.plan.mode
        caps = self.driver.capabilities()
        if not point_ids:
            raise ValueError("device has no readable points")
        # Set STARTING before opening callback-based handles. A callback may
        # receive valid data during start() and advance the state to RUNNING.
        self.actual_state = "STARTING"
        if mode == "poll":
            native_batch = ProtocolCapability.READ_MANY in caps
            iec_interrogation = (
                self.plan.point_table.protocol.name == "iec104"
                and ProtocolCapability.INTERROGATE in caps
            )
            if not (native_batch or iec_interrogation):
                raise ValueError("driver does not support synchronized polling")
            self._poll = asyncio.create_task(self._poll_loop(point_ids))
        elif mode == "subscribe":
            if ProtocolCapability.SUBSCRIBE not in caps:
                raise ValueError("driver does not support native subscriptions")
            subscription = self.driver.subscribe(
                point_ids, self._on_event, interval=self.plan.interval
            )
            self._subscription = subscription
            # Session establishment is protocol I/O too: an unbounded handshake
            # would pin this device lock and disable the watchdog permanently.
            await self._bounded(subscription.start(), self.connect_timeout)
        elif mode == "listen":
            if ProtocolCapability.LISTEN not in caps:
                raise ValueError("driver does not support native listening")
            self._listener = await self._bounded(
                self.driver.listen(point_ids, self._on_event), self.connect_timeout
            )
        else:
            raise ValueError(f"unsupported acquisition mode: {mode}")
        self.last_error = ""

    def _mark_running(self) -> None:
        if self._needs_reconnect or self._closed or self.desired_state != "START":
            return
        if self._recovery_started is not None:
            if self.telemetry is not None:
                self.telemetry.observe_milliseconds(
                    f"collector.device.{self.plan.device.device_id}.recovery_ms",
                    (time.monotonic() - self._recovery_started) * 1000,
                )
                self.telemetry.increment(
                    f"collector.device.{self.plan.device.device_id}.reconnections"
                )
            self._recovery_started = None
        self.actual_state = "RUNNING"

    async def _on_event(self, samples: tuple[ProtocolSample, ...]) -> None:
        """记录驱动回调入口，不能将它当作主动读取或设备时刻。"""
        token = event_timing.set(time.time_ns())
        try:
            await self._on_samples(samples)
        finally:
            event_timing.reset(token)

    async def _on_samples(
        self, samples: tuple[ProtocolSample, ...], *, sample_time: datetime | None = None
    ) -> None:
        # ISOLATED is also set transiently while a healthy device has an
        # in-flight read, so it must not suppress the owned poll's own
        # samples; stale callbacks are excluded by _needs_reconnect and the
        # RECOVERING/STOPPING windows, whose handles have already been closed.
        if (
            self.desired_state != "START"
            or self._closed
            or self._needs_reconnect
            or self.actual_state in {"RECOVERING", "STOPPING"}
        ):
            return
        # Preserve protocol-decoded scalars. Scale/offset and BusinessPoint
        # conversion belong to Sink, using the immutable PointTable closure.
        converted = [
            sample for sample in samples if sample.point_id in self.plan.point_table.points
        ]
        if any(sample.quality is Quality.GOOD for sample in converted):
            self._mark_running()
        if converted or self.plan.mode == "poll":
            if self.telemetry is not None:
                self.telemetry.increment("collector.points.collected", len(converted))
                bad = sum(item.quality is Quality.BAD for item in converted)
                self.telemetry.increment("collector.points.bad", bad)
                prefix = f"collector.device.{self.plan.device.device_id}."
                self.telemetry.increment(prefix + "points.collected", len(converted))
                self.telemetry.increment(prefix + "points.bad", bad)
            self.last_samples = tuple(converted)
            await self.sink.publish(
                str(self.plan.device.device_id),
                tuple(converted),
                device_type=self.plan.device_type,
                point_table_id=self.plan.point_table_id,
                task_id=self.plan.task_id,
                device_config_id=self.plan.device_config_id,
                sample_time=sample_time or datetime.now(UTC),
                expected_point_ids=tuple(self.plan.point_table.points),
            )

    @staticmethod
    def _open_slot(scheduled: float, now: float, interval: float) -> tuple[float, int]:
        """只跳过已经关闭的周期，保留当前周期原截止时间，不追补历史数据。"""
        skipped = max(0, int((now - scheduled) / interval))
        return scheduled + skipped * interval, skipped

    async def _poll_loop(self, point_ids: tuple[str, ...]) -> None:
        # 每台设备至多一个未结算事件。下次协议读取可与前次接纳重叠，
        # 但先结算前次再交付本次，禁止乱序、无限预读和停机遗留。
        pending: asyncio.Task[None] | None = None
        prefix = f"collector.device.{self.plan.device.device_id}.poll."

        async def admit(
            values: tuple[ProtocolSample, ...],
            stamp: datetime,
            started: float,
            read_finished: float,
            skipped: int,
            deadline: float,
            read_start_ns: int,
            read_end_ns: int,
            duration_ns: int,
        ) -> None:
            token = read_timing.set(
                (
                    read_start_ns,
                    read_end_ns,
                    duration_ns,
                    skipped,
                    round((started - deadline + self.plan.interval) * 1e9),
                )
            )
            try:
                await self._on_samples(values, sample_time=stamp)
            finally:
                read_timing.reset(token)
            ended = time.monotonic()
            if skipped or read_finished >= deadline or ended >= deadline:
                logging.getLogger(__name__).warning(
                    "Collector slot device=%s time=%s skipped=%d wake_ms=%.3f "
                    "read_ms=%.3f admission_ms=%.3f late=%s",
                    self.plan.device.device_id,
                    stamp.isoformat(),
                    skipped,
                    (started - deadline + self.plan.interval) * 1000,
                    (read_finished - started) * 1000,
                    (ended - read_finished) * 1000,
                    read_finished >= deadline,
                )
            if self.telemetry is not None:
                self.telemetry.observe_milliseconds(
                    prefix + "admission_ms", (time.monotonic() - read_finished) * 1000
                )
                self.telemetry.increment("collector.poll.success")
                if any(item.quality is Quality.BAD for item in values):
                    self.telemetry.increment("collector.poll.partial_success")
                self.telemetry.observe_milliseconds(
                    "collector.poll.latency_ms",
                    (time.monotonic() - started) * 1000,
                )

        try:
            try:
                delay = first_tick_delay(time.time_ns(), self.plan.interval, sampling=True)
                if delay:
                    await asyncio.sleep(delay)
                next_slot = time.monotonic()
                origin = datetime.now(UTC)
                slot = 0
                step = timedelta(seconds=self.plan.interval)
                while self.desired_state == "START" and not self._closed:
                    started = time.monotonic()
                    next_slot, skipped = self._open_slot(next_slot, started, self.plan.interval)
                    next_slot += self.plan.interval
                    slot += skipped
                    cycle_time = origin + step * slot
                    slot += 1
                    if self.telemetry is not None:
                        if skipped:
                            self.telemetry.increment("collector.poll.skipped_slots", skipped)
                            self.telemetry.increment(prefix + "skipped_slots", skipped)
                        self.telemetry.increment("collector.poll.executions")
                        self.telemetry.increment(prefix + "executions")
                        self.telemetry.observe_milliseconds(
                            prefix + "scheduler_deviation_ms",
                            max(0.0, (started - (next_slot - self.plan.interval)) * 1000),
                        )
                        self.telemetry.observe_milliseconds(
                            "collector.poll.scheduler_deviation_ms",
                            max(0.0, (started - (next_slot - self.plan.interval)) * 1000),
                        )
                    if pending is not None and pending.done():
                        pending.result()
                        pending = None
                    queued_ns = time.monotonic_ns()
                    async with self._lock:
                        acquired_ns = time.monotonic_ns()
                        if self._needs_reconnect or self._closed or self.desired_state != "START":
                            return
                        # A poll slot is a scheduling target, not the protocol I/O
                        # deadline. A slow but healthy response skips subsequent
                        # slots without forcing a reconnect or overlapping reads.
                        read_start_ns = time.time_ns()
                        read_mono = time.monotonic_ns()
                        if ProtocolCapability.READ_MANY in self.driver.capabilities():
                            received = await self._bounded(
                                self.driver.read_many(point_ids), self.timeout
                            )
                            read_end_ns = time.time_ns()
                            duration_ns = time.monotonic_ns() - read_mono
                            samples = tuple(received)
                            validate_read_many_results(point_ids, samples)
                        else:
                            # IEC104 has no native READ_MANY. A station interrogation
                            # completes per CA; do not merge unrelated LISTEN callbacks.
                            received = await self._bounded(
                                self.driver.interrogate(InterrogationRequest()), self.timeout
                            )
                            read_end_ns = time.time_ns()
                            duration_ns = time.monotonic_ns() - read_mono
                            by_point = {sample.point_id: sample for sample in received}
                            if len(by_point) != len(received) or not by_point.keys() <= set(
                                point_ids
                            ):
                                raise ValueError(
                                    "IEC104 interrogation returned duplicate or foreign points"
                                )
                            # 只有正常结束的总召允许缺测。发布器按冻结点表补缺测位，
                            # 不能把上周期的值带入，也不能抹掉本周期已返回的其他点。
                            samples = tuple(by_point[key] for key in point_ids if key in by_point)
                    read_finished = time.monotonic()
                    self._good_until = (
                        read_finished + 2 * self.plan.interval
                        if len(samples) == len(point_ids)
                        and all(s.quality is Quality.GOOD for s in samples)
                        and read_finished < next_slot
                        else 0.0
                    )
                    if self.telemetry is not None:
                        self.telemetry.observe_milliseconds(
                            prefix + "lock_ms", (acquired_ns - queued_ns) / 1e6
                        )
                        self.telemetry.observe_milliseconds(
                            prefix + "read_ms", (read_finished - started) * 1000
                        )
                    # Never fill a closed cycle with data received after its deadline.
                    if read_finished >= next_slot:
                        logger.warning(
                            "Late acquisition device=%s protocol=%s points=%d slot=%s "
                            "wake_delay_ms=%.3f lock_ms=%.3f setup_ms=%.3f "
                            "io_ms=%.3f decode_ms=%.3f late_ms=%.3f",
                            self.plan.device.device_id,
                            self.plan.point_table.protocol.name,
                            len(point_ids),
                            cycle_time.isoformat(),
                            (started - next_slot + self.plan.interval) * 1000,
                            (acquired_ns - queued_ns) / 1e6,
                            (read_mono - acquired_ns) / 1e6,
                            duration_ns / 1e6,
                            (read_finished - (read_mono + duration_ns) / 1e9) * 1000,
                            (read_finished - next_slot) * 1000,
                        )
                        if self.telemetry is not None:
                            self.telemetry.increment("collector.poll.late_discarded")
                            self.telemetry.increment(prefix + "late_discarded")
                        # The data missed its sampling window, but a completed
                        # healthy read still establishes a working session.
                        if any(sample.quality is Quality.GOOD for sample in samples):
                            self._mark_running()
                        samples = ()
                    if pending is not None:
                        await asyncio.shield(pending)
                    pending = asyncio.create_task(
                        admit(
                            samples,
                            cycle_time,
                            started,
                            read_finished,
                            skipped,
                            next_slot,
                            read_start_ns,
                            read_end_ns,
                            duration_ns,
                        )
                    )
                    await asyncio.sleep(max(0.0, next_slot - time.monotonic()))
            finally:
                if pending is not None:
                    await asyncio.shield(pending)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            self.actual_state = "FAULTED"
            self.last_error = str(exc)
            if self.telemetry is not None:
                self.telemetry.increment("collector.poll.failed")
                self.telemetry.event(
                    "ERROR",
                    str(self.plan.device.device_id),
                    "ACQUISITION_FAILED",
                    str(exc),
                )
            return

    async def stop(self) -> None:
        self._closed = True
        self.desired_state = "STOP"
        self.actual_state = "STOPPING"
        if self._monitor is not None:
            self._wake.set()
            await self._monitor
            self._monitor = None
        if self._poll is not None:
            self._poll.cancel()
            await asyncio.gather(self._poll, return_exceptions=True)
            self._poll = None
        # Active RPC work and protocol I/O own the same session. Wait for
        # both before releasing it, without holding their acquisition lock.
        if self._operations:
            await asyncio.gather(*tuple(self._operations), return_exceptions=True)
        await self._settle()
        async with self._lock:
            if self._subscription is not None:
                await self._subscription.stop()
                self._subscription = None
            if self._listener is not None:
                await self._listener.close()
                self._listener = None
            await self.driver.close()
            self.actual_state = "STOPPED"

    def submit_health(self) -> asyncio.Task[bool]:
        """Own diagnostic health I/O beyond gRPC cancellation or timeout."""
        task = asyncio.create_task(self.probe_health())
        self._operations.add(task)
        task.add_done_callback(self._operations.discard)
        return task

    def submit_read(self, point_ids: tuple[str, ...]) -> asyncio.Task[tuple[ProtocolSample, ...]]:
        """Own active reads after the requesting RPC times out or disconnects."""
        task = asyncio.create_task(self.read(point_ids))
        self._operations.add(task)
        task.add_done_callback(self._operations.discard)
        return task

    def submit_interrogation(
        self, request: InterrogationRequest
    ) -> asyncio.Task[tuple[ProtocolSample, ...]]:
        task = asyncio.create_task(self.interrogate(request))
        self._operations.add(task)
        task.add_done_callback(self._operations.discard)
        return task

    async def read(self, point_ids: tuple[str, ...]) -> tuple[ProtocolSample, ...]:
        """One active read, sharing exclusive session access with background reads."""
        for point_id in point_ids:
            point = self.plan.point_table.points.get(point_id)
            if point is None or point.access not in (PointAccess.READ, PointAccess.READ_WRITE):
                raise ValueError(f"unknown or non-readable point: {point_id}")
        async with self._lock:
            if not self.driver.is_open():
                raise RuntimeError("device is not connected")
            capabilities = self.driver.capabilities()
            if ProtocolCapability.READ_MANY in capabilities:
                samples = tuple(await self._bounded(self.driver.read_many(point_ids), self.timeout))
            elif ProtocolCapability.READ in capabilities:
                deadline = time.monotonic() + self.timeout
                values: list[ProtocolSample] = []
                for point_id in point_ids:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise TimeoutError("active read deadline expired")
                    values.append(await self._bounded(self.driver.read_one(point_id), remaining))
                samples = tuple(values)
            else:
                raise ValueError("device does not support active reading")
            expected = set(point_ids)
            received_ids = [sample.point_id for sample in samples]
            if len(received_ids) != len(set(received_ids)):
                raise ValueError("duplicate points returned by protocol")
            if not set(received_ids).issubset(expected):
                raise ValueError("protocol returned unrequested points")
            return samples

    async def interrogate(self, request: InterrogationRequest) -> tuple[ProtocolSample, ...]:
        async with self._lock:
            if not self.driver.is_open():
                raise RuntimeError("device is not connected")
            if ProtocolCapability.INTERROGATE not in self.driver.capabilities():
                raise ValueError("interrogation not supported")
            return tuple(await self._bounded(self.driver.interrogate(request), self.timeout))


class CollectorAcquisition:
    """Own each device worker and publisher; only changed devices are recreated."""

    def __init__(
        self,
        factory: DriverFactory,
        sink: SampleSink,
        *,
        telemetry: CollectorTelemetry | None = None,
        metrics_subject: MetricsSubjectPort | None = None,
    ) -> None:
        self._telemetry = telemetry
        self._metrics_subject = metrics_subject
        self._factory = factory
        self._sink = sink
        self._workers: dict[tuple[str, str], DeviceWorker] = {}
        self._errors: dict[tuple[str, str], str] = {}
        self._stopping: dict[tuple[str, str], asyncio.Task[None]] = {}
        self._shutdown_timeout = 10.0
        self._lock = asyncio.Lock()
        self._task_revisions: dict[str, int] = {}
        self._task_intents: dict[str, str] = {}

    def task_revision(self, task_id: str) -> str:
        return str(self._task_revisions.get(task_id, 0))

    def task_intent(self, task_id: str) -> str:
        return self._task_intents.get(task_id, "STOP")

    async def set_task_intent(
        self, task_id: str, desired: str, expected_revision: str
    ) -> tuple[str, str, str]:
        """Apply one process-local intent under the Reload/device lock."""
        if desired not in {"START", "STOP"}:
            raise ValueError("invalid Task intent")
        async with self._lock:
            if task_id not in self._task_revisions:
                raise LookupError("unknown Collector Task")
            if expected_revision != self.task_revision(task_id):
                raise RuntimeError("Task runtime revision conflict")
            workers = [
                worker for worker in self._workers.values() if worker.plan.task_id == task_id
            ]
            if not workers:
                raise ValueError("Task has no configured device acquisition")
            if desired == "START" and not any(worker.permitted for worker in workers):
                raise PermissionError("Task and devices have no effective enable permission")
            if desired != self.task_intent(task_id):
                self._task_intents[task_id] = desired
                self._task_revisions[task_id] += 1
            for worker in workers:
                next_state = "START" if desired == "START" and worker.permitted else "STOP"
                if worker.desired_state != next_state:
                    worker.desired_state = next_state
                    worker.plan = replace(worker.plan, desired_state=next_state)
                    worker._wake.set()
            states = {worker.actual_state for worker in workers}
            actual = next(iter(states)) if len(states) == 1 else "PARTIAL"
            return desired, actual, self.task_revision(task_id)

    @property
    def workers(self) -> dict[tuple[str, str], DeviceWorker]:
        return dict(self._workers)

    @property
    def errors(self) -> dict[tuple[str, str], str]:
        return dict(self._errors)

    async def start(self, plan: AcquisitionPlan, revision: str = "") -> None:
        await self._sink.start()
        try:
            errors = await self.reconfigure(plan, revision=revision)
            if errors and self._telemetry is not None:
                for key, message in errors.items():
                    self._telemetry.event(
                        "ERROR", f"{key[0]}/{key[1]}", "DEVICE_STARTUP_FAILED", message
                    )
        except BaseException:
            await self.stop()
            raise

    async def reconfigure(
        self, plan: AcquisitionPlan, *, revision: str = ""
    ) -> dict[tuple[str, str], str]:
        """Apply independent device changes and retain failed objects for retry."""
        async with self._lock:
            self._shutdown_timeout = plan.shutdown_timeout
            for task_id, intent in plan.initial_intents().items():
                self._task_revisions.setdefault(task_id, 0)
                self._task_intents.setdefault(task_id, intent)
            desired = {(str(item.device.device_id), item.task_id): item for item in plan.devices}
            errors: dict[tuple[str, str], str] = {}
            for key, worker in tuple(self._workers.items()):
                if desired.get(key) != worker.plan:
                    task = self._stopping.get(key)
                    if task is not None and task.done():
                        try:
                            task.result()
                        except Exception:
                            # Explicitly retry a failed close; preserve the
                            # original worker until it succeeds.
                            self._stopping.pop(key, None)
                            task = None
                    if task is None:
                        task = asyncio.create_task(worker.stop())
                        self._stopping[key] = task
                    try:
                        await asyncio.wait_for(asyncio.shield(task), timeout=self._shutdown_timeout)
                    except TimeoutError:
                        if self._telemetry is not None:
                            self._telemetry.event(
                                "ERROR",
                                f"{key[0]}/{key[1]}",
                                "UNSETTLED_IO",
                                "device stop exceeded configured deadline",
                            )
                        worker.actual_state = "ISOLATED"
                        errors[key] = "old device I/O has not safely settled"
                    except Exception as exc:
                        # A failed close does not grant permission to replace
                        # the worker: the old session still owns its resources.
                        errors[key] = str(exc) or type(exc).__name__
                    else:
                        self._stopping.pop(key, None)
                        del self._workers[key]
            for key, item in desired.items():
                if key in self._workers:
                    continue
                try:
                    worker = DeviceWorker(
                        item,
                        self._factory(item.device, item.point_table),
                        self._sink,
                        plan.read_timeout,
                        plan.connect_timeout,
                        plan.watchdog_interval,
                        health_timeout=plan.health_timeout,
                        telemetry=self._telemetry,
                    )
                    self._workers[key] = worker
                    await worker.start()
                    worker.applied_revision = revision
                except Exception as exc:
                    self._workers.pop(key, None)
                    errors[key] = str(exc) or type(exc).__name__
            if not errors:
                for worker in self._workers.values():
                    worker.applied_revision = revision
                self._sink.update_site(plan.site_id)
                if self._metrics_subject is not None:
                    self._metrics_subject.update_site(plan.site_id)
            else:
                # Unchanged healthy devices have applied the target
                # configuration even if a different device failed to settle.
                for key, worker in self._workers.items():
                    if key not in errors and desired.get(key) == worker.plan:
                        worker.applied_revision = revision
            self._errors = errors
            return dict(errors)

    async def switch_task_state(
        self,
        plan: AcquisitionPlan,
        *,
        revision: str,
        apply_runtime: Callable[[], None] | None = None,
    ) -> None:
        """Safely replace affected device sessions; retain unchanged workers.

        The old generation stops producing before a replacement can start.
        Any failed close retains ownership and prevents a conflicting session.
        """
        async with self._lock:
            if any(
                not math.isfinite(value) or value <= 0
                for value in (
                    plan.read_timeout,
                    plan.connect_timeout,
                    plan.watchdog_interval,
                    plan.shutdown_timeout,
                    plan.health_timeout,
                )
            ):
                raise ValueError("Collector runtime timeouts must be finite and positive")
            candidate, retained = plan.changes({key: w.plan for key, w in self._workers.items()})
            # Build all new drivers before taking any live device out of service.
            # No network I/O or callbacks are started while preparing.
            replaced: dict[tuple[str, str], DeviceWorker] = {}
            stable: dict[tuple[str, str], DeviceWorker] = {}
            for key, desired in candidate.items():
                if key in retained:
                    stable[key] = self._workers[key]
                    continue
                # Stage replacement workers idle. No new callback is allowed
                # until the complete device generation has committed.
                planned = replace(desired, desired_state="STOP")
                replaced[key] = DeviceWorker(
                    planned,
                    self._factory(planned.device, planned.point_table),
                    self._sink,
                    plan.read_timeout,
                    plan.connect_timeout,
                    plan.watchdog_interval,
                    health_timeout=plan.health_timeout,
                    telemetry=self._telemetry,
                )

            retired = {key: worker for key, worker in self._workers.items() if key not in stable}
            settled: list[DeviceWorker] = []
            started: list[DeviceWorker] = []
            try:
                for key, worker in sorted(retired.items()):
                    # Adopt an in-flight stop of this generation instead of
                    # opening a second close on unsettled protocol I/O.
                    task = self._stopping.get(key)
                    if task is not None and task.done():
                        try:
                            task.result()
                        except Exception:
                            self._stopping.pop(key, None)
                            task = None
                    if task is None:
                        task = asyncio.create_task(worker.stop())
                        self._stopping[key] = task
                    try:
                        await asyncio.wait_for(asyncio.shield(task), timeout=plan.shutdown_timeout)
                    except TimeoutError as exc:
                        worker.actual_state = "ISOLATED"
                        raise RuntimeError(
                            f"Collector old device {key} has unsettled protocol I/O"
                        ) from exc
                    finally:
                        if task.done():
                            self._stopping.pop(key, None)
                    settled.append(worker)

                # Old native callbacks are now stopped. New candidates can
                # start without overlapping an old session or sample identity.
                for _key, worker in sorted(replaced.items()):
                    await worker.start()
                    started.append(worker)
                # An unchanged plan may still name a worker whose supervision
                # loop an earlier failed reload stopped. Waking such a worker
                # is not enough, so restart it here in the pre-commit region
                # and leave it running on rollback: it still holds the old
                # plan, which is exactly the resource the failure retains.
                for _key, worker in sorted(stable.items()):
                    if worker._monitor is None:
                        worker._closed = False
                        await worker.start()
            except BaseException:
                for worker in started:
                    await worker.stop()
                # Restore old device ownership/intent if it has safely stopped.
                # A timed-out stop is never overridden or detached.
                for worker in settled:
                    worker._closed = False
                    worker.desired_state = worker.plan.desired_state
                    await worker.start()
                for worker in replaced.values():
                    if worker not in started:
                        await worker.driver.close()
                raise

            intents = dict(self._task_intents)
            revisions = dict(self._task_revisions)
            for item in plan.devices:
                intents.setdefault(
                    item.task_id, "START" if item.desired_state == "START" else "STOP"
                )
                revisions.setdefault(item.task_id, 0)
            for task_id in {item.task_id for item in plan.devices}:
                if (
                    not any(
                        item.task_id == task_id and item.desired_state == "START"
                        for item in plan.devices
                    )
                    and intents[task_id] != "STOP"
                ):
                    intents[task_id] = "STOP"
                    revisions[task_id] += 1

            # The callback validates and applies all runtime publication
            # bounds without an await. Failure rolls back the stopped sessions.
            if apply_runtime is not None:
                try:
                    apply_runtime()
                except Exception:
                    for worker in started:
                        await worker.stop()
                    for worker in settled:
                        worker._closed = False
                        worker.desired_state = worker.plan.desired_state
                        await worker.start()
                    raise
            # Commit is synchronous after all potentially blocking operations.
            # Unchanged workers retain their Session and in-memory Task intent.
            committed = {**stable, **replaced}
            for key, worker in committed.items():
                desired = candidate[key]
                worker.permitted = desired.desired_state == "START"
                worker.plan = apply_intent(desired, intents)
                worker.desired_state = worker.plan.desired_state
                worker.timeout = plan.read_timeout
                worker.connect_timeout = plan.connect_timeout
                worker.watchdog_interval = plan.watchdog_interval
                worker.health_timeout = plan.health_timeout
                worker.applied_revision = revision
                worker._wake.set()
            self._task_intents = intents
            self._task_revisions = revisions
            self._shutdown_timeout = plan.shutdown_timeout
            self._workers = committed
            self._errors = {}
            self._sink.update_site(plan.site_id)
            if self._metrics_subject is not None:
                self._metrics_subject.update_site(plan.site_id)

    async def stop(self) -> None:
        """Attempt every device stop concurrently, without abandoning blocked I/O."""
        async with self._lock:
            for key, worker in self._workers.items():
                if key not in self._stopping:
                    self._stopping[key] = asyncio.create_task(worker.stop())
            tasks = set(self._stopping.values())
            pending: set[asyncio.Task[None]] = set()
            failures: list[str] = []
            failed_keys: set[tuple[str, str]] = set()
            if tasks:
                done, pending = await asyncio.wait(tasks, timeout=self._shutdown_timeout)
                for task in done:
                    try:
                        task.result()
                    except Exception as exc:
                        failures.append(str(exc) or type(exc).__name__)
                        failed_keys.update(
                            key for key, operation in self._stopping.items() if operation is task
                        )
            # Unsettled tasks remain owned and observable; never mark safe.
            self._stopping = {
                key: task
                for key, task in self._stopping.items()
                if task in pending or key in failed_keys
            }
            self._workers = {
                key: worker
                for key, worker in self._workers.items()
                if key in self._stopping or key in failed_keys
            }
            await self._sink.stop()
            if pending or failures:
                raise RuntimeError(
                    f"Collector stop left {len(pending)} unsettled I/O task(s): "
                    + "; ".join(failures)
                )
