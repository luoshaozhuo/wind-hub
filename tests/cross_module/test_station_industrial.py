"""跨模块实测。运行在回环接口，不连接现场或共享 Redis。"""

import asyncio
import json
import shutil
import socket
import time
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pymodbus.client import AsyncModbusTcpClient

from collector.infrastructure.runtime_config import collector_plan
from commander.infrastructure.runtime_config import commander_plan
from configuration_service.infrastructure.persistence.sqlite_repository import ConfigurationReader
from contracts import configuration_pb2 as pb
from core.application.protocol_contract import InterrogationRequest
from core.application.runtime_config_model import ConfigSource
from core.configuration.projection import bind_projection
from core.domain import ConnectionEndpoint
from core.infrastructure.protocol.iec104 import IEC104Driver
from core.infrastructure.protocol.modbus import ModbusDriver
from data_generator.application.physical_engine import PhysicalEngine
from data_generator.application.settings import generator_settings
from data_generator.infrastructure.runtime_config import generator_plan, generator_shared_domain
from energy_manager.application.dto.control_input import Mode
from energy_manager.application.use_cases.control_targets import ControlTargetsUseCase
from energy_manager.infrastructure.adapters.outbound.redis_state import RedisStateReader
from energy_manager.infrastructure.config.runtime_config import prepare_runtime
from industrial_gateway.application.variable_store import Scalar, VariableStore
from industrial_gateway.infrastructure.adapters.inbound.iec104.server import DeviceIEC104Server
from industrial_gateway.infrastructure.adapters.inbound.modbus.codec import (
    decode_registers,
    encode_registers,
)
from industrial_gateway.infrastructure.adapters.inbound.modbus.server import (
    DeviceModbusServer,
    WriteCallback,
)
from industrial_gateway.infrastructure.config.resolution import ResolvedServer
from industrial_gateway.infrastructure.runtime_config import build_gateway_runtime
from scripts.deployment.station_bundle import build
from scripts.deployment.station_sources import GRID, SOURCES, group, owner
from sink_service.application.delivery_point import DeliveryPoint, target_value
from sink_service.infrastructure.adapters.outbound.realtime_adapters import RedisOutput
from storage_service.infrastructure.adapters.inbound.config_adapter import current_storage_config
from tests.support.gateway_writes import write_ids

pytestmark = [
    pytest.mark.cross_module,
    pytest.mark.functional,
    pytest.mark.real_service,
    pytest.mark.modbus,
    pytest.mark.network,
]


def _port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@asynccontextmanager
async def _listener(
    server: ResolvedServer, callback: WriteCallback | None = None
) -> AsyncIterator[tuple[VariableStore, int]]:
    store = VariableStore({k: v.data_type for k, v in server.variables.items()})
    port = _port()
    assert server.unit_id == 1
    listener = DeviceModbusServer(
        host="127.0.0.1",
        port=port,
        unit_id=1,
        mappings=server.registers,
        store=store,
        on_write=callback,
        allowed_writes=frozenset(x.variable_id for x in server.settings.control.mappings)
        if callback and server.settings.control.enabled
        else frozenset(),
        read_stale_after_ms=server.settings.read_stale_after_ms,
    )
    await listener.start()
    try:
        yield store, port
    finally:
        await listener.stop()


@asynccontextmanager
async def _redis(path: Path) -> AsyncIterator[tuple[RedisOutput, RedisStateReader]]:
    exe = shutil.which("redis-server")
    if not exe:
        pytest.skip("本机未提供 redis-server")
    port = _port()
    proc = await asyncio.create_subprocess_exec(
        exe,
        "--port",
        str(port),
        "--bind",
        "127.0.0.1",
        "--dir",
        str(path),
        "--save",
        "",
        "--appendonly",
        "no",
        stdout=asyncio.subprocess.DEVNULL,
    )
    reader = RedisStateReader(f"127.0.0.1:{port}", timeout_s=2)
    output = RedisOutput(host="127.0.0.1", port=port, namespace="windhub", timeout_ms=2000)
    try:
        for _ in range(100):
            if proc.returncode is not None:
                raise RuntimeError("isolated Redis startup failed")
            try:
                await reader.ping()
                break
            except OSError:
                await asyncio.sleep(0.02)
        await output.open()
        yield output, reader
    finally:
        await output.close()
        if proc.returncode is None:
            proc.terminate()
        await proc.wait()


