"""Current Sink realtime Data Plane using typed Task and PointTable bindings.

One shared target writer per Sink, NATS Core event intake, and an independent
RealtimeEngine per Delivery. No YAML, Snapshot, Candidate or GenerationStore.
Reliable tasks are not activated until JetStream ACK/DLQ semantics are migrated.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import time
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from typing import Any, Protocol

from contracts.redis_frame import Definition, install
from contracts.scalar_codec import decode_scalar
from core.application import records
from core.configuration.redis_layout import definition
from core.configuration.run_records import identity
from core.configuration.semantic_identity import device_config_identity, point_table_identity
from core.infrastructure.runtime_config import CurrentRuntimeConfig
from sink_service.application.delivery_point import DeliveryPoint
from sink_service.application.output_quota import OutputQuota
from sink_service.application.realtime import _BATCH_SIZE, PrepareBatch, RealtimeEngine
from sink_service.domain.value_objects.outcome import BatchOutcome
from sink_service.infrastructure.adapters.inbound.nats_consumer import NatsRealtimeIngress
from sink_service.infrastructure.adapters.outbound.gateway import GatewayOutput
from sink_service.infrastructure.adapters.outbound.realtime_adapters import (
    ModbusOutput,
    RedisBatchOutcome,
    RedisOutput,
)
from sink_service.infrastructure.quota_config import worker_output_quota
from sink_service.infrastructure.runtime_config import RuntimeSinkPlan, bind_projection, sink_plan


class _ScopedRealtimeEngine(RealtimeEngine):
    """Filter actual per-device point membership, never a Cartesian product."""

    def __init__(self, *, allowed: Mapping[str, frozenset[str]], **kwargs: Any) -> None:
        self._allowed = dict(allowed)
        super().__init__(**kwargs)

    async def _dispatch(self, prepare: PrepareBatch) -> BatchOutcome:
        if (
            self._slot_periodic
            and self._forward_invalidations
            and isinstance(self._writer, _SerializedTarget)
        ):
            return await self._writer.write_latest(prepare)
        return await super()._dispatch(prepare)

    def accepts(self, device_id: str, point_id: str) -> bool:
        return point_id in self._allowed.get(device_id, frozenset()) and super().accepts(
            device_id, point_id
        )


class _RealtimeOutput(Protocol):
    async def open(self) -> None: ...
    async def close(self) -> None: ...
    async def write_batch(self, samples: tuple[DeliveryPoint, ...]) -> BatchOutcome: ...


def _slice_result(result: BatchOutcome, begin: int, end: int) -> BatchOutcome:
    """逐交付还原确认索引，物理调用及延迟只统计一次。"""

    def local(offsets: tuple[int, ...]) -> tuple[int, ...]:
        return tuple(i - begin for i in offsets if begin <= i < end)

    error = result.error
    if isinstance(result, RedisBatchOutcome) and result.conflicts:
        conflicts = local(result.conflicts)
        error = f"Redis CAS conflicts at samples {list(conflicts)}" if conflicts else ""
    return BatchOutcome(
        local(result.delivered),
        local(result.settled),
        error,
        successful_attempts=result.successful_attempts if not begin else 0,
        failed_attempts=result.failed_attempts if not begin else 0,
        successful_latencies_ms=result.successful_latencies_ms if not begin else (),
        permanent=local(result.permanent),
        native_unknown=result.native_unknown,
    )


class _SerializedTarget:
    """限制单目标写入挂起时间；UNKNOWN 原生 I/O 结算前不得发出后续写入。"""

    def __init__(
        self,
        writer: _RealtimeOutput,
        *,
        timeout_ms: int,
        quota: OutputQuota | None = None,
        sink_id: str = "",
    ) -> None:
        if timeout_ms <= 0:
            raise ValueError("realtime target write timeout must be positive")
        self._writer = writer
        self._quota = quota
        self._sink_id = sink_id
        self._lock = asyncio.Lock()
        self._waiting: dict[asyncio.Future[BatchOutcome], PrepareBatch] = {}
        # Redis needs command+result round trips; native targets have their own timeout.
        self._budget = max(2.0, timeout_ms / 1000 * 4)
        self._unsettled: asyncio.Future[BatchOutcome] | None = None
        self._worker: asyncio.Task[None] | None = None
        self._ready = asyncio.Event()
        self._job: Callable[[], Awaitable[BatchOutcome]] | None = None
        self._reply: asyncio.Future[BatchOutcome] | None = None
        self._closing = False
        self._merge_until = 0.0

    def frame_window(self, tick: float) -> float:
        """同一目标的并发交付不重复延长合批等待。"""
        if self._merge_until <= tick:
            self._merge_until = tick + 0.005
        return self._merge_until

    def _start_worker(self) -> None:
        if self._worker is None:
            self._worker = asyncio.create_task(self._serve(), name=f"sink-writer:{self._sink_id}")
            self._worker.add_done_callback(self._worker_stopped)
        elif self._worker.done():
            raise RuntimeError("realtime writer stopped unexpectedly")

    def _worker_stopped(self, worker: asyncio.Task[None]) -> None:
        # 首轮调度前异常退出也必须唤醒交接者，不能把请求遗留在单槽中。
        if self._worker is worker and self._reply is not None:
            if not self._reply.done():
                self._reply.set_exception(RuntimeError("realtime writer stopped before dispatch"))
            self._job = self._reply = None

    async def _serve(self) -> None:
        """单槽交接，目标锁保证同一时刻只有一批持有写入权。"""
        while True:
            await self._ready.wait()
            self._ready.clear()
            job, reply = self._job, self._reply
            if job is None or reply is None:
                if self._closing:
                    return
                raise RuntimeError("missing realtime write")
            try:
                reply.set_result(await job())
            except asyncio.CancelledError:
                reply.set_exception(RuntimeError("resident writer cancelled"))
                raise
            except Exception as exc:
                reply.set_exception(exc)
            finally:
                self._job = self._reply = None
                del job, reply

    async def open(self) -> None:
        async with self._lock:
            if self._unsettled is not None:
                raise RuntimeError("realtime target still unsettled")
            await self._writer.open()
            self._closing = False
            self._start_worker()

    async def close(self) -> None:
        async with self._lock:
            self._closing = True
            pending = self._unsettled
            if pending is not None:
                # Do not close native resources while a possibly committed
                # write is still pending: cancellation is not a negative ACK.
                try:
                    await asyncio.wait_for(asyncio.shield(pending), timeout=self._budget)
                except TimeoutError:
                    # Quarantine still owns the native session; close must fail.
                    raise
                except Exception:
                    # A completed failed write still needs a clean close.
                    pass
                self._unsettled = None
            if self._worker is not None:
                self._ready.set()
                await asyncio.wait_for(asyncio.shield(self._worker), timeout=self._budget)
                self._worker = None
                self._ready.clear()
            if self._quota and self._quota.quarantined_for_sink(self._sink_id):
                raise RuntimeError("physical Sink I/O remains quarantined")
            await asyncio.wait_for(self._writer.close(), timeout=self._budget)

    async def write_latest(self, prepare: PrepareBatch) -> BatchOutcome:
        """每个实时任务仅等待一批。持锁后再取最新样本，按到达顺序合并已就绪键。"""
        result: asyncio.Future[BatchOutcome] = asyncio.get_running_loop().create_future()
        self._waiting[result] = prepare
        try:
            # 空闲目标让同轮已就绪的交付登记，不引入定时等待。
            if not self._lock.locked():
                await asyncio.sleep(0)
            while not result.done():
                async with self._lock:
                    if not result.done():
                        await self._flush_latest()
            return result.result()
        finally:
            self._waiting.pop(result, None)

    async def _flush_latest(self) -> None:
        limit = 2 * _BATCH_SIZE if isinstance(self._writer, RedisOutput) else _BATCH_SIZE
        parts: list[tuple[asyncio.Future[BatchOutcome], int, int]] = []

        def collect() -> tuple[DeliveryPoint, ...]:
            samples: list[DeliveryPoint] = []
            for future, prepare in tuple(self._waiting.items()):
                del self._waiting[future]
                start = len(samples)
                try:
                    batch = prepare(limit - start)
                except Exception as exc:
                    future.set_exception(exc)
                    continue
                if not batch:
                    future.set_result(BatchOutcome((), ()))
                    continue
                samples.extend(batch)
                parts.append((future, start, len(samples)))
                if len(samples) == limit:
                    break
            return tuple(samples)

        try:
            outcome = await self._write_locked(collect, pipeline=True)
        except BaseException:
            for future, _, _ in parts:
                future.set_result(BatchOutcome((), (), "TARGET_IO_UNSETTLED", native_unknown=True))
            raise
        for future, begin, end in parts:
            future.set_result(_slice_result(outcome, begin, end))

    async def write_batch(self, samples: tuple[DeliveryPoint, ...]) -> BatchOutcome:
        async with self._lock:
            return await self._write_locked(lambda: samples)

    async def _write_locked(
        self, collect: Callable[[], tuple[DeliveryPoint, ...]], *, pipeline: bool = False
    ) -> BatchOutcome:
        pending = self._unsettled
        if pending is not None:
            if not pending.done():
                collect()
                return BatchOutcome((), (), "TARGET_IO_UNSETTLED")
            self._unsettled = None
            # The previous UNKNOWN is not counted as a confirmed output.
            with contextlib.suppress(Exception, asyncio.CancelledError):
                pending.result()

        if self._closing:
            raise RuntimeError("realtime writer is closing")
        self._start_worker()
        loop = asyncio.get_running_loop()
        deadline = loop.time() + self._budget
        started = False
        abandoned = False
        admission: asyncio.Timeout | None = None

        async def submit() -> BatchOutcome:
            nonlocal started
            # 配额可能比目标锁更晚取得。超时或取消后禁止迟到提交。
            if admission is not None:
                admission.reschedule(None)
            if abandoned or loop.time() >= deadline:
                return BatchOutcome((), (), "TARGET_NOT_SUBMITTED")
            samples = collect()
            if not samples:
                return BatchOutcome((), ())
            started = True
            send = (
                self._writer.write_window
                if pipeline and isinstance(self._writer, RedisOutput) and len(samples) > _BATCH_SIZE
                else self._writer.write_batch
            )
            if not records.enabled():
                return await send(samples)
            begin = time.monotonic_ns()
            at = time.time_ns() // 1000
            success = 0
            try:
                outcome = await send(samples)
                success = int(not outcome.error and len(outcome.delivered) == len(samples))
                return outcome
            finally:
                records.capture(
                    lambda target: target.submit(
                        at,
                        (
                            identity(samples[0].collector_id, 31),
                            identity(self._sink_id, 31),
                            sum(x.width for x in samples),
                            success,
                            (time.monotonic_ns() - begin) // 1000,
                        ),
                    )
                )

        async def write() -> BatchOutcome:
            nonlocal admission
            if abandoned:
                return BatchOutcome((), (), "TARGET_NOT_SUBMITTED")
            try:
                async with asyncio.timeout_at(deadline) as admission:
                    if self._quota is None:
                        return await submit()
                    return await self._quota.run_resident(
                        self._sink_id,
                        submit,
                        self._writer.fence_unknown
                        if isinstance(self._writer, RedisOutput)
                        else None,
                    )
            except TimeoutError:
                if started:
                    raise
                return BatchOutcome((), (), "TARGET_NOT_SUBMITTED")

        operation: asyncio.Future[BatchOutcome] = loop.create_future()
        self._job, self._reply = write, operation
        self._ready.set()
        try:
            async with asyncio.timeout_at(deadline):
                response = await asyncio.shield(operation)
            if not started and response.error:
                collect()
            return response
        except (TimeoutError, asyncio.CancelledError) as exc:
            if started:
                self._unsettled = operation
            else:
                abandoned = True
                if admission is not None and not admission.expired() and not operation.done():
                    admission.reschedule(loop.time())
                self._unsettled = operation
                await asyncio.shield(operation)
                self._unsettled = None
            if isinstance(exc, asyncio.CancelledError):
                raise
            if not started:
                collect()
                return BatchOutcome((), (), "TARGET_NOT_SUBMITTED")
            return BatchOutcome((), (), "TARGET_IO_UNSETTLED", native_unknown=True)


@dataclass(frozen=True, slots=True)
class RealtimeStatus:
    delivery_ids: tuple[str, ...]
    source_connected: bool
    active_writers: tuple[str, ...]


class CurrentSinkRealtime:
    """Only real-time resources; ownership and orderly shutdown are explicit."""

    def __init__(self, source: CurrentRuntimeConfig) -> None:
        self._source = source
        self._plan: RuntimeSinkPlan = sink_plan(source)
        dto = source.config.sink
        self._targets = {target.id: target for target in dto.targets}
        self._quota = worker_output_quota(self._plan, dto.targets, "realtime")
        self._tasks = {task.id: task for task in dto.deliveries}
        self._tables = {table.table_name: table for table in dto.point_tables}
        self._devices = {device.device_id: device for device in dto.devices}
        if (
            len(self._targets) != len(dto.targets)
            or len(self._tasks) != len(dto.deliveries)
            or len(self._tables) != len(dto.point_tables)
            or len(self._devices) != len(dto.devices)
        ):
            raise ValueError("Sink runtime contains duplicate resource identities")
        identities: dict[str, tuple[str, str]] = {}
        for device in dto.devices:
            table = self._tables.get(device.point_table_name)
            if table is None:
                raise ValueError("Sink Device has no PointTable")
            identities[device.device_id] = (
                device_config_identity(device, table),
                point_table_identity(table),
            )
        enabled = tuple(item for item in self._plan.deliveries if item.enabled)
        settings = self._plan.service_settings
        self._ingress = NatsRealtimeIngress(
            servers=[f"nats://{self._plan.broker_address}"],
            subject_prefix=str(settings["reliable_subject"]),
            layouts={
                k: v for d in enabled if d.mode == "realtime" for k, v in d.layouts(dto).items()
            },
            tasks={d.delivery_id: d.collector_task_id for d in enabled if d.mode == "realtime"},
            max_samples=int(settings["max_samples_per_batch"]),
            max_bytes=int(settings["max_batch_bytes"]),
            identities=identities,
        )
        self._engines: dict[str, RealtimeEngine] = {}
        self._routes: dict[str, dict[tuple[str, str], list[tuple[str, str]]]] = {}
        self._writers: dict[str, _SerializedTarget] = {}
        self._started = False
        self._stopped = False
        self._active_deliveries: set[str] = set()
        self._open_targets: set[str] = set()
        self._unsettled_targets: set[str] = set()
        self._build(enabled, identities)

    def _allowed(
        self, device_group: str, point_group: str, model_id: str = ""
    ) -> dict[str, frozenset[str]]:
        allowed: dict[str, frozenset[str]] = {}
        for device in self._devices.values():
            if (
                device.group != device_group
                or not device.enabled
                or (model_id and device.model_id != model_id)
            ):
                continue
            table = self._tables.get(device.point_table_name)
            if table is None or table.protocol != device.protocol:
                raise ValueError("Sink Device lacks its authoritative PointTable")
            names = frozenset(
                point.point_name
                for point in table.points
                if "acquisition" in point.point_groups
                and (point_group == "all" or point_group in point.point_groups)
            )
            if not names:
                raise ValueError("Sink Delivery selected an empty Device PointGroup")
            allowed[device.device_id] = names
        if not allowed:
            raise ValueError("enabled Sink Delivery has no enabled source Devices")
        return allowed

    @staticmethod
    def _extension(target: Any) -> dict[str, Any]:
        return {item.column: decode_scalar(item.value) for item in target.target_parameters}

    def _redis_grant(self, target_id: str, data: dict[str, Any]) -> tuple[str, int, int]:
        """同一输出连接仅接受同一有效授权，不用其他目标凭据兜底。"""
        policies = {p.id: p for p in self._source.config.policies}
        active = []
        declared = False
        now = time.time_ns() // 1_000_000
        for policy in policies.values():
            if not policy.HasField("binding_spec"):
                continue
            binding = policy.binding_spec
            if binding.consumer != self._plan.service_id:
                continue
            resource = policies.get(binding.resource_id)
            if resource is None or not resource.HasField("resource_spec"):
                raise ValueError("missing Sink resource")
            spec = resource.resource_spec
            if spec.kind != "redis" or spec.sink_id != target_id:
                continue
            declared = True
            first = max(policy.from_ms, resource.from_ms)
            last = min(x.to_ms if x.HasField("to_ms") else 2**63 for x in (policy, resource))
            if not first <= now < last:
                continue
            task = self._tasks.get(spec.delivery_id)
            if (
                not policy.enabled
                or not resource.enabled
                or binding.access != "write"
                or policy.farm_id != self._plan.farm_id
                or resource.farm_id != self._plan.farm_id
                or not spec.HasField("db_index")
                or spec.db_index != data["db_index"]
                or spec.key_prefix != data["key_prefix"]
                or task is None
                or task.sink_id != target_id
                or not task.effective_enabled
                or task.delivery_mode != "realtime"
                or task.data_level != "business"
            ):
                raise ValueError("inconsistent Sink Redis grant")
            active.append((binding.credential_ref, first, last, task.id))
        if not declared:
            return "", 0, 2**63
        enabled = {
            task.id
            for task in self._tasks.values()
            if task.sink_id == target_id and task.effective_enabled
        }
        if len(active) != 1 or enabled != {active[0][3]}:
            raise ValueError("missing or ambiguous Sink Redis grant")
        credential, first, last, _ = active[0]
        return credential, first, last

    def _target_writer(self, target_id: str) -> _SerializedTarget:
        previous = self._writers.get(target_id)
        if previous is not None:
            return previous
        target = self._targets[target_id]
        data = self._extension(target)
        host = target.hostname or target.ip
        if not host or not 1 <= target.port <= 65535:
            raise ValueError("Sink output endpoint is invalid")
        writer: RedisOutput | GatewayOutput | ModbusOutput
        if target.target_type == "redis":
            credential, first, last = self._redis_grant(target_id, data)
            from sink_service.infrastructure.adapters.outbound.device_output import DeviceOutput

            writer = DeviceOutput(
                target_id=target_id,
                credential_ref=credential,
                valid_from_ms=first,
                valid_to_ms=last,
                host=host,
                port=target.port,
                namespace=str(data["key_prefix"]),
                timeout_ms=int(data["write_timeout_ms"]),
                db_index=int(data["db_index"]),
            )
        elif target.target_type == "modbus_tcp":
            if data["value_encoding"] != "float32_be":
                raise ValueError("Modbus output requires float32_be value encoding")
            if data["quality_encoding"] != "separate_register":
                raise ValueError("Modbus output requires separate quality registers")
            quality_codes = json.loads(str(data["quality_codes"]))
            if quality_codes != {"good": 0, "bad": 1, "uncertain": 2}:
                raise ValueError("Modbus output quality codes differ from the wire contract")
            if "quality_register_start" not in data:
                raise ValueError("Modbus output requires an explicit quality register start")
            source_points: set[tuple[str, str, str, str]] = set()
            for delivery in self._plan.deliveries:
                if not delivery.enabled or delivery.mode != "realtime":
                    continue
                if delivery.sink_id != target_id:
                    continue
                for device_id, point_ids in self._allowed(
                    delivery.device_group, delivery.point_group, delivery.model_id
                ).items():
                    source_points.update(
                        (self._plan.farm_id, delivery.collector_id, device_id, point_id)
                        for point_id in point_ids
                    )
            points = tuple(sorted(source_points))
            if not points:
                raise ValueError("Modbus target has no enabled source points")
            value_start = int(data["register_start"])
            quality_start = int(data["quality_register_start"])
            value_end = value_start + 2 * len(points)
            quality_end = quality_start + len(points)
            if (
                value_end > 65536
                or quality_end > 65536
                or not (value_end <= quality_start or quality_end <= value_start)
            ):
                raise ValueError("Modbus value and quality register ranges are invalid")
            writer = ModbusOutput(
                host=host,
                port=target.port,
                unit_id=int(data["unit_id"]),
                points=points,
                value_start=value_start,
                quality_start=quality_start,
            )
        elif target.target_type == "gateway":
            all_targets: list[str] = []
            for delivery in self._plan.deliveries:
                if delivery.sink_id != target_id or not delivery.enabled:
                    continue
                mappings = self._routes.setdefault(delivery.delivery_id, {})
                raw = delivery.options.get("target_mappings")
                try:
                    parsed = json.loads(raw) if isinstance(raw, str) else raw
                except json.JSONDecodeError as exc:
                    raise ValueError("invalid Gateway mapping JSON") from exc
                if not isinstance(parsed, list) or not parsed:
                    raise ValueError("Gateway requires explicit target_mappings")
                for item in parsed:
                    if not isinstance(item, dict):
                        raise ValueError("invalid Gateway target mapping")
                    source_key = (
                        str(item["source_device_id"]),
                        str(item["source_point_id"]),
                    )
                    variable_id = str(item["variable_id"])
                    if not variable_id:
                        raise ValueError("Gateway target variable name is empty")
                    conversion = item.get("conversion", "")
                    if conversion not in (
                        "",
                        "int01_to_bool",
                        "w_to_kw",
                        "var_to_kvar",
                        "rad_s_to_rpm",
                    ):
                        raise ValueError("unsupported Gateway target conversion")
                    mappings.setdefault(source_key, []).append((variable_id, conversion))
                    all_targets.append(variable_id)
            if len(all_targets) != len(set(all_targets)):
                raise ValueError("Gateway target variable has multiple writers")
            writer = GatewayOutput(
                endpoint=f"{host}:{target.port}",
                gateway_id=str(data["gateway_id"]),
                owner_id=self._plan.service_id,
                variable_ids=tuple(sorted(all_targets)),
                timeout_ms=int(data["write_timeout_ms"]),
                lease_ms=int(data["lease_ms"]),
                max_batch_size=int(data["max_batch_size"]),
            )
        else:
            raise ValueError(f"unsupported realtime target {target.target_type}")
        managed = _SerializedTarget(
            writer,
            timeout_ms=int(data["write_timeout_ms"]),
            quota=self._quota,
            sink_id=target_id,
        )
        self._writers[target_id] = managed
        return managed

    def _build(self, deliveries: tuple[Any, ...], identities: dict[str, tuple[str, str]]) -> None:
        definitions: list[Definition] = []
        projections = {}
        levels: dict[tuple[str, str, str, str], str] = {}
        settings = self._plan.service_settings
        for delivery in deliveries:
            if delivery.mode != "realtime":
                continue
            allowed = self._allowed(delivery.device_group, delivery.point_group, delivery.model_id)
            writer = self._target_writer(delivery.sink_id)
            routes = self._routes.get(delivery.delivery_id, {})
            if delivery.target_type == "gateway":
                # 同型号机组共用采集任务。仅将显式绑定到该出口的源点送入实时缓存。
                selected: dict[str, set[str]] = {}
                for device_id, point_id in routes:
                    if device_id not in allowed or point_id not in allowed[device_id]:
                        raise ValueError("Gateway mapping outside delivery source scope")
                    selected.setdefault(device_id, set()).add(point_id)
                allowed = {key: frozenset(points) for key, points in selected.items()}
            tables = {}
            for device_id, names in allowed.items():
                # Gateway 按目标变量排他，允许同一源点分发到不同变量。
                if delivery.target_type != "gateway":
                    for name in names:
                        key = (delivery.sink_id, delivery.collector_id, device_id, name)
                        if levels.setdefault(key, delivery.data_level) != delivery.data_level:
                            raise ValueError("conflicting Delivery levels for one target point")
                if delivery.data_level == "business":
                    revision, table_id = identities[device_id]
                    if table_id not in projections:
                        device = self._devices[device_id]
                        projections[table_id] = bind_projection(
                            device, self._tables[device.point_table_name], revision, table_id
                        )
                    tables[table_id] = projections[table_id]
            if delivery.target_type == "redis":
                for dev in allowed:
                    tbl = self._tables[self._devices[dev].point_table_name]
                    definitions.append(
                        definition(
                            delivery.delivery_id,
                            self._plan.farm_id,
                            delivery.collector_id,
                            delivery.collector_task_id,
                            dev,
                            tbl,
                            delivery.source_group,
                            delivery.point_group,
                            delivery.data_level,
                        )
                    )
            engine = _ScopedRealtimeEngine(
                redis_delivery=delivery.delivery_id if delivery.target_type == "redis" else "",
                allowed=allowed,
                frame_window=writer.frame_window
                if (
                    delivery.target_type == "redis"
                    and delivery.options["policy"] == "periodic"
                    and delivery.options.get("source_interval_ms", 0) > 0
                )
                else None,
                data_level=delivery.data_level,
                tables=tables,
                raw_units={
                    (device_id, point.point_name): point.raw_unit
                    for device_id in allowed
                    for point in self._tables[self._devices[device_id].point_table_name].points
                    if (device_id, point.point_name) in routes
                },
                mappings={key: tuple(values) for key, values in routes.items()},
                writer=writer,
                wind_farm_id=self._plan.farm_id,
                collector_id=delivery.collector_id,
                devices=frozenset(allowed),
                points=frozenset().union(*allowed.values()),
                source_interval_ms=delivery.options.get("source_interval_ms", 0),
                sampling_multiplier=delivery.options["sampling_multiplier"],
                forward_invalidations=delivery.target_type == "redis",
                policy=str(delivery.options["policy"]),
                period_ms=int(delivery.options["period_ms"]),
                max_points=int(settings["max_pending_points"]),
                max_age_ms=delivery.options.get("max_age_ms"),
                absolute_threshold=float(delivery.options.get("absolute_threshold") or 0.0),
                relative_threshold=float(delivery.options.get("relative_threshold") or 0.0),
                metrics_window_ms=int(settings["metrics_window_ms"]),
            )
            self._engines[delivery.delivery_id] = engine
        if definitions:
            install(tuple(definitions))

    async def start(self, initially_stopped: frozenset[str] = frozenset()) -> None:
        if self._stopped or self._started:
            raise RuntimeError("Sink realtime runtime cannot start twice")
        opened: list[_SerializedTarget] = []
        activated: list[str] = []
        try:
            active = set(self._engines).difference(initially_stopped)
            targets = {
                item.sink_id
                for item in self._plan.deliveries
                if item.delivery_id in active and item.mode == "realtime"
            }
            for target_id in targets:
                writer = self._writers[target_id]
                await writer.open()
                opened.append(writer)
                self._open_targets.add(target_id)
            for name, engine in self._engines.items():
                if name not in active:
                    continue
                await engine.start()
                await self._ingress.add(name, engine)
                activated.append(name)
                self._active_deliveries.add(name)
            self._started = True
        except BaseException:
            for name in reversed(activated):
                await self._ingress.remove(name)
                self._active_deliveries.discard(name)
            for engine in reversed(tuple(self._engines.values())):
                await engine.stop()
            for writer in reversed(opened):
                await writer.close()
            self._open_targets.clear()
            raise

    async def stop(self) -> None:
        if self._stopped:
            return
        self._stopped = True
        errors: list[Exception] = []
        for name in tuple(self._active_deliveries):
            try:
                await self._ingress.remove(name)
                self._active_deliveries.discard(name)
            except Exception as exc:
                errors.append(exc)
        for engine in reversed(tuple(self._engines.values())):
            try:
                await engine.stop()
            except Exception as exc:
                errors.append(exc)
        for target_id in tuple(self._open_targets):
            try:
                await self._writers[target_id].close()
                self._open_targets.discard(target_id)
            except Exception as exc:
                errors.append(exc)
        if errors:
            raise ExceptionGroup("Sink teardown could not confirm all IO", errors)

    async def start_delivery(self, delivery_id: str) -> None:
        """Activate a configured Realtime Task without duplicating Sink writers."""
        if not self._started or self._stopped:
            raise RuntimeError("Realtime Sink is not running")
        engine = self._engines.get(delivery_id)
        if engine is None:
            raise LookupError("unknown or disabled realtime Delivery")
        if delivery_id in self._active_deliveries:
            return
        task = next(
            item
            for item in self._plan.deliveries
            if item.delivery_id == delivery_id and item.mode == "realtime"
        )
        if task.sink_id in self._unsettled_targets:
            raise RuntimeError("Realtime Sink target has unresolved native I/O")
        opened_here = task.sink_id not in self._open_targets
        if opened_here:
            await self._writers[task.sink_id].open()
            self._open_targets.add(task.sink_id)
        try:
            await engine.start()
            await self._ingress.add(delivery_id, engine)
        except BaseException:
            await asyncio.shield(engine.stop())
            if opened_here:
                try:
                    await asyncio.shield(self._writers[task.sink_id].close())
                    self._open_targets.discard(task.sink_id)
                except BaseException:
                    self._unsettled_targets.add(task.sink_id)
            raise
        self._active_deliveries.add(delivery_id)

    async def stop_delivery(self, delivery_id: str) -> None:
        """Unsubscribe before draining the serial output owner."""
        if delivery_id not in self._engines:
            raise LookupError("unknown or disabled realtime Delivery")
        if delivery_id not in self._active_deliveries:
            return
        await self._ingress.remove(delivery_id)
        self._active_deliveries.remove(delivery_id)
        await asyncio.shield(self._engines[delivery_id].stop())
        task = next(
            item
            for item in self._plan.deliveries
            if item.delivery_id == delivery_id and item.mode == "realtime"
        )
        still_needed = any(
            item.delivery_id in self._active_deliveries and item.sink_id == task.sink_id
            for item in self._plan.deliveries
        )
        if not still_needed and task.sink_id in self._open_targets:
            try:
                await asyncio.shield(self._writers[task.sink_id].close())
            except BaseException:
                self._unsettled_targets.add(task.sink_id)
                raise
            self._open_targets.discard(task.sink_id)
            self._unsettled_targets.discard(task.sink_id)

    @property
    def status(self) -> RealtimeStatus:
        return RealtimeStatus(
            delivery_ids=tuple(
                sorted(
                    delivery_id
                    for delivery_id in self._active_deliveries
                    if self._engines[delivery_id].running
                )
            ),
            source_connected=self._ingress.connected,
            active_writers=tuple(sorted(self._writers)),
        )

    def delivery_state(self, delivery_id: str) -> str:
        """区分未启动、调度任务终止与实际 NATS 连接降级。"""
        if delivery_id not in self._engines:
            return "STOPPED"
        task = next(item for item in self._plan.deliveries if item.delivery_id == delivery_id)
        if task.sink_id in self._unsettled_targets:
            return "DEGRADED" if delivery_id in self._active_deliveries else "STOPPING"
        if delivery_id not in self._active_deliveries:
            return "STOPPED"
        engine = self._engines[delivery_id]
        if not engine.running:
            return "FAILED"
        return "DEGRADED" if not self._ingress.connected or engine.last_error else "RUNNING"

    def delivery_error(self, delivery_id: str) -> str:
        """Expose delivery-loop failure evidence, not only the NATS ingress error."""
        engine = self._engines.get(delivery_id)
        if engine is not None:
            task = next(item for item in self._plan.deliveries if item.delivery_id == delivery_id)
            if task.sink_id in self._unsettled_targets:
                return "target native I/O has not safely settled"
        return (engine.last_error if engine is not None else "") or self._ingress.last_error
