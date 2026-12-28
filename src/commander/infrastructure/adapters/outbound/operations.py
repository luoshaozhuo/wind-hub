"""Resolve reviewed operations against the pinned Commander and Sink snapshots."""

from __future__ import annotations

import asyncio
import json
import logging
import math
import os
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from commander.application.settings import feedback_timeout_ms
from commander.domain.command import CommandResult, CommandSpec, CommandState, Feedback
from commander.infrastructure.runtime_config import CommanderPlan
from contracts import configuration_pb2 as pb
from contracts.scalar_codec import decode_scalar
from core.configuration.semantic_identity import point_table_identity
from core.infrastructure.redis_reader import RedisReader
from core.infrastructure.runtime_config import (
    CurrentRuntimeConfig,
    RuntimeBootstrap,
    get_runtime_config,
)


def _active(policy: pb.DomainPolicy, now: datetime) -> bool:
    ms = int(now.timestamp() * 1000)
    return (
        policy.enabled
        and policy.from_ms <= ms
        and (not policy.HasField("to_ms") or ms < policy.to_ms)
    )


@dataclass(frozen=True, slots=True)
class Reading:
    at: datetime
    value: float | int | bool


@dataclass(frozen=True, slots=True)
class Source:
    reader: RedisReader
    binding: pb.DomainPolicy
    resource: pb.DomainPolicy
    signal: pb.DomainPolicy
    collector: str
    point: str
    table: str

    @property
    def key(self) -> str:
        return ":".join(
            (
                self.resource.resource_spec.key_prefix,
                self.signal.farm_id,
                self.collector,
                self.signal.signal_spec.device_id,
                self.point,
            )
        )

    def parse(self, blob: bytes | None, now: datetime) -> Reading:
        if not blob or not all(_active(p, now) for p in (self.binding, self.resource, self.signal)):
            raise ValueError("missing or expired read authority")
        row = json.loads(blob)
        signal = self.signal.signal_spec
        expected = {
            "wind_farm_id": self.signal.farm_id,
            "collector_id": self.collector,
            "device_id": signal.device_id,
            "point_id": self.point,
            "point_table_id": self.table,
            "business_point_id": signal.point,
            "unit": signal.unit,
            "data_level": "business",
            "quality": "good",
        }
        if (
            not isinstance(row, dict)
            or not row.get("sample_id")
            or any(row.get(k) != v for k, v in expected.items())
        ):
            raise ValueError("invalid business sample")
        ts = datetime.fromisoformat(row["sample_time"])
        if ts.tzinfo is None or not 0 <= (now - ts).total_seconds() * 1000 <= signal.max_skew_ms:
            raise ValueError("stale or future sample")
        value = row["value"]
        if type(value) not in (bool, int, float) or not math.isfinite(value):
            raise ValueError("invalid sample value")
        return Reading(ts, value)


class _ReadWindow:
    """合并同一事件循环轮次、同一授权读者的精确键，不缓存跨轮次样本。"""

    def __init__(self) -> None:
        self.groups: dict[RedisReader, dict[str, asyncio.Future[bytes | None]]] = {}
        self.tasks: set[asyncio.Task[None]] = set()

    async def read(self, reader: RedisReader, key: str) -> bytes | None:
        group = self.groups.get(reader)
        if group is None:
            group = self.groups[reader] = {}
            task = asyncio.create_task(self._fetch(reader))
            self.tasks.add(task)
            task.add_done_callback(self.tasks.discard)
        if key not in group:
            group[key] = asyncio.get_running_loop().create_future()
        return await asyncio.shield(group[key])

    async def _fetch(self, reader: RedisReader) -> None:
        group = self.groups.pop(reader)
        try:
            values = await reader.mget(tuple(group))
            if len(values) != len(group):
                raise ValueError("incomplete feedback response")
            for future, value in zip(group.values(), values, strict=True):
                future.set_result(value)
        except asyncio.CancelledError:
            for future in group.values():
                future.cancel()
            raise
        except Exception as exc:
            for future in group.values():
                future.set_exception(exc)
                # 某个观察者可能已单独到期。
                future.exception()


