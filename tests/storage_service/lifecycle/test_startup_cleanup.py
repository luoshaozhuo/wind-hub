"""启动失败不得遗留 Kafka 消费者或 TDengine 连接。"""

import asyncio
import socket
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import grpc
import pytest

from contracts import common_pb2 as common
from contracts import common_pb2_grpc
from storage_service import main as storage
from tests.storage_service.config_factory import build_storage_config

pytestmark = [pytest.mark.unit, pytest.mark.functional]


@pytest.fixture
async def runtime(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, unused_tcp_port: int
) -> MagicMock:
    """隔离外部依赖，保留真实元数据目录与运行入口。"""
    config = build_storage_config()
    config = config.model_copy(
        update={"grpc": config.grpc.model_copy(update={"listen_port": unused_tcp_port})}
    )
    loop = asyncio.get_running_loop()
    monkeypatch.setattr(loop, "add_signal_handler", MagicMock())
    monkeypatch.setenv("WIND_HUB_STORAGE_CURSOR_SECRET", "s" * 32)
    monkeypatch.setattr(storage, "RuntimeBootstrap", MagicMock())
    monkeypatch.setattr(storage, "get_runtime_config", AsyncMock(return_value=MagicMock()))
    configuration = MagicMock(return_value=(config, MagicMock(farms=("farm",)), tmp_path))
    monkeypatch.setattr(storage, "current_storage_config", configuration)
    for name in (
        "CurrentStorageResolver",
        "_reload_manager",
        "StorageServicer",
        "StorageCommonService",
        "AuthorizationPolicy",
        "NativeTDengineBackup",
    ):
        monkeypatch.setattr(storage, name, MagicMock())
    backend = AsyncMock()
    consumer = MagicMock(stop=AsyncMock())
    jobs = MagicMock(close=AsyncMock())
    factory = MagicMock(return_value=consumer)
    monkeypatch.setattr(storage, "TDengineBackend", MagicMock(return_value=backend))
    monkeypatch.setattr(storage, "KafkaStorageConsumer", factory)
    monkeypatch.setattr(storage, "AsyncStorageTasks", MagicMock(return_value=jobs))
    periods = AsyncMock()
    monkeypatch.setattr(storage, "resolve_periods", periods)
    return MagicMock(
        configuration=configuration,
        backend=backend,
        factory=factory,
        consumer=consumer,
        jobs=jobs,
        periods=periods,
        port=unused_tcp_port,
    )


@pytest.mark.parametrize("failure", ["farm", "bind", "cancel"])
async def test_storage_boot_failure(
    monkeypatch: pytest.MonkeyPatch, runtime: MagicMock, failure: str
) -> None:
    """同一数据目录再次进入启动路径，逐次检查资源所有权。"""
    backend, factory, consumer, jobs, periods = (
        runtime.backend,
        runtime.factory,
        runtime.consumer,
        runtime.jobs,
        runtime.periods,
    )
    server = MagicMock(stop=AsyncMock(), start=AsyncMock(side_effect=asyncio.CancelledError))
    monkeypatch.setattr(grpc.aio, "server", MagicMock(return_value=server))
    if failure == "farm":
        periods.side_effect = RuntimeError("trace farm not provisioned")
    server.add_insecure_port.return_value = 0 if failure == "bind" else 50123
    for attempt in (1, 2):
        with pytest.raises(
            asyncio.CancelledError if failure == "cancel" else RuntimeError,
            match={"farm": "trace farm", "bind": "bind failed", "cancel": "^$"}[failure],
        ):
            await storage.serve()
        assert backend.close.await_count == attempt
        assert factory.call_count == (0 if failure == "farm" else attempt)
        assert consumer.stop.await_count == jobs.close.await_count == factory.call_count
        assert server.stop.await_count == factory.call_count


async def test_cancel_during_backend_open(runtime: MagicMock) -> None:
    """外部取消不能遗留仍在打开的连接任务。"""
    entered = asyncio.Event()
    released = asyncio.Event()

    async def opening() -> None:
        try:
            entered.set()
            await asyncio.Event().wait()
        finally:
            released.set()

    runtime.backend.open.side_effect = opening
    task = asyncio.create_task(storage.serve())
    await asyncio.wait_for(entered.wait(), 3)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert released.is_set()
    runtime.backend.close.assert_awaited_once()
    runtime.factory.assert_not_called()


