"""在回环监听器上验证 Gateway 生命周期、只读诊断与换代租约。"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import grpc
import pytest
from pymodbus.client import AsyncModbusTcpClient

from contracts import common_pb2 as common
from contracts import common_pb2_grpc as common_rpc
from contracts import industrial_gateway_pb2 as gateway
from contracts import industrial_gateway_pb2_grpc as rpc
from industrial_gateway.application.runtime import GatewayApplicationRuntime
from industrial_gateway.application.variable_leases import ClaimRequest, LeaseError
from industrial_gateway.infrastructure.adapters.inbound.grpc.data_server import GatewayGrpcService
from industrial_gateway.infrastructure.adapters.inbound.grpc.service import GatewayCommonService
from industrial_gateway.infrastructure.adapters.inbound.modbus.codec import RegisterMapping
from industrial_gateway.infrastructure.adapters.inbound.modbus.server import DeviceModbusServer
from industrial_gateway.infrastructure.observability import GatewayObservability
from tests.support.gateway_writes import write_ids
from tests.support.process import free_port

pytestmark = [
    pytest.mark.module,
    pytest.mark.functional,
    pytest.mark.modbus,
    pytest.mark.real_service,
]


def _view(port: int) -> SimpleNamespace:
    return SimpleNamespace(
        settings=SimpleNamespace(
            desired_state="STOP",
            device_id="wtg",
            listen_port=port,
            control=SimpleNamespace(enabled=False, mappings=()),
        ),
        variables={"power": SimpleNamespace(data_type="uint16", scale=1, offset=0)},
    )


def _listener(name: str, view: Any, store: Any, callback: Any) -> DeviceModbusServer:
    return DeviceModbusServer(
        host="127.0.0.1",
        port=view.settings.listen_port,
        unit_id=7,
        mappings=(RegisterMapping(view.settings.device_id, "power", "holding", 0, "uint16"),),
        store=store,
        on_write=callback,
        allowed_writes=frozenset({"power"}),
    )


async def test_reload_replaces_only_changed_view_and_fences_its_lease(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = "test-gw-" + "q" * 40
    key = "WIND_HUB_GW_TEST_ADMIN"
    monkeypatch.setenv(key, token)
    admin = SimpleNamespace(caller_id="admin", token_env=key, permissions=("lifecycle", "diagnose"))
    service = SimpleNamespace(security=SimpleNamespace(callers=[admin]), grpc=None, metrics=None)
    port = free_port()
    views = {"g1": _view(port), "g2": _view(free_port())}
    config = SimpleNamespace(service=service, revision="a" * 64, servers=views)
    runtime = GatewayApplicationRuntime(
        config,
        build_listener=_listener,
        build_forwarder=lambda *args: pytest.fail("no command forwarding configured"),
        observability=GatewayObservability(window_seconds=60, interval_ms=1000),
    )
    server = grpc.aio.server()
    rpc.add_IndustrialGatewayServiceServicer_to_server(GatewayGrpcService(runtime), server)
    from unittest.mock import Mock

    endpoint_runtime: Any = runtime
    common_rpc.add_CommonServiceServicer_to_server(
        GatewayCommonService(endpoint_runtime, Mock(), "gateway"), server
    )
    endpoint = f"127.0.0.1:{server.add_insecure_port('127.0.0.1:0')}"
    options: dict[str, Any] = {"metadata": (("authorization", f"Bearer {token}"),), "timeout": 5}
    await server.start()
    try:
        async with grpc.aio.insecure_channel(endpoint) as channel:
            client = rpc.IndustrialGatewayServiceStub(channel)
            diagnostic = common_rpc.CommonServiceStub(channel)
            operation = common.OperationRequest(id="g1", expected_revision=config.revision)
            started = await client.StartGateway(operation, **options)
            assert started.accepted and started.actual_state == "RUNNING"
            first, second = runtime.instances["g1"], runtime.instances["g2"]
            leases = {}
            for name in views:
                claim = await runtime.claim_targets(
                    ClaimRequest(name, "sink", "user", ("power",), "ACQUIRE", lease_ms=60000)
                )
                assert claim.accepted
                leases[name] = claim.lease_token
            modbus = AsyncModbusTcpClient("127.0.0.1", port=port, timeout=5)
            try:
                assert await modbus.connect()
                assert not (await modbus.write_register(0, 42, device_id=7)).isError()
            finally:
                modbus.close()
            history = tuple(write_ids(runtime))
            assert len(history) == 1 and first.store.read("power").value == 42
            snapshot = first.store.read("power")
            report = await diagnostic.Diagnose(common.DiagnoseRequest(target_id="g1"), **options)
            assert report.overall_status == "UNKNOWN"
            assert [(s.stage, s.status) for s in report.stages] == [
                ("injection", "UNKNOWN"),
                ("protocol", "UNKNOWN"),
                ("control", "NOT_SUPPORTED"),
            ]
            assert {e.name: e.value for e in report.stages[1].evidence}["g1.listener"] == "true"
            assert first.store.read("power") == snapshot and tuple(write_ids(runtime)) == history
            stopped = await client.StopGateway(operation, **options)
            assert stopped.accepted and stopped.actual_state == "STOPPED"
            assert first.protocol_server is not None and not first.protocol_server.is_serving
            replacement = _view(free_port())
            replacement.settings.read_stale_after_ms = 5000
            candidate = SimpleNamespace(
                service=service, revision="b" * 64, servers={"g1": replacement, "g2": views["g2"]}
            )
            results, restart = await runtime.reconfigure(candidate)
            assert not restart
            assert {r.object_id: r.status for r in results} == {"g1": "APPLIED", "g2": "UNCHANGED"}
            assert runtime.instances["g1"] is not first and runtime.instances["g2"] is second
            current = runtime.instances["g1"].store
            assert current.read("power") == snapshot
            with pytest.raises(LeaseError, match="LEASE_LOST"):
                await runtime.update_variables("g1", [("power", 99)], leases["g1"], "user")
            await runtime.update_variables("g2", [("power", 17)], leases["g2"], "user")
            assert second.store.read("power").value == 17
            with pytest.raises(grpc.aio.AioRpcError) as stale:
                await client.StartGateway(operation, **options)
            assert stale.value.code() == grpc.StatusCode.ABORTED
            assert current.read("power") == snapshot and tuple(write_ids(runtime)) == history
            # 连续换代，包括回到原先的监听端口。旧租约不得因配置回退而复活。
            retired = [leases["g1"]]
            ports = (port, replacement.settings.listen_port, port)
            for generation, next_port in enumerate(ports, 1):
                previous = runtime.instances["g1"]
                claim = await runtime.claim_targets(
                    ClaimRequest("g1", "sink", "user", ("power",), "ACQUIRE", lease_ms=60000)
                )
                assert claim.accepted and claim.lease_token not in retired
                retired.append(claim.lease_token)
                await runtime.update_variables(
                    "g1", [("power", generation)], claim.lease_token, "user"
                )
                retained = previous.store.read("power")
                changed = _view(next_port)
                changed.settings.read_stale_after_ms = 5000 + generation
                next_config = SimpleNamespace(
                    service=service,
                    revision=f"{generation:064x}",
                    servers={"g1": changed, "g2": views["g2"]},
                )
                results, restart = await runtime.reconfigure(next_config)
                assert not restart
                assert {r.object_id: r.status for r in results} == {
                    "g1": "APPLIED",
                    "g2": "UNCHANGED",
                }
                assert runtime.instances["g2"] is second
                assert runtime.instances["g1"] is not previous
                for token in retired:
                    with pytest.raises(LeaseError, match="LEASE_LOST"):
                        await runtime.update_variables("g1", [("power", 99)], token, "user")
                assert runtime.instances["g1"].store.read("power") == retained
                await runtime.update_variables("g2", [("power", generation)], leases["g2"], "user")
                assert second.store.read("power").value == generation
                assert tuple(write_ids(runtime)) == history
    finally:
        await server.stop(0)
        await runtime.stop()


async def test_no_simulation_permit_rpc():
    assert (
        "PrepareProtocolWrite"
        not in gateway.DESCRIPTOR.services_by_name["IndustrialGatewayService"].methods_by_name
    )
