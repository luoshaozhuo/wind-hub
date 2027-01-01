"""Collector 直写 Redis，Sink 禁止再取得相同分发的写权限。"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from contracts import configuration_pb2 as config_pb
from contracts.redis_frame import install
from contracts.sample_batch import SampleBatch, SampleItem
from core.application.runtime_config_model import ConfigSource
from core.configuration.semantic_identity import (
    device_config_identity,
    point_table_identity,
)
from sink_service.infrastructure.realtime_runtime import CurrentSinkRealtime
from tests.support.redis_client import parse_address

pytestmark = [
    pytest.mark.module,
    pytest.mark.functional,
    pytest.mark.real_service,
    pytest.mark.docker,
]


@pytest.fixture(autouse=True)
def isolate_catalog():
    install(())
    yield
    install(())


def _config(redis_address: str, nats_url: str) -> config_pb.ServiceRuntimeConfigResponse:
    response = config_pb.ServiceRuntimeConfigResponse(
        service_type=config_pb.SERVICE_SINK,
        service_id="sink-main",
        config_hash="a" * 64,
    )
    dto = response.sink
    dto.service.service_id = "sink-main"
    dto.service.hostname = "sink"
    dto.service.bind_host = "0.0.0.0"
    dto.service.port = 50053
    dto.service.enabled = True
    dto.service.farm_id = "farm-a"
    dto.farm.farm_id = "farm-a"
    dto.farm.enabled = True
    dto.broker.id = "broker-1"
    dto.broker.hostname = "127.0.0.1"
    dto.broker.port = int(nats_url.rsplit(":", 1)[-1])
    dto.broker.enabled = True

    host, port = parse_address(redis_address)
    target = dto.targets.add()
    target.id = "redis-main"
    target.target_type = "redis"
    target.hostname = host
    target.port = port
    target.enabled = True
    for column, value in (
        ("key_prefix", "wind-hub"),
        ("write_timeout_ms", 2000),
        ("max_safe_inflight", 4),
        ("supports_concurrent_write", 1),
        ("db_index", 0),
    ):
        entry = target.target_parameters.add()
        entry.column = column
        if isinstance(value, int):
            entry.value.sint64_value = value
        else:
            entry.value.string_value = value

    numeric = {
        "metrics_window_ms": 60_000,
        "max_active_rpcs": 8,
        "max_samples_per_batch": 500,
        "max_batch_bytes": 1_048_576,
        "max_pending_points": 10_000,
        "max_reconnect_interval_ms": 5_000,
        "max_inflight_global": 8,
        "max_inflight_per_sink": 4,
    }
    textual = {"reliable_subject": "wh.hist.batch"}
    for column, value in numeric.items():
        entry = dto.service_parameters.fields.add()
        entry.column = column
        entry.value.sint64_value = value
    for column, value in textual.items():
        entry = dto.service_parameters.fields.add()
        entry.column = column
        entry.value.string_value = value

    delivery = dto.deliveries.add()
    delivery.id = "delivery-rt"
    delivery.collector_task_id = "task-1"
    delivery.model_id = "model-1"
    delivery.source_point_group = "acquisition"
    delivery.sink_service_id = "sink-main"
    delivery.collector_id = "collector-rt"
    delivery.sink_id = "redis-main"
    delivery.device_group = "group-a"
    delivery.point_group = "all"
    delivery.data_level = "protocol"
    delivery.delivery_mode = "realtime"
    delivery.enabled = True
    delivery.effective_enabled = True
    for column, value in (
        ("policy", "periodic"),
        ("sampling_multiplier", 1),
        ("source_interval_ms", 1000),
    ):
        option = delivery.delivery_parameters.add()
        option.column = column
        if isinstance(value, int):
            option.value.sint64_value = value
        else:
            option.value.string_value = value

    device = dto.devices.add()
    device.device_id = "device-1"
    device.farm_id = "farm-a"
    device.group = "group-a"
    device.enabled = True
    device.device_type = "turbine"
    device.model_id = "model-1"
    device.ip = "127.0.0.1"
    device.port = 502
    device.protocol = "modbus"
    device.point_table_name = "pt-1"

    table = dto.point_tables.add()
    table.table_name = "pt-1"
    table.protocol = "modbus"
    point = table.points.add()
    point.point_name = "p1"
    point.business_point_name = "bp1"
    point.dtype = "float64"
    point.raw_unit = "watt"
    point.protocol = "modbus"
    point.raw_dtype = "float64"
    point.raw_unit_symbol = "W"
    point.business_unit = "kilowatt"
    point.business_unit_symbol = "kW"
    point.business_scale_to_base = 1000.0
    point.business_quantity = point.raw_quantity = "active_power"
    point.raw_scale_to_base = 1.0
    point.scale = 2.0
    point.offset = 16.0
    point.point_groups.extend(("all", "acquisition"))
    return response


def _batch(response: config_pb.ServiceRuntimeConfigResponse) -> SampleBatch:
    table = response.sink.point_tables[0]
    device = response.sink.devices[0]
    now = datetime.now(UTC)
    return SampleBatch(
        batch_id="batch-real-link",
        mode="realtime",
        wind_farm_id="farm-a",
        collector_id="collector-rt",
        task_id="task-1",
        device_type="turbine",
        device_id="device-1",
        point_table_id=point_table_identity(table),
        device_config_id=device_config_identity(device, table),
        sample_time=now,
        publish_time=now,
        samples=(
            SampleItem(
                point_id="p1",
                sample_id="s-real-link",
                value=42.0,
                raw_payload_hex="4045000000000000",
                quality="good",
                sample_time=now,
                source_time=now,
                max_staleness_ms=60_000,
            ),
        ),
    )


def test_sink_excludes_redis_from_execution():
    config = _config("127.0.0.1:6379", "nats://127.0.0.1:4222")
    runtime = CurrentSinkRealtime(ConfigSource(config.config_hash, config))
    assert not runtime._engines and not runtime._writers and not runtime._plan.deliveries


@pytest.mark.asyncio
async def test_supervised_stop_reload_and_diagnose_preserve_delivery_ownership(
    nats_service: str, redis_service: str, tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """在真实子进程与 Modbus 出口验证启停、诊断和代次切换。"""
    import asyncio
    import struct

    from pymodbus.client import AsyncModbusTcpClient

    from contracts.redis_frame import Block, Frame, Layout
    from core.configuration.redis_layout import definition
    from core.infrastructure.redis_wire import _redis_command
    from sink_service.infrastructure.runtime import SinkRuntime
    from tests.sink_service.modbus.modbus_dto import UNIT, modbus_sink_source
    from tests.support.process import free_port

    monkeypatch.setenv("WIND_HUB_SINK_SEMANTICS_DIR", str(tmp_path))
    delivery = "delivery-rt"

    def source(version: str):
        cfg = _config(redis_service, nats_service)
        cfg.config_hash = version * 64
        target = modbus_sink_source(port=free_port()).config.sink.targets[0]
        cfg.sink.targets.add().CopyFrom(cfg.sink.targets[0])
        cfg.sink.deliveries.add().CopyFrom(cfg.sink.deliveries[0])
        cfg.sink.deliveries[-1].id = "source-redis"
        cfg.sink.targets[0].CopyFrom(target)
        cfg.sink.deliveries[0].sink_id = target.id
        return ConfigSource(config_hash=cfg.config_hash, config=cfg)

    runtime = SinkRuntime(source("a"))
    reader, writer = await asyncio.open_connection(*parse_address(redis_service))

    async def wait_state(state: str) -> None:
        async with asyncio.timeout(15):
            while runtime.actual_state(delivery) != state:
                await asyncio.sleep(0.05)

    async def publish(value: float) -> None:
        batch = _batch(runtime.source.config)
        from contracts.scalar_codec import decode_scalar

        source = runtime.source.config.sink
        prefix = next(
            str(decode_scalar(p.value))
            for p in source.targets[1].target_parameters
            if p.column == "key_prefix"
        )
        d = definition(
            "task-1",
            "farm-a",
            "collector-rt",
            "task-1",
            "device-1",
            source.point_tables[0],
            "acquisition",
            "all",
            "protocol",
        )
        layout = Layout(d)
        at = int(batch.sample_time.timestamp() * 1000000)
        frame = Frame(
            d.task,
            d.farm,
            d.collector,
            d.task,
            d.device,
            d.table,
            d.level,
            (),
            Block(layout.schema, (value,), at, at, at // 1000 + 500, None),
        )
        writer.write(
            _redis_command(
                "SET", frame.key(prefix), layout.encode(frame), "PXAT", str(at // 1000 + 500)
            )
        )
        assert await reader.readline() == b"+OK\r\n"

    async def verify(value: float) -> None:
        port = runtime.source.config.sink.targets[0].port
        client = AsyncModbusTcpClient("127.0.0.1", port=port, timeout=2)
        assert await client.connect()
        try:
            async with asyncio.timeout(5):
                while True:
                    result = await client.read_holding_registers(0, count=2, device_id=UNIT)
                    assert not result.isError()
                    if list(result.registers) == list(
                        struct.unpack(">HH", struct.pack(">f", value))
                    ):
                        return
                    await asyncio.sleep(0.03)
        finally:
            client.close()

    try:
        await runtime.start()
        await wait_state("RUNNING")
        assert set(runtime._children) == {"realtime", "reliable"}
        old = tuple(runtime._children.values())
        pids = {child.process.pid for child in old}
        await publish(41.0)
        await verify(41.0)
        report = await runtime.diagnose(delivery)
        assert report["source_redis"]["status"] == "PASS"
        assert report[f"delivery.{delivery}"]["status"] == "NOT_RUN"
        await verify(41.0)
        assert await runtime.set_delivery(delivery, start=False) == "STOPPED"
        await wait_state("STOPPED")
        await publish(51.0)
        child = runtime._children["realtime"]
        async with asyncio.timeout(8):
            for _ in range(2):
                before = child.status
                while child.status is before:
                    await asyncio.sleep(0.05)
                assert runtime.desired_state(delivery) == "STOP"
                assert child.status[delivery]["state"] == "STOPPED"
        await runtime.apply_configuration(source("b"))
        assert runtime.plan.config_hash == "b" * 64
        assert all(child.connection.closed for child in old)
        assert set(runtime._children) == {"realtime", "reliable"}
        assert pids.isdisjoint(child.process.pid for child in runtime._children.values())
        assert all(child.generation == "b" * 64 for child in runtime._children.values())
        await wait_state("STOPPED")
        assert runtime.desired_state(delivery) == "STOP"
        await runtime.set_delivery(delivery, start=True)
        await wait_state("RUNNING")
        await publish(61.0)
        await verify(61.0)
    finally:
        await runtime.stop()
        writer.close()
        await writer.wait_closed()
