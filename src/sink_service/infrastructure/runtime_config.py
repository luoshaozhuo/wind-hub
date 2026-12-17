"""Resolve Sink delivery definitions from one current Configuration transaction."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from contracts import configuration_pb2 as pb
from contracts.scalar_codec import decode_scalar
from core.configuration.typed_domain import build_runtime_domain
from core.domain import DeviceId
from core.infrastructure.runtime_config import CurrentRuntimeConfig
from sink_service.application.business_projection import HistoricalPointTable


def bind_projection(
    device: pb.RuntimeDevice, source: pb.RuntimePointTable, revision: str, table_id: str
) -> HistoricalPointTable:
    """实时与历史路径使用同一套 Core 点表和业务单位定义。"""
    shared = build_runtime_domain(
        farm_id=device.farm_id,
        revision=revision,
        devices_source=[device],
        point_tables_source=[source],
        enabled_ids=frozenset({device.device_id}),
    )
    model = shared.device_models[shared.site.devices[DeviceId(device.device_id)].device_model_id]
    return HistoricalPointTable(
        point_table_id=table_id,
        device_type=device.device_type,
        manifest_sha256=table_id[3:],
        table=shared.point_tables[model.point_table_id],
        business_points=dict(shared.business_points),
    )


@dataclass(frozen=True, slots=True)
class RuntimeDelivery:
    """A stable source/target binding for a single Delivery Task."""

    delivery_id: str
    collector_id: str
    sink_id: str
    target_type: str
    device_group: str
    point_group: str
    data_level: str
    mode: str
    enabled: bool
    options: dict[str, Any]


@dataclass(frozen=True, slots=True)
class RuntimeSinkPlan:
    service_id: str
    farm_id: str
    config_hash: str
    bind_address: str
    broker_address: str
    service_settings: dict[str, Any]
    deliveries: tuple[RuntimeDelivery, ...]


def sink_plan(source: CurrentRuntimeConfig) -> RuntimeSinkPlan:
    """Fail closed on invalid mode, unbound targets and duplicate Task IDs."""
    response = source.config
    if response.WhichOneof("config") != "sink":
        raise ValueError("Sink runtime DTO expected")
    dto = response.sink
    if dto.service.service_id != response.service_id or dto.service.farm_id != dto.farm.farm_id:
        raise ValueError("Sink identity or Farm mismatch")
    if not dto.farm.farm_id or not dto.service.service_id:
        raise ValueError("Sink requires a valid configured Service and Farm")
    if not dto.broker.hostname or not 1 <= dto.broker.port <= 65535:
        raise ValueError("Sink NATS Broker is missing")
    targets = {target.id: target for target in dto.targets}
    if len(targets) != len(dto.targets):
        raise ValueError("duplicate Sink target IDs")
    service_settings = {
        item.column: decode_scalar(item.value) for item in dto.service_parameters.fields
    }
    allowed_levels = {"raw", "protocol", "business"}
    deliveries: list[RuntimeDelivery] = []
    seen: set[str] = set()
    for task in dto.deliveries:
        if task.id in seen or task.sink_service_id != response.service_id:
            raise ValueError("Sink Delivery ID or ownership is invalid")
        seen.add(task.id)
        target = targets.get(task.sink_id)
        if target is None:
            raise ValueError("Sink Delivery target is missing")
        if task.data_level not in allowed_levels:
            raise ValueError("Sink Delivery has an unknown data level")
        if task.data_level == "raw" and target.target_type not in {"kafka", "redis"}:
            raise ValueError("RAW requires a byte-preserving Sink target")
        if task.delivery_mode not in {"realtime", "reliable"}:
            raise ValueError("Sink Delivery has an unknown transport mode")
        if (task.delivery_mode == "reliable" and target.target_type != "kafka") or (
            task.delivery_mode == "realtime" and target.target_type == "kafka"
        ):
            raise ValueError("Sink Delivery target cannot handle its transport mode")
        options = {item.column: decode_scalar(item.value) for item in task.delivery_parameters}
        if task.delivery_mode == "realtime":
            if options.get("policy") not in {
                "periodic",
                "on_change",
                "change_with_heartbeat",
            } or not isinstance(options.get("period_ms"), int):
                raise ValueError("realtime Delivery requires policy and period_ms")
        elif any(options.get(column) is not None for column in ("policy", "period_ms")):
            raise ValueError("reliable Delivery cannot configure realtime gating")
        if task.effective_enabled and not (
            target.enabled and dto.broker.enabled and task.point_group
        ):
            raise ValueError("enabled Delivery depends on disabled or absent resources")
        deliveries.append(
            RuntimeDelivery(
                delivery_id=task.id,
                collector_id=task.collector_id,
                sink_id=task.sink_id,
                target_type=target.target_type,
                device_group=task.device_group,
                point_group=task.point_group,
                data_level=task.data_level,
                mode=task.delivery_mode,
                enabled=bool(
                    task.effective_enabled
                    and target.enabled
                    and dto.service.enabled
                    and dto.farm.enabled
                ),
                options=options,
            )
        )
    return RuntimeSinkPlan(
        service_id=response.service_id,
        farm_id=dto.farm.farm_id,
        config_hash=source.config_hash,
        bind_address=f"{dto.service.bind_host}:{dto.service.port}",
        broker_address=f"{dto.broker.hostname}:{dto.broker.port}",
        service_settings=service_settings,
        deliveries=tuple(deliveries),
    )
