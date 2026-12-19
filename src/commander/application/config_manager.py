"""Commander authoritative typed configuration manager.

The command journal, execution queue and fencing remain owned by CommanderService.
This adapter replaces the YAML SharedDocuments source, not the command state
machine. Unknown point write permissions are denied explicitly.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from commander.application.settings import ServiceSettings
from commander.domain.command import CommandSpec
from contracts.scalar_codec import decode_scalar
from core.application.protocol_contract import ProtocolWrite
from core.configuration.shared_snapshot import SharedDomainSnapshot
from core.configuration.typed_domain import build_runtime_domain
from core.domain import (
    ConnectionEndpoint,
    DeviceId,
    PointAccess,
    PointTable,
    convert_value,
)
from core.domain.point import raw_write_value
from core.infrastructure.runtime_config import CurrentRuntimeConfig, runtime_kind


def build_commander_snapshot(source: CurrentRuntimeConfig) -> SharedDomainSnapshot:
    """Build one authorized Commander view of the current typed Domain."""
    response = source.config
    if runtime_kind(source) != "commander":
        raise ValueError("Commander runtime configuration expected")
    dto = response.commander
    return build_runtime_domain(
        farm_id=dto.farm.farm_id,
        revision=source.config_hash,
        devices_source=dto.devices,
        point_tables_source=dto.point_tables,
        enabled_ids=frozenset(task.device_id for task in dto.tasks if task.effective_enabled),
    )


@dataclass(frozen=True, slots=True)
class ReloadReport:
    revision: str
    changed: tuple[str, ...]
    unchanged: tuple[str, ...]
    blocked: tuple[str, ...]
    restart_required: bool


class CurrentCommanderConfigManager:
    """Single active Snapshot; Reload is managed by the generic service boundary."""

    def __init__(
        self,
        source: CurrentRuntimeConfig,
        settings: ServiceSettings,
    ) -> None:
        self._source = source
        self._settings = settings
        self._snapshot: SharedDomainSnapshot | None = None
        self._routes = {
            route.device_id: route
            for route in source.config.commander.tasks
            if route.effective_enabled
        }
        # ADS 的冻结点表只有符号地址，无单点写权限标记。
        # 必须另外由当前 G2 控制映射限定可执行点，不能把测量点一并授权。
        gateways = {task.id: task for task in source.config.commander.gateway_tasks}
        devices = {device.device_id: device for device in source.config.commander.devices}
        self._ads_control_points: dict[str, frozenset[str]] = {}
        for device_id, route in self._routes.items():
            device = devices.get(device_id)
            if device is None or device.protocol != "ads":
                continue
            gateway = gateways.get(route.gateway_task_id)
            if gateway is None:
                raise ValueError("ADS Commander route lacks a Gateway control Task")
            controls = [
                decode_scalar(field.value)
                for field in gateway.control_parameters
                if field.column == "control"
            ]
            if len(controls) != 1 or not isinstance(controls[0], str):
                raise ValueError("ADS Gateway control mapping is missing")
            try:
                config = json.loads(controls[0])
            except json.JSONDecodeError as exc:
                raise ValueError("ADS Gateway control mapping is malformed") from exc
            if not isinstance(config, dict) or config.get("enabled") is not True:
                raise ValueError("ADS Gateway control mapping is disabled")
            mappings = config.get("mappings")
            if (
                not isinstance(mappings, list)
                or not mappings
                or any(
                    not isinstance(mapping, dict)
                    or not isinstance(mapping.get("target_point_id"), str)
                    or not mapping["target_point_id"].strip()
                    for mapping in mappings
                )
            ):
                raise ValueError("ADS Gateway control targets are invalid")
            self._ads_control_points[device_id] = frozenset(
                mapping["target_point_id"] for mapping in mappings
            )

    def start(self) -> ServiceSettings:
        if self._snapshot is not None:
            raise RuntimeError("Commander configuration already initialized")
        self._snapshot = build_commander_snapshot(self._source)
        for device_id in self._routes:
            if DeviceId(device_id) not in self._snapshot.site.devices:
                raise ValueError("Commander route refers to missing Device")
        return self._settings

    @property
    def active_settings(self) -> ServiceSettings:
        return self._settings

    @property
    def snapshot(self) -> SharedDomainSnapshot:
        if self._snapshot is None:
            raise RuntimeError("Commander configuration was not initialized")
        return self._snapshot

    @property
    def revision(self) -> str:
        return self._source.config_hash

    def task_routes(self) -> dict[str, tuple[str, str, bool]]:
        """保留停用任务的身份供查询，启用许可使用配置闭包的有效值。"""
        return {
            task.id: (task.device_id, task.gateway_task_id, task.effective_enabled)
            for task in self._source.config.commander.tasks
        }

    def point_writable(self, device_id: str, point_id: str) -> bool:
        """反映 Commander 真正可下发的活动点位，而非单纯协议 Symbol 可写性。"""
        if device_id not in self._routes:
            return False
        device = self.snapshot.site.devices.get(DeviceId(device_id))
        if device is None or not device.enabled:
            return False
        model = self.snapshot.device_models[device.device_model_id]
        table = self.snapshot.point_tables[model.point_table_id]
        point = table.points.get(point_id)
        if point is None or point.access not in {PointAccess.WRITE, PointAccess.READ_WRITE}:
            return False
        return table.protocol.name != "ads" or point_id in self._ads_control_points.get(
            device_id, frozenset()
        )

    def authorized(self, spec: CommandSpec) -> bool:
        if spec.config_reference != self.revision or not self.point_writable(
            spec.device_id, spec.point_id
        ):
            return False
        device = self.snapshot.site.devices[DeviceId(spec.device_id)]
        model = self.snapshot.device_models[device.device_model_id]
        point = self.snapshot.point_tables[model.point_table_id].points[spec.point_id]
        business = self.snapshot.business_points[point.business_point_id]
        try:
            business.coerce(spec.value)
        except (TypeError, ValueError, OverflowError):
            return False
        return True

    def prepare_write(self, spec: CommandSpec) -> ProtocolWrite:
        if not self.authorized(spec):
            raise PermissionError("not an authorized current-configuration command")
        device = self.snapshot.site.devices[DeviceId(spec.device_id)]
        model = self.snapshot.device_models[device.device_model_id]
        point = self.snapshot.point_tables[model.point_table_id].point(spec.point_id)
        business = self.snapshot.business_points[point.business_point_id]
        typed = business.coerce(spec.value)
        value: Any = typed
        if (
            isinstance(typed, int | float)
            and not isinstance(typed, bool)
            and business.standard_unit != point.source_unit
        ):
            if isinstance(typed, int) and abs(typed) > 2**53:
                raise ValueError("integer unit conversion would lose precision")
            value = convert_value(float(typed), business.standard_unit, point.source_unit)
        return ProtocolWrite(point=spec.point_id, value=raw_write_value(point, value))

    def device_connection(
        self, device_id: str
    ) -> tuple[ConnectionEndpoint, PointTable, dict[str, Any]]:
        raise RuntimeError(
            f"native device control {device_id} is not enabled without external fencing"
        )

    def device_revision(self, device_id: str) -> str | None:
        return self.revision if device_id in self._routes else None

    def blocked_devices(self) -> frozenset[str]:
        return frozenset()

    async def reload(self) -> ReloadReport:
        return ReloadReport(
            revision=self.revision,
            changed=(),
            unchanged=tuple(sorted(self._routes)),
            blocked=(),
            restart_required=True,
        )