class OperationGuard:
    def __init__(
        self,
        plan: CommanderPlan,
        policies: dict[str, pb.DomainPolicy],
        sources: dict[str, list[Source]],
    ) -> None:
        self.timeout = timedelta(milliseconds=feedback_timeout_ms())
        self.plan = plan
        self.policies = policies
        self.sources = sources
        self._reads = _ReadWindow()

    def source(self, key: str, now: datetime) -> Source:
        (source,) = [
            s for s in self.sources[key] if _active(s.binding, now) and _active(s.resource, now)
        ]
        return source

    def resolve(self, spec: CommandSpec, caller: str, now: datetime) -> pb.OperationSpec:
        p = self.policies[spec.operation_id or ""]
        op = p.operation_spec
        if (
            not _active(p, now)
            or p.kind != "operation"
            or p.object_id != spec.device_id
            or p.farm_id != self.plan.farm_id
            or spec.config_reference != self.plan.config_hash
            or not spec.expires_at
            or not 0 < (spec.expires_at - now).total_seconds() * 1000 <= op.timeout_ms
            or caller not in {"web_operator", "energy_manager", "gateway"}
            or (caller != "energy_manager" and op.action in {"release", "limit"})
        ):
            raise ValueError("operation unavailable")
        (route,) = [
            r
            for r in self.plan.routes
            if r.enabled and r.device_id == spec.device_id and r.task_id == op.command_task_id
        ]
        (point,) = [x for x in route.points if x.point_name == spec.point_id]
        signals = [
            self.policies[k]
            for k in (op.output_role, op.feedback_role, op.interlock_id, op.permit_role)
        ]
        for policy in signals:
            sig = policy.signal_spec
            if (
                not _active(policy, now)
                or policy.farm_id != p.farm_id
                or not sig.point
                or not sig.approved_digest
                or not sig.reviewer_id
                or sig.reviewed_ms <= 0
            ):
                raise ValueError("operation requires approved direct signals")
        output, feedback, interlock, permit = (s.signal_spec for s in signals)
        if (
            output.device_id != spec.device_id
            or feedback.device_id != spec.device_id
            or output.point != point.business_point_name
            or output.unit != point.business_unit
            or feedback.unit != output.unit
            or len({(s.device_id, s.point) for s in (output, feedback, interlock, permit)}) != 4
            or not all(s.max_skew_ms for s in (feedback, interlock, permit))
        ):
            raise ValueError("operation point mismatch")
        self.source(op.feedback_role, now)
        value = spec.value
        if isinstance(value, str) or (isinstance(value, int) and abs(value) > 2**53):
            raise ValueError("invalid operation value")
        if op.HasField("value"):
            if value != op.value:
                raise ValueError("wrong fixed operation value")
        elif (
            isinstance(value, bool)
            or not op.HasField("minimum")
            or not op.HasField("maximum")
            or not op.minimum <= value <= op.maximum
        ):
            raise ValueError("outside approved bounds")
        return op

    async def _automatic_feedback(
        self, spec: CommandSpec, sent: datetime, result: CommandResult
    ) -> Feedback | None:
        """普通自动指令只读独立目标遥测，不赋予任何写权限或试验身份。"""
        if result.state != CommandState.SUCCEEDED or not result.completed_at:
            return Feedback("UNAVAILABLE", reason="execution_unconfirmed")
        now = datetime.now(UTC)
        try:
            (point,) = [
                point
                for route in self.plan.routes
                if route.enabled and route.device_id == spec.device_id
                for point in route.points
                if point.point_name == spec.point_id
            ]
            (source,) = [
                source
                for candidates in self.sources.values()
                for source in candidates
                if source.binding.binding_spec.purpose == "command_feedback"
                and source.signal.id in source.binding.inputs
                and source.signal.signal_spec.role == "feedback:" + spec.point_id
                and source.signal.signal_spec.device_id == spec.device_id
                and source.signal.farm_id == self.plan.farm_id
                and _active(source.signal, now)
                and _active(source.binding, now)
                and _active(source.resource, now)
            ]
            signal = source.signal.signal_spec
            if (
                not signal.approved_digest
                or not signal.reviewer_id
                or signal.reviewed_ms <= 0
                or not signal.max_skew_ms
                or not signal.point
                or source.point == spec.point_id
                or signal.point == point.business_point_name
                or signal.unit != point.business_unit
                or isinstance(spec.value, bool)
                or not isinstance(spec.value, int | float)
            ):
                return Feedback("UNAVAILABLE")
            end = result.completed_at + self.timeout
        except (ValueError, OverflowError):
            return Feedback("UNAVAILABLE")
        sample_at = None
        reason = "outside_window"
        try:
            async with asyncio.timeout(max(0, (end - now).total_seconds())):
                blob = await self._reads.read(source.reader, source.key)
            now = datetime.now(UTC)
            reading = source.parse(blob, now)
            sample_at = reading.at
            if (
                sent < reading.at <= end
                and now <= end
                and reading.at >= result.completed_at
                and not isinstance(reading.value, bool)
            ):
                # 单精度遥测的表示误差不能充当并网点调节精度。
                reason = "value_mismatch"
                tolerance = abs(spec.value) * 2**-24 if point.business_dtype == "float32" else 0.0
                if abs(reading.value - spec.value) <= tolerance:
                    return Feedback("CONFIRMED", reading.at, reading.value, tolerance)
        except (
            ValueError,
            KeyError,
            TypeError,
            OverflowError,
            OSError,
            EOFError,
            RuntimeError,
        ) as exc:
            reason = type(exc).__name__
        observed = datetime.now(UTC)
        if observed < end:
            return None
        logging.getLogger(__name__).warning(
            "Feedback timeout command=%s sent=%s completed=%s observed=%s sample=%s reason=%s",
            result.command.command_id,
            sent,
            result.completed_at,
            observed,
            sample_at,
            reason,
        )
        return Feedback("TIMEOUT", reason=reason, deadline=end)

    async def observe(self, result: CommandResult) -> Feedback | None:
        """Only a fresh independent sample after dispatch can confirm business effect."""
        sent = result.dispatched_at
        spec = result.command.spec
        if not sent:
            return None
        if not spec.operation_id:
            if not result.command.automatic_feedback:
                return None
            if spec.config_reference != self.plan.config_hash:
                return Feedback("UNAVAILABLE")
            return await self._automatic_feedback(spec, sent, result)
        policy = self.policies.get(spec.operation_id)
        if not policy or spec.config_reference != self.plan.config_hash:
            return Feedback("UNAVAILABLE")
        op = policy.operation_spec
        try:
            if result.state != CommandState.SUCCEEDED or not result.completed_at:
                return Feedback("UNAVAILABLE", reason="execution_unconfirmed")
            end = result.completed_at + min(self.timeout, timedelta(milliseconds=op.timeout_ms))
        except OverflowError:
            return Feedback("UNAVAILABLE")
        now = datetime.now(UTC)
        if not _active(policy, now):
            return Feedback("UNAVAILABLE", tolerance=op.tolerance)
        try:
            source = self.source(op.feedback_role, now)
            async with asyncio.timeout(max(0, (end - now).total_seconds())):
                (blob,) = await source.reader.mget((source.key,))
            now = datetime.now(UTC)
            sample = source.parse(blob, now)
            if (
                sent < sample.at <= end
                and sample.at >= result.completed_at
                and now <= end
                and _active(policy, now)
            ):
                desired = spec.value
                if isinstance(desired, bool):
                    match = sample.value is desired
                elif isinstance(desired, int | float) and not isinstance(sample.value, bool):
                    match = abs(sample.value - desired) <= op.tolerance
                else:
                    raise ValueError("invalid feedback type")
                state = "CONFIRMED" if match else ("PENDING" if now < end else "TIMEOUT")
                return Feedback(state, sample.at, sample.value, op.tolerance)
        except (ValueError, KeyError, TypeError, OverflowError, OSError, EOFError, RuntimeError):
            pass
        if datetime.now(UTC) >= end:
            return Feedback("TIMEOUT", tolerance=op.tolerance)
        return None

    async def check(self, spec: CommandSpec, caller: str) -> None:
        try:
            now = datetime.now(UTC)
            op = self.resolve(spec, caller, now)
            pair = (self.source(op.interlock_id, now), self.source(op.permit_role, now))
            if pair[0].reader is not pair[1].reader:
                raise ValueError("non-atomic interlock sources")
            async with asyncio.timeout(op.timeout_ms / 1000):
                blobs = await pair[0].reader.mget(tuple(s.key for s in pair))
            now = datetime.now(UTC)
            self.resolve(spec, caller, now)
            for source, blob in zip(pair, blobs, strict=True):
                if source.parse(blob, now).value is not True:
                    raise ValueError("interlock or remote permit inactive")
        except (
            ValueError,
            TypeError,
            KeyError,
            OverflowError,
            OSError,
            EOFError,
            RuntimeError,
        ) as exc:
            raise PermissionError("operation denied or independent evidence unavailable") from exc


