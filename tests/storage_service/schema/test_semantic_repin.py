"""S-2: immutable historical pins survive an additive RuntimeConfig re-pin."""

from __future__ import annotations

from pathlib import Path

import pytest

from contracts import configuration_pb2 as pb
from core.configuration.semantic_identity import device_config_identity, point_table_identity
from core.domain.kafka_wire import WideDataLevel
from storage_service.infrastructure.adapters.outbound.metadata_store import MetadataStore
from storage_service.infrastructure.schema_resolver import CurrentStorageResolver


def _source(*, point_name: str) -> tuple[pb.RuntimeDevice, pb.RuntimePointTable]:
    table = pb.RuntimePointTable(table_name="modbus-turbine", protocol="modbus")
    table.points.add(
        point_name=point_name,
        protocol=table.protocol,
        raw_dtype="float64",
        dtype="float64",
        business_point_name=f"business_{point_name}",
    )
    device = pb.RuntimeDevice(
        device_id="WT01",
        farm_id="farm-a",
        model_id="turbine-model",
        point_table_name=table.table_name,
        protocol=table.protocol,
        device_type="wind_turbine",
        enabled=True,
    )
    return device, table


def test_repin_retains_old_and_new_semantic_device_versions(tmp_path: Path) -> None:
    old_device, old_table = _source(point_name="power")
    new_device, new_table = _source(point_name="reactive_power")
    assert point_table_identity(old_table) != point_table_identity(new_table)
    old_id = device_config_identity(old_device, old_table)
    new_id = device_config_identity(new_device, new_table)
    assert old_id != new_id

    with MetadataStore(tmp_path / "metadata.sqlite3") as store:
        resolver = CurrentStorageResolver(tmp_path / "semantic-bindings", store)
        resolver.pin_current((old_device,), (old_table,), frozenset({"farm-a"}))
        old_binding = resolver.archive.load_device(old_id)
        resolver.pin_current((new_device,), (new_table,), frozenset({"farm-a"}))
        assert resolver.archive.load_device(old_id) == old_binding
        assert resolver.archive.load_device(new_id).point_table_id == point_table_identity(
            new_table
        )
        bindings = store.list_device_bindings()
        assert ("farm-a", "WT01", old_id, point_table_identity(old_table)) in bindings
        assert ("farm-a", "WT01", new_id, point_table_identity(new_table)) in bindings
        assert len(bindings) == 2

    # 关闭连接并重新创建解析器，交替 pin，不能依靠原进程缓存。
    for device, table in ((new_device, new_table), (old_device, old_table)):
        with MetadataStore(tmp_path / "metadata.sqlite3") as reopened:
            cold = CurrentStorageResolver(tmp_path / "semantic-bindings", reopened)
            cold.preload_history()
            cold.pin_current((device,), (table,), frozenset({"farm-a"}))
            assert set(reopened.list_device_bindings()) == set(bindings)
            for version, expected_table in ((old_id, old_table), (new_id, new_table)):
                selected = cold.list_wide_identities(
                    wind_farm_id="farm-a",
                    device_ids=("WT01",),
                    point_table_id=point_table_identity(expected_table),
                    device_type="wind_turbine",
                    data_level=WideDataLevel.PROTOCOL,
                )
                assert [item.device_config_id for item in selected] == [version]
                assert cold.archive.load_device(version).point_table == expected_table


def test_invalid_candidate_does_not_partially_pin_valid_devices(tmp_path: Path) -> None:
    valid_device, valid_table = _source(point_name="power")
    broken_device, broken_table = _source(point_name="temperature")
    broken_table.table_name = "modbus-temperature"
    broken_device.point_table_name = broken_table.table_name
    broken_device.protocol = "ads"
    with MetadataStore(tmp_path / "metadata.sqlite3") as store:
        resolver = CurrentStorageResolver(tmp_path / "semantic-bindings", store)
        with pytest.raises(ValueError, match="PointTable"):
            resolver.pin_current(
                (valid_device, broken_device),
                (valid_table, broken_table),
                frozenset({"farm-a"}),
            )
        assert store.list_semantic_pins() == {}
        assert store.list_device_bindings() == ()
        assert not (tmp_path / "semantic-bindings").exists()


def test_repin_does_not_allow_other_farm_or_duplicate_table(tmp_path: Path) -> None:
    device, table = _source(point_name="power")
    with MetadataStore(tmp_path / "metadata.sqlite3") as store:
        resolver = CurrentStorageResolver(tmp_path / "semantic-bindings", store)
        with pytest.raises(ValueError, match="enabled Farm"):
            resolver.pin_current((device,), (table,), frozenset({"farm-b"}))
        with pytest.raises(ValueError, match="duplicate"):
            resolver.pin_current((device,), (table, table), frozenset({"farm-a"}))
        assert store.list_device_bindings() == ()
