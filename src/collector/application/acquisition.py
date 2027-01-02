"""Device-scoped acquisition runtime; protocol drivers are injected at assembly."""

from __future__ import annotations

import asyncio
import contextlib
import inspect
import logging
import math
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Any, TypeVar

from collector.domain.value_objects.plan import AcquisitionPlan as AcquisitionPlan
from collector.domain.value_objects.plan import DevicePlan as DevicePlan
from collector.domain.value_objects.plan import apply_intent
from contracts.ordered_values import instant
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
from core.application.sample_columns import ColumnCallback, SampleBatchInput, SampleColumns
from core.domain import Device, PointAccess, PointTable

from .ports.acquisition import MetricsSubjectPort, SampleSink
from .telemetry import CollectorTelemetry

T = TypeVar("T")

logger = logging.getLogger(__name__)


DriverFactory = Callable[[Device, PointTable], ProtocolPort]


class _Resident:
    """一个设备阶段只承接一件工作。退出时允许已交付的原生读取自行结算。"""

    def __init__(self, name: str) -> None:
        self._wake = asyncio.Event()
        self.completed = asyncio.Event()
        self._work: tuple[Awaitable[Any], asyncio.Future[Any]] | None = None
        self._closing = False
        self.task = asyncio.create_task(self._run(), name=name)

    def submit(self, work: Awaitable[T]) -> asyncio.Future[T]:
        if self._closing or self.task.done() or self._work is not None:
            if inspect.iscoroutine(work):
                work.close()
            raise RuntimeError("设备阶段未释放")
        result: asyncio.Future[T] = asyncio.get_running_loop().create_future()
        self.completed.clear()
        self._work = work, result
        self._wake.set()
        return result

    def close(self) -> None:
        self._closing = True
        self._wake.set()

    async def _run(self) -> None:
        while True:
            await self._wake.wait()
            self._wake.clear()
            if self._work is not None:
                work, result = self._work
                try:
                    value = await work
                except asyncio.CancelledError:
                    result.cancel()
                    raise
                except Exception as exc:
                    result.set_exception(exc)
                else:
                    result.set_result(value)
                    del value
                finally:
                    self._work = None
                    self.completed.set()
                    del result, work
            if self._closing:
                return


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
    last_samples: SampleBatchInput = ()
    telemetry: CollectorTelemetry | None = None
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    _monitor: asyncio.Task[None] | None = None
    _good_until: float = field(default=0.0, init=False)
    _poll: asyncio.Task[None] | None = None
    _subscription: SubscriptionHandle | None = None
    _listener: ListenHandle | None = None
    _inflight: asyncio.Future[Any] | None = None
    _operation: asyncio.Task[Any] | None = field(default=None, init=False)
    _closed: bool = False
    _wake: asyncio.Event = field(default_factory=asyncio.Event)
    _needs_reconnect: bool = False
    _recovery_started: float | None = None

    def __post_init__(self) -> None:
        self.permitted = self.plan.desired_state == "START"
        self.desired_state = self.plan.desired_state

    async def _bounded(
        self, work: Awaitable[T], timeout: float, resident: _Resident | None = None
    ) -> T:
        """Do not relinquish I/O ownership on a timeout."""
        if self._inflight is not None and not self._inflight.done():
            if inspect.iscoroutine(work):
                work.close()
            raise TimeoutError("device I/O is still unsettled")
        task = resident.submit(work) if resident else asyncio.ensure_future(work)
        self._inflight = task
        try:
            async with asyncio.timeout(timeout):
                if resident is not None:
                    # 取消等待者不取消原生读取。每设备独占通知，免逐槽 shield 回调。
                    await resident.completed.wait()
                    return task.result()
                return await asyncio.shield(task)
        finally:
            if task.done():
                # 读取结束与等待者撤销可能发生在同一次循环，仍须回收迟到异常。
                if not task.cancelled():
                    task.exception()
                self._inflight = None
            else:
                task.add_done_callback(lambda done: None if done.cancelled() else done.exception())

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
                    # 协议异常也可能保留可用连接。先回收已结束的轮询，确保本轮
                    # 可直接重连，不对旧会话探活后再空等下一次巡检。
                    poll_ended = self._poll is not None and self._poll.done()
                    # 重连后尚未取得有效采样又失败，释放句柄后按巡检周期重试。
                    retry_pending = poll_ended and self._recovery_started is not None
                    if (
                        self._needs_reconnect
                        or poll_ended
                        or (
                            not self.driver.is_open()
                            and any(
                                handle is not None
                                for handle in (self._poll, self._subscription, self._listener)
                            )
                        )
                    ):
                        await self._recover()
                    # Queue health checks behind a bounded read. Sampling _inflight
                    # before acquiring the lock can starve a watchdog at the poll rate.
                    if not self._needs_reconnect and not retry_pending:
                        if self.driver.is_open() and not await self._check_health():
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
                        or self._operation is not None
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
                if self._subscription is None and self._listener is None:
                    await self._report_failure()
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
                async with asyncio.timeout(self.watchdog_interval):
                    await self._wake.wait()
            self._wake.clear()

    async def _report_failure(self) -> None:
        """故障由会话所有者发布，不能走会屏蔽失联回调的普通入口。"""
        if self.desired_state != "START" or self._closed:
            return
        stamp = datetime.now(UTC)
        failed = SampleColumns(self.plan.point_ids)
        for name in failed.ids:
            failed.put(name, None, Quality.BAD, stamp, stamp)
        try:
            await self._publish_samples(failed, stamp)
        except Exception:
            logger.warning("cannot publish failed device cycle", exc_info=True)

    async def _recover(self) -> None:
        """重连前释放旧采集句柄。"""
        self._good_until = 0.0
        self.actual_state = "RECOVERING"
        if self._recovery_started is None:
            self._recovery_started = time.monotonic()
        if self.telemetry is not None:
            self.telemetry.increment(
                f"collector.device.{self.plan.device.device_id}.disconnections"
            )
        if not self._needs_reconnect:
            self._needs_reconnect = True
            await self._report_failure()
        if self._operation is not None or (
            self._inflight is not None and not self._inflight.done()
        ):
            self.actual_state = "ISOLATED"
            return
        await self._release_handle()
        async with self._lock:
            if self._operation is not None or (
                self._inflight is not None and not self._inflight.done()
            ):
                self.actual_state = "ISOLATED"
                return
            await self.driver.close()
            self._needs_reconnect = False

    async def _release_handle(self) -> None:
        self.last_samples = ()
        self._good_until = 0.0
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

    def _recent_poll(self) -> bool:
        return (
            self.plan.mode == "poll"
            and self._poll is not None
            and not self._poll.done()
            and time.monotonic() < self._good_until
            and not self._needs_reconnect
            and self.driver.is_open()
        )

    async def _check_health(self) -> bool:
        if self._recent_poll():
            return True
        async with self._lock:
            # 排队期间本轮读取可能刚刚成功，避免紧接着插入冗余探测。
            return self._recent_poll() or await self._health_locked()

    async def _health_locked(self) -> bool:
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

    async def probe_health(self, *, deadline: float) -> bool:
        """诊断探测不触发重连。"""
        return await self._rpc(self._health_locked, deadline)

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
                point_ids, ColumnCallback(point_ids, self._on_event), interval=self.plan.interval
            )
            self._subscription = subscription
            # Session establishment is protocol I/O too: an unbounded handshake
            # would pin this device lock and disable the watchdog permanently.
            await self._bounded(subscription.start(), self.connect_timeout)
        elif mode == "listen":
            if ProtocolCapability.LISTEN not in caps:
                raise ValueError("driver does not support native listening")
            self._listener = await self._bounded(
                self.driver.listen(point_ids, ColumnCallback(point_ids, self._on_event)),
                self.connect_timeout,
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

    async def _on_event(self, samples: SampleBatchInput) -> None:
        await self._on_samples(samples)

    async def _on_samples(
        self, samples: SampleBatchInput, *, sample_time: datetime | None = None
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
        # 保留协议值。实时消费者和可靠分发分别使用冻结点表投影。
        if isinstance(samples, SampleColumns):
            good = "good" in samples.qualities
        else:
            points = self.plan.point_table.points
            if not all(sample.point_id in points for sample in samples):
                samples = tuple(sample for sample in samples if sample.point_id in points)
            good = any(sample.quality is Quality.GOOD for sample in samples)
        if good:
            self._mark_running()
        if samples or self.plan.mode == "poll":
            await self._publish_samples(samples, sample_time or datetime.now(UTC))

    async def _publish_samples(self, samples: SampleBatchInput, stamp: datetime) -> None:
        if self.telemetry is not None:
            self.telemetry.increment("collector.points.collected", len(samples))
            bad = (
                samples.qualities.count("bad")
                if isinstance(samples, SampleColumns)
                else sum(item.quality is Quality.BAD for item in samples)
            )
            self.telemetry.increment("collector.points.bad", bad)
            prefix = f"collector.device.{self.plan.device.device_id}."
            self.telemetry.increment(prefix + "points.collected", len(samples))
            self.telemetry.increment(prefix + "points.bad", bad)
        self.last_samples = samples
        await self.sink.publish(
            str(self.plan.device.device_id),
            samples,
            device_type=self.plan.device_type,
            point_table_id=self.plan.point_table_id,
            task_id=self.plan.task_id,
            device_config_id=self.plan.device_config_id,
            sample_time=stamp,
            expected_point_ids=self.plan.point_ids,
        )

    @staticmethod
    def _open_slot(scheduled: float, now: float, interval: float) -> tuple[float, int]:
        """只跳过已经关闭的周期，保留当前周期原截止时间，不追补历史数据。"""
        # 二进制浮点相减可能把恰好到达的下一槽归入前一槽。
        start_ns = round(scheduled * 1e9)
        step_ns = round(interval * 1e9)
        skipped = max(0, (round(now * 1e9) - start_ns) // step_ns)
        return (start_ns + skipped * step_ns) / 1e9, skipped

    async def _poll_loop(self, point_ids: tuple[str, ...]) -> None:
        # 每台设备至多一个未结算事件。下次协议读取可与前次接纳重叠，
        # 但先结算前次再交付本次，禁止乱序、无限预读和停机遗留。
        pending: asyncio.Future[None] | None = None
        prefix = f"collector.device.{self.plan.device.device_id}.poll."

        reads = _Resident(prefix + "read")
        # 生产接纳仅编码、提交和有界入队，不等待网络。异步接纳仍隔离。
        admissions = (
            None
            if getattr(self.sink, "inline_admission", False) is True
            else _Resident(prefix + "admit")
        )
        read_many = ProtocolCapability.READ_MANY in self.driver.capabilities()
        allowed = frozenset(point_ids)
        executions = prefix + "executions"
        wake_metric = prefix + "scheduler_deviation_ms"
        lock_metric = prefix + "lock_ms"
        read_metric = prefix + "read_ms"
        admission_metric = prefix + "admission_ms"

        # 读取与接纳最多重叠一轮。先结算上轮才能再次使用同一个缓冲。
        read_into = getattr(
            self.driver, "read_columns" if read_many else "interrogate_columns", None
        )
        buffers = (SampleColumns(point_ids), SampleColumns(point_ids)) if read_into else ()
        active = 0

        owner = asyncio.current_task()
        assert owner is not None
        accept_until = 0.0

        async def read_slot() -> tuple[SampleBatchInput, datetime, int, float]:
            nonlocal active
            if read_into is not None:
                columns = buffers[active]
                active = 1 - active
                await read_into(columns)
                read_end = time.time_ns()
                returned = time.monotonic_ns()
                if read_many and len(columns) != len(point_ids):
                    raise ValueError("协议批读不完整")
                samples: SampleBatchInput = columns
            # 读取和校验都在受保护的 I/O 任务中完成。
            elif read_many:
                received = await self.driver.read_many(point_ids)
                read_end = time.time_ns()
                returned = time.monotonic_ns()
                samples = tuple(received)
                validate_read_many_results(point_ids, samples)
            else:
                # 总召只能使用本次返回值，不与监听回调或前一周期合并。
                received = await self.driver.interrogate(InterrogationRequest())
                read_end = time.time_ns()
                returned = time.monotonic_ns()
                by_point = {sample.point_id: sample for sample in received}
                if len(by_point) != len(received) or not by_point.keys() <= allowed:
                    raise ValueError("IEC104 interrogation returned duplicate or foreign points")
                samples = tuple(by_point[key] for key in point_ids if key in by_point)
            if isinstance(samples, SampleColumns):
                stamp = samples.earliest(instant(read_end // 1000))
            else:
                stamp = min(
                    (sample.receive_time for sample in samples), default=instant(read_end // 1000)
                )
            finished = time.monotonic()
            if admissions is None:
                # 直接接纳不跨任务。原生 I/O 超时或轮询已撤销时禁止迟到提交。
                if finished >= accept_until or owner.cancelling():
                    raise TimeoutError("采集读取已超时或撤销")
                await admit(samples, stamp, started, finished, skipped, scheduled, next_slot)
            return samples, stamp, returned, finished

        async def admit(
            values: SampleBatchInput,
            stamp: datetime,
            started: float,
            read_finished: float,
            skipped: int,
            scheduled: float,
            deadline: float,
        ) -> None:
            await self._on_samples(values, sample_time=stamp)
            ended = time.monotonic()
            if read_finished < deadline and (skipped or ended >= deadline):
                logging.getLogger(__name__).warning(
                    "Collector slot device=%s time=%s skipped=%d wake_ms=%.3f "
                    "read_ms=%.3f admission_ms=%.3f late=%s",
                    self.plan.device.device_id,
                    stamp.isoformat(),
                    skipped,
                    max(0.0, (started - scheduled) * 1000),
                    (read_finished - started) * 1000,
                    (ended - read_finished) * 1000,
                    read_finished >= deadline,
                )
            if self.telemetry is not None:
                self.telemetry.observe_milliseconds(
                    admission_metric, (time.monotonic() - read_finished) * 1000
                )
                self.telemetry.increment("collector.poll.success")
                if (
                    "bad" in values.qualities
                    if isinstance(values, SampleColumns)
                    else any(item.quality is Quality.BAD for item in values)
                ):
                    self.telemetry.increment("collector.poll.partial_success")
                self.telemetry.observe_milliseconds(
                    "collector.poll.latency_ms",
                    (time.monotonic() - started) * 1000,
                )

        try:
            try:
                interval = 0.0
                phase: int | None = -1
                next_slot = 0.0
                while self.desired_state == "START" and not self._closed:
                    if phase != self.plan.phase_ns or interval != self.plan.interval:
                        phase, interval = self.plan.phase_ns, self.plan.interval
                        delay = first_tick_delay(
                            time.time_ns(), interval, sampling=True, offset_ns=phase
                        )
                        next_slot = time.monotonic() + delay
                        if delay:
                            await asyncio.sleep(delay)
                            continue
                    started = time.monotonic()
                    if started < next_slot:
                        # 毫秒级定时器可能提前唤醒。重新让出事件循环，禁止提前读取。
                        await asyncio.sleep(max(0.001, next_slot - started))
                        continue
                    cpu_start = time.thread_time_ns()
                    gc_start = self.telemetry.gc_elapsed_ns if self.telemetry else 0
                    if pending is not None and pending.done():
                        pending.result()
                        pending = None
                    queued_ns = time.monotonic_ns()
                    async with self._lock:
                        acquired_ns = time.monotonic_ns()
                        if self._needs_reconnect or self._closed or self.desired_state != "START":
                            return
                        # 等锁时可能跨过多个周期。拿到会话后只启动当前槽的一次读取。
                        if phase != self.plan.phase_ns or interval != self.plan.interval:
                            continue
                        scheduled, skipped = self._open_slot(next_slot, acquired_ns / 1e9, interval)
                        next_slot = scheduled + interval
                        if self.telemetry is not None:
                            if skipped:
                                self.telemetry.increment("collector.poll.skipped_slots", skipped)
                                self.telemetry.increment(prefix + "skipped_slots", skipped)
                            self.telemetry.increment("collector.poll.executions")
                            self.telemetry.increment(executions)
                            self.telemetry.observe_milliseconds(
                                wake_metric,
                                max(0.0, (started - scheduled) * 1000),
                            )
                            self.telemetry.observe_milliseconds(
                                "collector.poll.scheduler_deviation_ms",
                                max(0.0, (started - scheduled) * 1000),
                            )
                        read_mono = time.monotonic_ns()
                        accept_until = read_mono / 1e9 + self.timeout
                        try:
                            samples, sample_time, returned, read_finished = await self._bounded(
                                read_slot(), self.timeout, reads
                            )
                        finally:
                            accept_until = 0.0
                        duration_ns = returned - read_mono
                    self._good_until = (
                        read_finished + 2 * interval
                        if len(samples) == len(point_ids)
                        and (
                            samples.qualities.count("good") == len(point_ids)
                            if isinstance(samples, SampleColumns)
                            else all(s.quality is Quality.GOOD for s in samples)
                        )
                        else 0.0
                    )
                    if self.telemetry is not None:
                        self.telemetry.observe_milliseconds(
                            lock_metric, (acquired_ns - queued_ns) / 1e6
                        )
                        self.telemetry.observe_milliseconds(
                            read_metric, (read_finished - started) * 1000
                        )
                    if read_finished >= next_slot:
                        gc_end = self.telemetry.gc_elapsed_ns if self.telemetry else 0
                        logger.warning(
                            "Late acquisition device=%s protocol=%s points=%d sampled_at=%s "
                            "wake_delay_ms=%.3f lock_ms=%.3f setup_ms=%.3f "
                            "io_ms=%.3f decode_ms=%.3f late_ms=%.3f "
                            "loop_cpu_ms=%.3f gc_ms=%.3f skipped=%d",
                            self.plan.device.device_id,
                            self.plan.point_table.protocol.name,
                            len(point_ids),
                            sample_time.isoformat(),
                            max(0.0, (started - scheduled) * 1000),
                            (acquired_ns - queued_ns) / 1e6,
                            (read_mono - acquired_ns) / 1e6,
                            duration_ns / 1e6,
                            (read_finished - (read_mono + duration_ns) / 1e9) * 1000,
                            (read_finished - next_slot) * 1000,
                            (time.thread_time_ns() - cpu_start) / 1e6,
                            (gc_end - gc_start) / 1e6,
                            skipped,
                        )
                        if self.telemetry is not None:
                            self.telemetry.increment("collector.poll.late_reads")
                            self.telemetry.increment(prefix + "late_reads")
                    if pending is not None:
                        await asyncio.shield(pending)
                    if admissions is not None:
                        pending = admissions.submit(
                            admit(
                                samples,
                                sample_time,
                                started,
                                read_finished,
                                skipped,
                                scheduled,
                                next_slot,
                            )
                        )
                    await asyncio.sleep(max(0.0, next_slot - time.monotonic()))
            finally:
                reads.close()
                if admissions is not None:
                    admissions.close()
                if pending is not None:
                    await asyncio.shield(pending)
                if admissions is not None:
                    await admissions.task
                # 未结算的原生读取仍由 _inflight 隔离，禁止强制取消或提前重连。
                if self._inflight is None or self._inflight.done():
                    await reads.task
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            self.actual_state = "FAULTED"
            self._wake.set()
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
        self.last_samples = ()
        self._good_until = 0.0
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
        if self._operation is not None:
            await asyncio.gather(self._operation, return_exceptions=True)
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

    async def _rpc(self, call: Callable[[], Awaitable[T]], deadline: float) -> T:
        """排队可以撤销，启动后的操作持有会话直到结束。"""

        async def invoke() -> T:
            async with self._lock:
                if time.monotonic() >= deadline:
                    raise TimeoutError("device RPC expired in queue")
                if self._closed or self._needs_reconnect:
                    raise RuntimeError("device session unavailable")
                self._operation = asyncio.current_task()
                try:
                    return await call()
                finally:
                    self._operation = None

        task = asyncio.create_task(invoke())
        try:
            return await asyncio.shield(task)
        except asyncio.CancelledError:
            if self._operation is not task:
                task.cancel()
            # 已开始的协议调用可能在 RPC 退出后才失败。
            task.add_done_callback(lambda done: None if done.cancelled() else done.exception())
            raise

    async def read(
        self, point_ids: tuple[str, ...], *, deadline: float
    ) -> tuple[ProtocolSample, ...]:
        """One active read, sharing exclusive session access with background reads."""
        for point_id in point_ids:
            point = self.plan.point_table.points.get(point_id)
            if point is None or point.access not in (PointAccess.READ, PointAccess.READ_WRITE):
                raise ValueError(f"unknown or non-readable point: {point_id}")
        return await self._rpc(lambda: self._read_locked(point_ids, deadline), deadline)

    async def _read_locked(
        self, point_ids: tuple[str, ...], deadline: float
    ) -> tuple[ProtocolSample, ...]:
        if not self.driver.is_open():
            raise RuntimeError("device is not connected")
        capabilities = self.driver.capabilities()
        if ProtocolCapability.READ_MANY in capabilities:
            samples = tuple(await self._bounded(self.driver.read_many(point_ids), self.timeout))
        elif ProtocolCapability.READ in capabilities:
            deadline = min(deadline, time.monotonic() + self.timeout)
            values: list[ProtocolSample] = []
            for point_id in point_ids:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError("active read deadline expired")
                single = await self._bounded(self.driver.read_one(point_id), remaining)
                values.append(single.diagnostic(point_id))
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

    async def interrogate(
        self, request: InterrogationRequest, *, deadline: float
    ) -> tuple[ProtocolSample, ...]:
        async def invoke() -> tuple[ProtocolSample, ...]:
            if not self.driver.is_open():
                raise RuntimeError("device is not connected")
            if ProtocolCapability.INTERROGATE not in self.driver.capabilities():
                raise ValueError("interrogation not supported")
            return tuple(await self._bounded(self.driver.interrogate(request), self.timeout))

        return await self._rpc(invoke, deadline)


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
                target = desired.get(key)
                if target is not None and target == worker.plan:
                    worker.plan = target
                else:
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
