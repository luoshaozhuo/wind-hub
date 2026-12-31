"""FIND-O: full historical IEC104 identity with monitoring-only GI columns."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from contracts import configuration_pb2 as pb
from contracts.sample_batch import SampleBatch, SampleItem
from sink_service.domain.value_objects.delivery_definition import DeliveryDefinition
from sink_service.infrastructure.reliable_runtime import (
    CurrentReliableDeliveryRuntime,
    _historical_readable_points,
)

pytestmark = [pytest.mark.module, pytest.mark.functional]


def _table(protocol: str = "iec104") -> pb.RuntimePointTable:
    table = pb.RuntimePointTable(table_name="stock-mixed", protocol=protocol)
    for name, kind, dtype in (
        ("power", "M_ME_NB_1", "int32"),
        ("running", "M_SP_NA_1", "bool"),
        ("frequency", "M_ME_NC_1", "float32"),
        ("setpoint", "C_SE_NC_1", "float32"),
    ):
        point = table.points.add()
        point.point_name = name
        point.raw_dtype = dtype
        point.dtype = dtype
        point.point_groups.extend(("all", "acquisition"))
        field = point.protocol_address_fields.add()
        field.column = "type"
        field.value.string_value = kind
    return table


def _batch() -> SampleBatch:
    stamp = datetime.now(UTC)
    return SampleBatch(
        batch_id="find-o-source-batch",
        mode="reliable",
        wind_farm_id="simulation",
        collector_id="collector",
        task_id="int_i104_reliable",
        device_id="WTG_I104_SIM",
        device_type="turbine",
        point_table_id="pt_" + "a" * 64,
        device_config_id="dev_" + "b" * 64,
        sample_time=stamp,
        publish_time=stamp,
        samples=(
            SampleItem(
                point_id="power",
                sample_id="power-sample",
                value=1938,
                quality="good",
                sample_time=stamp,
            ),
            SampleItem(
                point_id="running",
                sample_id="running-sample",
                value=True,
                quality="good",
                sample_time=stamp,
            ),
            SampleItem(
                point_id="frequency",
                sample_id="frequency-sample",
                value=None,
                quality="bad",
                sample_time=stamp,
            ),
        ),
    )


def _runtime(table: pb.RuntimePointTable) -> CurrentReliableDeliveryRuntime:
    device = pb.RuntimeDevice(device_id="WTG_I104_SIM", farm_id="simulation", device_type="turbine")
    binding = SimpleNamespace(device=device, point_table=table)
    runtime = object.__new__(CurrentReliableDeliveryRuntime)
    runtime._archive = SimpleNamespace(load=lambda *_args: binding)  # type: ignore[assignment]
    runtime._definition = DeliveryDefinition(
        delivery_id="delivery-rel", sink_id="target", channel="reliable", desired_state="START"
    )
    runtime._data_level = "protocol"
    runtime._columns = {}
    runtime._selector = {"point_group": "all", "collector_task_id": "collect"}
    runtime._batch_bytes = 131072
    runtime._indices = {"WTG_I104_SIM": 0}
    runtime._sources = {}
    runtime._preload(_batch().device_config_id, _batch().point_table_id)
    return runtime


def test_monitoring_projection_excludes_control_but_retains_full_table() -> None:
    table = _table()
    original = tuple(point.point_name for point in table.points)
    assert _historical_readable_points(table) == frozenset({"power", "running", "frequency"})
    assert tuple(point.point_name for point in table.points) == original
    assert "setpoint" in original


def test_non_iec104_table_keeps_all_physical_columns() -> None:
    assert _historical_readable_points(_table("modbus")) == frozenset(
        {"power", "running", "frequency", "setpoint"}
    )


async def test_stock_mixed_iec104_gi_batch_encodes_real_kafka_wide_row() -> None:
    batch = _batch()
    payloads = await _runtime(_table())._encode_kafka_wide(batch, batch.samples)
    assert len(payloads) == 1
    from tests.support.kafka_wire import decoded

    record = decoded(payloads[0], batch, delivery="delivery-rel")
    assert record.identity.device_config_id == batch.device_config_id
    names = sorted(_historical_readable_points(_table()))
    assert names == ["frequency", "power", "running"]
    values, quality = record.values(len(names))
    assert quality[0] == "bad" and values[0] is None
    assert values[1:] == tuple(p.value for p in batch.samples[:2])
    with pytest.raises(ValueError):
        record.values(4)


async def test_missing_monitoring_point_remains_invalid() -> None:
    batch = _batch()
    partial = batch.model_copy(update={"samples": batch.samples[:2]})
    with pytest.raises(ValueError, match="missing historical physical columns"):
        await _runtime(_table())._encode_kafka_wide(partial, partial.samples)


def test_conflicting_iec104_asdu_declarations_are_rejected() -> None:
    table = _table()
    field = table.points[0].protocol_address_fields.add()
    field.column = "type_id"
    field.value.string_value = "C_SE_NC_1"
    with pytest.raises(ValueError, match="conflicting ASDU"):
        _historical_readable_points(table)


async def test_preload_frozen_columns_and_revalidate_on_reload() -> None:
    batch = _batch()
    runtime = _runtime(_table())
    first = await runtime._encode_kafka_wide(batch, batch.samples)
    plan = next(iter(runtime._columns.values()))
    samples = (batch.samples[0].model_copy(update={"value": 41}), *batch.samples[1:])
    second = await runtime._encode_kafka_wide(
        batch.model_copy(update={"samples": samples}), samples
    )
    assert second != first
    assert next(iter(runtime._columns.values())) is plan

    def missing(*_args: str) -> None:
        raise FileNotFoundError

    runtime._archive = SimpleNamespace(load=missing)  # type: ignore[assignment]
    assert await runtime._encode_kafka_wide(batch, batch.samples) == first
    with pytest.raises(ValueError, match="historical semantic binding"):
        runtime._preload(batch.device_config_id, batch.point_table_id)
