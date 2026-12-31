"""启动入口通过回环配置服务收到 UNAVAILABLE 时不得提前创建业务服务器。"""

import asyncio
from importlib import import_module

import grpc
import pytest

from contracts import configuration_pb2_grpc as rpc
from core.infrastructure.runtime_config import RuntimeBootstrap

pytestmark = [pytest.mark.cross_module, pytest.mark.reliability]


@pytest.mark.mock_service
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


@pytest.mark.parametrize("module", ["collector", "sink_service"])
@pytest.mark.asyncio
@pytest.mark.real_service
async def test_configuration_recovery_serves_pinned_hash_until_sigterm(
    module,
    tmp_path,
    nats_service,
    redis_service,
) -> None:
    """子进程使用正式 serve，配置对端先拒绝两次，再提供隔离的有效 DTO。"""
    import os
    import sys
    from uuid import uuid4

    from configuration_service.infrastructure.persistence.sqlite_repository import (
        ConfigurationReader,
    )
    from contracts import common_pb2 as common
    from contracts import common_pb2_grpc as common_rpc
    from contracts import configuration_pb2 as cfg
    from tests.cross_module.configuration_runtime.test_xmod_tc_002_configuration_reload import (
        SERVICE,
        _isolated_seed,
    )
    from tests.sink_service.test_realtime_real_link import _config
    from tests.support.process import free_port

    business_port = free_port()
    if module == "collector":
        response = ConfigurationReader(_isolated_seed(tmp_path)).get_runtime_config(
            cfg.SERVICE_COLLECTOR, SERVICE
        )
        dto = response.collector
        # 不连接种子中的任何设备，单独验证配置恢复和服务启动。
        dto.ClearField("tasks")
        dto.ClearField("redis_targets")
        dto.ClearField("redis_deliveries")
        dto.ClearField("live_tasks")
        dto.ClearField("devices")
        dto.broker.hostname = "127.0.0.1"
        dto.broker.port = int(nats_service.rsplit(":", 1)[1])
        role = "COLLECTOR"
    else:
        response = _config(redis_service, nats_service)
        dto = response.sink
        role = "SINK"
        for field in dto.targets[0].target_parameters:
            if field.column == "key_prefix":
                field.value.string_value = f"recovery-{uuid4().hex}"
    dto.service.bind_host = "127.0.0.1"
    dto.service.port = business_port
    response.config_hash = "e" * 64
    attempts = []
    waiting = asyncio.Event()
    permit = asyncio.Event()

    class Recovering(rpc.ConfigurationServiceServicer):
        async def GetServiceRuntimeConfig(self, request, context):  # noqa: N802
            attempts.append(request.service_id)
            if len(attempts) <= 2:
                if len(attempts) == 2:
                    waiting.set()
                await context.abort(grpc.StatusCode.UNAVAILABLE, "temporary outage")
            await permit.wait()
            return response

    server = grpc.aio.server()
    rpc.add_ConfigurationServiceServicer_to_server(Recovering(), server)
    port = server.add_insecure_port("127.0.0.1:0")
    await server.start()
    directory = tmp_path / "semantics"
    directory.mkdir()
    env = {**os.environ, "WIND_HUB_SINK_SEMANTICS_DIR": str(directory)}
    for scope in ("QUERY", "CONTROL", "CONFIG"):
        env[f"WIND_HUB_{role}_{scope}_TOKEN"] = uuid4().hex + uuid4().hex
    metadata = (("authorization", "Bearer " + env[f"WIND_HUB_{role}_QUERY_TOKEN"]),)
    program = """
import asyncio, logging, sys
from importlib import import_module
from core.infrastructure.runtime_config import RuntimeBootstrap
logging.basicConfig(level=logging.INFO)
bootstrap = RuntimeBootstrap(service_id=sys.argv[2], configuration_endpoint=sys.argv[3])
RuntimeBootstrap.from_environment = classmethod(lambda cls: bootstrap)
asyncio.run(import_module(sys.argv[1] + ".main").serve())
"""
    log = tmp_path / "service.log"
    child = None
    try:
        with log.open("wb") as output:
            child = await asyncio.create_subprocess_exec(
                sys.executable,
                "-c",
                program,
                module,
                response.service_id,
                f"127.0.0.1:{port}",
                env=env,
                stdout=output,
                stderr=asyncio.subprocess.STDOUT,
            )
            await asyncio.wait_for(waiting.wait(), 15)
            with pytest.raises(ConnectionRefusedError):
                await asyncio.open_connection("127.0.0.1", business_port)
            permit.set()
            async with grpc.aio.insecure_channel(f"127.0.0.1:{business_port}") as channel:
                stub = common_rpc.CommonServiceStub(channel)
                status = await stub.GetServiceStatus(
                    common.Empty(), metadata=metadata, timeout=30, wait_for_ready=True
                )
                assert status.config_hash == response.config_hash
                active = await stub.GetConfig(common.Empty(), metadata=metadata, timeout=5)
                assert active.config_hash == response.config_hash
            assert attempts == [response.service_id] * 3
            child.terminate()
            assert await asyncio.wait_for(child.wait(), 25) == 0
            lines = [
                line for line in log.read_text().splitlines() if "CONFIGURATION_RECOVERED" in line
            ]
            assert len(lines) == 1 and "failures=2" in lines[0]
            assert response.service_id in lines[0] and response.config_hash in lines[0]
    finally:
        permit.set()
        if child is not None and child.returncode is None:
            child.terminate()
            try:
                await asyncio.wait_for(child.wait(), 20)
            except TimeoutError:
                child.kill()
                await child.wait()
        await server.stop(0)
