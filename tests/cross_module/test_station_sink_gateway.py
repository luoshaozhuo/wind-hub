"""用独立数据库验证实时出口的源范围、目标租约及异名映射。"""

import asyncio
import json
import secrets
import socket
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pymodbus.client import AsyncModbusTcpClient

from collector.application.telemetry import CollectorTelemetry
from collector.infrastructure.adapters.outbound.dispatch import Limits
from collector.infrastructure.adapters.outbound.redis_sender import RedisSender
from configuration_service.infrastructure.persistence.sqlite_repository import ConfigurationReader
from contracts import configuration_pb2 as pb
from contracts.redis_frame import Block, Frame
from core.application.runtime_config_model import ConfigSource
from core.domain.target_conversion import target_value
from core.infrastructure.redis_wire import _redis_command
from data_generator.application.physical_engine import PhysicalEngine
from data_generator.application.settings import generator_settings
from data_generator.infrastructure.runtime_config import generator_plan, generator_shared_domain
from industrial_gateway.infrastructure.adapters.inbound.modbus.codec import decode_registers
from industrial_gateway.infrastructure.redis_input import GatewayInput
from industrial_gateway.infrastructure.runtime import GatewayRuntime
from industrial_gateway.infrastructure.runtime_config import build_gateway_runtime
from scripts.deployment.station_bundle import build

pytestmark = [
    pytest.mark.cross_module,
    pytest.mark.functional,
    pytest.mark.network,
    pytest.mark.real_service,
]


@pytest.mark.asyncio
async def test_gateway_delivery(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, redis_service: str
) -> None:
    monkeypatch.setenv("WIND_HUB_GATEWAY_SINK_TOKEN", secrets.token_hex(32))
    build(tmp_path / "out", count=30, simulate_remote=True)
    reader = ConfigurationReader(tmp_path / "out/candidate/dcems/configuration.sqlite3")
    gd = reader.get_runtime_config(pb.SERVICE_GATEWAY, "gateway-g1")
    config = build_gateway_runtime(ConfigSource(gd.config_hash, gd))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        modbus_port = sock.getsockname()[1]
    station = config.servers["g1-GRID_SIM01"]
    settings = station.settings.model_copy(
        update={"listen_host": "127.0.0.1", "listen_port": modbus_port}
    )
    gateway = GatewayRuntime(
        replace(
            config, servers={**config.servers, "g1-GRID_SIM01": replace(station, settings=settings)}
        )
    )
    dto = reader.get_runtime_config(pb.SERVICE_DATA_GENERATOR, "data-generator")
    source = ConfigSource(dto.config_hash, dto)
    plan = generator_plan(source)
    gen = generator_settings(plan, generator_shared_domain(source, plan))
    model = PhysicalEngine(next(iter(gen.scenarios.values())))
    for i in range(1, 31):
        model.set_inputs(
            f"WTG_SIM{i:02d}",
            {"active_power_setpoint": i * 10000, "reactive_power_setpoint": -i * 1000},
        )
    values = model.advance(0.05, 1360)
    collector = reader.get_runtime_config(pb.SERVICE_COLLECTOR, "collector")
    sender = RedisSender(
        collector, collector.collector.redis_targets[0], Limits(), CollectorTelemetry()
    )
    slots = {(slot.layout.d.task, slot.layout.d.device): slot.layout for slot in sender.slots}
    host, port = redis_service.rsplit(":", 1)
    prefix = secrets.token_hex(12)
    r, w = await asyncio.open_connection(host, int(port))
    listener = gateway.instances["g1-GRID_SIM01"].protocol_server
    assert listener is not None

    try:
        await listener.start()
        try:
            count = 0
            for item in sorted(
                gd.gateway.inputs, key=lambda v: v.mapping.delivery_id, reverse=True
            ):
                expected_device = item.mapping.delivery_id.removeprefix("g1-")
                turbine = expected_device.startswith("WTG")
                item.redis.hostname = host
                item.redis.port = int(port)
                for param in item.redis.target_parameters:
                    if param.column == "key_prefix":
                        param.value.string_value = prefix
                source = GatewayInput(gateway, item, gd.config_hash)
                routes = json.loads(item.target_mappings)
                if turbine:
                    assert len(source.keys) == 43
                    assert len(source.targets) == 49
                    assert {v["source_device_id"] for v in routes} == {expected_device}
                try:
                    for device in {v["source_device_id"] for v in routes}:
                        layout = slots[item.mapping.collector_task_id, device]
                        d = layout.d
                        at = int(datetime.now(UTC).timestamp() * 1e6)
                        raw = tuple(values[device, key] for key in d.fields.names)
                        frame = Frame(
                            d.task,
                            d.farm,
                            d.collector,
                            d.task,
                            device,
                            d.table,
                            d.level,
                            (),
                            Block(layout.schema, raw, at, at, at // 1000 + 500, None),
                        )
                        w.write(
                            _redis_command(
                                "SET",
                                frame.key(prefix),
                                layout.encode(frame),
                                "PXAT",
                                str(at // 1000 + 500),
                            )
                        )
                        assert await r.readline() == b"+OK\r\n"
                    await source.poll()
                finally:
                    source.reader.close()
                store = source.store
                for route, (_, name, op, unit) in zip(routes, source.targets, strict=True):
                    value = values[route["source_device_id"], route["source_point_id"]]
                    assert store.read(name).value == pytest.approx(target_value(value, op, unit))
                    count += 1
                if turbine:
                    index = int(expected_device[-2:])
                    assert store.read("emsActPowerMaxSetFeedback").value == index * 10
                    assert store.read("emsReactPowerMaxSetFeedback").value == -index
            assert count == 30 * 49 + 14
            client = AsyncModbusTcpClient("127.0.0.1", port=modbus_port)
            try:
                assert await client.connect()
                reg = next(r for r in station.registers if r.point_id == "freReactDst")
                reply = await client.read_holding_registers(reg.address, count=2, device_id=1)
                assert not reply.isError()
                assert decode_registers(reg, reply.registers) == -2400
            finally:
                client.close()
        finally:
            await listener.stop()
    finally:
        w.close()
        await w.wait_closed()


@pytest.mark.parametrize(
    "field,bad", [("source_device_id", "FAST01"), ("source_point_id", "missing")]
)
def test_invalid_source(tmp_path: Path, field: str, bad: str) -> None:
    build(tmp_path / "out", count=1)
    reader = ConfigurationReader(tmp_path / "out/candidate/dcems/configuration.sqlite3")
    gd = reader.get_runtime_config(pb.SERVICE_GATEWAY, "gateway-g1")
    gateway = GatewayRuntime(build_gateway_runtime(ConfigSource(gd.config_hash, gd)))
    task = next(t for t in gd.gateway.inputs if t.mapping.delivery_id == "g1-WTG_SIM01")
    routes = json.loads(task.target_mappings)
    routes[0][field] = bad
    task.target_mappings = json.dumps(routes)
    with pytest.raises(ValueError, match="未授权"):
        GatewayInput(gateway, task, gd.config_hash)
