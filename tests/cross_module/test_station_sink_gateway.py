"""用独立数据库验证实时出口的源范围、目标租约及异名映射。"""

import json
import secrets
import socket
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import grpc
import pytest
from pymodbus.client import AsyncModbusTcpClient

from configuration_service.infrastructure.persistence.sqlite_repository import ConfigurationReader
from contracts import configuration_pb2 as pb
from contracts import industrial_gateway_pb2_grpc as rpc
from contracts.scalar_codec import decode_scalar, encode_scalar
from core.application.runtime_config_model import ConfigSource
from data_generator.application.physical_engine import PhysicalEngine
from data_generator.application.settings import generator_settings
from data_generator.infrastructure.runtime_config import generator_plan, generator_shared_domain
from industrial_gateway.infrastructure.adapters.inbound.grpc.data_server import GatewayGrpcService
from industrial_gateway.infrastructure.adapters.inbound.modbus.codec import decode_registers
from industrial_gateway.infrastructure.runtime import GatewayRuntime
from industrial_gateway.infrastructure.runtime_config import build_gateway_runtime
from scripts.deployment.station_bundle import build
from sink_service.application.delivery_point import DeliveryPoint
from sink_service.infrastructure.realtime_runtime import CurrentSinkRealtime

pytestmark = [
    pytest.mark.cross_module,
    pytest.mark.functional,
    pytest.mark.network,
    pytest.mark.real_service,
]


@pytest.mark.asyncio
async def test_gateway_delivery(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WIND_HUB_GATEWAY_SINK_TOKEN", secrets.token_hex(32))
    monkeypatch.setenv("WIND_HUB_GATEWAY_EXECUTION_DIR", str(tmp_path))
    monkeypatch.delenv("WIND_HUB_GATEWAY_EXECUTION_ID", raising=False)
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
    server = grpc.aio.server()
    rpc.add_IndustrialGatewayServiceServicer_to_server(GatewayGrpcService(gateway), server)
    port = server.add_insecure_port("127.0.0.1:0")
    sd = reader.get_runtime_config(pb.SERVICE_SINK, "sink-main")
    for target in sd.sink.targets:
        if target.target_type == "gateway":
            target.hostname = "127.0.0.1"
            target.port = port
    runtime = CurrentSinkRealtime(ConfigSource(sd.config_hash, sd))
    listener = gateway.instances["g1-GRID_SIM01"].protocol_server
    assert listener is not None
    await server.start()
    try:
        await listener.start()
        try:
            count = 0
            for delivery, engine in sorted(runtime._engines.items(), reverse=True):
                if not delivery.startswith("g1-"):
                    continue
                task = runtime._tasks[delivery]
                sink = task.sink_id
                expected_device = sink.removeprefix("g1-")
                turbine = expected_device.startswith("WTG")
                if turbine:
                    assert len(engine._mappings) == 43
                    assert sum(map(len, engine._mappings.values())) == 49
                now = datetime.now(UTC).replace(microsecond=0)
                for (device, key), value in values.items():
                    if not engine.accepts(device, key):
                        continue
                    if turbine:
                        assert device == expected_device
                    assert not isinstance(value, bytes)
                    sample = DeliveryPoint(
                        "simulation",
                        "collector",
                        task.collector_task_id,
                        "device",
                        device,
                        "table",
                        "batch",
                        key,
                        f"{device}-{key}",
                        value,
                        "good",
                        now,
                        now,
                        None,
                        3000,
                    )
                    assert engine.offer(sample, now=now), engine.last_error
                assert set(engine._latest) == set(engine._mappings)
                batch = tuple(pair[0] for pair in engine._latest.values())
                writer = runtime._writers[sink]
                await writer.open()
                try:
                    outcome = await writer.write_batch(batch)
                    assert len(outcome.delivered) == len(batch), outcome.error
                finally:
                    await writer.close()
                store = gateway.instances[
                    "gateway:gw-g1-wtg" if sink == "g1-WTG_SIM01" else sink
                ].store
                for item in batch:
                    for variable, converted in item.target_values:
                        assert store.read(variable).value == pytest.approx(converted)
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
        await server.stop(0)


@pytest.mark.parametrize(
    "field,bad", [("source_device_id", "FAST01"), ("source_point_id", "missing")]
)
def test_invalid_source(tmp_path: Path, field: str, bad: str) -> None:
    build(tmp_path / "out", count=1)
    reader = ConfigurationReader(tmp_path / "out/candidate/dcems/configuration.sqlite3")
    sd = reader.get_runtime_config(pb.SERVICE_SINK, "sink-main")
    task = next(t for t in sd.sink.deliveries if t.id == "g1-WTG_SIM01")
    param = next(p for p in task.delivery_parameters if p.column == "target_mappings")
    raw = decode_scalar(param.value)
    assert isinstance(raw, str)
    routes = json.loads(raw)
    routes[0][field] = bad
    param.value.CopyFrom(encode_scalar(json.dumps(routes)))
    with pytest.raises(ValueError, match="outside delivery source scope"):
        CurrentSinkRealtime(ConfigSource(sd.config_hash, sd))
