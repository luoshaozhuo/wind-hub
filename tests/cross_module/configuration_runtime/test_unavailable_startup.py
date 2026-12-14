"""启动入口通过回环配置服务收到 UNAVAILABLE 时不得提前创建业务服务器。"""

import asyncio
from importlib import import_module

import grpc
import pytest

from contracts import configuration_pb2_grpc as rpc
from core.infrastructure.runtime_config import RuntimeBootstrap

pytestmark = [pytest.mark.cross_module, pytest.mark.reliability, pytest.mark.mock_service]


@pytest.mark.parametrize(
    "module",
    [
        "collector",
        "sink_service",
        "commander",
        "data_generator",
        "industrial_gateway",
        "storage_service",
    ],
)
@pytest.mark.asyncio
async def test_no_business_server_before_configuration(
    module: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    implementation = import_module(f"{module}.main")
    attempts: asyncio.Queue[str] = asyncio.Queue()

    class Unavailable(rpc.ConfigurationServiceServicer):
        async def GetServiceRuntimeConfig(self, request, context):  # noqa: N802
            attempts.put_nowait(request.service_id)
            await context.abort(grpc.StatusCode.UNAVAILABLE, "isolated configuration outage")

    def reject(*args, **kwargs):
        pytest.fail("在获取有效配置前创建业务 gRPC Server")

    server = grpc.aio.server()
    rpc.add_ConfigurationServiceServicer_to_server(Unavailable(), server)
    port = server.add_insecure_port("127.0.0.1:0")
    await server.start()
    bootstrap = RuntimeBootstrap(service_id=module, configuration_endpoint=f"127.0.0.1:{port}")
    monkeypatch.setattr(RuntimeBootstrap, "from_environment", classmethod(lambda cls: bootstrap))
    monkeypatch.setattr(grpc.aio, "server", reject)
    task = asyncio.create_task(implementation.serve())
    try:
        assert await asyncio.wait_for(attempts.get(), 5) == module
        if module in ("collector", "sink_service"):
            assert await asyncio.wait_for(attempts.get(), 5) == module
            assert not task.done()
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        else:
            with pytest.raises(grpc.aio.AioRpcError) as error:
                await asyncio.wait_for(task, 5)
            assert error.value.code() == grpc.StatusCode.UNAVAILABLE
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        await server.stop(0)