@pytest.mark.parametrize("mode", ["dcems", "em"])
@pytest.mark.asyncio
async def test_industrial_input(mode: str, tmp_path: Path) -> None:
    build(tmp_path / "bundle", count=3)
    config = ConfigurationReader(tmp_path / "bundle" / "candidate" / mode / "configuration.sqlite3")
    hashes = set()

    def load(
        service: pb.ServiceType.ValueType, name: str
    ) -> ConfigSource[pb.ServiceRuntimeConfigResponse]:
        data = config.get_runtime_config(service, name)
        hashes.add(data.config_hash)
        return ConfigSource(data.config_hash, data)

    dg = load(pb.SERVICE_DATA_GENERATOR, "data-generator")
    gp = generator_plan(dg)
    gen = generator_settings(gp, generator_shared_domain(dg, gp))
    engine = PhysicalEngine(next(iter(gen.scenarios.values())))
    turbines = [key for key, kind in engine.kinds.items() if kind == "wtg"]
    assert len(turbines) == len({engine.weather_refs[key] for key in turbines}) == 3
    assert len({id(engine.models[key]) for key in turbines}) == 3
    g2 = build_gateway_runtime(load(pb.SERVICE_GATEWAY, "gateway-g2"))
    collector = load(pb.SERVICE_COLLECTOR, "collector")
    col = collector_plan(collector.config)
    assert len(col.devices) == 10
    commander_plan(load(pb.SERVICE_COMMANDER, "commander-main"))
    current_storage_config(load(pb.SERVICE_STORAGE, "storage-main"))
    load(pb.SERVICE_ENERGY_EVALUATOR, "ee-main")
    async with AsyncExitStack() as stack:
        channels = {}

        async def reject(key: str, value: Scalar) -> None:
            raise AssertionError(key)

        for source, proto in {GRID: "modbus", **SOURCES}.items():
            server = next(s for s in g2.servers.values() if s.settings.device_id == source)
            dev = next(d for d in col.devices if d.device.device_id == source)
            table = bind_projection(
                next(x for x in collector.config.collector.devices if x.device_id == source),
                next(
                    t
                    for t in collector.config.collector.point_tables
                    if t.table_name == proto + "_" + group(source)
                ),
                collector.config_hash,
                dev.point_table_id,
            )
            if proto == "iec104":
                port = _port()
                store = VariableStore({k: v.data_type for k, v in server.variables.items()})
                listener = DeviceIEC104Server(
                    host="127.0.0.1",
                    port=port,
                    variables=server.variables,
                    store=store,
                    on_write=reject,
                    allowed_writes=frozenset(),
                )
                await listener.start()
                stack.push_async_callback(listener.stop)
            else:
                store, port = await stack.enter_async_context(_listener(server))
            driver = (IEC104Driver if proto == "iec104" else ModbusDriver)(
                ConnectionEndpoint("127.0.0.1", port), dev.point_table, dev.device.protocol_options
            )
            await driver.connect()
            stack.push_async_callback(driver.close)
            channels[source] = (dev, table, store, driver)

        async def read(step: int) -> dict[str, float | int | bool]:
            values = engine.advance(0.05, step)
            raw = {}
            for source, (dev, _, store, driver) in channels.items():
                results = await store.update_many(
                    [(key, val) for (device, key), val in values.items() if device == source]
                )
                assert all(x.success for x in results)
                samples = (
                    await driver.interrogate(InterrogationRequest())
                    if isinstance(driver, IEC104Driver)
                    else await driver.read_many(tuple(dev.point_table.points))
                )
                assert len(samples) == len(results)
                for sample in samples:
                    assert sample.quality.value.lower() == "good" and isinstance(
                        sample.value, int | float
                    )
                    assert owner(sample.point_id) == source and sample.point_id not in raw
                    raw[sample.point_id] = sample.value
            # 独立核对现场量纲，避免只验证转发两边收到相同的错误倍率。
            assert raw["agc_target"] == pytest.approx(
                1200 if step < 600 else 1800 if step < 2800 else 1050
            )
            assert raw["avc_reactive_target"] == pytest.approx(
                0 if step < 600 or step >= 2800 else 300 if step < 2000 else -300
            )
            assert raw["central_active_target"] == pytest.approx(1350)
            assert raw["central_reactive_target"] == pytest.approx(120)
            assert raw["pfr_target"] == pytest.approx(1650)
            assert raw["pvr_reactive_target"] == pytest.approx(-240)
            return raw

        if mode == "dcems":
            upstream = build_gateway_runtime(load(pb.SERVICE_GATEWAY, "gateway-g1")).servers[
                "g1-GRID_SIM01"
            ]
            routes = [
                m
                for t in load(pb.SERVICE_GATEWAY, "gateway-g1").config.gateway.inputs
                if t.server_id == "g1-GRID_SIM01"
                for m in json.loads(t.target_mappings)
            ]
            assert len(routes) == 14
            assert any(
                m["variable_id"] == "emsSyzAct"
                and m["source_point_id"] == "sim_active_power__grid_sim"
                for m in routes
            )
            async with _listener(upstream) as (view, endpoint):
                client = AsyncModbusTcpClient("127.0.0.1", port=endpoint)
                assert await client.connect()
                try:
                    assert (
                        await client.read_holding_registers(42001, count=2, device_id=1)
                    ).isError()
                    for step in (1, 1360, 1600, 2000, 2800):
                        raw = await read(step)
                        for mapping in routes:
                            await view.update(
                                mapping["variable_id"],
                                target_value(
                                    raw[mapping["source_point_id"]],
                                    mapping.get("conversion", ""),
                                    None,
                                ),
                            )
                        for reg in upstream.registers:
                            if reg.area == "holding":
                                response = await client.read_holding_registers(
                                    reg.address, count=reg.count, device_id=1
                                )
                                assert not response.isError()
                                got = decode_registers(reg, response.registers)
                            else:
                                response = await client.read_discrete_inputs(
                                    reg.address, count=1, device_id=1
                                )
                                assert not response.isError()
                                got = response.bits[0]
                            assert got == pytest.approx(view.read(reg.point_id).value, abs=0.001)
                        assert view.read("emsSyzAct").value == pytest.approx(
                            raw["sim_active_power__grid_sim"] / 1000
                        )
                        assert view.read("emsSyzReact").value == pytest.approx(
                            raw["sim_reactive_power__grid_sim"] / 1000
                        )
                        assert view.read("freReactDst").value == pytest.approx(-240)
                        assert view.read("freReactMod").value is (step == 1360)
                        assert view.read("emsIsFreMod").value is (step == 1360)
                    assert (await client.write_registers(42001, [0, 0], device_id=1)).isError()
                    await asyncio.sleep(1.05)
                    assert (
                        await client.read_discrete_inputs(12900, count=1, device_id=1)
                    ).isError()
                finally:
                    client.close()
        else:
            prepared = prepare_runtime(load(pb.SERVICE_ENERGY_MANAGER, "energy-manager-main"))
            inputs = prepared.new_inputs()
            assert not inputs.service_enabled
            inputs.set_service_enabled(True)
            for m in Mode:
                inputs.set_mode_enabled(m, True)
            targets = ControlTargetsUseCase(inputs, prepared.target_routes(), frozenset())
            from collector.application.batch_builder import BatchBuilder
            from collector.application.telemetry import CollectorTelemetry
            from collector.infrastructure.adapters.outbound.dispatch import Limits
            from collector.infrastructure.adapters.outbound.redis_sender import RedisSender
            from core.application import ProtocolSample
            from energy_manager.infrastructure.service import _layouts, _redis_points

            bindings = tuple(p for p in _redis_points(prepared) if not p.device_id)
            async with _redis(tmp_path) as (_, reader):
                reader.layouts = _layouts(prepared, bindings)
                target = next(
                    t for t in collector.config.collector.redis_targets if t.id == "ems_redis"
                )
                target.hostname = "127.0.0.1"
                target.port = reader._port
                sender = RedisSender(collector.config, target, Limits(), CollectorTelemetry())
                builder = BatchBuilder(
                    site_id="simulation",
                    collector_id="collector",
                    delivery="reliable",
                    max_staleness_ms=500,
                    max_samples_per_batch=512,
                    max_batch_bytes=1048576,
                )
                task = asyncio.create_task(sender.run())
                stack.push_async_callback(asyncio.wait_for, task, 3)
                stack.callback(sender.stop.set)
                async with asyncio.timeout(3):
                    while not sender.connected:
                        await asyncio.sleep(0.005)
                for step, p, q in [
                    (1, Mode.AGC, Mode.AVC),
                    (1200, Mode.PFR, Mode.AVC),
                    (1360, Mode.INR, Mode.PVR),
                    (1420, Mode.PFR, Mode.PVR),
                    (1500, Mode.PFR, Mode.AVC),
                    (1600, Mode.AGC, Mode.AVC),
                    (3600, Mode.PFR, Mode.AVC),
                ]:
                    raw = await read(step)
                    now = datetime.now(UTC)
                    for source, (dev, _, _, _) in channels.items():
                        slot = sender.slots[sender.routes[dev.task_id, source][0]]
                        names = slot.layout.fields.names
                        columns = builder.columns(
                            names,
                            tuple(ProtocolSample(k, raw[k], now, receive_time=now) for k in names),
                        )
                        (frame,) = builder.pack(
                            source,
                            columns,
                            device_type="station",
                            task_id=dev.task_id,
                            point_table_id=dev.point_table_id,
                            device_config_id=dev.device_config_id,
                            sample_time=now,
                            expected_point_ids=names,
                        )
                        sender.offer(frame, columns)
                    await asyncio.wait_for(sender.drain(), 0.45)
                    samples = await reader.read(bindings)
                    targets.accept_redis(samples, now=time.time())
                    for expected in (p, q):
                        selected = inputs.selected(expected.channel, now=time.time())
                        assert selected and selected.mode == expected
        assert len(hashes) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["dcems", "em"])
