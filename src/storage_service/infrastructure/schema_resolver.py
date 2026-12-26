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
from core.domain.kafka_wire import WideDataLevel, WideIdentity
from core.domain.protocol_types import normalize_protocol_scalar_type
from storage_service.application.config import TypeMapping
from storage_service.application.ingestion_contract import ConfigHistoryUnavailableError
from storage_service.domain.wide_schema import PhysicalPoint, WideSchema
from storage_service.infrastructure.adapters.outbound.metadata_store import MetadataStore


class CurrentStorageResolver:
    """Historical schema builder with durable content-based binding ownership."""

    def __init__(self, directory: Path, metadata: MetadataStore) -> None:
        self._archive = SemanticBindingArchive(directory)
        self._metadata = metadata
        self._schemas: dict[tuple[str, WideDataLevel, int, str], WideSchema] = {}

    @property
    def archive(self) -> SemanticBindingArchive:
        """Expose exact semantic archive for native TDengine backup only."""
        return self._archive

    @staticmethod
    def validate_current(
        devices: Any,
        tables: Any,
        allowed_farms: frozenset[str],
        projections: tuple[config_pb.StorageProjection, ...] = (),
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
        indexed = {d.device_id: (d, t) for d, t in result}
        for projection in projections:
            if projection.device_id not in indexed or not projection.delivery_id:
                raise ValueError("Storage 分发投影缺少设备或任务")
            d, t = indexed[projection.device_id]
            projected = delivery_table(t, projection.point_group)
            if projected is not t:
                result.append((d, projected))
        return tuple(result)

    def pin_current(
        self,
        devices: Any,
        tables: Any,
        allowed_farms: frozenset[str],
        projections: tuple[config_pb.StorageProjection, ...] = (),
    ) -> None:
        """Add only validated immutable bindings; never replace historical IDs."""
        bindings = self.validate_current(devices, tables, allowed_farms, projections)
        for device, table in bindings:
            binding = self._archive.pin(device, table)
            self._metadata.register_semantic_binding(binding)

    def _binding(self, identity: WideIdentity) -> SemanticBinding:
        """Require an exact registered historical source device and hash."""
        try:
            binding = self._archive.load_device(identity.device_config_id)
        except (OSError, ValueError) as exc:
            raise ConfigHistoryUnavailableError(
                "exact historical Device semantic archive not available"
            ) from exc
        if (
            binding.device.device_id != identity.device_id
            or binding.device.farm_id != identity.wind_farm_id
        ):
            raise ConfigHistoryUnavailableError("historical Device/Farm identity mismatch")
        if not self._metadata.has_device_binding(
            identity.wind_farm_id,
            identity.device_id,
            identity.device_config_id,
            binding.point_table_id,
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
            type_mapping.model_dump_json(),
        )
        cached = self._schemas.get(key)
        if cached is not None:
            return cached
        schema = self.physical_schema(
            binding.point_table, record.data_level, type_mapping, max_row_bytes
        )
        if len(self._schemas) > 512:
            self._schemas.clear()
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
