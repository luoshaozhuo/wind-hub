"""Translate the typed Collector runtime DTO into protocol acquisition plans."""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime

from collector.application.acquisition import AcquisitionPlan, DevicePlan
from collector.application.batch_builder import BatchBuilder
from contracts import configuration_pb2 as pb
from core.configuration.iec104_history import historical_point_readable
from core.configuration.semantic_identity import (
    device_config_identity,
    point_table_identity,
)
from core.domain import (
    BusinessPointId,
    ConnectionEndpoint,
    DataType,
    Device,
    DeviceGroupId,
    DeviceId,
    DeviceModelId,
    Point,
    PointAccess,
    PointTable,
    PointTableId,
    Protocol,
    Quantity,
    Unit,
)


def _scalar(field: pb.ScalarField) -> str | int | float | bool:
    name = field.value.WhichOneof("kind")
    if name is None or name == "bytes_value":
        raise ValueError("unsupported or missing protocol scalar field")
    value: str | int | float | bool = getattr(field.value, name)
    return value


def _iec104_monitoring(entry: pb.RuntimePoint) -> bool:
    """Apply the shared historical monitoring-column contract."""
    return historical_point_readable("iec104", entry)


def _points(table: pb.RuntimePointTable, selected_group: str) -> PointTable:
    points: dict[str, Point] = {}
    business_names: set[str] = set()
    for entry in table.points:
        if table.protocol == "iec104" and not _iec104_monitoring(entry):
            continue
        if selected_group not in ("all", "") and selected_group not in entry.point_groups:
            continue
        if entry.point_name in points:
            raise ValueError("duplicate protocol point identity in selected table")
        if entry.business_point_name in business_names:
            raise ValueError("duplicate business point mapping in selected table")
        business_names.add(entry.business_point_name)
        if not entry.raw_unit or not entry.raw_quantity:
            raise ValueError("point is missing source unit or quantity")
        points[entry.point_name] = Point(
            point_id=entry.point_name,
            business_point_id=BusinessPointId(entry.business_point_name),
            source_unit=Unit(
                unit_id=entry.raw_unit,
                symbol=entry.raw_unit_symbol,
                quantity=Quantity(entry.raw_quantity),
                scale_to_base=entry.raw_scale_to_base,
                offset_to_base=entry.raw_offset_to_base,
            ),
            access=PointAccess.READ,
            scale=entry.scale,
            offset=entry.offset,
            point_groups=tuple(entry.point_groups),
            ext={
                **{item.column: _scalar(item) for item in entry.protocol_address_fields},
                **({"data_type": entry.raw_dtype} if table.protocol in {"ads", "modbus"} else {}),
            },
        )
    if not points:
        raise ValueError("Collector Task has no points in the selected PointGroup")
    return PointTable(
        point_table_id=PointTableId(table.table_name),
        protocol=Protocol(table.protocol),
        points=points,
    )


