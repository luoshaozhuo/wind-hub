"""在回环监听器上验证 Gateway 生命周期、只读诊断与换代租约。"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import grpc
import pytest
from pymodbus.client import AsyncModbusTcpClient

from contracts import common_pb2 as common
from contracts import common_pb2_grpc as common_rpc
from contracts import data_generator_pb2_grpc as dg_rpc
from contracts import industrial_gateway_pb2 as gateway
from contracts import industrial_gateway_pb2_grpc as rpc
from contracts.execution_identity import expected_execution, new_command_id
from industrial_gateway.application.runtime import GatewayApplicationRuntime
from industrial_gateway.application.variable_leases import ClaimRequest, LeaseError
from industrial_gateway.infrastructure.adapters.inbound.grpc.data_server import GatewayGrpcService
from industrial_gateway.infrastructure.adapters.inbound.grpc.service import GatewayCommonService
from industrial_gateway.infrastructure.adapters.inbound.modbus.codec import RegisterMapping
from industrial_gateway.infrastructure.adapters.inbound.modbus.server import DeviceModbusServer
from industrial_gateway.infrastructure.observability import GatewayObservability
from tests.industrial_gateway.lifecycle.test_generator_rpc_client import (
    DEVICE_ID,
    GENERATION_ID,
    POINT_ID,
    SCENARIO_ID,
    TOKEN,
    TOKEN_ENV,
    ScriptedGeneratorService,
)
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
        variables={"power": SimpleNamespace(data_type="uint16")},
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
    common_rpc.add_CommonServiceServicer_to_server(
        GatewayCommonService(runtime, None, "gateway"), server
    )
    endpoint = f"127.0.0.1:{server.add_insecure_port('127.0.0.1:0')}"
    options = {"metadata": (("authorization", f"Bearer {token}"),), "timeout": 5}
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
            history = tuple(runtime.write_events)
            assert [(event.variable_id, event.value) for event in history] == [("power", 42)]
            snapshot = first.store.read("power")
            report = await diagnostic.Diagnose(common.DiagnoseRequest(target_id="g1"), **options)
            assert report.overall_status == "UNKNOWN"
            assert [(s.stage, s.status) for s in report.stages] == [
                ("injection", "UNKNOWN"),
                ("protocol", "UNKNOWN"),
                ("control", "NOT_SUPPORTED"),
            ]
            assert {e.name: e.value for e in report.stages[1].evidence}["g1.listener"] == "true"
            assert first.store.read("power") == snapshot and tuple(runtime.write_events) == history
            stopped = await client.StopGateway(operation, **options)
            assert stopped.accepted and stopped.actual_state == "STOPPED"
            assert not first.protocol_server.is_serving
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
            assert current.read("power") == snapshot and tuple(runtime.write_events) == history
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
                assert tuple(runtime.write_events) == history
    finally:
        await server.stop(0)
        await runtime.stop()


async def test_simulation_command_replay_and_execution_evidence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """经两个回环 RPC 核对一次提交、重放与独立的执行证据。"""
    caller = SimpleNamespace(
        caller_id="commander",
        token_env="WIND_HUB_TEST_SIMULATION_CALLER",
        permissions=("simulation_execute",),
    )
    token = "commander-" + "c" * 40
    monkeypatch.setenv(caller.token_env, token)
    monkeypatch.setenv(TOKEN_ENV, TOKEN)
    generator = ScriptedGeneratorService(evidence_state="PENDING")
    upstream = grpc.aio.server()
    dg_rpc.add_DataGeneratorServiceServicer_to_server(generator, upstream)
    address = f"127.0.0.1:{upstream.add_insecure_port('127.0.0.1:0')}"
    view = _view(free_port())
    view.settings.device_id = DEVICE_ID
    view.settings.control = SimpleNamespace(
        enabled=True,
        mappings=(SimpleNamespace(target_point_id=POINT_ID),),
        simulation=SimpleNamespace(endpoint=address, token_env=TOKEN_ENV, scenario_id=SCENARIO_ID),
    )
    config = SimpleNamespace(
        service=SimpleNamespace(security=SimpleNamespace(callers=[caller])),
        revision="a" * 64,
        servers={"g1": view},
    )
    forwarder = AsyncMock()
    runtime = GatewayApplicationRuntime(
        config,
        build_listener=_listener,
        build_forwarder=lambda *args: forwarder,
        observability=GatewayObservability(window_seconds=60, interval_ms=1000),
    )
    server = grpc.aio.server()
    rpc.add_IndustrialGatewayServiceServicer_to_server(GatewayGrpcService(runtime), server)
    endpoint = f"127.0.0.1:{server.add_insecure_port('127.0.0.1:0')}"
    options = {"metadata": (("authorization", f"Bearer {token}"),), "timeout": 5}
    request = gateway.SimulationCommandRequest(
        gateway_id="g1",
        device_id=DEVICE_ID,
        point_id=POINT_ID,
        request_id="sim-1",
        expected_revision=config.revision,
        value=common.ScalarValue(double_value=1500.0),
    )
    query = gateway.SimulationExecutionQuery(gateway_id="g1", request_id=request.request_id)
    await upstream.start()
    try:
        await runtime.start()
        await runtime.start_server("g1")
        await server.start()
        async with grpc.aio.insecure_channel(endpoint) as channel:
            client = rpc.IndustrialGatewayServiceStub(channel)
            # 首次拒绝即使丢包，也能按原身份复核，不能为过期请求触发模型写入。
            expired = gateway.SimulationCommandRequest()
            expired.CopyFrom(request)
            expired.request_id = new_command_id()
            expired.expires_at.FromDatetime(datetime.now(UTC) - timedelta(seconds=1))
            refused = await client.ExecuteSimulationCommand(expired, **options)
            assert not refused.accepted and refused.state == "REJECTED"
            assert refused.error_code == "EXPIRED"
            assert refused.execution_id == expected_execution(expired.request_id, "g1")
            lookup = gateway.SimulationExecutionQuery(
                gateway_id="g1", request_id=expired.request_id
            )
            assert await client.GetSimulationExecutionResult(lookup, **options) == refused
            assert await client.ExecuteSimulationCommand(expired, **options) == refused
            assert not generator.update_calls and not generator.execution_calls

            request.expires_at.FromDatetime(datetime.now(UTC) + timedelta(seconds=15))
            generator.expected_expires_ns = request.expires_at.ToNanoseconds()
            accepted = await client.ExecuteSimulationCommand(request, **options)
            assert accepted.accepted and accepted.state == "ACCEPTED"
            assert accepted.request_id == request.request_id and accepted.execution_id
            assert accepted.effective_step == 12 and not generator.execution_calls
            assert await client.ExecuteSimulationCommand(request, **options) == accepted
            for state in ("PENDING", "APPLIED"):
                generator.evidence_state = state
                result = await client.GetSimulationExecutionResult(query, **options)
                assert result.accepted and result.state == state
                assert result.execution_id == accepted.execution_id
                assert result.request_id == request.request_id and result.effective_step == 12
            (update,) = generator.update_calls
            assert update.device_id == DEVICE_ID and update.generation_id == GENERATION_ID
            assert update.request_id == request.request_id
            (point,) = update.values
            assert point.point_id == POINT_ID and point.value == request.value
            assert [(q.generation_id, q.request_id) for q in generator.execution_calls] == [
                (GENERATION_ID, request.request_id),
                (GENERATION_ID, request.request_id),
            ]
            assert not runtime.write_events
            forwarder.capture.assert_not_called()
    finally:
        await server.stop(0)
        await upstream.stop(0)
        await runtime.stop()
