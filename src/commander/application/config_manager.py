"""Commander authoritative typed configuration manager.

The command journal, execution queue and fencing remain owned by CommanderService.
This adapter replaces the YAML SharedDocuments source, not the command state
machine. Unknown point write permissions are denied explicitly.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from commander.application.settings import ServiceSettings
from commander.domain.command import CommandSpec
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
from core.infrastructure.runtime_config import CurrentRuntimeConfig


def build_commander_snapshot(source: CurrentRuntimeConfig) -> SharedDomainSnapshot:
    """Build one authorized Commander view of the current typed Domain."""
    response = source.config
    if response.WhichOneof("config") != "commander":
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

    def authorized(self, spec: CommandSpec) -> bool:
        if spec.config_reference != self.revision or spec.device_id not in self._routes:
            return False
        device = self.snapshot.site.devices.get(DeviceId(spec.device_id))
        if device is None or not device.enabled:
            return False
        model = self.snapshot.device_models[device.device_model_id]
        point = self.snapshot.point_tables[model.point_table_id].points.get(spec.point_id)
        if point is None or point.access not in {
            PointAccess.WRITE,
            PointAccess.READ_WRITE,
        }:
            return False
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
