"""单网关租约等待不得阻塞其他网关或越过配置切换。"""

import asyncio
from dataclasses import replace
from unittest.mock import Mock

import pytest

from industrial_gateway.application.runtime import GatewayApplicationRuntime
from industrial_gateway.application.variable_leases import ClaimRequest, LeaseError
from industrial_gateway.infrastructure.config.resolution import (
    ResolvedGateway,
    ResolvedServer,
    ResolvedVariable,
)
from industrial_gateway.infrastructure.config.schema import (
    ControlTarget,
    ServerConfig,
    ServerControl,
)

pytestmark = pytest.mark.module


def _config() -> ResolvedGateway:
    servers = {}
    for i in range(1, 3):
        key = f"g{i}"
        settings = ServerConfig(
            server_id=key,
            device_id=f"d{i}",
            listen_host="127.0.0.1",
            listen_port=15000 + i,
            control=ServerControl(enabled=False, target=ControlTarget(kind="none")),
        )
        servers[key] = ResolvedServer(
            settings,
            "modbus",
            {"status_word": ResolvedVariable("status_word", "uint16", {})},
            (),
            1,
        )
    return ResolvedGateway(service=Mock(), servers=servers, revision="test")


@pytest.mark.asyncio
@pytest.mark.parametrize("action", ["stop", "reload"])
async def test_lease_wait_is_local_and_configuration_drains(action: str) -> None:
    config = _config()
    runtime = GatewayApplicationRuntime(
        config, build_listener=lambda *_: None, build_forwarder=Mock(), observability=Mock()
    )
    first = runtime.instances["g1"]
    second = runtime.instances["g2"].store
    claim = ClaimRequest("g1", "gen", "writer", ("status_word",), "ACQUIRE", lease_ms=10000)
    token = (await runtime.claim_targets(claim)).lease_token
    async with runtime.variable_leases.exclusive("g1"):
        blocked = asyncio.create_task(
            runtime.update_variables("g1", [("status_word", 1)], token, "writer")
        )
        await asyncio.sleep(0)
        async with asyncio.timeout(1):
            other = await runtime.claim_targets(replace(claim, gateway_id="g2"))
            result = await runtime.update_variables(
                "g2", [("status_word", 2)], other.lease_token, "writer"
            )
            assert result[0].success and second.read("status_word").value == 2
        assert not blocked.done()
        cancelled = asyncio.create_task(
            runtime.update_variables("g1", [("status_word", 3)], token, "writer")
        )
        await asyncio.sleep(0)
        cancelled.cancel()
        with pytest.raises(asyncio.CancelledError):
            await cancelled
        if action == "reload":
            changed = replace(config.servers["g1"], unit_id=2)
            reload_task = asyncio.create_task(
                runtime.reconfigure(
                    replace(config, servers={**config.servers, "g1": changed}, revision="next")
                )
            )
        else:
            stop_task = asyncio.create_task(runtime.stop_requested("g1", "test"))
        await asyncio.sleep(0)
        assert not (reload_task if action == "reload" else stop_task).done()
        if action == "stop":
            async with asyncio.timeout(1):
                await runtime.update_variables(
                    "g2", [("status_word", 5)], other.lease_token, "writer"
                )
            assert second.read("status_word").value == 5
    assert (await blocked)[0].success
    if action == "reload":
        await reload_task
        assert runtime.instances["g1"] is not first
        with pytest.raises(LeaseError):
            await runtime.update_variables("g1", [("status_word", 4)], token, "writer")
    else:
        await stop_task
    assert first.store.read("status_word").value == 1
