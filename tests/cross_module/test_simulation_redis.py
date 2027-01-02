"""独立 Redis、G2 和真实 Modbus 对端验证失源与新代隔离。"""

import asyncio
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from pymodbus.client import AsyncModbusTcpClient

from data_generator.domain.model import DeviceFrame, GeneratorError, OutputMapping, OutputTarget
from data_generator.domain.scenario import Scenario
from data_generator.infrastructure.adapters.outbound.redis_output import RedisWriter
from industrial_gateway.application.runtime import GatewayApplicationRuntime
from industrial_gateway.infrastructure.observability import GatewayObservability
from industrial_gateway.infrastructure.redis_input import SimulationInput
from tests.industrial_gateway.lifecycle.test_reload_diagnostics import _listener, _view
from tests.support.process import free_port

pytestmark = [
    pytest.mark.cross_module,
    pytest.mark.functional,
    pytest.mark.real_service,
    pytest.mark.redis,
    pytest.mark.asyncio,
]


@pytest.fixture
def simulation(monkeypatch, redis_service):
    monkeypatch.setenv("WIND_HUB_DG_REDIS_ENDPOINT", redis_service)
    monkeypatch.setenv("WIND_HUB_DG_REDIS_PREFIX", uuid4().hex)
    gateway = "g:1"
    scenario = Scenario(
        "scene",
        "1",
        "",
        {},
        ("d",),
        {},
        (OutputMapping("d", "p", OutputTarget(gateway, "power")),),
        {gateway: "g2"},
    )
    return scenario, RedisWriter(farm="f", timeout=1, max_points=500, max_inflight=1)


def frame(seq, age=0, owner="one"):
    return DeviceFrame(
        owner, seq, datetime.now(UTC) - timedelta(seconds=age), "d", ("p",), (42,), frozenset()
    )


async def test_exclusive_owner_and_replay(simulation):
    scenario, writer = simulation
    await writer.validate(scenario)
    await writer.claim(scenario, "one")
    with pytest.raises(GeneratorError, match="conflict"):
        await writer.claim(scenario, "two")
    assert (await writer.send(scenario, frame(1)))[0].state == "SUCCESS"
    assert (await writer.send(scenario, frame(1)))[0].error_code == "STALE"
    assert (await writer.send(scenario, frame(2, 1)))[0].error_code == "STALE"
    assert await writer.release(scenario, "one")
    await writer.claim(scenario, "two")
    assert (await writer.send(scenario, frame(3)))[0].state == "FAILED"
    assert (await writer.send(scenario, frame(1, owner="two")))[0].state == "SUCCESS"
    assert await writer.release(scenario, "two")
    assert await writer.close()


async def test_lost_reply_is_unknown(simulation, monkeypatch):
    scenario, writer = simulation
    await writer.claim(scenario, "one")
    client = writer.clients[0]
    original = client.eval_int

    async def lose(*args):
        await original(*args)
        raise TimeoutError

    with monkeypatch.context() as patch:
        patch.setattr(client, "eval_int", lose)
        assert (await writer.send(scenario, frame(1)))[0].state == "UNKNOWN"
    assert (await writer.send(scenario, frame(1)))[0].error_code == "STALE"
    assert await writer.release(scenario, "one")
    assert await writer.close()


async def test_generator_ack_and_independent_modbus_observation(simulation):
    scenario, writer = simulation
    name = "g:1"
    port = free_port()
    view = _view(port)
    view.settings.desired_state = "START"
    config = SimpleNamespace(
        service=SimpleNamespace(grpc=None, metrics=None), revision="a" * 64, servers={name: view}
    )
    runtime = GatewayApplicationRuntime(
        config,
        build_listener=_listener,
        build_forwarder=lambda *args: pytest.fail("unexpected forwarding"),
        observability=GatewayObservability(window_seconds=60, interval_ms=1000),
    )
    source = SimulationInput(runtime, "f")
    await runtime.start()
    listener = runtime.instances[name].protocol_server
    assert listener is not None
    assert not listener.is_serving
    await writer.claim(scenario, "one")
    tasks = [asyncio.create_task(runtime.watch_sources()), asyncio.create_task(source.run())]
    client = AsyncModbusTcpClient("127.0.0.1", port=port, reconnect_delay=0)

    async def wait(online):
        async with asyncio.timeout(0.5):
            while listener.is_serving != online:
                await asyncio.sleep(0.01)

    try:
        for seq in (1, 2):
            assert (await writer.send(scenario, frame(seq)))[0].state == "SUCCESS"
            await wait(True)
            assert await client.connect()
            reply = await client.read_holding_registers(0, count=1, device_id=7)
            assert reply.registers == [42]
            await asyncio.sleep(0.5)
            await wait(False)
            await asyncio.sleep(0.03)
            assert not client.connected
        assert isinstance(runtime.observability, GatewayObservability)
        assert runtime.observability.counters[name, "update_batches_total"] == 2
        assert len(runtime.observability._latencies[name]) == 2
        await runtime.stop_requested(name, config.revision)
        assert (await writer.send(scenario, frame(3)))[0].state == "SUCCESS"
        await asyncio.sleep(0.25)
        assert not listener.is_serving
    finally:
        client.close()
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await runtime.stop()
        await writer.release(scenario, "one")
        await writer.close()


async def test_recover_empty_redis_without_replaying_measurements(simulation):
    scenario, writer = simulation
    await writer.claim(scenario, "one")
    assert (await writer.send(scenario, frame(1)))[0].state == "SUCCESS"
    token, keys = writer.owners["one"]
    target = keys["g:1"]
    try:
        assert (
            await writer.control.eval_int(
                "return redis.call('del',KEYS[1],KEYS[1]..':owner')", (target,)
            )
            == 2
        )
        async with asyncio.timeout(2):
            while not await writer.control.eval_int(
                "return redis.call('exists',KEYS[1]..':owner')", (target,)
            ):
                await asyncio.sleep(0.05)
        assert await writer.control.mget((target,)) == [None]
        assert (await writer.send(scenario, frame(2)))[0].state == "SUCCESS"
        assert (
            await writer.control.eval_int(
                "return redis.call('hset',KEYS[1]..':owner','id',ARGV[1])",
                (target,),
                token + "other",
            )
            == 0
        )
        assert (await writer.send(scenario, frame(3)))[0].state == "FAILED"
        await writer.release(scenario, "one")
        assert (
            await writer.control.eval_int(
                "return redis.call('exists',KEYS[1]..':owner')", (target,)
            )
            == 1
        )
    finally:
        await writer.release(scenario, "one")
        await writer.close()


async def test_multi_target_settles_each_device_independently(simulation):
    scenario, writer = simulation
    from dataclasses import replace

    gateways = {f"sim-{i}": "d" for i in range(10)}
    mappings = tuple(OutputMapping("d", "p", OutputTarget(g, "power")) for g in gateways)
    scene = replace(scenario, gateways=gateways, mappings=mappings)
    writer = RedisWriter(farm="f", timeout=1, max_points=500, max_inflight=10)
    await writer.claim(scene, "one")
    try:
        assert all(r.state == "SUCCESS" for r in await writer.send(scene, frame(1)))
        first = replace(scene, mappings=mappings[:1])
        assert (await writer.send(first, frame(2)))[0].state == "SUCCESS"
        results = await writer.send(scene, frame(2))
        assert [r.state for r in results] == ["FAILED"] + ["SUCCESS"] * 9
    finally:
        await writer.release(scene, "one")
        await writer.close()