def collector_plan(response: pb.ServiceRuntimeConfigResponse) -> AcquisitionPlan:
    """Return a complete plan without touching any running device or NATS connection."""
    if response.WhichOneof("config") != "collector":
        raise ValueError("expected CollectorRuntimeConfig")
    config = response.collector
    if not config.HasField("service") or not config.HasField("farm"):
        raise ValueError("Collector service or Farm is missing")
    if config.service.farm_id != config.farm.farm_id:
        raise ValueError("Collector Service and Farm identity mismatch")
    if not config.broker.enabled and any(task.effective_enabled for task in config.tasks):
        raise ValueError("enabled Collector requires an enabled NATS Broker")
    tables = {table.table_name: table for table in config.point_tables}
    tasks = defaultdict(list)
    task_ids: set[str] = set()
    for task in config.tasks:
        if task.id in task_ids:
            raise ValueError("duplicate Collector Task identity")
        task_ids.add(task.id)
        if task.collector_id != config.service.service_id:
            raise ValueError("Collector Task references a different Service")
        if task.interval_ms <= 0:
            raise ValueError("Collector Task requires a positive interval")
        tasks[task.device_group].append(task)
    parameters = {field.column: _scalar(field) for field in config.service_parameters.fields}
    devices: list[DevicePlan] = []
    for item in config.devices:
        if item.farm_id != config.farm.farm_id:
            raise ValueError("Collector Device references another Farm")
        matches = tasks.get(item.group, [])
        if (
            sum(t.effective_enabled and t.model_id == item.model_id for t in matches if t.model_id)
            > 1
        ):
            raise ValueError(f"设备 {item.device_id} 重复采集")
        if not matches:
            continue
        for task in matches:
            if task.model_id and (task.model_id != item.model_id or not task.effective_enabled):
                continue
            requires_ack = (
                task.requires_ack
                if task.model_id
                else parameters.get("delivery_mode") == "reliable"
            )
            point_table = tables.get(item.point_table_name)
            if point_table is None:
                raise ValueError("Device model refers to an unknown PointTable")
            if item.protocol != point_table.protocol:
                raise ValueError("Device and PointTable protocol mismatch")
            options = {field.column: _scalar(field) for field in item.protocol_parameters}
            device = Device(
                device_id=DeviceId(item.device_id),
                device_model_id=DeviceModelId(item.model_id),
                endpoint=ConnectionEndpoint(item.ip, item.port),
                protocol_options=options,
                name=None,
                device_group_ids=(DeviceGroupId(item.group),),
                enabled=bool(item.enabled),
            )
            readable_table = _points(point_table, task.point_group)
            if requires_ack:
                expected = sum(
                    point_table.protocol != "iec104" or _iec104_monitoring(point)
                    for point in point_table.points
                )
                if len(readable_table.points) != expected:
                    raise ValueError("Reliable wide rows require the complete readable PointTable")
            devices.append(
                DevicePlan(
                    device=device,
                    point_table=readable_table,
                    interval=task.interval_ms / 1000.0,
                    desired_state=("START" if task.effective_enabled and item.enabled else "STOP"),
                    mode=(
                        ("poll" if requires_ack else "listen")
                        if item.protocol == "iec104"
                        else "subscribe"
                        if (
                            item.protocol == "ads"
                            and options.get("notification_trigger") in {"cyclic", "on_change"}
                        )
                        else "poll"
                    ),
                    device_type=item.device_type,
                    point_table_id=point_table_identity(point_table),
                    task_id=task.id,
                    device_config_id=device_config_identity(item, point_table),
                    data_types={
                        point.point_name: DataType(point.dtype).value
                        for point in point_table.points
                        if (
                            task.point_group in ("all", "")
                            or task.point_group in point.point_groups
                        )
                        and (point_table.protocol != "iec104" or _iec104_monitoring(point))
                    },
                )
            )
    # 只有已发布的活动归属才能生成采集器，停用的候选任务不能绕过发布直接启动。
    keys = [str(item.device.device_id) for item in devices]
    if len(keys) != len(set(keys)):
        raise ValueError("Collector cannot assign one Device to multiple Tasks")
    confirmed = frozenset(
        t.id
        for t in config.tasks
        if t.requires_ack or parameters.get("delivery_mode") == "reliable"
    )
    if any(plan.mode != "poll" and plan.task_id in confirmed for plan in devices):
        raise ValueError(
            "Reliable Collector requires synchronized polling; "
            "subscribe/listen tasks must use realtime"
        )
    if confirmed or "delivery_mode" not in parameters:
        builder = BatchBuilder(
            site_id=config.farm.farm_id,
            collector_id=config.service.service_id,
            delivery="reliable",
            confirmed_tasks=confirmed if "delivery_mode" not in parameters else None,
            max_staleness_ms=int(parameters.get("max_staleness_ms", 500)),
            max_samples_per_batch=int(parameters["max_samples_per_batch"]),
            max_batch_bytes=int(parameters["max_batch_bytes"]),
        )
        # Check every configured worker, including STOP: a later StartTask
        # must not activate an impossible wide-row plan. Encode an actual
        # all-NOT_COLLECTED row with the exact immutable identities to
        # establish a minimum byte requirement. Variable payloads remain
        # subject to the live all-or-nothing BatchBuilder guard.
        at = datetime.now(UTC)
        for planned in devices:
            try:
                builder.pack(
                    str(planned.device.device_id),
                    (),
                    device_type=planned.device_type,
                    point_table_id=planned.point_table_id,
                    task_id=planned.task_id,
                    device_config_id=planned.device_config_id,
                    sample_time=at,
                    expected_point_ids=tuple(planned.point_table.points),
                )
            except ValueError as exc:
                raise ValueError(
                    f"Reliable wide row for {planned.device.device_id} cannot fit "
                    "the configured sample/byte limits"
                ) from exc
    return AcquisitionPlan(
        site_id=config.farm.farm_id,
        devices=tuple(devices),
        read_timeout=float(parameters["read_timeout_s"]),
        connect_timeout=float(parameters["connect_timeout_s"]),
        watchdog_interval=float(parameters["watchdog_interval_s"]),
        shutdown_timeout=float(parameters["shutdown_timeout_s"]),
        health_timeout=float(parameters["health_timeout_s"]),
    )
