"""Exact historic Storage schema from immutable Device/PointTable content pins.

No YAML Repository, recommended PointTable, synthetic file version, or
fallback to a newer mapping is permitted when replaying Kafka data.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from contracts import configuration_pb2 as config_pb
from contracts.scalar_codec import decode_scalar
from core.configuration.iec104_history import historical_point_readable
from core.configuration.semantic_archive import SemanticBinding, SemanticBindingArchive
from core.configuration.semantic_identity import (
    delivery_table,
    device_config_identity,
    point_table_identity,
)
from core.domain import DataType
from core.domain.history_batch import partition
from core.domain.kafka_wire import WideDataLevel, WideIdentity
from core.domain.ordered_record import Route
from core.domain.protocol_types import normalize_protocol_scalar_type
from storage_service.application.config import TypeMapping
from storage_service.application.ingestion_contract import ConfigHistoryUnavailableError
from storage_service.domain.wide_schema import PhysicalPoint, WideSchema
from storage_service.infrastructure.adapters.outbound.metadata_store import MetadataStore


def _project(task: config_pb.FrozenDelivery) -> config_pb.RuntimePointTable:
    """迁移前的全点任务使用原始协议点表。"""
    if task.source_point_group == "all" and task.point_group == "all":
        return task.point_table
    return delivery_table(task.point_table, task.point_group)


class CurrentStorageResolver:
    """Historical schema builder with durable content-based binding ownership."""

    def __init__(
        self,
        directory: Path,
        metadata: MetadataStore,
        *,
        partitions: int = 3,
        type_mapping: TypeMapping | None = None,
    ) -> None:
        self._archive = SemanticBindingArchive(directory)
        self._metadata = metadata
        self._partitions = partitions
        self._type_mapping = type_mapping
        self._routes: dict[str, tuple[Route, ...]] = {}
        self._schemas: dict[tuple[str, WideDataLevel, int, TypeMapping], WideSchema] = {}
        self._pins: dict[str, SemanticBinding] = {}

    def preload_history(self) -> None:
        """服务就绪前验证历史与退役设备绑定，全部成功后才切换目录。"""
        pins = self._pins.copy()
        for farm, device, config_id, table_id in self._metadata.list_device_bindings():
            binding = self._archive.load(config_id, table_id)
            if (binding.device.farm_id, binding.device.device_id) != (farm, device):
                raise ConfigHistoryUnavailableError("historic device binding conflict")
            pins[config_id] = binding
        tasks = []
        for name, raw in self._metadata.list_deliveries().items():
            task = config_pb.FrozenDelivery.FromString(raw)
            if task.delivery_id != name:
                raise ConfigHistoryUnavailableError("历史任务身份冲突")
            tasks.append(task)
        routes = self._compile_routes(tuple(tasks), pins)
        self._pins = pins
        self._routes = routes

    def _compile_routes(
        self, history: tuple[config_pb.FrozenDelivery, ...], pins: dict[str, SemanticBinding]
    ) -> dict[str, tuple[Route, ...]]:
        routes = self._routes.copy()
        for task in history:
            table = _project(task)
            items = tuple(
                Route(
                    WideIdentity(
                        d.farm_id,
                        device_config_identity(d, table),
                        d.device_id,
                        WideDataLevel(task.data_level),
                    ),
                    task.collector_id,
                    task.collector_task_id,
                    partition(d.farm_id, d.device_id, self._partitions),
                )
                for d in task.devices
            )
            if not items or any(
                r.identity.device_config_id not in pins or r.identity.wind_farm_id != task.farm_id
                for r in items
            ):
                raise ConfigHistoryUnavailableError("冻结分发引用未登记的设备")
            if self._type_mapping is not None:
                for route in items:
                    identity = route.identity
                    key = (
                        identity.device_config_id,
                        identity.data_level,
                        65536,
                        self._type_mapping,
                    )
                    if key not in self._schemas:
                        self._schemas[key] = self.physical_schema(
                            pins[identity.device_config_id].point_table,
                            identity.data_level,
                            self._type_mapping,
                            65536,
                        )
            if routes.setdefault(task.delivery_id, items) != items:
                raise ValueError("历史分发定义冲突")
        return routes

    @property
    def archive(self) -> SemanticBindingArchive:
        """Expose exact semantic archive for native TDengine backup only."""
        return self._archive

    @staticmethod
    def validate_current(
        devices: Any,
        tables: Any,
        allowed_farms: frozenset[str],
        history: tuple[config_pb.FrozenDelivery, ...] = (),
    ) -> tuple[tuple[config_pb.RuntimeDevice, config_pb.RuntimePointTable], ...]:
        """Validate the complete candidate before any immutable pin is written."""
        catalog = {table.table_name: table for table in tables}
        if len(catalog) != len(tables):
            raise ValueError("duplicate Storage PointTable identity")
        result: list[tuple[config_pb.RuntimeDevice, config_pb.RuntimePointTable]] = []
        for device in devices:
            if device.farm_id not in allowed_farms:
                raise ValueError("Storage Device is not bound to an enabled Farm")
            table = catalog.get(device.point_table_name)
            if table is None or table.protocol != device.protocol:
                raise ValueError("Storage Device lacks its authoritative PointTable")
            point_table_identity(table)
            device_config_identity(device, table)
            result.append((device, table))
        for task in history:
            if task.farm_id not in allowed_farms or not task.delivery_id or not task.devices:
                raise ValueError("Storage 分发缺少设备、授权或任务")
            table = _project(task)
            for d in task.devices:
                if d.farm_id != task.farm_id:
                    raise ValueError("跨场设备索引")
                device_config_identity(d, table)
                result.append((d, table))
        return tuple(result)

    def pin_current(
        self,
        devices: Any,
        tables: Any,
        allowed_farms: frozenset[str],
        history: tuple[config_pb.FrozenDelivery, ...] = (),
    ) -> None:
        """Add only validated immutable bindings; never replace historical IDs."""
        bindings = self.validate_current(devices, tables, allowed_farms, history)
        pins = self._pins.copy()
        for device, table in bindings:
            binding = self._archive.pin(device, table)
            self._metadata.register_semantic_binding(binding)
            pins[binding.device_config_id] = binding
        routes = self._compile_routes(history, pins)
        self._metadata.register_deliveries(
            {t.delivery_id: t.SerializeToString(deterministic=True) for t in history}
        )
        self._pins = pins
        self._routes = routes

    @property
    def routes(self) -> dict[str, tuple[Route, ...]]:
        return self._routes

    def _binding(self, identity: WideIdentity) -> SemanticBinding:
        """Require an exact registered historical source device and hash."""
        binding = self._pins.get(identity.device_config_id)
        if binding is None or (
            binding.device.device_id != identity.device_id
            or binding.device.farm_id != identity.wind_farm_id
        ):
            raise ConfigHistoryUnavailableError("historical semantic pin is not registered")
        return binding

    @staticmethod
    def _address(point: config_pb.RuntimePoint) -> dict[str, Any]:
        return {item.column: decode_scalar(item.value) for item in point.protocol_address_fields}

    @staticmethod
    def _width(point: config_pb.RuntimePoint, kind: WideDataLevel) -> int:
        address = CurrentStorageResolver._address(point)
        if kind is WideDataLevel.RAW:
            if point.protocol == "modbus":
                count = address.get("count")
                value = count * 2 if type(count) is int else None
            elif point.protocol == "ads":
                value = address.get("size")
            else:
                value = address.get("raw_max_bytes")
        else:
            value = address.get("max_length", address.get("size"))
        if type(value) is not int or not 0 < value <= 16374:
            raise ConfigHistoryUnavailableError(
                "historical physical point width is unavailable or out of range"
            )
        return value

    async def resolve_wide_schema(
        self, record: WideIdentity, *, type_mapping: TypeMapping, max_row_bytes: int
    ) -> WideSchema:
        binding = self._binding(record)
        key = (
            binding.device_config_id,
            record.data_level,
            max_row_bytes,
            type_mapping,
        )
        cached = self._schemas.get(key)
        if cached is not None:
            return cached
        schema = self.physical_schema(
            binding.point_table, record.data_level, type_mapping, max_row_bytes
        )
        self._schemas[key] = schema
        return schema

    @classmethod
    def physical_schema(
        cls,
        table: config_pb.RuntimePointTable,
        level: WideDataLevel,
        type_mapping: TypeMapping,
        max_row_bytes: int,
    ) -> WideSchema:
        """按冻结点表推导物理列，供写入与独立只读查询定位同一历史表。"""
        mapping = type_mapping.model_dump()
        points: list[PhysicalPoint] = []
        unique: set[str] = set()
        for point in table.points:
            if not historical_point_readable(table.protocol, point):
                continue
            # Kafka keeps the immutable source point_id at every level.
            # BUSINESS adds business_point_id as point metadata, not as the
            # physical source column identity.
            logical_name = point.point_name
            if level is WideDataLevel.BUSINESS:
                scalar = DataType(point.dtype)
            else:
                scalar = normalize_protocol_scalar_type(table.protocol, point.raw_dtype)
            if logical_name in unique or not logical_name:
                raise ConfigHistoryUnavailableError("duplicate historical physical point")
            unique.add(logical_name)
            if level is WideDataLevel.RAW:
                sql_type = f"VARBINARY({cls._width(point, WideDataLevel.RAW)})"
            else:
                dtype = "string" if scalar.value == "str" else scalar.value
                sql_type = str(mapping[dtype])
                if sql_type in ("VARCHAR", "VARBINARY"):
                    sql_type += f"({cls._width(point, level)})"
            points.append(PhysicalPoint(logical_name, sql_type))
        return WideSchema.build(
            point_table_id=point_table_identity(table),
            data_level=level,
            points=tuple(points),
            max_row_bytes=max_row_bytes,
        )

    def wide_device_type(self, identity: WideIdentity) -> str:
        return self._binding(identity).device.device_type

    def list_wide_identities(
        self,
        *,
        wind_farm_id: str,
        device_ids: tuple[str, ...],
        point_table_id: str,
        device_type: str,
        data_level: WideDataLevel,
    ) -> tuple[WideIdentity, ...]:
        if not wind_farm_id or len(set(device_ids)) != len(device_ids):
            raise ValueError("invalid grouped history device selector")
        items: list[WideIdentity] = []
        for farm, device_id, config_id, table_id in self._metadata.list_device_bindings():
            if farm != wind_farm_id:
                continue
            if device_ids and device_id not in device_ids:
                continue
            if point_table_id and point_table_id != table_id:
                continue
            identity = WideIdentity(farm, config_id, device_id, data_level)
            binding = self._binding(identity)
            if device_type and binding.device.device_type != device_type:
                continue
            items.append(identity)
        return tuple(sorted(items, key=lambda item: (item.device_id, item.device_config_id)))

    def _historical_table(self, point_table_id: str) -> config_pb.RuntimePointTable:
        if self._metadata.list_semantic_pins().get(point_table_id) != point_table_id[3:]:
            raise ConfigHistoryUnavailableError("unknown historic PointTable identity")
        for _farm, _device, config_id, table_id in self._metadata.list_device_bindings():
            if table_id != point_table_id:
                continue
            try:
                binding = self._archive.load(config_id, point_table_id)
            except (OSError, ValueError) as exc:
                raise ConfigHistoryUnavailableError("semantic archive missing") from exc
            return binding.point_table
        raise ConfigHistoryUnavailableError("historical PointTable is not retained")

    async def get_wide_column_metadata(
        self,
        *,
        point_table_id: str,
        physical_point_id: str,
        data_level: WideDataLevel,
    ) -> tuple[str, str, str, str]:
        table = self._historical_table(point_table_id)
        matches = [
            p
            for p in table.points
            if p.point_name == physical_point_id and historical_point_readable(table.protocol, p)
        ]
        if len(matches) != 1:
            raise ConfigHistoryUnavailableError("ambiguous historical physical column")
        point = matches[0]
        if data_level is WideDataLevel.RAW:
            dtype, unit = "bytes", ""
        elif data_level is WideDataLevel.PROTOCOL:
            dtype, unit = point.raw_dtype, point.raw_unit
        else:
            dtype, unit = point.dtype, point.business_unit
        return point.point_name, point.business_point_name, dtype, unit

    async def get_wide_unit(
        self,
        *,
        point_table_id: str,
        point_id: str,
        data_level: WideDataLevel,
    ) -> str:
        return (
            await self.get_wide_column_metadata(
                point_table_id=point_table_id,
                physical_point_id=point_id,
                data_level=data_level,
            )
        )[3]
