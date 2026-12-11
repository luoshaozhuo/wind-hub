"""FIND-O: Storage wide schema must match IEC104 monitoring-only GI source."""

from __future__ import annotations

from pathlib import Path

import pytest

from contracts import configuration_pb2 as pb
from core.configuration.semantic_identity import device_config_identity, point_table_identity
from storage_service.application.config import TypeMapping
from storage_service.application.ingestion_contract import ConfigHistoryUnavailableError
from storage_service.domain.wide_record import WideDataLevel, WideIdentity
from storage_service.infrastructure.adapters.outbound.metadata_store import MetadataStore
from storage_service.infrastructure.schema_resolver import CurrentStorageResolver

pytestmark = [pytest.mark.module, pytest.mark.functional]


def _type_mapping() -> TypeMapping:
    return TypeMapping(
        bool="BOOL",
        int8="TINYINT",
        uint8="TINYINT UNSIGNED",
        int16="SMALLINT",
        uint16="SMALLINT UNSIGNED",
        int32="INT",
        uint32="INT UNSIGNED",
        int64="BIGINT",
        uint64="BIGINT UNSIGNED",
        float32="FLOAT",
        float64="DOUBLE",
        string="VARCHAR",
        bytes="VARBINARY",
    )


def _stock_table() -> tuple[pb.RuntimeDevice, pb.RuntimePointTable]:
    table = pb.RuntimePointTable(table_name="stock-iec104", protocol="iec104")
    for name, dtype, kind in (
        ("power", "int32", "M_ME_NB_1"),
        ("running", "bool", "M_SP_NA_1"),
        ("frequency", "float32", "M_ME_NC_1"),
        ("setpoint", "float32", "C_SE_NC_1"),
    ):
        point = table.points.add(
            point_name=name,
            protocol="iec104",
            raw_dtype=dtype,
            dtype=dtype,
            business_point_name=name + "_business",
        )
        point.point_groups.append("all")
        field = point.protocol_address_fields.add()
        field.column = "type"
        field.value.string_value = kind
    device = pb.RuntimeDevice(
        device_id="WTG_I104_SIM",
        farm_id="simulation",
        model_id="wtg-model",
        point_table_name=table.table_name,
        protocol="iec104",
        device_type="turbine",
        enabled=True,
    )
    return device, table


async def test_storage_uses_monitoring_columns_with_full_point_table_identity(
    tmp_path: Path,
) -> None:
    device, table = _stock_table()
    full_table_id = point_table_identity(table)
    full_device_id = device_config_identity(device, table)
    with MetadataStore(tmp_path / "metadata.sqlite3") as store:
        resolver = CurrentStorageResolver(tmp_path / "semantic-bindings", store)
        resolver.pin_current((device,), (table,), frozenset({"simulation"}))
        schema = await resolver.resolve_wide_schema(
            WideIdentity("simulation", full_device_id, device.device_id, WideDataLevel.PROTOCOL),
            type_mapping=_type_mapping(),
            max_row_bytes=65536,
        )
        assert schema.point_table_id == full_table_id
        assert schema.point_ids == ("frequency", "power", "running")
        assert "setpoint" not in schema.point_ids
        retained = resolver.archive.load_device(full_device_id).point_table.points
        assert {point.point_name for point in retained} == {
            "frequency",
            "power",
            "running",
            "setpoint",
        }
        with pytest.raises(ConfigHistoryUnavailableError, match="historical physical column"):
            await resolver.get_wide_column_metadata(
                point_table_id=full_table_id,
                physical_point_id="setpoint",
                data_level=WideDataLevel.PROTOCOL,
            )
