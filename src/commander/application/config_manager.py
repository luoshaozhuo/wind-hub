"""以本地配置快照执行写权限检查和工程量转换。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from commander.application.settings import ServiceSettings
from commander.domain.command import CommandSpec
from core.application.protocol_contract import ProtocolWrite
from core.configuration.shared_snapshot import SharedDomainSnapshot
from core.domain import (
    ConnectionEndpoint,
    DeviceId,
    PointAccess,
    PointTable,
    convert_value,
)
from core.domain.point import BusinessPoint, Point, raw_write_value


@dataclass(frozen=True, slots=True)
class CommanderInput:
    config_hash: str
    snapshot: SharedDomainSnapshot
    tasks: dict[str, tuple[str, str, bool]]
    control_points: dict[str, frozenset[str]]


@dataclass(frozen=True, slots=True)
class ReloadReport:
    revision: str
    changed: tuple[str, ...]
    unchanged: tuple[str, ...]
    blocked: tuple[str, ...]
    restart_required: bool


@dataclass(frozen=True, slots=True)
class _OutputBinding:
    point: Point
    business: BusinessPoint
    convert_units: bool


class CurrentCommanderConfigManager:
    """Single active Snapshot; Reload is managed by the generic service boundary."""

    def __init__(
        self,
        source: CommanderInput,
        settings: ServiceSettings,
    ) -> None:
        self._source = source
        self._settings = settings
        self._snapshot: SharedDomainSnapshot | None = None
        self._routes = frozenset(device for device, _, enabled in source.tasks.values() if enabled)
        self._outputs: dict[tuple[str, str], _OutputBinding] = {}

    def start(self) -> ServiceSettings:
        if self._snapshot is not None:
            raise RuntimeError("Commander configuration already initialized")
        self._snapshot = self._source.snapshot
        for device_id in self._routes:
            if DeviceId(device_id) not in self._snapshot.site.devices:
                raise ValueError("Commander route refers to missing Device")
        outputs: dict[tuple[str, str], _OutputBinding] = {}
        occupied: set[tuple[object, ...]] = set()
        for name in self._routes:
            endpoint, table, options = self.device_connection(name)
            permitted = self._source.control_points.get(name, frozenset())
            for key, point in table.points.items():
                if key not in permitted or point.access not in (
                    PointAccess.WRITE,
                    PointAccess.READ_WRITE,
                ):
                    continue
                ext = point.ext
                address: tuple[object, ...] = (
                    table.protocol.name,
                    endpoint.host.lower(),
                    endpoint.port,
                )
                if table.protocol.name == "modbus":
                    base = int(str(ext["address"]))
                    width = int(str(ext["count"]))
                    if width < 1 or base < 0 or base + width > 65536:
                        raise ValueError("invalid Modbus command range")
                    address += (
                        int(str(ext.get("slave_id", options.get("slave_id", 1)))),
                        ext["register_type"],
                    )
                    slots = {(*address, i) for i in range(base, base + width)}
                elif table.protocol.name == "iec104":
                    slots = {(*address, int(str(ext["ca"])), int(str(ext["ioa"])))}
                elif table.protocol.name == "ads":
                    slots = {
                        (
                            "ads",
                            options.get("target_net_id", endpoint.host),
                            options.get("target_port", endpoint.port),
                            ext["symbol"],
                        )
                    }
                else:
                    raise ValueError("unsupported control protocol")
                if occupied.intersection(slots):
                    raise ValueError("overlapping Commander physical outputs")
                occupied.update(slots)
                business = self.snapshot.business_points[point.business_point_id]
                outputs[name, key] = _OutputBinding(
                    point, business, business.standard_unit != point.source_unit
                )
        self._outputs = outputs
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
        return dict(self._source.tasks)

    def point_writable(self, device_id: str, point_id: str) -> bool:
        """反映 Commander 真正可下发的活动点位，而非单纯协议 Symbol 可写性。"""
        return (device_id, point_id) in self._outputs

    def authorized(self, spec: CommandSpec) -> bool:
        binding = self._outputs.get((spec.device_id, spec.point_id))
        if spec.config_reference != self.revision or binding is None:
            return False
        try:
            binding.business.coerce(spec.value)
        except (TypeError, ValueError, OverflowError):
            return False
        return True

    def prepare_write(self, spec: CommandSpec) -> ProtocolWrite:
        binding = self._outputs.get((spec.device_id, spec.point_id))
        if spec.config_reference != self.revision or binding is None:
            raise PermissionError("not an authorized current-configuration command")
        point, business = binding.point, binding.business
        try:
            typed = business.coerce(spec.value)
        except (TypeError, ValueError, OverflowError) as exc:
            raise PermissionError("invalid command value") from exc
        value: Any = typed
        if isinstance(typed, int | float) and not isinstance(typed, bool) and binding.convert_units:
            if isinstance(typed, int) and abs(typed) > 2**53:
                raise ValueError("integer unit conversion would lose precision")
            value = convert_value(float(typed), business.standard_unit, point.source_unit)
        return ProtocolWrite(point=spec.point_id, value=raw_write_value(point, value))

    def device_connection(
        self, device_id: str
    ) -> tuple[ConnectionEndpoint, PointTable, dict[str, Any]]:
        device = self.snapshot.site.devices[DeviceId(device_id)]
        if not device.enabled or device_id not in self._routes:
            raise PermissionError("inactive device route")
        model = self.snapshot.device_models[device.device_model_id]
        table = self.snapshot.point_tables[model.point_table_id]
        return device.endpoint, table, dict(device.protocol_options)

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
