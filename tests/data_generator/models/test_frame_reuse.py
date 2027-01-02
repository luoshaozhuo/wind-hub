"""验证同源派生点的数值等价、设备隔离及请求复用边界。"""

from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import Any
from unittest.mock import Mock

import pytest

from contracts import industrial_gateway_pb2 as gw
from contracts.scalar_codec import decode_scalar
from data_generator.application.physical_engine import PhysicalEngine
from data_generator.application.ports.gateway_rpc import Columns
from data_generator.application.simulation import SimulationCoordinator
from data_generator.infrastructure.adapters.outbound.gateway_rpc import GatewayRpcClient
from tests.data_generator.models.test_iec104_physical_projection import _turbine_scenario

pytestmark = [pytest.mark.module, pytest.mark.reliability]


def test_projection_matches_full_steps(make_params: Any, make_weather_config: Any) -> None:
    scene = _turbine_scenario(make_params, make_weather_config)
    points = {
        f"channel_{i:03d}": {
            "variable_id": "active_power",
            "data_type": "float32",
            "derived": {
                "gain": 0.95 + i / 12500,
                "offset": i * 0.01,
                "amplitude": i * 0.2,
                "period_seconds": 3 + (i % 37) * 0.1,
                "phase": i % 29 * 0.19,
            },
        }
        for i in range(500)
    }
    devices = ("a", "b")
    scene = replace(
        scene,
        devices=devices,
        points={
            (device, name): meta for device in devices for name, meta in reversed(points.items())
        },
        bindings={device: {"device_id": device, "model_ref": "wtg-model"} for device in devices},
    )
    full = PhysicalEngine(scene)
    sim = SimulationCoordinator(scene)
    assert sim.physical is not None and sim._table is not None
    saved: tuple[object, ...] = ()
    initial: tuple[object, ...] = ()
    for index in range(1, 51):
        if index == 6:
            for engine in (full, sim.physical):
                engine.set_inputs("a", {"active_power_setpoint": 1000.0, "control_mode": 1.0})
        reference = full.advance(0.1, index)
        if 4 <= index <= 9:
            sim.physical.advance_state(0.1, index)
            continue
        frames = sim.advance(index, 0.1, 43)
        for device in devices:
            assert frames[device] == tuple(reference[(device, k)] for k in sim.names[device])
        if index == 1:
            saved = frames["a"]
            initial = tuple(reference[("a", k)] for k in sim.names["a"])
        assert saved == initial
    assert sim.physical.last == full.last
    assert sim.physical.inputs["a"] != sim.physical.inputs["b"]


@pytest.mark.asyncio
async def test_reuse_after_completion_only(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DG_TEST_TOKEN", "t" * 40)
    client = GatewayRpcClient("DG_TEST_TOKEN")
    gate = asyncio.Event()
    entered = asyncio.Event()
    requests = []

    async def update(
        request: gw.UpdateVariablesRequest, **kwargs: Any
    ) -> gw.UpdateVariablesResponse:
        requests.append(request)
        if len(requests) == 1:
            entered.set()
            await gate.wait()
        reply = gw.UpdateVariablesResponse()
        for item in request.values:
            reply.results.add(variable_id=item.variable_id, success=True)
        return reply

    monkeypatch.setattr(client, "_stub", lambda _: Mock(UpdateVariables=update))
    names = ("a", "b", "c")
    first = asyncio.create_task(client.update("e", "g", "t", Columns(names, (1.0, 2, False)), 1))
    await entered.wait()
    await client.update("e", "g", "t", Columns(names, (True, 3.0, -2)), 1)
    assert requests[0] is not requests[1]
    assert tuple(decode_scalar(x.value) for x in requests[0].values) == (1.0, 2, False)
    gate.set()
    await first
    await client.update("e", "g", "t", Columns(names, (True, 2**63, -5.0)), 1)
    assert requests[2] is requests[0]
    assert tuple(decode_scalar(x.value) for x in requests[2].values) == (True, 2**63, -5.0)
    await client.update("e", "g", "other", Columns(names, (1, 2, 3)), 1)
    assert requests[3] is not requests[2]
    await client.close()
    assert not client._idle


@pytest.mark.asyncio
async def test_fresh_ack_and_order(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DG_TEST_TOKEN", "t" * 40)
    client = GatewayRpcClient("DG_TEST_TOKEN")
    reply = gw.UpdateVariablesResponse()
    reply.results.add(variable_id="x", success=True)
    reply.results.add(variable_id="y", success=True)

    async def update(*args: Any, **kwargs: Any) -> gw.UpdateVariablesResponse:
        return reply

    monkeypatch.setattr(client, "_stub", lambda _: Mock(UpdateVariables=update))

    async def send() -> Any:
        return await client.update("e", "g", "t", Columns(("x", "y"), (1.0, 2.0)), 1)

    first = await send()
    assert await send() is first
    reply.results[1].success = False
    reply.results[1].error_code = "denied"
    assert (await send())[1].error_code == "denied"
    del reply.results[0]
    assert len(await send()) == 1
    with pytest.raises(ValueError, match="finite"):
        await client.update("e", "g", "t", Columns(("x",), (float("nan"),)), 1)
    await client.close()
