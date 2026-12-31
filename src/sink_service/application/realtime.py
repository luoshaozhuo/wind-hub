"""Realtime Delivery policy, bounded latest-value cache and deterministic batches."""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from time import monotonic
from typing import Any, cast

import msgspec

from contracts.acquisition_frame import DeviceColumns, FrameItem
from contracts.ordered_values import micros
from contracts.redis_frame import Block, Cell, Columns, Frame
from contracts.sample_batch import SampleBatch, SampleItem
from contracts.sampling import selected_slot
from core.domain import DataType
from sink_service.application.business_projection import HistoricalPointTable
from sink_service.application.delivery_point import DeliveryPoint, project_value, target_value
from sink_service.application.latency_window import LatencyWindow
from sink_service.application.ports.output import BatchWriter
from sink_service.domain.value_objects.outcome import BatchOutcome

_BATCH_SIZE = 500
PrepareBatch = Callable[[int], tuple[DeliveryPoint, ...]]


@dataclass(slots=True)
class SharedProjection:
    """仅在同一测点分发期间复用无目标映射的不可变业务值。"""

    source: DeliveryPoint
    table: HistoricalPointTable | None = field(default=None, init=False)
    projected: DeliveryPoint | None = field(default=None, init=False)


class RealtimeEngine:
    """One serial output owner; callbacks only replace the newest cached sample."""

    # Per-(device, point) latest confirmed evidence with a hard key cap. A
    # global four-entry tail rotates a non-dominant device out under wide
    # point fan-out, which would make its pipeline correlation unprovable.
    # 256 entries at ~170 B stay well below the 64 KiB Worker IPC frame limit.
    EVIDENCE_MAX_KEYS = 256

    def __init__(
        self,
        *,
        writer: BatchWriter,
        wind_farm_id: str,
        collector_id: str,
        devices: frozenset[str],
        points: frozenset[str],
        policy: str,
        period_ms: int,
        max_points: int,
        max_age_ms: int | None,
        absolute_threshold: float,
        relative_threshold: float,
        data_level: str = "protocol",
        tables: Mapping[str, HistoricalPointTable] | None = None,
        mappings: Mapping[tuple[str, str], tuple[tuple[str, str], ...]] | None = None,
        raw_units: Mapping[tuple[str, str], str] | None = None,
        preserve_upstream_sample: bool = False,
        source_interval_ms: int = 0,
        sampling_multiplier: int = 1,
        forward_invalidations: bool = False,
        metrics_window_ms: int = 60000,
        redis_delivery: str = "",
        frame_window: Callable[[float], float] | None = None,
    ) -> None:
        if policy not in {"periodic", "on_change", "change_with_heartbeat"}:
            raise ValueError("unknown realtime output policy")
        if period_ms <= 0 or max_points <= 0:
            raise ValueError("invalid realtime interval or point capacity")
        if not absolute_threshold >= 0 or not relative_threshold >= 0:
            raise ValueError("negative change threshold")
        if data_level not in {"protocol", "raw", "business"}:
            raise ValueError("unknown realtime Delivery level")
        if data_level == "business" and not tables:
            raise ValueError("business Delivery requires pinned PointTables")
        self._column_plans: dict[
            tuple[str, tuple[str, ...], tuple[int, ...]], tuple[bytes, tuple[Any, ...]]
        ] = {}
        self._redis_delivery = redis_delivery
        self._mappings = dict(mappings or {})
        self._raw_units = dict(raw_units or {})
        self._level = data_level
        self._tables = dict(tables or {})
        self._writer = writer
        self._wind_farm_id = wind_farm_id
        self._collector_id = collector_id
        self._devices = devices
        self._points = points
        self._source_interval = source_interval_ms
        self._multiple = sampling_multiplier
        self._forward_invalidations = forward_invalidations
        self._slot_periodic = source_interval_ms > 0 and policy == "periodic"
        self._policy = policy
        self._interval = period_ms / 1000
        self._capacity = max_points
        self._max_age_ms = max_age_ms
        self._absolute = absolute_threshold
        self._relative = relative_threshold
        self._preserve_upstream_sample = preserve_upstream_sample
        # 已接收样本的剩余寿命再受单调时钟约束，UTC 回拨不能延长缓存寿命。
        self._latest: dict[tuple[str, str], tuple[DeliveryPoint, float]] = {}
        self._authorities: dict[tuple[str, str], str] = {}
        self._conflicted: set[tuple[str, str]] = set()
        self._stop_evidence: tuple[dict[str, str], ...] = ()
        self._sent: dict[tuple[str, str], DeliveryPoint] = {}
        self._sent_at: dict[tuple[str, str], float] = {}
        self._confirmed_at: dict[tuple[str, str], datetime] = {}
        self._skipped: dict[tuple[str, str], str] = {}
        self._retry_pending = False
        self._saturated = False
        self._wakeup = asyncio.Event()
        if frame_window is not None and not self._slot_periodic:
            raise ValueError("frame windows require periodic source slots")
        self._frame_window = frame_window
        self._dirty: set[tuple[str, str]] = set()
        self._timer: asyncio.TimerHandle | None = None
        self._stop = asyncio.Event()
        self._task: asyncio.Task[None] | None = None
        self.last_error = ""
        self.received_total = 0
        self.dropped_total = 0
        self._inflight: dict[tuple[str, str], int] = {}
        self._replaced: set[int] = set()
        self.delivered_total = 0
        self.failed_total = 0
        self.write_success_total = 0
        self.latency_window = LatencyWindow(window_ms=metrics_window_ms)

    @property
    def running(self) -> bool:
        """仅在实时调度 Task 存活且未进入 STOP 时报告运行状态。"""
        return self._task is not None and not self._task.done() and not self._stop.is_set()

    @property
    def confirmed_samples(self) -> tuple[dict[str, str], ...]:
        """每（设备、点位）暴露一条最新确认证据，键数硬上限以保证 Worker IPC 安全。"""
        if self._stop_evidence:
            return tuple(row.copy() for row in self._stop_evidence)
        recent = sorted(
            self._sent.values(),
            key=lambda sample: self._confirmed_at[self._key(sample)],
            reverse=True,
        )[: self.EVIDENCE_MAX_KEYS]
        rows = []
        for sample in recent:
            at = self._confirmed_at[self._key(sample)].isoformat()
            pairs = (
                ((sample.point_id, sample.sample_id),)
                if not sample.frame
                else tuple(
                    (c.point, f"{sample.batch_id}.{c.index}") for c in sample.frame.expanded()
                )
            )
            for point, identity in pairs:
                rows.append(
                    {
                        "device_id": sample.device_id,
                        "point_id": point,
                        "sample_id": identity,
                        "confirmed_at": at,
                    }
                )
                if len(rows) >= self.EVIDENCE_MAX_KEYS:
                    return tuple(rows)
        return tuple(rows)

    @property
    def source_identity(self) -> tuple[str, str]:
        """Index subscriptions by immutable wind-farm and Collector identities."""
        return self._wind_farm_id, self._collector_id

    @staticmethod
    def _key(sample: DeliveryPoint) -> tuple[str, str]:
        return sample.device_id, sample.point_id

    def _remaining_seconds(
        self, sample: DeliveryPoint | SampleItem | FrameItem, now: datetime
    ) -> float:
        max_age = sample.max_staleness_ms
        if max_age is None:
            return 0.0
        if self._max_age_ms is not None:
            max_age = min(max_age, self._max_age_ms)
        return max_age / 1000 - (now - sample.sample_time).total_seconds()

    def _changed(self, current: DeliveryPoint, previous: DeliveryPoint | None) -> bool:
        if previous is None or current.quality != previous.quality:
            return True
        a, b = current.value, previous.value
        if a is None or b is None:
            return a != b
        if isinstance(a, bool) or isinstance(b, bool):
            return a != b
        if isinstance(a, int | float) and isinstance(b, int | float):
            difference = abs(a - b)
            if self._absolute == 0 and self._relative == 0:
                return difference > 0
            absolute_hit = self._absolute > 0 and difference >= self._absolute
            relative_hit = self._relative > 0 and b != 0 and difference / abs(b) >= self._relative
            return absolute_hit or relative_hit
        return a != b

    def accepts(self, device_id: str, point_id: str) -> bool:
        """Return whether this Delivery owns the source point identity."""
        return (not self._devices or device_id in self._devices) and (
            not self._points or point_id in self._points
        )

    def _project(
        self, sample: DeliveryPoint, shared: SharedProjection | None = None
    ) -> DeliveryPoint:
        """只有同源同表且没有目标映射时才共享业务值，各出口独立判断变化和时效。"""
        if sample.data_level != "protocol":
            raise ValueError("expected unprojected protocol sample")
        business = None
        table = None
        targets = self._mappings.get((sample.device_id, sample.point_id), ())
        if self._level == "business":
            table = self._tables.get(sample.point_table_id)
            if table is None:
                raise ValueError("unbound business PointTable")
            if (
                not targets
                and shared is not None
                and shared.source is sample
                and shared.table is table
                and shared.projected is not None
            ):
                return shared.projected
            business = table.project(sample.point_id, sample.value)
        if self._level == "protocol" and not targets:
            return sample
        result = project_value(sample, self._level, business)
        mapped: tuple[tuple[str, float | int | bool | str], ...] = ()
        if targets and result.value is not None:
            unit = (
                self._raw_units.get((sample.device_id, sample.point_id))
                if self._level == "protocol"
                else result.unit
            )
            mapped = tuple(
                (variable, target_value(result.value, conversion, unit))
                for variable, conversion in targets
            )
        projected = replace(
            sample,
            target_values=mapped,
            value=result.value,
            data_level=self._level,
            unit=result.unit,
            business_point_id=result.business_point_id,
        )
        if table is not None and not targets and shared is not None and shared.source is sample:
            shared.table = table
            shared.projected = projected
        return projected

    def offer(
        self,
        sample: DeliveryPoint,
        *,
        now: datetime | None = None,
        routed: bool = False,
        shared: SharedProjection | None = None,
    ) -> bool:
        """Route first, then count received, expired, overwritten and rejected samples."""
        if self._stop.is_set():
            return False
        if not routed and (
            sample.wind_farm_id != self._wind_farm_id
            or sample.collector_id != self._collector_id
            or not self.accepts(sample.device_id, sample.point_id)
        ):
            # A sample outside the declared source is not a dropped sample.
            return False
        deadline = self._admit(sample, now if now is not None else datetime.now(UTC))
        if deadline is None:
            return False
        try:
            sample = self._project(sample, shared)
        except ValueError as exc:
            self.dropped_total += 1
            self.last_error = str(exc)
            return False
        return self._store(sample, deadline)

    @property
    def whole_device(self) -> bool:
        return bool(
            self._redis_delivery
            and self._slot_periodic
            and self._multiple == 1
            and not self._mappings
        )

    def prepare_device(
        self, table_id: str, all_names: tuple[str, ...], indices: tuple[int, ...]
    ) -> None:
        """在订阅生效时一次编译静态投影和转换。"""
        if self._level == "raw":
            return
        table = self._tables.get(table_id)
        key = (table_id, all_names, indices)
        if key not in self._column_plans:
            names = tuple(all_names[i] for i in indices)
            biz: list[str | None] = []
            units: list[str | None] = []
            converters = []
            for name in names:
                if self._level == "business":
                    if not table:
                        raise ValueError("未绑定业务点表")
                    point = table.table.points[name]
                    bp = table.business_points[point.business_point_id]
                    unit_id = bp.standard_unit.unit_id
                    if not bp.business_point_id or not unit_id:
                        raise ValueError("缺少业务身份")
                    biz.append(str(bp.business_point_id))
                    units.append(unit_id)
                    unit_def = bp.standard_unit
                    direct = (
                        point.scale == 1
                        and point.offset == 0
                        and point.source_unit == unit_def
                        and unit_def.scale_to_base == 1
                        and unit_def.offset_to_base == 0
                    )
                    converters.append(
                        (
                            float
                            if bp.data_type is DataType.FLOAT64
                            else bool
                            if bp.data_type is DataType.BOOL
                            else bp.coerce
                        )
                        if direct
                        else None
                    )
                else:
                    biz.append(None)
                    units.append(None)
            schema = msgspec.msgpack.encode(Columns(names, indices, tuple(biz), tuple(units)))
            self._column_plans[key] = (schema, tuple(converters))

    def offer_device(self, batch: DeviceColumns, indices: tuple[int, ...], now: datetime) -> bool:
        """整帧共享准入时钟，按原始序号投影。异常帧不提交半成品。"""
        if self._stop.is_set() or not batch.ttl or not indices:
            return False
        ttl = min(batch.ttl, self._max_age_ms or batch.ttl)
        remaining = ttl / 1000 - (now - batch.sample_time).total_seconds()
        self.received_total += len(indices)
        if batch.sample_time > now or remaining <= 0:
            self.dropped_total += len(indices)
            return False
        deadline = monotonic() + remaining
        at = micros(batch.sample_time)
        pub = micros(batch.publish_time)
        expiry = at // 1000 + ttl
        cells = []
        table = self._tables.get(batch.point_table_id)
        invalid = False
        try:
            block = None
            if self._level != "raw" and all(
                batch.qualities[i] == "good" and batch.values[i] is not None for i in indices
            ):
                key = (batch.point_table_id, batch.layout.names, indices)
                if key not in self._column_plans:
                    self.prepare_device(*key)
                schema, ops = self._column_plans[key]
                if (
                    len(indices) == len(batch.values)
                    and self._level == "business"
                    and tuple(map(type, batch.values)) == ops
                ):
                    values = batch.values
                elif table and self._level == "business":
                    values = tuple(
                        batch.values[i]
                        if type(batch.values[i]) is op
                        else op(batch.values[i])
                        if op and op is not float and op is not bool
                        else table.project(batch.layout.names[i], batch.values[i]).value
                        for i, op in zip(indices, ops, strict=True)
                    )
                else:
                    values = tuple(batch.values[i] for i in indices)
                source = (
                    tuple(micros(t) if (t := batch.source[i]) else None for i in indices)
                    if any(batch.source)
                    else None
                )
                block = Block(schema, values, at, pub, expiry, source)
            else:
                for i in indices:
                    name = batch.layout.names[i]
                    val = batch.values[i]
                    unit = business = None
                    if self._level == "business":
                        if table is None:
                            raise ValueError("unbound business PointTable")
                        projected = table.project(name, val)
                        business, unit, val = (
                            projected.business_point_id,
                            projected.unit,
                            projected.value,
                        )
                        if not business or not unit:
                            raise ValueError("missing business identity")
                    elif self._level == "raw":
                        val = project_value(batch.item(i), "raw", None).value
                    q = batch.qualities[i]
                    if q == "good" and val is None:
                        q = "bad"
                    if q != "good":
                        invalid = True
                    src = batch.source[i]
                    cells.append(
                        Cell(
                            name,
                            i,
                            business,
                            unit,
                            val,
                            cast(Any, q),
                            micros(src) if src else None,
                            at,
                            pub,
                            expiry,
                            at,
                            expiry,
                        )
                    )
        except (ValueError, TypeError, KeyError, OverflowError) as exc:
            self.dropped_total += len(indices)
            self.last_error = str(exc)
            return False
        frame = Frame(
            self._redis_delivery,
            batch.wind_farm_id,
            batch.collector_id,
            batch.task_id,
            batch.device_id,
            batch.point_table_id,
            cast(Any, self._level),
            tuple(cells),
            block,
        )
        item = DeliveryPoint(
            batch.wind_farm_id,
            batch.collector_id,
            batch.task_id,
            batch.device_type,
            batch.device_id,
            batch.point_table_id,
            batch.batch_id,
            "__device__",
            batch.batch_id,
            True,
            "bad" if invalid else "good",
            batch.sample_time,
            batch.publish_time,
            None,
            ttl,
            frame=frame,
            data_level=self._level,
        )
        return self._store(item, deadline)

    def offer_routed_item(
        self, batch: SampleBatch | DeviceColumns, item: SampleItem | FrameItem, now: datetime
    ) -> bool:
        """单一无映射业务出口直接投影，避免先构造中间协议点。"""
        if self._level != "business" or self._mappings:
            return self.offer(DeliveryPoint.from_batch(batch, item), now=now, routed=True)
        if self._stop.is_set():
            return False
        deadline = self._admit(item, now)
        if deadline is None:
            return False
        try:
            table = self._tables.get(batch.point_table_id)
            if table is None:
                raise ValueError("unbound business PointTable")
            business = table.project(item.point_id, item.value)
            projected = project_value(item, self._level, business)
        except ValueError as exc:
            self.dropped_total += 1
            self.last_error = str(exc)
            return False
        return self._store(DeliveryPoint.from_batch(batch, item, projected=projected), deadline)

    def _admit(self, sample: DeliveryPoint | SampleItem | FrameItem, now: datetime) -> float | None:
        # 失效通知不等待下一个抽样槽。恢复的正常值仍遵循配置周期。
        invalidation = self._forward_invalidations and (
            sample.quality != "good" or sample.value is None
        )
        if (
            not invalidation
            and self._source_interval
            and not selected_slot(sample.sample_time, self._source_interval, self._multiple)
        ):
            return None
        self.received_total += 1
        admitted_at = monotonic()
        remaining = self._remaining_seconds(sample, now)
        if sample.sample_time > now or remaining <= 0:
            self.dropped_total += 1
            return None
        return admitted_at + remaining

    def _store(self, sample: DeliveryPoint, deadline: float) -> bool:
        key = self._key(sample)
        authority = self._authorities.get(key)
        if key in self._conflicted:
            return False
        if authority is not None and authority != sample.task_id:
            self._conflicted.add(key)
            self.last_error = (
                f"conflicting task authorities for {sample.device_id}:{sample.point_id}"
            )
            return False
        cached = self._latest.get(key)
        prior = cached[0] if cached is not None else None
        if prior is not None and (
            sample.sample_time < prior.sample_time
            or (sample.sample_time == prior.sample_time and sample.sample_id != prior.sample_id)
        ):
            self.dropped_total += 1
            return False
        if prior is not None and sample.sample_id == prior.sample_id:
            return False
        if prior is None and len(self._latest) >= self._capacity:
            self.dropped_total += 1
            self.last_error = "realtime latest-value cache at capacity"
            return False
        if prior is not None:
            confirmed = self._sent.get(key)
            if confirmed is None or confirmed.sample_id != prior.sample_id:
                # 首次覆盖在途值时延后结算。再覆盖的中间值仍立即计损。
                offset = self._inflight.pop(key, None)
                if offset is None:
                    self.dropped_total += prior.width
                else:
                    self._replaced.add(offset)
        if self._redis_delivery and sample.frame is None:
            sample = replace(sample, redis_delivery=self._redis_delivery)
        self._latest[key] = (sample, deadline)
        self._authorities[key] = sample.task_id
        if self._frame_window is not None:
            # 共用目标的首帧定时器只设一次，后续帧不延长截止时间。
            self._dirty.add(key)
            if not self._wakeup.is_set():
                loop = asyncio.get_running_loop()
                tick = loop.time()
                # 以本地准入截止时间反推样本年龄，传输消耗的合批预算不能再等。
                ttl = sample.max_staleness_ms or 0
                if self._max_age_ms is not None:
                    ttl = min(ttl, self._max_age_ms)
                latest = deadline - ttl / 1000 + self._interval / 4
                if (
                    tick >= latest
                    or len(self._dirty) >= min(_BATCH_SIZE, self._capacity)
                    or sample.quality != "good"
                    or sample.value is None
                    or deadline - tick <= 0.100
                ):
                    self._wakeup.set()
                elif self._timer is None or latest < self._timer.when():
                    if self._timer is not None:
                        self._timer.cancel()
                    cutoff = min(self._frame_window(tick), latest)
                    self._timer = loop.call_at(cutoff, self._wakeup.set)
            return True
        if not self._wakeup.is_set() and (
            self._slot_periodic
            or (self._policy != "periodic" and self._changed(sample, self._sent.get(key)))
        ):
            self._wakeup.set()
        return True

    async def start(self) -> None:
        if self._task is not None:
            return
        self._stop_evidence = ()
        self._stop.clear()
        task = asyncio.create_task(self._run())
        task.add_done_callback(self._on_task_finished)
        self._task = task

    def _on_task_finished(self, task: asyncio.Task[None]) -> None:
        if task.cancelled():
            self.last_error = "Realtime scheduler was cancelled unexpectedly"
            return
        failure = task.exception()
        if failure is not None:
            self.last_error = f"Realtime scheduler terminated: {failure}"
        elif not self._stop.is_set():
            self.last_error = "Realtime scheduler exited without STOP"

    async def stop(self) -> None:
        self._stop.set()
        self._clear_frames()
        self._wakeup.set()
        task = self._task
        if task is not None:
            if task.cancelled():
                self.last_error = "Realtime scheduler was cancelled"
            else:
                try:
                    await asyncio.shield(task)
                except Exception as exc:
                    self.last_error = f"Realtime scheduler terminated: {exc}"
            self._task = None
        # 仅保留有界诊断摘要，不持有点值，不参与下次投递。
        self._stop_evidence = self.confirmed_samples
        # 已交付批次先收束；未发的实时值不能跨停启继续发送。
        for key, (sample, _) in tuple(self._latest.items()):
            self._expire(key, sample)
        self._wakeup.clear()
        self._retry_pending = False
        self._saturated = False

    def _clear_frames(self) -> None:
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        self._dirty.clear()
        self._wakeup.clear()

    async def _run(self) -> None:
        # 调度任务结束后，观察者可能先于完成回调读到停止状态。
        try:
            await self._schedule()
        except Exception as exc:
            self.last_error = f"Realtime scheduler terminated: {exc}"
            raise

    def _evict_expired(self, now: datetime, tick: float) -> None:
        """仅清退到期值。回拨时已准入样本暂停发送，保留原有确认基准。"""
        # 只暂存过期键，避免每次唤醒都复制全场键值对。
        expired = [
            key
            for key, (sample, deadline) in self._latest.items()
            if tick >= deadline or self._remaining_seconds(sample, now) <= 0
        ]
        for key in expired:
            self._expire(key, self._latest[key][0])

    def _expire(self, key: tuple[str, str], sample: DeliveryPoint) -> None:
        confirmed = self._sent.get(key)
        if confirmed is None or confirmed.sample_id != sample.sample_id:
            self.dropped_total += sample.width
        self._dirty.discard(key)
        self._latest.pop(key, None)
        self._authorities.pop(key, None)
        self._conflicted.discard(key)
        self._sent.pop(key, None)
        self._sent_at.pop(key, None)
        self._confirmed_at.pop(key, None)
        self._skipped.pop(key, None)

    def _due(self, key: tuple[str, str], periodic_due: bool, now_mono: float) -> bool:
        """按本轮触发条件复核最新样本，避免覆盖后误发已回落的变化量。"""
        sample = self._latest[key][0]
        if self._skipped.get(key) == sample.sample_id:
            return False
        sent = self._sent.get(key)
        if self._slot_periodic and sent is not None and sent.sample_id == sample.sample_id:
            return False
        if self._policy == "periodic":
            return periodic_due or self._slot_periodic
        return self._changed(sample, sent) or (
            self._policy == "change_with_heartbeat"
            and periodic_due
            and now_mono - self._sent_at.get(key, float("-inf")) >= self._interval
        )

    def _writable(self, sample: DeliveryPoint, now: datetime, tick: float) -> bool:
        """逐批复核，前一批等待 I/O 期间可能发生覆盖、回拨或到期。"""
        key = self._key(sample)
        cached = self._latest.get(key)
        if cached is None or cached[0] is not sample:
            return False
        if tick >= cached[1] or self._remaining_seconds(sample, now) <= 0:
            self._expire(key, sample)
            return False
        if sample.sample_time > now:
            # on_change 不能依赖下一条输入唤醒，UTC 恢复后仍需按周期重试。
            self._retry_pending = True
            return False
        return True

    async def _dispatch(self, prepare: PrepareBatch) -> BatchOutcome:
        batch = prepare(_BATCH_SIZE)
        return await self._writer.write_batch(batch) if batch else BatchOutcome((), ())

    async def _schedule(self) -> None:
        """At most one serial output cycle per configured interval."""
        loop = asyncio.get_running_loop()
        next_tick = loop.time() + self._interval
        while not self._stop.is_set():
            delay = max(0.0, next_tick - loop.time())
            if self._policy == "periodic" and not self._slot_periodic:
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(self._stop.wait(), timeout=delay)
                event_fired = False
            else:
                if self._policy == "change_with_heartbeat" and self._saturated:
                    # While new changes arrive during target I/O, bound the
                    # following write cycle to the configured heartbeat tick.
                    # An isolated change still uses the immediate path.
                    with contextlib.suppress(TimeoutError):
                        await asyncio.wait_for(self._stop.wait(), timeout=delay)
                else:
                    with contextlib.suppress(TimeoutError):
                        await asyncio.wait_for(self._wakeup.wait(), timeout=delay)
                event_fired = self._wakeup.is_set()
                self._wakeup.clear()
            if self._stop.is_set():
                return
            if (
                self._frame_window is None
                and event_fired
                and not (self._slot_periodic and self._saturated)
            ):
                # A bounded microbatch lets a high-rate change burst coalesce
                # into 500-point writes without waiting for the heartbeat tick.
                await asyncio.sleep(min(0.005, self._interval / 20))
                if self._stop.is_set():
                    return
                self._wakeup.clear()
            now_mono = loop.time()
            periodic_due = now_mono >= next_tick
            if periodic_due:
                next_tick += (
                    max(1, int((now_mono - next_tick) / self._interval) + 1) * self._interval
                )
            # 常规微批只检查实际候选；每个周期仍回收未被再次访问的过期项。
            if self._frame_window is None or periodic_due or self._retry_pending:
                self._evict_expired(datetime.now(UTC), monotonic())
            if self._policy == "periodic" and not periodic_due and not self._slot_periodic:
                continue
            if (
                self._policy == "on_change"
                and not event_fired
                and not (periodic_due and self._retry_pending)
            ):
                continue
            if self._frame_window is not None and not (event_fired or self._retry_pending):
                # 周期仍执行清退，空闲或合批中无需争抢配额。
                continue
            scan_all = self._retry_pending or self._frame_window is None
            self._retry_pending = False
            index = 0
            keys: list[tuple[str, str]] = []
            while not index or index < len(keys):
                if self._stop.is_set():
                    return
                batch: tuple[DeliveryPoint, ...] = ()

                def prepare(
                    limit: int,
                    periodic_due: bool = periodic_due,
                    now_mono: float = now_mono,
                    scan_all: bool = scan_all,
                ) -> tuple[DeliveryPoint, ...]:
                    nonlocal index, keys, batch
                    if self._stop.is_set():
                        return ()
                    # 首批取得目标写入权后固定本轮键序，尾批仍按原顺序复核最新样本。
                    if not index:
                        candidates = self._latest.keys() if scan_all else self._dirty
                        keys = sorted(
                            key for key in candidates if self._due(key, periodic_due, now_mono)
                        )
                        if self._frame_window is not None:
                            self._clear_frames()
                        if not keys:
                            return ()
                        if len(keys) > limit:
                            keys.sort(key=lambda key: self._sent_at.get(key, float("-inf")))
                    selected = keys[index : index + limit]
                    if (
                        index
                        and self._slot_periodic
                        and self._forward_invalidations
                        and len(selected) < limit
                    ):
                        # 尾批有余量时捎带已确认键的新样本。整组放不下则留给下一轮，
                        # 避免持续满载时总是偏向键序靠前的设备。
                        refresh = [
                            key
                            for key in keys[max(0, index - _BATCH_SIZE) : index]
                            if key in self._sent and self._due(key, periodic_due, now_mono)
                        ]
                        if len(refresh) <= limit - len(selected):
                            selected.extend(refresh)
                    now = datetime.now(UTC)
                    tick = monotonic()
                    batch = tuple(
                        replace(
                            sample,
                            max_staleness_ms=self._max_age_ms,
                        )
                        if (
                            not self._preserve_upstream_sample
                            and self._max_age_ms is not None
                            and sample.max_staleness_ms is not None
                            and sample.max_staleness_ms > self._max_age_ms
                        )
                        else sample
                        for key in selected
                        if (not index or self._due(key, periodic_due, now_mono))
                        and self._writable(sample := self._latest[key][0], now, tick)
                    )
                    for offset, point in enumerate(batch):
                        self._inflight[self._key(point)] = offset
                    index += limit
                    return batch

                try:
                    outcome = await self._dispatch(prepare)
                    if not batch:
                        if not index:
                            break
                        continue
                    if not isinstance(outcome, BatchOutcome):
                        raise RuntimeError("Adapter returned an invalid batch result")
                    delivered = set(outcome.delivered)
                    settled = set(outcome.settled)
                    if (
                        not delivered.issubset(settled)
                        or any(not 0 <= offset < len(batch) for offset in settled)
                        or len(settled) != len(outcome.settled)
                    ):
                        raise RuntimeError("Adapter returned invalid sample indexes")
                    if self._replaced:
                        self._replaced.difference_update(delivered)
                except Exception as exc:
                    self.last_error = str(exc)
                    self._retry_pending = True
                    break
                finally:
                    # 异常或取消时也只结算已被替换、不能再投的样本。
                    self.dropped_total += sum(batch[i].width for i in self._replaced)
                    self._replaced.clear()
                    self._inflight.clear()
                if self._frame_window is not None and len(settled) != len(batch):
                    self._retry_pending = True
                confirmed_at = datetime.now(UTC)
                sent_at = loop.time()
                for offset in settled:
                    sample = batch[offset]
                    key = self._key(sample)
                    if offset in delivered:
                        self._sent[key] = sample
                        self._sent_at[key] = sent_at
                        self._confirmed_at[key] = confirmed_at
                        self._skipped.pop(key, None)
                    else:
                        # A stale/duplicate target-side CAS skip is not a new success.
                        self._skipped[key] = sample.sample_id
                self.delivered_total += sum(batch[i].width for i in delivered)
                self.write_success_total += outcome.successful_attempts
                self.failed_total += outcome.failed_attempts
                timestamp = datetime.now(UTC)
                latency_error = ""
                try:
                    for value in outcome.successful_latencies_ms:
                        self.latency_window.add(timestamp, value)
                    for value, count in outcome.successful_latency_weights:
                        self.latency_window.add(timestamp, value, count=count)
                except (TypeError, ValueError) as exc:
                    # 传输已经结算，坏的可观测性字段不得杀死实时调度器。
                    latency_error = f"INVALID_TARGET_LATENCY: {type(exc).__name__}"
                self.last_error = outcome.error or latency_error
                if outcome.error:
                    self._retry_pending = True
                    break
            if self._slot_periodic and self._forward_invalidations:
                # 上一批等待期间新帧已完成聚合，无需再等一个微批窗口。
                self._saturated = self._wakeup.is_set()
            if self._policy == "change_with_heartbeat":
                # Persistent changes while a write was in flight signal that
                # event-by-event EVAL would be wasteful; coalesce until next
                # configured tick, then resume prompt triggering once quiet.
                self._saturated = self._wakeup.is_set()
