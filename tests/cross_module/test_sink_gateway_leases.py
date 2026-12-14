"""在回环 gRPC 上验证 Sink 和 Gateway 的租约、逐点结果与写事件边界。"""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import NoReturn

import grpc
import pytest

from contracts import industrial_gateway_pb2 as pb
from contracts import industrial_gateway_pb2_grpc as rpc
from industrial_gateway.application.runtime import GatewayApplicationRuntime
from industrial_gateway.infrastructure.adapters.inbound.grpc.data_server import GatewayGrpcService
from industrial_gateway.infrastructure.observability import GatewayObservability
from sink_service.application.delivery_point import DeliveryPoint
from sink_service.infrastructure.adapters.outbound.gateway import GatewayOutput

pytestmark = [pytest.mark.cross_module, pytest.mark.functional, pytest.mark.mock_service]


class _Forwarder:
    def capture(self, **kwargs: object) -> NoReturn:
        raise AssertionError("注入不应生成控制命令")


@pytest.mark.asyncio
async def test_sink_lease_partial_update_and_stale_generation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = "test-only-sink-" + "x" * 32
    key = "WIND_HUB_GATEWAY_SINK_TOKEN"
    monkeypatch.setenv(key, token)
    caller = SimpleNamespace(caller_id="sink", token_env=key, permissions=("inject",))
    security = SimpleNamespace(callers=[caller])
    settings = SimpleNamespace(
        desired_state="STOP", device_id="wtg", control=SimpleNamespace(enabled=True)
    )
    variables = {name: SimpleNamespace(data_type="float32") for name in ("power", "speed")}
    config = SimpleNamespace(
        service=SimpleNamespace(security=security),
        servers={"g1": SimpleNamespace(settings=settings, variables=variables)},
        revision="a" * 64,
    )
    runtime = GatewayApplicationRuntime(
        config,
        build_listener=lambda *args: None,
        build_forwarder=lambda *args: _Forwarder(),
        observability=GatewayObservability(window_seconds=60, interval_ms=1000),
    )
    server = grpc.aio.server()
    rpc.add_IndustrialGatewayServiceServicer_to_server(GatewayGrpcService(runtime), server)
    endpoint = f"127.0.0.1:{server.add_insecure_port('127.0.0.1:0')}"
    output = GatewayOutput(
        endpoint=endpoint,
        gateway_id="g1",
        owner_id="sink-generation-1",
        mappings={("wtg", "p"): ("power",), ("wtg", "s"): ("speed",)},
        timeout_ms=3000,
        lease_ms=10000,
        max_batch_size=10,
    )
    store = runtime.instances["g1"].store
    await server.start()
    try:
        await output.open()
        try:
            now = datetime.now(UTC)
            point = DeliveryPoint(
                wind_farm_id="farm",
                collector_id="collector",
                task_id="task",
                device_type="wind",
                device_id="wtg",
                point_table_id="table",
                batch_id="batch",
                point_id="p",
                sample_id="sample",
                value=41.5,
                quality="good",
                sample_time=now,
                publish_time=now,
                receive_time=now,
                max_staleness_ms=30000,
            )
            receipt = await output.write_batch((point,))
            assert receipt.delivered == (0,)
            assert store.read("power").value == 41.5
            request = pb.UpdateVariablesRequest(gateway_id="g1", lease_token=output._lease_token)
            request.values.add(variable_id="power").value.double_value = 42.5
            request.values.add(variable_id="speed").value.string_value = "invalid"
            metadata = (("authorization", f"Bearer {token}"),)
            async with grpc.aio.insecure_channel(endpoint) as channel:
                client = rpc.IndustrialGatewayServiceStub(channel)
                reply = await client.UpdateVariables(request, metadata=metadata, timeout=5)
                assert [(r.variable_id, r.success) for r in reply.results] == [
                    ("power", True),
                    ("speed", False),
                ]
                assert reply.results[1].error_code
                assert store.read("speed").value is None
                snapshot = store.read("power")
                assert snapshot.value == 42.5
        finally:
            await output.close()
        async with grpc.aio.insecure_channel(endpoint) as channel:
            client = rpc.IndustrialGatewayServiceStub(channel)
            with pytest.raises(grpc.aio.AioRpcError) as stale:
                await client.UpdateVariables(request, metadata=metadata, timeout=5)
            assert stale.value.code() == grpc.StatusCode.FAILED_PRECONDITION
        assert store.read("power") == snapshot
        assert not runtime.write_events
    finally:
        await server.stop(0)