async def test_turbine_modbus_feedback(tmp_path: Path, mode: str) -> None:
    """覆盖软件设备 Modbus 写入与下一帧回读，不代替 Commander 审计。"""
    build(tmp_path / "bundle", count=3, simulate_remote=True)
    cfg = ConfigurationReader(tmp_path / "bundle" / "candidate" / mode / "configuration.sqlite3")
    dg = cfg.get_runtime_config(pb.SERVICE_DATA_GENERATOR, "data-generator")
    source = ConfigSource(dg.config_hash, dg)
    gp = generator_plan(source)
    settings = generator_settings(gp, generator_shared_domain(source, gp))
    scene = next(iter(settings.scenarios.values()))
    engine = PhysicalEngine(scene)
    gw = cfg.get_runtime_config(pb.SERVICE_GATEWAY, "gateway-g2")
    resolved = build_gateway_runtime(ConfigSource(gw.config_hash, gw))
    device = "WTG_SIM03"
    server = next(s for s in resolved.servers.values() if s.settings.device_id == device)
    registers = {r.point_id: r for r in server.registers}
    received: list[str] = []

    async def apply_write(point: str, value: Scalar) -> None:
        assert isinstance(value, float)
        engine.set_inputs(device, {str(scene.points[device, point]["variable_id"]): value})
        received.append(point)

    async with _listener(server, apply_write) as (store, port):
        client = AsyncModbusTcpClient("127.0.0.1", port=port)
        assert await client.connect()
        try:
            first = engine.advance(0.05, 1)
            assert first[device, "wtg_local_state_rep"] is True
            for step, (kind, feedback, target) in enumerate(
                [
                    ("active", "sim_demand_feedback", 350000.0),
                    ("reactive", "sim_q_feedback", -8000.0),
                ],
                2,
            ):
                key = f"sim_{kind}_power_setpoint__wtg_sim"
                address = registers[key]
                result = await client.write_registers(
                    address.address, list(encode_registers(address, target)), device_id=1
                )
                assert not result.isError()
                assert received[-1] == key and len(received) == step - 1
                values = engine.advance(0.05, step)
                assert values[device, feedback] == pytest.approx(target)
                assert values["WTG_SIM01", feedback] != target
                await store.update(feedback, values[device, feedback])
                reg = registers[feedback]
                assert reg.area == "input"
                reply = await client.read_input_registers(reg.address, count=reg.count, device_id=1)
                assert not reply.isError()
                assert decode_registers(reg, reply.registers) == pytest.approx(target)
            other = registers["sim_power_limit_setpoint"]
            assert (await client.write_registers(other.address, [0, 0], device_id=1)).isError()
            assert len(received) == 2
        finally:
            client.close()


