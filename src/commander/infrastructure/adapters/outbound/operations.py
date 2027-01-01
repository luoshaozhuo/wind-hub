"""Resolve reviewed operations against the pinned Commander and Sink snapshots."""

from __future__ import annotations

import asyncio
import math
import os
from dataclasses import dataclass, field
from datetime import UTC, datetime

from commander.domain.command import CommandSpec
from commander.infrastructure.runtime_config import CommanderPlan
from contracts import configuration_pb2 as pb
from contracts.redis_frame import PointView, Result, reference
from contracts.scalar_codec import decode_scalar
from core.configuration.redis_layout import ReadLayouts, definitions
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

    key: str = field(init=False)
    expected: tuple[tuple[str, str], ...] = field(init=False)

    def __post_init__(self) -> None:
        signal = self.signal.signal_spec
        object.__setattr__(
            self,
            "key",
            reference(
                ":".join(
                    (
                        self.resource.resource_spec.key_prefix,
                        self.signal.farm_id,
                        self.collector,
                        self.signal.signal_spec.device_id,
                        self.point,
                    )
                ),
                self.resource.resource_spec.delivery_id,
            ),
        )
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
        object.__setattr__(self, "expected", tuple(expected.items()))

    def parse(self, blob: Result, now: datetime) -> Reading:
        if not blob or not all(_active(p, now) for p in (self.binding, self.resource, self.signal)):
            raise ValueError("missing or expired read authority")
        row = blob
        signal = self.signal.signal_spec
        if (
            not isinstance(row, dict | PointView)
            or not row.get("sample_id")
            or any(row.get(k) != v for k, v in self.expected)
        ):
            raise ValueError("invalid business sample")
        ts = row.stamp if isinstance(row, PointView) else datetime.fromisoformat(row["sample_time"])
        if ts.tzinfo is None or not 0 <= (now - ts).total_seconds() * 1000 <= signal.max_skew_ms:
            raise ValueError("stale or future sample")
        value = row["value"]
        if type(value) not in (bool, int, float) or not math.isfinite(value):
            raise ValueError("invalid sample value")
        return Reading(ts, value)


class OperationGuard:
    def __init__(
        self,
        plan: CommanderPlan,
        policies: dict[str, pb.DomainPolicy],
        sources: dict[str, list[Source]],
    ) -> None:
        self.plan = plan
        self.policies = policies
        self.sources = sources
        self._pairs: dict[tuple[str, str], tuple[str, str]] = {}
        for policy in policies.values():
            if not policy.HasField("operation_spec"):
                continue
            op = policy.operation_spec
            for left in sources.get(op.interlock_id, []):
                for right in sources.get(op.permit_role, []):
                    if left.reader is right.reader:
                        keys = left.key, right.key
                        self._pairs[keys] = keys
                        if left.reader.layouts is not None:
                            left.reader.layouts.bind(keys)

    def close(self) -> None:
        for group in self.sources.values():
            for source in group:
                source.reader.close()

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
        signals = [self.policies[k] for k in (op.output_role, op.interlock_id, op.permit_role)]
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
        output, interlock, permit = (s.signal_spec for s in signals)
        if (
            output.device_id != spec.device_id
            or output.point != point.business_point_name
            or output.unit != point.business_unit
            or len({(s.device_id, s.point) for s in (output, interlock, permit)}) != 3
            or not all(s.max_skew_ms for s in (interlock, permit))
        ):
            raise ValueError("operation point mismatch")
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

    async def check(self, spec: CommandSpec, caller: str) -> None:
        try:
            now = datetime.now(UTC)
            op = self.resolve(spec, caller, now)
            pair = (self.source(op.interlock_id, now), self.source(op.permit_role, now))
            if pair[0].reader is not pair[1].reader:
                raise ValueError("non-atomic interlock sources")
            async with asyncio.timeout(op.timeout_ms / 1000):
                blobs = await pair[0].reader.read_points(self._pairs[(pair[0].key, pair[1].key)])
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
    required = {
        role
        for policy in policies.values()
        if policy.enabled and policy.kind == "operation"
        for role in (policy.operation_spec.interlock_id, policy.operation_spec.permit_role)
    }
    if not required:
        return OperationGuard(plan, policies, sources)
    authorized = {
        (layout.delivery, layout.device, name)
        for layout in definitions(current.config.redis_layouts)
        if layout.farm == plan.farm_id
        for name in layout.fields.names
    }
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
                if reader_id not in readers:
                    reader = RedisReader(
                        f"{target.hostname or target.ip}:{target.port}",
                        db_index=r.db_index,
                        password=password,
                        timeout_s=1,
                    )
                    reader.layouts = ReadLayouts.from_frozen(
                        current.config.redis_layouts, current.config_hash
                    )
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
                        if (d.id, device.device_id, point.point_name) not in authorized:
                            continue
                        if "acquisition" not in point.point_groups or (
                            d.point_group != "all" and d.point_group not in point.point_groups
                        ):
                            continue
                        for signal in policies.values():
                            if signal.id not in required:
                                continue
                            s = signal.signal_spec
                            if (
                                (not binding.inputs or signal.id in binding.inputs)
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
