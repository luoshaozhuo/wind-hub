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