@pytest.mark.asyncio
async def test_full_wind_poll(tmp_path: Path) -> None:
    """逐点和连续读覆盖全部风机地址，核对写权限不随读映射放宽。"""
    import sqlite3
    from contextlib import closing

    build(tmp_path / "bundle", count=1, simulate_remote=True)
    folder = tmp_path / "bundle" / "candidate" / "dcems"
    db = folder / "configuration.sqlite3"
    cfg = ConfigurationReader(db)
    dg = cfg.get_runtime_config(pb.SERVICE_DATA_GENERATOR, "data-generator")
    src = ConfigSource(dg.config_hash, dg)
    gp = generator_plan(src)
    scene = next(iter(generator_settings(gp, generator_shared_domain(src, gp)).scenarios.values()))
    engine = PhysicalEngine(scene)
    device = "WTG_SIM01"

    def gateway(name: str, identity: str) -> ResolvedServer:
        dto = cfg.get_runtime_config(pb.SERVICE_GATEWAY, name)
        runtime = build_gateway_runtime(ConfigSource(dto.config_hash, dto))
        return next(s for s in runtime.servers.values() if s.settings.device_id == identity)

    g1 = gateway("gateway-g1", "g1-" + device)
    g2 = gateway("gateway-g2", device)
    gc = cfg.get_runtime_config(pb.SERVICE_COLLECTOR, "collector")
    dev = next(d for d in collector_plan(gc).devices if d.device.device_id == device)
    inputs = cfg.get_runtime_config(pb.SERVICE_GATEWAY, "gateway-g1").gateway.inputs
    routes = [
        m
        for t in inputs
        if t.mapping.delivery_id == "g1-" + device
        for m in json.loads(t.target_mappings)
    ]
    assert len(routes) == len(g1.registers) == 49
    with closing(sqlite3.connect(db)) as conn:
        units = dict(conn.execute("select name,raw_unit from pt_point where set_id='wtg_sim'"))
    names = {r["varPath"] for r in json.loads((folder / "data.json").read_text())["edgeaddrset"]}
    assert {"emsPowReact10Sec", "emsPowReact60Sec"} <= names
    assert not {"emsPowReact10", "emsPowReact60"} & names
    writes = []

    async def capture(point: str, value: Scalar) -> None:
        writes.append((point, value))

    async with _listener(g2) as (store, port), _listener(g1, capture) as (view, endpoint):
        driver = ModbusDriver(
            ConnectionEndpoint("127.0.0.1", port), dev.point_table, dev.device.protocol_options
        )
        client = AsyncModbusTcpClient("127.0.0.1", port=endpoint)
        await driver.connect()
        assert await client.connect()
        try:
            engine.set_inputs(
                device, {"active_power_setpoint": 300000, "reactive_power_setpoint": -7000}
            )
            values = engine.advance(0.05, 1)
            updates = await store.update_many(
                [(k, v) for (d, k), v in values.items() if d == device]
            )
            assert all(x.success for x in updates)
            raw = {
                s.point_id: s.value
                for s in await driver.read_many(tuple(dev.point_table.points))
                if s.quality.value.lower() == "good"
            }
            for r in routes:
                key = r["source_point_id"]
                source_value = raw[key]
                assert source_value is not None
                value = target_value(source_value, r.get("conversion", ""), units[key])
                result = await view.update(r["variable_id"], value)
                assert result.value == value, r
            block = await client.read_holding_registers(41501, count=76, device_id=1)
            assert not block.isError()
            flags = await client.read_discrete_inputs(12800, count=8, device_id=1)
            coils = await client.read_coils(12808, count=3, device_id=1)
            assert not flags.isError() and not coils.isError()
            for reg in g1.registers:
                if reg.area == "holding":
                    start = reg.address - 41501
                    got = decode_registers(reg, block.registers[start : start + reg.count])
                else:
                    got = (
                        flags.bits[reg.address - 12800]
                        if reg.area == "discrete_input"
                        else coils.bits[reg.address - 12808]
                    )
                assert got == pytest.approx(view.read(reg.point_id).value, abs=0.0001)
            assert raw["wtg_p_enabled"] is True
            assert not flags.bits[1] and not flags.bits[6]
            assert view.read("emsActPowerChangeRate").value == 5
            assert view.read("ctrlReset").value is False
            assert view.read("emsActPowerRead").value == 300
            assert view.read("emsReactPowerSet").value == -7
            for reg in g1.registers:
                if reg.area == "coil":
                    assert (await client.write_coil(reg.address, True, device_id=1)).isError() == (
                        reg.point_id == "ctrlReset"
                    )
                if reg.area == "holding":
                    result_write = await client.write_registers(
                        reg.address, list(encode_registers(reg, 0)), device_id=1
                    )
                    assert result_write.isError() == (
                        reg.point_id
                        not in {
                            "ctrlActPow",
                            "ctrlReActPow",
                            "emsActPowerSetInertia",
                            "emsActCtrlMode",
                            "emsReactPowerSetStatusWrite",
                        }
                    )
            assert len(writes) == 7
            engine.set_inputs(device, {"stop_pulse": 1})
            assert engine.advance(0.05, 2)[device, "wtg_limit_stop"] is True
            assert engine.advance(0.05, 3)[device, "wtg_stop_pulse"] is False
            engine.set_inputs(device, {"start_pulse": 1})
            assert engine.advance(0.05, 4)[device, "wtg_limit_stop"] is False
            engine.set_inputs(device, {"inertia_target": 375000, "inertia_mode": 1})
            assert engine.advance(0.05, 5)[device, "sim_demand_feedback"] == 375000
            engine.set_inputs(device, {"inertia_mode": 0})
            assert engine.advance(0.05, 6)[device, "sim_demand_feedback"] == 300000
        finally:
            client.close()
            await driver.close()