async def load_operations(
    boot: RuntimeBootstrap,
    current: CurrentRuntimeConfig,
    plan: CommanderPlan,
    sink_ids: tuple[str, ...],
) -> OperationGuard:
    policies = {p.id: p for p in current.config.policies}
    if len(policies) != len(current.config.policies):
        raise ValueError("duplicate Commander policy")
    sources: dict[str, list[Source]] = {}
    readers: dict[tuple[str, str, str], RedisReader] = {}
    for ident in sink_ids:
        snapshot = await get_runtime_config(
            RuntimeBootstrap(ident, boot.configuration_endpoint), pb.SERVICE_SINK
        )
        sink = snapshot.config.sink
        if snapshot.config_hash != plan.config_hash or sink.farm.farm_id != plan.farm_id:
            raise ValueError("Commander and Sink snapshot mismatch")
        for binding in policies.values():
            b = binding.binding_spec
            if (
                not binding.enabled
                or b.consumer != plan.service_id
                or b.access != "read"
                or binding.farm_id != plan.farm_id
            ):
                continue
            resource = policies[b.resource_id]
            r = resource.resource_spec
            if (
                not resource.enabled
                or resource.farm_id != plan.farm_id
                or r.kind != "redis"
                or not r.HasField("db_index")
                or not r.key_prefix
            ):
                continue
            for d in sink.deliveries:
                if (
                    d.id != r.delivery_id
                    or d.sink_id != r.sink_id
                    or not d.effective_enabled
                    or d.sink_service_id != ident
                    or d.data_level != "business"
                    or d.delivery_mode != "realtime"
                ):
                    continue
                (target,) = [
                    t
                    for t in sink.targets
                    if t.enabled and t.id == r.sink_id and t.target_type == "redis"
                ]
                params = {v.column: decode_scalar(v.value) for v in target.target_parameters}
                if params.get("key_prefix") != r.key_prefix or params.get("db_index") != r.db_index:
                    raise ValueError("Redis authorization mismatch")
                password = None
                if b.credential_ref and (
                    b.credential_ref != "env:WIND_HUB_COMMANDER_REDIS_PASSWORD"
                    or not (password := os.getenv("WIND_HUB_COMMANDER_REDIS_PASSWORD"))
                ):
                    raise ValueError("unavailable Commander Redis credential")
                # 已分别核验每个绑定。只复用同快照、同资源、同凭据的只读连接配置。
                reader_id = (ident, b.resource_id, b.credential_ref)
                if b.purpose != "command_feedback" or reader_id not in readers:
                    reader = RedisReader(
                        f"{target.hostname or target.ip}:{target.port}",
                        db_index=r.db_index,
                        password=password,
                        timeout_s=1,
                    )
                    if b.purpose == "command_feedback":
                        readers[reader_id] = reader
                else:
                    reader = readers[reader_id]
                for device in sink.devices:
                    if (
                        device.group != d.device_group
                        or not device.enabled
                        or device.farm_id != plan.farm_id
                    ):
                        continue
                    (table,) = [
                        t
                        for t in sink.point_tables
                        if t.table_name == device.point_table_name and t.protocol == device.protocol
                    ]
                    for point in table.points:
                        if d.point_group not in point.point_groups:
                            continue
                        for signal in policies.values():
                            s = signal.signal_spec
                            if (
                                (b.purpose != "command_feedback" or signal.id in binding.inputs)
                                and s.device_id == device.device_id
                                and s.point == point.business_point_name
                                and s.unit == point.business_unit
                            ):
                                sources.setdefault(signal.id, []).append(
                                    Source(
                                        reader,
                                        binding,
                                        resource,
                                        signal,
                                        d.collector_id,
                                        point.point_name,
                                        point_table_identity(table),
                                    )
                                )
    return OperationGuard(plan, policies, sources)