async def test_real_grpc_interrupt_and_rebind(
    runtime: MagicMock, monkeypatch: pytest.MonkeyPatch
) -> None:
    """真实端口冲突、启动中断、关闭中重复取消后同目录同端口重启。"""
    loop = asyncio.get_running_loop()
    errors: list[dict[str, Any]] = []
    prior = loop.get_exception_handler()
    loop.set_exception_handler(lambda _, context: errors.append(context))
    original = grpc.aio.server
    entered = asyncio.Event()
    stopping = asyncio.Event()
    release = asyncio.Event()
    stops: list[float | None] = []

    def create(**kwargs: Any) -> grpc.aio.Server:
        server = original(**kwargs)
        start = server.start
        stop = server.stop

        async def begin() -> None:
            entered.set()
            await start()

        async def finish(grace: float | None) -> None:
            stops.append(grace)
            if entered.is_set():
                stopping.set()
                await release.wait()
            await stop(grace)

        monkeypatch.setattr(server, "start", begin)
        monkeypatch.setattr(server, "stop", finish)
        return server

    monkeypatch.setattr(grpc.aio, "server", create)
    try:
        async with asyncio.timeout(5):
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", runtime.port))
                sock.listen()
                with pytest.raises(RuntimeError, match="bind"):
                    await storage.serve()
            task = asyncio.create_task(storage.serve())
            await entered.wait()
            task.cancel()
            await stopping.wait()
            task.cancel()
            await asyncio.sleep(0)
            release.set()
            with pytest.raises(asyncio.CancelledError):
                await task
            runtime.consumer.start_and_run = AsyncMock(return_value=None)
            await storage.serve()
            await asyncio.sleep(0.02)
        assert stops == [None, None, 3]
        assert not errors
        assert runtime.jobs.close.await_count == runtime.backend.close.await_count == 3
        assert runtime.consumer.stop.await_count == 2
        runtime.consumer.start_and_run.assert_awaited_once()
    finally:
        release.set()
        loop.set_exception_handler(prior)


@pytest.mark.parametrize("failure", ["server", "ingestion"])
async def test_cleanup_continues_after_failure(
    runtime: MagicMock, monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    """服务停止或消费任务失败时继续关闭后台任务和后端。"""
    server = MagicMock(start=AsyncMock(), stop=AsyncMock())
    monkeypatch.setattr(grpc.aio, "server", MagicMock(return_value=server))
    runtime.consumer.start_and_run = AsyncMock(return_value=None)
    target = server.stop if failure == "server" else runtime.consumer.start_and_run
    target.side_effect = RuntimeError(failure)
    with pytest.raises(RuntimeError, match=failure):
        await storage.serve()
    server.stop.assert_awaited_once_with(grace=3)
    runtime.jobs.close.assert_awaited_once()
    runtime.backend.close.assert_awaited_once()


async def test_graceful_stop_finishes_active_rpc(
    runtime: MagicMock, monkeypatch: pytest.MonkeyPatch
) -> None:
    """受控停止时允许在途请求在原有宽限期内正常返回。"""
    entered, release, draining = asyncio.Event(), asyncio.Event(), asyncio.Event()

    async def fetch(
        request: common.Empty, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.GetServiceInfoResponse:
        entered.set()
        await release.wait()
        return common.GetServiceInfoResponse(service_id="storage")

    service = MagicMock(GetServiceInfo=fetch)
    monkeypatch.setattr(storage, "StorageCommonService", MagicMock(return_value=service))
    runtime.consumer.start_and_run = draining.wait
    runtime.consumer.request_stop.side_effect = draining.set
    signal_handler = asyncio.get_running_loop().add_signal_handler
    task = asyncio.create_task(storage.serve())
    try:
        async with asyncio.timeout(6):
            async with grpc.aio.insecure_channel(f"127.0.0.1:{runtime.port}") as channel:
                client = common_pb2_grpc.CommonServiceStub(channel)
                call = client.GetServiceInfo(common.Empty(), wait_for_ready=True, timeout=5)
                await entered.wait()
                assert isinstance(signal_handler, MagicMock)
                signal_handler.call_args.args[1]()
                await draining.wait()
                await asyncio.sleep(0.02)
                assert not task.done()
                release.set()
                assert (await call).service_id == "storage"
            await task
    finally:
        release.set()
        if not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
    runtime.jobs.close.assert_awaited_once()
    runtime.backend.close.assert_awaited_once()


async def test_drain_timeout_reports_unconfirmed(runtime: MagicMock) -> None:
    """超期必须报告未确认，不能把正在等待的写入伪装成成功。"""
    config, plan, root = runtime.configuration.return_value
    runtime.configuration.return_value = (
        config.model_copy(
            update={"kafka": config.kafka.model_copy(update={"shutdown_drain_timeout_ms": 1000})}
        ),
        plan,
        root,
    )
    release = asyncio.Event()
    pending: list[asyncio.Task[Any]] = []

    async def ingest() -> None:
        current = asyncio.current_task()
        assert current is not None
        pending.append(current)
        signal_handler = asyncio.get_running_loop().add_signal_handler
        assert isinstance(signal_handler, MagicMock)
        signal_handler.call_args.args[1]()
        await release.wait()

    runtime.consumer.start_and_run = ingest
    try:
        with pytest.raises(RuntimeError, match="unconfirmed write"):
            await asyncio.wait_for(storage.serve(), timeout=4)
        assert not pending[0].done()
        runtime.jobs.close.assert_awaited_once()
        runtime.backend.close.assert_awaited_once()
    finally:
        release.set()
        await asyncio.gather(*pending)
