"""Resolve current Configuration resource objects into immutable Core Domain."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from contracts import configuration_pb2 as pb
from contracts.scalar_codec import decode_scalar
from core.configuration.shared_snapshot import SharedDomainSnapshot
from core.domain import (
    BusinessPoint,
    BusinessPointId,
    ConnectionEndpoint,
    DataType,
    Device,
    DeviceGroup,
    DeviceGroupId,
    DeviceId,
    DeviceModel,
    DeviceModelId,
    DeviceType,
    DeviceTypeId,
    Point,
    PointAccess,
    PointTable,
    PointTableId,
    Protocol,
    Quantity,
    Site,
    Unit,
    UnitCatalog,
)


def _values(fields: Any) -> dict[str, Any]:
    return {field.column: decode_scalar(field.value) for field in fields}


def _writable(protocol: str, address: dict[str, Any]) -> bool:
    """Allow writes only where protocol functions have explicit write semantics."""
    if protocol == "modbus":
        return address.get("register_type") in {"coil", "holding"}
    if protocol == "iec104":
        return str(address.get("type", "")).startswith("C_")
    if protocol == "ads":
        # ADS symbol handles support read/write; the fixed SQLite extension
        # has no independent writable flag. A valid symbol is mandatory.
        symbol = address.get("symbol")
        return isinstance(symbol, str) and bool(symbol.strip())
    return False


def _unit(
    unit_id: str,
    symbol: str,
    quantity: str,
    scale_to_base: float,
    offset_to_base: float,
) -> Unit:
    return Unit(
        unit_id=unit_id,
        symbol=symbol,
        quantity=Quantity(quantity),
        scale_to_base=scale_to_base,
        offset_to_base=offset_to_base,
    )


def build_runtime_domain(
    *,
    farm_id: str,
    revision: str,
    devices_source: Sequence[pb.RuntimeDevice],
    point_tables_source: Sequence[pb.RuntimePointTable],
    enabled_ids: frozenset[str],
) -> SharedDomainSnapshot:
    """Construct immutable Core Domain from the current typed resource closure."""
    unit_index: dict[str, Unit] = {}
    business: dict[BusinessPointId, BusinessPoint] = {}
    tables: dict[PointTableId, PointTable] = {}
    for table in point_tables_source:
        if table.protocol not in {"ads", "modbus", "iec104"}:
            raise ValueError("unsupported PointTable protocol")
        identity = PointTableId(table.table_name)
        if identity in tables:
            raise ValueError("duplicate PointTable")
        points: dict[str, Point] = {}
        for point in table.points:
            if point.protocol != table.protocol:
                raise ValueError("Point protocol differs from enclosing PointTable")
            if point.point_name in points:
                raise ValueError("duplicate point identity in PointTable")
            raw_unit = _unit(
                point.raw_unit,
                point.raw_unit_symbol,
                point.raw_quantity,
                point.raw_scale_to_base,
                point.raw_offset_to_base,
            )
            business_unit = _unit(
                point.business_unit,
                point.business_unit_symbol,
                point.business_quantity,
                point.business_scale_to_base,
                point.business_offset_to_base,
            )
            for unit in (raw_unit, business_unit):
                prior = unit_index.setdefault(unit.unit_id, unit)
                if prior != unit:
                    raise ValueError("conflicting canonical Unit metadata")
            business_id = BusinessPointId(point.business_point_name)
            value = BusinessPoint(
                business_point_id=business_id,
                data_type=DataType(point.dtype),
                standard_unit=business_unit,
            )
            previous = business.setdefault(business_id, value)
            if previous != value:
                raise ValueError("conflicting BusinessPoint definitions")
            address = _values(point.protocol_address_fields)
            if table.protocol in {"modbus", "ads"}:
                address["data_type"] = point.raw_dtype
            points[point.point_name] = Point(
                point_id=point.point_name,
                business_point_id=business_id,
                source_unit=raw_unit,
                access=(
                    PointAccess.READ_WRITE
                    if _writable(point.protocol, address)
                    else PointAccess.READ
                ),
                scale=point.scale,
                offset=point.offset,
                ext=address,
                point_groups=tuple(point.point_groups),
            )
        tables[identity] = PointTable(
            point_table_id=identity,
            protocol=Protocol(table.protocol),
            points=points,
        )
    types: dict[DeviceTypeId, DeviceType] = {}
    models: dict[DeviceModelId, DeviceModel] = {}
    groups: dict[DeviceGroupId, DeviceGroup] = {}
    devices: dict[DeviceId, Device] = {}
    for item in devices_source:
        if item.farm_id != farm_id or item.device_id in devices:
            raise ValueError("duplicate Device or cross-Farm reference")
        type_id = DeviceTypeId(item.device_type)
        types.setdefault(type_id, DeviceType(type_id, item.device_type))
        model_id = DeviceModelId(item.model_id)
        point_table = tables.get(PointTableId(item.point_table_name))
        if point_table is None:
            raise ValueError("DeviceModel PointTable was not supplied")
        if item.protocol != point_table.protocol.name:
            raise ValueError("Device protocol differs from referenced PointTable")
        model = DeviceModel(
            device_model_id=model_id,
            device_type_id=type_id,
            point_table_id=PointTableId(item.point_table_name),
        )
        if model_id in models and models[model_id] != model:
            raise ValueError("conflicting DeviceModel reference")
        models[model_id] = model
        group_id = DeviceGroupId(item.group)
        groups.setdefault(group_id, DeviceGroup(group_id, item.group))
        devices[DeviceId(item.device_id)] = Device(
            device_id=DeviceId(item.device_id),
            device_model_id=model_id,
            endpoint=ConnectionEndpoint(item.ip, item.port),
            protocol_options=_values(item.protocol_parameters),
            device_group_ids=(group_id,),
            enabled=bool(item.enabled and item.device_id in enabled_ids),
        )
    if not enabled_ids.issubset(devices):
        raise ValueError("enabled device ID not supplied by this Farm closure")
    base_units: dict[str, str] = {}
    for unit in unit_index.values():
        if not unit.is_base_transform:
            continue
        quantity_id = unit.quantity.quantity_id
        prior_base = base_units.setdefault(quantity_id, unit.unit_id)
        if prior_base != unit.unit_id:
            raise ValueError("conflicting base units for the same Quantity")
    # RuntimePoint transports referenced units only; absent base units are not synthesized.
    catalog = UnitCatalog(units=unit_index, base_units=base_units)
    return SharedDomainSnapshot(
        site=Site(
            site_id=farm_id,
            name=farm_id,
            devices=devices,
        ),
        device_types=types,
        device_models=models,
        device_groups=groups,
        point_tables=tables,
        units=catalog,
        business_points=business,
        revision=revision,
    )
