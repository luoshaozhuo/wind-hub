"""Validate the typed Commander command-routing closure before admitting control.

Configuration owns Task/Device/PointTable relationships. Commander remains the
authority for fencing, execution, unknown results, and its durable audit journal.
No local YAML configuration or implicit network target is consulted here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from contracts.scalar_codec import decode_scalar
from core.infrastructure.runtime_config import CurrentRuntimeConfig


@dataclass(frozen=True, slots=True)
class CommanderPoint:
    """One commandable point with its protocol addressing and engineering type."""

    point_name: str
    business_point_name: str
    raw_dtype: str
    business_dtype: str
    raw_unit: str
    business_unit: str
    address: tuple[tuple[str, Any], ...]


@dataclass(frozen=True, slots=True)
class CommanderRoute:
    """设备协议路由，端点来自当前设备配置。"""

    task_id: str
    device_id: str
    protocol: str
    enabled: bool
    points: tuple[CommanderPoint, ...]


@dataclass(frozen=True, slots=True)
class CommanderPlan:
    """Complete service-level control and audit configuration."""

    service_id: str
    farm_id: str
    config_hash: str
    bind_address: str
    settings: tuple[tuple[str, Any], ...]
    routes: tuple[CommanderRoute, ...]


def commander_plan(source: CurrentRuntimeConfig) -> CommanderPlan:
    """Fail closed on unresolved, cross-Farm, or ambiguous control routes."""
    response = source.config
    if response.WhichOneof("config") != "commander":
        raise ValueError("Commander runtime DTO expected")
    dto = response.commander
    if dto.service.service_id != response.service_id or dto.service.farm_id != dto.farm.farm_id:
        raise ValueError("Commander identity or Farm mismatch")
    devices = {device.device_id: device for device in dto.devices}
    tables = {table.table_name: table for table in dto.point_tables}
    if len(devices) != len(dto.devices) or len(tables) != len(dto.point_tables):
        raise ValueError("Commander routing closure has duplicate identities")
    routes = []
    used_devices: set[str] = set()
    for task in dto.tasks:
        if task.commander_id != response.service_id or (
            task.effective_enabled and task.device_id in used_devices
        ):
            raise ValueError("Commander Task has incorrect ownership or duplicate device")
        if task.effective_enabled:
            used_devices.add(task.device_id)
        device = devices.get(task.device_id)
        if device is None or device.farm_id != dto.farm.farm_id:
            raise ValueError("Commander device or Farm mismatch")
        if task.effective_enabled and (not device.enabled or not task.control_points):
            raise ValueError("active control requires enabled device and authorized points")
        if any(kind not in {"continuous", "discrete"} for kind in task.control_points.values()):
            raise ValueError("invalid control point type")
        table = tables.get(device.point_table_name)
        if table is None or table.protocol != device.protocol:
            raise ValueError("Commander Device has invalid PointTable binding")
        names: set[str] = set()
        business: set[str] = set()
        points = []
        for point in table.points:
            if point.point_name in names or point.business_point_name in business:
                raise ValueError("duplicate control point mapping")
            names.add(point.point_name)
            business.add(point.business_point_name)
            addresses = tuple(
                sorted(
                    (field.column, decode_scalar(field.value))
                    for field in point.protocol_address_fields
                )
            )
            points.append(
                CommanderPoint(
                    point_name=point.point_name,
                    business_point_name=point.business_point_name,
                    raw_dtype=point.raw_dtype,
                    business_dtype=point.dtype,
                    raw_unit=point.raw_unit,
                    business_unit=point.business_unit,
                    address=addresses,
                )
            )
        if not set(task.control_points).issubset(names):
            raise ValueError("unknown control point")
        if task.effective_enabled and not points:
            raise ValueError("enabled Commander route has no configured points")
        routes.append(
            CommanderRoute(
                task_id=task.id,
                device_id=task.device_id,
                protocol=device.protocol,
                enabled=bool(task.effective_enabled and device.enabled),
                points=tuple(points),
            )
        )
    settings = tuple(
        sorted(
            (field.column, decode_scalar(field.value)) for field in dto.service_parameters.fields
        )
    )
    return CommanderPlan(
        service_id=response.service_id,
        farm_id=dto.farm.farm_id,
        config_hash=source.config_hash,
        bind_address=f"{dto.service.bind_host}:{dto.service.port}",
        settings=settings,
        routes=tuple(routes),
    )
