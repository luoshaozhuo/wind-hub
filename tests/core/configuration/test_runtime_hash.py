"""通过真实 gRPC 通道检查业务启动配置的权威 Hash 边界。"""

import grpc
import pytest

from contracts import configuration_pb2 as pb
from contracts import configuration_pb2_grpc as rpc
from core.infrastructure.runtime_config import RuntimeBootstrap, get_runtime_config

pytestmark = [pytest.mark.module, pytest.mark.functional, pytest.mark.mock_service]


@pytest.mark.asyncio
async def test_configuration_hash_is_authoritative() -> None:
    response = pb.ServiceRuntimeConfigResponse(
        service_id="collector-a", service_type=pb.SERVICE_COLLECTOR
    )
    response.collector.service.service_id = response.service_id

    class Configuration(rpc.ConfigurationServiceServicer):
        async def GetServiceRuntimeConfig(self, request, context):  # noqa: N802
            assert request.service_id == response.service_id
            return response

    server = grpc.aio.server()
    rpc.add_ConfigurationServiceServicer_to_server(Configuration(), server)
    port = server.add_insecure_port("127.0.0.1:0")
    bootstrap = RuntimeBootstrap(response.service_id, f"127.0.0.1:{port}")
    await server.start()
    try:
        for invalid in ("", "a" * 63, "b" * 65, "A" * 64, "z" * 64, "a" * 63 + " "):
            response.config_hash = invalid
            with pytest.raises(ValueError, match="invalid service configuration hash"):
                await get_runtime_config(bootstrap, response.service_type)
        for valid in ("ab" * 32, "ca" * 32):
            response.config_hash = valid
            loaded = await get_runtime_config(bootstrap, response.service_type)
            assert loaded.config_hash == valid and loaded.config == response
    finally:
        await server.stop(0)


@pytest.mark.parametrize("role", ["collector", "commander", "sink", "gateway", "generator"])
@pytest.mark.asyncio
async def test_bootstrap_rejects_alias_and_does_not_fallback_on_dns_failure(
    monkeypatch: pytest.MonkeyPatch, role: str
) -> None:
    kinds = {
        "collector": pb.SERVICE_COLLECTOR,
        "commander": pb.SERVICE_COMMANDER,
        "sink": pb.SERVICE_SINK,
        "gateway": pb.SERVICE_GATEWAY,
        "generator": pb.SERVICE_DATA_GENERATOR,
    }
    monkeypatch.setenv("SERVICE_ID", role)
    for host in ("127.0.0.1", "configuration.invalid", "localhost"):
        monkeypatch.setenv("CONFIGURATION_ENDPOINT", f"{host}:50051")
        with pytest.raises(ValueError, match="configuration:<port>"):
            RuntimeBootstrap.from_environment()
    monkeypatch.setenv("CONFIGURATION_ENDPOINT", "configuration:50051")
    attempted = []

    def unavailable(endpoint, **options):
        attempted.append(endpoint)
        raise OSError("DNS unavailable")

    monkeypatch.setattr(grpc.aio, "insecure_channel", unavailable)
    with pytest.raises(OSError, match="DNS unavailable"):
        await get_runtime_config(RuntimeBootstrap.from_environment(), kinds[role])
    assert attempted == ["configuration:50051"]