def test_turbine_statistics() -> None:
    from data_generator.domain.services.turbine_signals import TurbineSignals, Window

    window = Window(10)
    assert window.add(6, 2, 10, -20) == (2, 10, -20)
    assert window.add(8, 4, 20, 5) == pytest.approx((3.6, 18, 0))
    assert window.add(12, 3, 70, -5) == pytest.approx((3, 70, -5))
    model = TurbineSignals()
    values: dict[str, float | bool | int] = {
        "wind_speed": 4,
        "active_power": 360000,
        "reactive_power": -10000,
        "power_limit_setpoint": 800000,
        "remote_control_enabled": False,
        "control_mode": 2,
    }
    data = model.sample(10, values, {}, rated=1000000, minimum_pitch=0, ambient=15, voltage=690)
    assert data["local_control"] and data["local_limited"] and not data["remote_limited"]
    assert data["energy_total"] == 1 and data["reactive_power_avg_60s"] == -10000
    assert data["gear_oil_temperature"] > 15 and data["nacelle_temperature"] > 15


@pytest.mark.parametrize("internal", [frozenset({"PVR"}), frozenset({"PFR", "INR", "PVR"})])
def test_internal_selection(tmp_path: Path, internal: frozenset[str]) -> None:
    build(tmp_path / "bundle", count=1, internal=internal)
    reader = ConfigurationReader(tmp_path / "bundle" / "candidate" / "em" / "configuration.sqlite3")
    data = reader.get_runtime_config(pb.SERVICE_ENERGY_MANAGER, "energy-manager-main")
    prepared = prepare_runtime(ConfigSource(data.config_hash, data))
    assert {opt.mode.name for opt in prepared.internal_modes()} == internal
    assert {r.mode.name for r in prepared.target_routes() if r.redis_role} == {
        "AGC",
        "AVC",
        "PFR",
        "PVR",
        "INR",
    } - internal
    for point in prepared.dto.point_bindings:
        if point.scope == "FARM":
            assert all(f":{name.lower()}_" not in point.redis_key for name in internal)


