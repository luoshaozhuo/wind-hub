"""Runtime DTO -> physical Modbus writer wiring and contract enforcement."""

from __future__ import annotations

import struct
from dataclasses import replace

import pytest
from pymodbus.client import AsyncModbusTcpClient

from core.configuration.semantic_identity import point_table_identity
from sink_service.infrastructure.adapters.outbound.gateway import GatewayOutput
from sink_service.infrastructure.adapters.outbound.realtime_adapters import ModbusOutput
from sink_service.infrastructure.realtime_runtime import CurrentSinkRealtime
from tests.industrial_gateway.protocol_helpers import free_port
from tests.sink_service.modbus.modbus_dto import (
    UNIT,
    field,
    modbus_sink_source,
    sample,
)

pytestmark = [pytest.mark.module, pytest.mark.functional, pytest.mark.modbus]


def _single_writer(runtime: CurrentSinkRealtime) -> ModbusOutput:
    managed = runtime._writers["modbus-view"]
    writer = managed._writer
    assert isinstance(writer, ModbusOutput)
    return writer


async def test_modbus_delivery_from_runtime_dto_starts_a_real_server() -> None:
    port = free_port()
    runtime = CurrentSinkRealtime(modbus_sink_source(port=port))
    writer = _single_writer(runtime)
    assert writer._address == ("127.0.0.1", port)
    assert writer._context._unit_id == UNIT
    assert writer._image._value_start == 0
    assert writer._image._quality_start == 100
    assert list(writer._image._positions) == [
        ("simulation", "collector", "wtg-1", "p1"),
        ("simulation", "collector", "wtg-1", "p2"),
    ]
    await writer.open()
    try:
        client = AsyncModbusTcpClient("127.0.0.1", port=port, timeout=5)
        assert await client.connect()
        try:
            outcome = await writer.write_batch((sample("p1", -12.5),))
            assert outcome.delivered == (0,)
            response = await client.read_holding_registers(0, count=2, device_id=UNIT)
            assert not response.isError(), response
            assert list(response.registers) == list(  # type: ignore[attr-defined]
                struct.unpack(">HH", struct.pack(">f", -12.5))
            )
        finally:
            client.close()
    finally:
        await writer.close()


def test_shared_target_writer_is_constructed_once_across_deliveries() -> None:
    port = free_port()
    runtime = CurrentSinkRealtime(modbus_sink_source(port=port, delivery_count=2))
    assert len(runtime._engines) == 2
    assert set(runtime._writers) == {"modbus-view"}
    first = runtime._target_writer("modbus-view")
    second = runtime._target_writer("modbus-view")
    assert first is second


@pytest.mark.parametrize(
    ("column", "value"),
    [
        ("value_encoding", "float32_le"),
        ("quality_encoding", "inline"),
        ("quality_codes", '{"good": 0, "bad": 2, "uncertain": 1}'),
    ],
)
def test_modbus_target_rejects_wire_contract_violations(column: str, value: str) -> None:
    port = free_port()
    source = modbus_sink_source(port=port)
    parameters = source.config.sink.targets[0].target_parameters
    for entry in parameters:
        if entry.column == column:
            entry.value.CopyFrom(field(column, value).value)
    with pytest.raises(ValueError):
        CurrentSinkRealtime(source)


def test_modbus_target_requires_an_explicit_quality_register_start() -> None:
    port = free_port()
    source = modbus_sink_source(port=port)
    parameters = source.config.sink.targets[0].target_parameters
    kept = [entry for entry in parameters if entry.column != "quality_register_start"]
    del parameters[:]
    parameters.extend(kept)
    with pytest.raises(ValueError, match="quality register start"):
        CurrentSinkRealtime(source)


@pytest.mark.parametrize(
    ("value_start", "quality_start"),
    [
        (0, 1),  # value range 0..3 overlaps quality range 1..2
        (65535, 0),  # value range crosses the 16-bit address boundary
        (0, 65535),  # quality range crosses the 16-bit address boundary
    ],
)
def test_modbus_target_rejects_overlapping_or_out_of_range_registers(
    value_start: int, quality_start: int
) -> None:
    port = free_port()
    source = modbus_sink_source(port=port, value_start=value_start, quality_start=quality_start)
    with pytest.raises(ValueError, match="register ranges are invalid"):
        CurrentSinkRealtime(source)


