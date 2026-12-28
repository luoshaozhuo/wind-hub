"""真实 gRPC 运行状态、能力、鉴权、热更新与有界订阅。"""

import asyncio
from contextlib import closing
from pathlib import Path

import grpc
import pytest

from contracts import common_pb2 as pb
from contracts import common_pb2_grpc as wire
from contracts import configuration_pb2 as config
from core.infrastructure.common_runtime import ProcessIdentity
from core.infrastructure.runtime_config import RuntimeBootstrap, get_runtime_config
from energy_evaluator.infrastructure.adapters.outbound.ledger import Ledger
from energy_evaluator.infrastructure.service import Service, load
from energy_evaluator.main import build_server

pytestmark = pytest.mark.module


@pytest.mark.asyncio
async def test_process_common(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    tokens = {}
    for i, role in enumerate(("query", "config", "delete", "task")):
        token = str(i) * 32
        tokens[role] = (("authorization", "Bearer " + token),)
        monkeypatch.setenv(f"WIND_HUB_ENERGY_EVALUATOR_{role.upper()}_TOKEN", token)
    query = tokens["query"]
    admin = tokens["config"]
    dto = config.ServiceRuntimeConfigResponse(
        service_id="ee", service_type=config.SERVICE_ENERGY_EVALUATOR, config_hash="a" * 64
    )
    c = dto.energy_evaluator
    c.service_id = "ee"
    c.enabled = True
    c.farm_id = "f"
    c.bind_host = "127.0.0.1"
    c.port = 55222
    c.options.result_path = str(tmp_path / "ee.sqlite")
    c.options.queue_limit = 32

    class Source:
        async def GetServiceRuntimeConfig(self, request, context):  # noqa: N802
            assert request.service_type == config.SERVICE_ENERGY_EVALUATOR
            return dto

    provider = grpc.aio.server()
    provider.add_generic_rpc_handlers(
        (
            grpc.method_handlers_generic_handler(
                config.DESCRIPTOR.services_by_name["ConfigurationService"].full_name,
                {
                    "GetServiceRuntimeConfig": grpc.unary_unary_rpc_method_handler(
                        Source().GetServiceRuntimeConfig,
                        request_deserializer=config.GetServiceRuntimeConfigRequest.FromString,
                        response_serializer=config.ServiceRuntimeConfigResponse.SerializeToString,
                    )
                },
            ),
        )
    )
    addr = f"127.0.0.1:{provider.add_insecure_port('127.0.0.1:0')}"
    await provider.start()
    try:
        boot = RuntimeBootstrap("ee", addr)
        source = await get_runtime_config(boot, config.SERVICE_ENERGY_EVALUATOR)
        prepared = await load(boot, source, "domain", ())
        with closing(Ledger(Path(c.options.result_path))) as ledger:
            service = Service(boot, source, prepared, ledger, "domain", ())
            from energy_evaluator.infrastructure.adapters.outbound.history import History

            service.attach_storage(History("127.0.0.1:59999", "x" * 32))
            server = build_server(service, ProcessIdentity("ee", "energy_evaluator", "test", "1"))
            port = server.add_insecure_port("127.0.0.1:0")
            await server.start()
            monitor = asyncio.create_task(service.monitor())
            try:
                async with grpc.aio.insecure_channel(f"127.0.0.1:{port}") as channel:
                    stub = wire.CommonServiceStub(channel)
                    assert (
                        await stub.GetServiceInfo(pb.Empty(), metadata=query)
                    ).service_id == "ee"
                    assert (
                        await stub.GetServiceStatus(pb.Empty(), metadata=query)
                    ).runtime_state == pb.RUNTIME_READY
                    caps = await stub.GetCapabilities(pb.Empty(), metadata=query)
                    assert len(caps.rpc_names) == 18
                    assert "StartReplay" not in caps.rpc_names
                    assert (await stub.GetEvents(pb.GetEventsRequest(), metadata=query)).events[
                        0
                    ].error_code == "START"
                    assert (await stub.GetMetrics(pb.GetMetricsRequest(), metadata=query)).metrics
                    assert (
                        await stub.Diagnose(pb.DiagnoseRequest(), metadata=query)
                    ).overall_status == "PASS"
                    sub = stub.Watch(
                        pb.WatchRequest(topic="service.status"), metadata=query, timeout=3
                    )
                    frame = await sub.read()
                    assert isinstance(frame, pb.WatchFrame) and frame.config_hash == dto.config_hash
                    sub.cancel()
                    with pytest.raises(grpc.aio.AioRpcError) as error:
                        await stub.GetConfig(pb.Empty(), metadata=query)
                    assert error.value.code() == grpc.StatusCode.PERMISSION_DENIED
                    assert (
                        await stub.GetConfig(pb.Empty(), metadata=admin)
                    ).config_hash == dto.config_hash
                    dto.config_hash = "b" * 64
                    req = pb.ReloadConfigRequest(request_id="1")
                    assert (
                        await stub.ReloadConfig(req, metadata=admin)
                    ).result == pb.RELOAD_APPLIED
                    dto.config_hash = "c" * 64
                    c.options.queue_limit = 64
                    req.request_id = "2"
                    reply = await stub.ReloadConfig(req, metadata=admin)
                    assert (
                        reply.result == pb.RELOAD_RESTART_REQUIRED and reply.config_hash == "b" * 64
                    )
            finally:
                service.stopping = True
                await server.stop(0)
                await monitor
    finally:
        await provider.stop(0)