@pytest.mark.parametrize("mode", ["dcems", "em"])
@pytest.mark.asyncio
async def test_automatic_register_feedback(
    tmp_path: Path, mode: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """真实候选、风机模型与隔离 Redis。只替代配置服务的网络发现。"""
    from commander.infrastructure.adapters.outbound import operations
    from core.infrastructure.runtime_config import CurrentRuntimeConfig, RuntimeBootstrap

    build(tmp_path / "review", count=3, simulate_remote=True)
    reviews = {}
    for name, count in [("dcems", 15), ("em", 6)]:
        feedback = json.loads(
            (tmp_path / "review" / "candidate" / name / "manifest.json").read_text()
        )["feedback"]
        assert not feedback["enabled"] and len(feedback["points"]) == count
        assert all(
            p["direction"] == "read" and p["purpose"] == "binding" for p in feedback["points"]
        )
        reviews[name] = feedback["digest"]
    build(tmp_path / "bundle", count=3, simulate_remote=True, feedback_reviews=reviews)
    cfg = ConfigurationReader(tmp_path / "bundle" / "candidate" / mode / "configuration.sqlite3")

    def source(kind: pb.ServiceType.ValueType, identity: str) -> CurrentRuntimeConfig:
        data = cfg.get_runtime_config(kind, identity)
        return ConfigSource(data.config_hash, data)

    current = source(pb.SERVICE_COMMANDER, "commander-main")
    plan = commander_plan(current)
    dg = source(pb.SERVICE_DATA_GENERATOR, "data-generator")
    gp = generator_plan(dg)
    settings = generator_settings(gp, generator_shared_domain(dg, gp))
    engine = PhysicalEngine(next(iter(settings.scenarios.values())))
    device = "WTG_SIM03"
    engine.set_inputs(
        device, {"active_power_setpoint": 300000, "inertia_mode": 1, "inertia_target": 375000}
    )
    values = engine.advance(0.05, 1)
    assert values[device, "sim_demand_feedback"] == 375000
    assert values[device, "readback_active"] == 300000
    async with _redis(tmp_path) as (writer, reader):
        from core.configuration.semantic_identity import point_table_identity

        guard = await operations.load_operations(
            RuntimeBootstrap(plan.service_id, "localhost:1"), current, plan, ("sink-main",)
        )
        assert not guard.sources
        sink = source(pb.SERVICE_SINK, "sink-main").config.sink
        table = next(t for t in sink.point_tables if t.table_name == "modbus_wtg_sim")
        now = datetime.now(UTC)
        point = DeliveryPoint(
            "simulation",
            "collector",
            "station-wtg_sim_physical",
            "simulation",
            device,
            point_table_identity(table),
            "1",
            "readback_active",
            "sample",
            float(values[device, "readback_active"]),
            "good",
            now,
            now,
            None,
            3000,
            data_level="business",
            business_point_id="readback_active",
            unit="watt",
        )
        assert (await writer.write_batch((point,))).delivered
        (blob,) = await reader.mget((f"windhub:simulation:collector:{device}:readback_active",))
        assert blob and json.loads(blob)["value"] == 300000


@pytest.mark.asyncio
async def test_generation_deadline_before_install(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """真实 Generation 和模型跨过截止点后，不能用完成步推进冒充写入。"""
    from unittest.mock import Mock

    from data_generator.application.runtime import GenerationState, Runtime
    from data_generator.domain.model import GeneratorError

    build(tmp_path / "bundle", count=1, simulate_remote=True)
    cfg = ConfigurationReader(tmp_path / "bundle" / "candidate" / "dcems" / "configuration.sqlite3")
    data = cfg.get_runtime_config(pb.SERVICE_DATA_GENERATOR, "data-generator")
    src = ConfigSource(data.config_hash, data)
    gp = generator_plan(src)
    settings = generator_settings(gp, generator_shared_domain(src, gp))
    scene = next(iter(settings.scenarios.values()))
    engine = PhysicalEngine(scene)
    runtime = Runtime(settings, Mock(), history_reader=Mock())
    state = GenerationState("gen", scene, settings, actual_state="RUNNING", physical_engine=engine)
    runtime.generations["gen"] = state
    runtime._tasks["gen"] = asyncio.create_task(asyncio.sleep(0))
    device = "WTG_SIM01"
    cmd: dict[str, Scalar] = {"sim_active_power_setpoint__wtg_sim": 300000.0, "wtg_inertia_mode": 1}
    with monkeypatch.context() as patch:
        patch.setattr(time, "time_ns", lambda: 100)
        assert (
            await runtime.update_inputs("gen", device, "gateway", "late", b"a", cmd, expires_ns=101)
            == 1
        )
        assert (
            await runtime.update_inputs(
                "gen",
                device,
                "gateway",
                "valid",
                b"b",
                {"wtg_inertia_target": 377000.0},
                expires_ns=102,
            )
            == 1
        )
        patch.setattr(time, "time_ns", lambda: 101)
        runtime._install_inputs(state, 1)
        assert await runtime.get_input_execution("gen", "gateway", "valid") == ("PENDING", 1)
        engine.advance(0.05, 1)
        state.completed_step = 1
        assert await runtime.get_input_execution("gen", "gateway", "late") == ("EXPIRED", 1)
        assert await runtime.get_input_execution("gen", "gateway", "valid") == ("APPLIED", 1)
        assert await runtime.get_input_execution("gen", "other", "late") == ("UNKNOWN", 0)
        with pytest.raises(GeneratorError, match="expired"):
            await runtime.update_inputs("gen", device, "gateway", "late", b"a", cmd, expires_ns=300)
        with pytest.raises(GeneratorError, match="expired"):
            await runtime.update_inputs(
                "gen", device, "gateway", "early", b"c", cmd, expires_ns=101
            )
        await runtime.update_inputs(
            "gen", device, "gateway", "preempted", b"d", cmd, expires_ns=102
        )
        clock = iter((101, 102))
        patch.setattr(time, "time_ns", lambda: next(clock))
        runtime._install_inputs(state, 2)
        assert await runtime.get_input_execution("gen", "gateway", "preempted") == ("EXPIRED", 2)
    assert "active_power_setpoint" not in engine.inputs[device]
    assert "inertia_mode" not in engine.inputs[device]
    point = "sim_active_power_setpoint__wtg_sim"
    for i, value in enumerate((250000.0, 350000.0, 450000.0)):
        await runtime.update_inputs(
            "gen", device, "gateway", f"continuous{i}", bytes([i]), {point: value}
        )
    runtime._install_inputs(state, 3)
    engine.advance(0.05, 3)
    state.completed_step = 3
    assert engine.inputs[device]["active_power_setpoint"] == 450000.0
    for i in range(3):
        assert await runtime.get_input_execution("gen", "gateway", f"continuous{i}") == (
            "APPLIED" if i == 2 else "OVERWRITTEN",
            3,
        )
    with monkeypatch.context() as patch:
        patch.setattr(time, "time_ns", lambda: 100)
        await runtime.update_inputs("gen", device, "gateway", "before", b"old", {point: 100000.0})
        await runtime.update_inputs(
            "gen", device, "gateway", "after", b"new", {point: 200000.0}, expires_ns=101
        )
        patch.setattr(time, "time_ns", lambda: 101)
        runtime._install_inputs(state, 4)
        assert await runtime.get_input_execution("gen", "gateway", "before") == ("OVERWRITTEN", 4)
        assert await runtime.get_input_execution("gen", "gateway", "after") == ("EXPIRED", 4)
        assert engine.inputs[device]["active_power_setpoint"] == 450000.0
    assert engine.inputs[device]["inertia_target"] == 377000.0 and not state.pending_inputs
    await runtime._tasks["gen"]


def test_internal_station_disturbances(tmp_path: Path) -> None:
    """内部模式直接消费生成模型的实测量，检查扰动与稳态阶段的抢占及退出。"""
    from energy_manager.application.services.mode_signals import ModeSignalBank
    from energy_manager.application.use_cases.internal_targets import InternalTargetUseCase
    from energy_manager.domain.value_objects.device import Sample

    build(
        tmp_path / "bundle",
        count=3,
        simulate_remote=True,
        internal=frozenset({"PFR", "INR", "PVR"}),
    )
    cfg = ConfigurationReader(tmp_path / "bundle" / "candidate" / "em" / "configuration.sqlite3")
    data = cfg.get_runtime_config(pb.SERVICE_DATA_GENERATOR, "data-generator")
    src = ConfigSource(data.config_hash, data)
    gp = generator_plan(src)
    settings = generator_settings(gp, generator_shared_domain(src, gp))
    engine = PhysicalEngine(next(iter(settings.scenarios.values())))
    em = cfg.get_runtime_config(pb.SERVICE_ENERGY_MANAGER, "energy-manager-main")
    prepared = prepare_runtime(ConfigSource(em.config_hash, em))
    inputs = prepared.new_inputs()
    inputs.set_service_enabled(True)
    for mode in Mode:
        inputs.set_mode_enabled(mode, True)
    internal = InternalTargetUseCase(
        prepared.internal_modes(), inputs, ModeSignalBank(prepared.signal_options)
    )
    for step in (1196, 1198, 1200, 1202, 1360, 1362, 1500, 1600, 1602, 7800, 7802, 8200, 8202):
        row = engine.advance(0.05, step)
        now = step * 0.05
        internal.update(
            {
                k: Sample(float(row[GRID, v]), now, "GOOD", 1)
                for k, v in (
                    ("f_meas", "grid_frequency_2"),
                    ("u_meas", "grid_voltage"),
                    ("q_meas", "sim_reactive_power__grid_sim"),
                )
            },
            now=now,
        )
        if step in (1200, 1202, 7802):
            selected = inputs.selected("p", now=now)
            assert selected and selected.mode == (Mode.INR if step == 1200 else Mode.PFR)
            pfr = inputs.available(Mode.PFR, now=now)
            assert pfr and (pfr.value > 0) == (step < 7800)
        if step in (1198, 1602, 8202):
            assert inputs.selected("p", now=now) is None
        assert (inputs.available(Mode.PVR, now=now) is not None) == (1360 <= step < 1500)


def test_station_installed_grid_input_overrides_only_its_channel(tmp_path: Path) -> None:
    """用真实场站配置验证已安装扰动、恢复和下一代的计划输入。"""
    build(tmp_path / "station", count=1, simulate_remote=True)
    cfg = ConfigurationReader(tmp_path / "station/candidate/dcems/configuration.sqlite3")
    data = cfg.get_runtime_config(pb.SERVICE_DATA_GENERATOR, "data-generator")
    source = ConfigSource(data.config_hash, data)
    plan = generator_plan(source)
    settings = generator_settings(plan, generator_shared_domain(source, plan))
    scene = next(iter(settings.scenarios.values()))
    engine = PhysicalEngine(scene)
    dt = float(scene.source["interval_seconds"])
    assert dt == 0.1
    assert engine.advance(dt, 1)[GRID, "grid_frequency_2"] == 50.0
    for step, hz, rate in [(2, 50.2, 2), (3, 49.8, -4), (4, 49.825, 0.25), (5, 50.0, 1.75)]:
        engine.set_inputs(GRID, {"grid_frequency_input": hz})
        row = engine.advance(dt, step)
        assert row[GRID, "grid_frequency_2"] == pytest.approx(hz)
        assert row[GRID, "frequency_rocof"] == pytest.approx(rate)
    assert engine.advance(dt, 6)[GRID, "frequency_rocof"] == pytest.approx(0)
    row = engine.advance(dt, round(68 / dt))
    assert row[GRID, "grid_frequency_2"] == 50
    assert engine.dispatch and engine.dispatch.values(68)["grid_voltage_source"] == 700
    assert PhysicalEngine(scene).advance(dt, round(68 / dt))[GRID, "grid_frequency_2"] == 49.6


@pytest.mark.asyncio
async def test_station_commander_protocol(tmp_path: Path) -> None:
    """站点原始点表及工程量转换通过真实回环写帧，无 DG 查询接口。"""
    from commander.assembly import build_commander
    from commander.domain.command import AcceptedCommand, CommandSpec
    from commander.infrastructure.adapters.outbound.protocol import ProtocolSession
    from core.application.protocol_contract import WriteOutcome

    build(tmp_path / "bundle", count=3, simulate_remote=True)
    cfg = ConfigurationReader(tmp_path / "bundle/candidate/dcems/configuration.sqlite3")
    data = cfg.get_runtime_config(pb.SERVICE_COMMANDER, "commander-main")
    _, manager = build_commander(ConfigSource(data.config_hash, data))
    manager.start()
    device = "WTG_SIM01"
    point = "sim_active_power_setpoint__wtg_sim"
    assert manager.point_writable(device, point)
    assert not manager.point_writable(device, "sim_power_limit_setpoint")
    gw = cfg.get_runtime_config(pb.SERVICE_GATEWAY, "gateway-g2")
    resolved = build_gateway_runtime(ConfigSource(gw.config_hash, gw))
    server = next(s for s in resolved.servers.values() if s.settings.device_id == device)
    events: list[object] = []

    async def before() -> None:
        events.append("before")

    async def received(name: str, value: Scalar) -> None:
        events.append((name, value))

    async with _listener(server, received) as (_, port):
        _, table, options = manager.device_connection(device)
        driver = ModbusDriver(ConnectionEndpoint("127.0.0.1", port), table, options)
        session = ProtocolSession(device, driver, protocol=table.protocol.name)
        await session.connect()
        try:
            spec = CommandSpec(device, point, 350000.0, manager.revision)
            cmd = AcceptedCommand(
                command_id="c",
                request_id="r",
                caller_id="gateway",
                spec=spec,
                received_at=datetime.now(UTC),
                receive_seq=1,
            )
            result = await session.write_authorized(
                cmd, manager.prepare_write(spec), before_send=before
            )
            assert result.outcome == WriteOutcome.CONFIRMED_SUCCESS
            assert events == ["before", (point, 350000.0)]
        finally:
            await session.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("reply", ["accepted", "rejected", "unknown"])
async def test_station_direct_protocol_frame(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, reply: str
) -> None:
    """真实配置、认证 RPC 及工业帧。模拟端仅接纳，不提供执行状态查询。"""
    from dataclasses import replace

    from commander.assembly import build_commander
    from commander.domain.command import AcceptedCommand, CommandSpec
    from commander.infrastructure.adapters.outbound.protocol import ProtocolSession
    from core.application.protocol_contract import WriteOutcome
    from industrial_gateway.application.runtime import GatewayApplicationRuntime
    from industrial_gateway.application.simulation import SimulationCommand, SimulationOutcome
    from industrial_gateway.infrastructure.observability import GatewayObservability
    from industrial_gateway.infrastructure.runtime import _make_listener

    build(tmp_path / "bundle", count=3, simulate_remote=True)
    cfg = ConfigurationReader(tmp_path / "bundle/candidate/em/configuration.sqlite3")
    data = cfg.get_runtime_config(pb.SERVICE_COMMANDER, "commander-main")
    _, manager = build_commander(ConfigSource(data.config_hash, data))
    manager.start()
    device = "WTG_SIM03"
    point = "sim_reactive_power_setpoint__wtg_sim"
    gw = cfg.get_runtime_config(pb.SERVICE_GATEWAY, "gateway-g2")
    config = build_gateway_runtime(ConfigSource(gw.config_hash, gw))
    key, view = next((k, v) for k, v in config.servers.items() if v.settings.device_id == device)
    port = _port()
    settings = view.settings.model_copy(
        update={"listen_host": "127.0.0.1", "listen_port": port, "desired_state": "START"}
    )
    runtime = GatewayApplicationRuntime(
        replace(config, servers={key: replace(view, settings=settings)}),
        build_listener=_make_listener,
        build_forwarder=lambda *args: pytest.fail("unexpected G1 forwarding"),
        observability=GatewayObservability(window_seconds=60, interval_ms=1000),
    )
    events: list[str | tuple[str, str, Scalar]] = []

    async def before() -> None:
        events.append("before")

    async def accept(cmd: SimulationCommand) -> SimulationOutcome:
        events.append((cmd.request_id, cmd.point_id, cmd.value))
        if reply == "rejected":
            return SimulationOutcome(cmd.request_id, False, "REJECTED", "INPUT_REJECTED")
        if reply == "unknown":
            return SimulationOutcome(cmd.request_id, True, "UNKNOWN", "SUBMISSION_UNKNOWN")
        return SimulationOutcome(cmd.request_id, True, "ACCEPTED")

    runtime.protocol_input = accept
    _, table, options = manager.device_connection(device)
    driver = ModbusDriver(ConnectionEndpoint("127.0.0.1", port), table, options)
    session = ProtocolSession(
        device,
        driver,
        protocol=table.protocol.name,
    )
    try:
        await runtime.start()
        await session.connect()
        spec = CommandSpec(device, point, -8000.0, manager.revision)
        command = AcceptedCommand(
            "command", "request", "energy_manager", spec, datetime.now(UTC), 1
        )
        result = await session.write_authorized(
            command, manager.prepare_write(spec), before_send=before
        )
        expected = {
            "accepted": WriteOutcome.CONFIRMED_SUCCESS,
            "rejected": WriteOutcome.CONFIRMED_FAILURE,
            "unknown": WriteOutcome.UNKNOWN,
        }
        assert result.outcome == expected[reply]
        if reply == "accepted":
            assert result.dispatched_at
        else:
            code = 3 if reply == "rejected" else 4
            assert result.message == f"Modbus exception code: {code}"
        assert events == ["before", (write_ids(runtime)[0], point, -8000.0)]
        assert len(write_ids(runtime)) == 1
    finally:
        await session.close()
        await runtime.stop()


@pytest.mark.asyncio
@pytest.mark.parametrize("source", ["AGC01", "FAST01"])
async def test_g2_source_loss_and_equal_value_recovery(tmp_path: Path, source: str) -> None:
    """F-01、F-12。连接持续在线，源停更后不得把恒值当作新样本。"""
    from dataclasses import replace

    from core.application.errors import ProtocolError
    from industrial_gateway.infrastructure.runtime import _make_listener

    build(tmp_path / "bundle", count=3)
    config = ConfigurationReader(tmp_path / "bundle/candidate/em/configuration.sqlite3")
    dg = config.get_runtime_config(pb.SERVICE_DATA_GENERATOR, "data-generator")
    cfg = ConfigSource(dg.config_hash, dg)
    gp = generator_plan(cfg)
    settings = generator_settings(gp, generator_shared_domain(cfg, gp))
    values = PhysicalEngine(next(iter(settings.scenarios.values()))).advance(0.05, 1)
    data = config.get_runtime_config(pb.SERVICE_GATEWAY, "gateway-g2")
    g2 = build_gateway_runtime(ConfigSource(data.config_hash, data))
    server = next(s for s in g2.servers.values() if s.settings.device_id == source)
    devices = collector_plan(config.get_runtime_config(pb.SERVICE_COLLECTOR, "collector")).devices
    dev = next(d for d in devices if d.device.device_id == source)
    store = VariableStore({k: v.data_type for k, v in server.variables.items()})
    points = [(key, v) for (device, key), v in values.items() if device == source]

    async def reject(key: str, value: Scalar) -> None:
        raise AssertionError(key)

    port = _port()

    server = replace(
        server,
        settings=server.settings.model_copy(
            update={"listen_host": "127.0.0.1", "listen_port": port}
        ),
    )
    listener = _make_listener(server.settings.server_id, server, store, reject)
    assert listener
    driver = (IEC104Driver if server.protocol == "iec104" else ModbusDriver)(
        ConnectionEndpoint("127.0.0.1", port), dev.point_table, dev.device.protocol_options
    )

    async def fresh() -> None:
        assert all(r.success for r in await store.update_many(points))
        samples = (
            await driver.interrogate(InterrogationRequest())
            if isinstance(driver, IEC104Driver)
            else await driver.read_many(tuple(dev.point_table.points))
        )
        assert samples and all(s.quality.value.lower() == "good" for s in samples)

    async with AsyncExitStack() as stack:
        await listener.start()
        stack.push_async_callback(listener.stop)
        await driver.connect()
        stack.push_async_callback(driver.close)
        await fresh()
        # 同值实际更新持续超过一个失效周期，之后只保留协议连接。
        for _ in range(3):
            await asyncio.sleep(0.4)
            await fresh()
        await asyncio.sleep(1.1)
        if isinstance(driver, IEC104Driver):
            stale = await driver.interrogate(InterrogationRequest())
            assert stale and all(s.quality.value.lower() != "good" for s in stale)
        else:
            with pytest.raises(ProtocolError, match="read exception"):
                await driver.read_many(tuple(dev.point_table.points))
        await fresh()