def test_modbus_target_rejects_a_delivery_without_enabled_source_points() -> None:
    port = free_port()
    source = modbus_sink_source(port=port)
    source.config.sink.deliveries[0].point_group = "never-selected"
    with pytest.raises(ValueError):
        CurrentSinkRealtime(source)


def test_unsupported_realtime_target_type_is_still_rejected() -> None:
    source = modbus_sink_source(port=free_port(), target_type="smtp")
    with pytest.raises(ValueError, match="unsupported realtime target"):
        CurrentSinkRealtime(source)


def test_redis_target_cannot_start_a_sink_writer() -> None:
    source = modbus_sink_source(port=6379, target_type="redis")
    parameters = source.config.sink.targets[0].target_parameters
    del parameters[:]
    parameters.extend(
        [
            field("key_prefix", "test:prefix"),
            field("write_timeout_ms", 1000),
            # inst_sink_ext_redis.db_index NOT NULL DEFAULT 0（Configuration 设计 §15 DDL）
            field("db_index", 0),
        ]
    )
    runtime = CurrentSinkRealtime(source)
    assert not runtime._engines and not runtime._writers
    with pytest.raises(ValueError, match="unsupported realtime target"):
        runtime._target_writer("modbus-view")


def test_gateway_realtime_dispatch_is_unchanged() -> None:
    source = modbus_sink_source(
        port=5020,
        target_type="gateway",
        delivery_options=[
            field("policy", "periodic"),
            field("sampling_multiplier", 1),
            field("source_interval_ms", 1000),
            field(
                "target_mappings",
                '[{"source_device_id": "wtg-1", "source_point_id": "p1", "variable_id": "v1"}]',
            ),
        ],
    )
    parameters = source.config.sink.targets[0].target_parameters
    del parameters[:]
    parameters.extend(
        [
            field("gateway_id", "gateway-g1"),
            field("write_timeout_ms", 1000),
            field("lease_ms", 5000),
            field("max_batch_size", 100),
        ]
    )
    runtime = CurrentSinkRealtime(source)
    writer = runtime._target_writer("modbus-view")._writer
    assert isinstance(writer, GatewayOutput)


def test_reliable_kafka_delivery_parses_unchanged_and_realtime_kafka_is_refused() -> None:
    source = modbus_sink_source(
        port=9092,
        target_type="kafka",
        delivery_mode="reliable",
        delivery_options=[field("sampling_multiplier", 1), field("source_interval_ms", 1000)],
    )
    runtime = CurrentSinkRealtime(source)
    assert runtime._writers == {}
    realtime_on_kafka = modbus_sink_source(port=9092, target_type="kafka")
    with pytest.raises(ValueError, match="transport mode"):
        CurrentSinkRealtime(realtime_on_kafka)


async def test_modbus_register_receives_projected_business_value() -> None:
    port = free_port()
    source = modbus_sink_source(port=port, points=("p1",))
    table = source.config.sink.point_tables[0]
    point = table.points[0]
    point.business_point_name = "active_power"
    point.protocol = "modbus"
    point.raw_dtype = point.dtype = "float64"
    point.raw_unit = "watt"
    point.raw_unit_symbol = "W"
    point.raw_scale_to_base = 1.0
    point.business_unit = "kilowatt"
    point.business_unit_symbol = "kW"
    point.business_scale_to_base = 1000.0
    point.business_quantity = point.raw_quantity = "active_power"
    point.scale = 2.0
    point.offset = 16.0
    source.config.sink.deliveries[0].data_level = "business"
    runtime = CurrentSinkRealtime(source)
    engine = runtime._engines["delivery-0"]
    original = replace(sample("p1", 42.0), point_table_id=point_table_identity(table))
    assert engine.offer(original)
    projected = engine._latest[(original.device_id, "p1")][0]
    writer = _single_writer(runtime)
    await writer.open()
    try:
        assert (await writer.write_batch((projected,))).delivered == (0,)
        client = AsyncModbusTcpClient("127.0.0.1", port=port, timeout=5)
        assert await client.connect()
        try:
            reply = await client.read_holding_registers(0, count=2, device_id=UNIT)
            assert not reply.isError()
            assert list(reply.registers) == list(struct.unpack(">HH", struct.pack(">f", 0.1)))
        finally:
            client.close()
    finally:
        await writer.close()
