"""服务级 write-behind 健康面：worker 异常退出 DEGRADED、排空超时如实报告。

不依赖 Docker/真实 NATS：注入内存 AuditTransport 与明确的测试配置管理器，
不读取退役的 YAML 配置树。故障通过
EventRepository 子类注入，不在运行时替换实例方法。
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Mapping
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest

from commander.application.config_manager import CurrentCommanderConfigManager
from commander.application.service_lifecycle import CommanderService, ServiceState
from commander.application.settings import ServiceSettings
from commander.domain.command import CommandSpec
from commander.infrastructure.persistence.event_repository import EventRepository, RepositoryError
from core.application.protocol_registry import ProtocolRegistry

pytestmark = pytest.mark.module


class _MemoryTransport:
    def __init__(self) -> None:
        self.published: list[Mapping[str, Any]] = []
        self.closed = False

    async def publish(self, event: Mapping[str, Any]) -> None:
        self.published.append(event)

    async def close(self) -> None:
        self.closed = True


class _AppendFailsRepository(EventRepository):
    """append_events 永久失败：模拟长期 SQLite 不可用。"""

    def append_events(self, events) -> None:
        raise RepositoryError("simulated permanent SQLite outage")


class _AppendKillsWorkerRepository(EventRepository):
    """append_events 抛出 BaseException 级 CancelledError：杀死 worker 任务。

    PersistenceWorker._run 只捕获 Exception；任务死亡必须被看门狗看见。
    """

    def append_events(self, events) -> None:
        raise asyncio.CancelledError("simulated unexpected worker exit")


class _FixedConfigManager:
    """只用于持久化故障测试；保持当前配置管理器对 Service 的接口形态。"""

    def __init__(self, settings: ServiceSettings) -> None:
        self._settings = settings
        self.snapshot = SimpleNamespace(site=SimpleNamespace(devices={}))
        self.revision = "persistence-fixture"

    def start(self) -> ServiceSettings:
        return self._settings

    @property
    def active_settings(self) -> ServiceSettings:
        return self._settings

    def task_routes(self) -> dict[str, tuple[str, str, bool]]:
        return {"task": ("WT01", "gw", True)}

    def authorized(self, spec: CommandSpec) -> bool:
        return spec.device_id == "WT01"

    def prepare_write(self, spec: CommandSpec) -> None:
        raise AssertionError("persistence failure must prevent physical dispatch")

    def device_revision(self, device_id: str) -> str | None:
        return self.revision if device_id == "WT01" else None

    def blocked_devices(self) -> frozenset[str]:
        return frozenset()


def _service(
    tmp_path: Path, *, journal_cls: type[EventRepository] = EventRepository, grace: float = 1.0
) -> CommanderService:
    db_path = tmp_path / "state" / "commander.db"
    settings = ServiceSettings(
        queue_timeout=1.0,
        connect_timeout=3.0,
        write_timeout=3.0,
        idle_timeout=30.0,
        watchdog_interval=0.05,
        global_capacity=10,
        max_queued_batches_per_device=10,
        max_queued_batches_global=100,
        max_batch_points=10,
        sqlite_path=db_path,
        max_storage_bytes=64 * 1024**3,
        reserved_storage_bytes=64 * 1024**2,
        admission_stop_ratio=0.9,
        retention_seconds=1800,
        cleanup_interval_seconds=3600.0,
        audit_stream="S",
        audit_subject="sub",
        nats_servers=("nats://127.0.0.1:1",),
        audit_retry_base=0.01,
        audit_retry_max=0.05,
        shutdown_grace_seconds=grace,
        persistence_interval_seconds=0.02,
        persistence_batch_size=500,
        persistence_max_events=100_000,
        accept_commit_timeout=0.3,
    )
    manager = cast(CurrentCommanderConfigManager, _FixedConfigManager(settings))

    return CommanderService(
        protocol_registry=ProtocolRegistry(),
        audit_transport=_MemoryTransport(),
        configuration_manager=manager,
        journal_factory=lambda settings: journal_cls(settings.sqlite_path),
    )


async def _shutdown_leaked_resources(service: CommanderService) -> None:
    # FAILED 早退路径按设计把进程交还给外部监督者重启；测试内显式回收线程/连接。
    # 先结束本测试实例的后台协程，避免其在事件循环关闭后访问已关闭的日志。
    for worker in (service._persistence, service._audit):  # noqa: SLF001
        if worker is None:
            continue
        task = worker._task  # noqa: SLF001
        if task is not None and not task.done():
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
    writer = service._writer  # noqa: SLF001
    journal = service._journal  # noqa: SLF001
    if writer is not None:
        if journal is not None:
            with contextlib.suppress(Exception):
                await asyncio.get_running_loop().run_in_executor(writer, journal.close)
        await asyncio.to_thread(writer.shutdown, wait=True)


async def _wait_state(
    service: CommanderService, state: ServiceState, *, timeout: float = 2.0
) -> None:
    deadline = asyncio.get_running_loop().time() + timeout
    while asyncio.get_running_loop().time() < deadline:
        if service.health().state is state:
            return
        await asyncio.sleep(0.02)
    assert service.health().state is state


async def test_persistence_worker_death_is_degraded(tmp_path: Path) -> None:
    service = _service(tmp_path, journal_cls=_AppendKillsWorkerRepository)
    await service.start()
    try:
        assert service.health().state is ServiceState.READY
        assert service.health().ready is True
        # 受理一条命令：T1 入内存队列即触发后台 append，worker 任务死亡；
        # RR-01 门禁等不到 COMMIT，在 accept_commit_timeout 处 fail-closed。
        with pytest.raises(TimeoutError):
            await service.control.accept(
                [CommandSpec("WT01", "setpoint_power", 1.0, "ref-not-checked")],
                caller_id="op",
                request_id="req-health-worker-death",
            )
        await _wait_state(service, ServiceState.DEGRADED)
        health = service.health()
        assert health.ready is False
        # worker 已死：停机不得伪装干净，明确报告持久化队列不安全。
        stopped = await service.stop()
        assert stopped == frozenset({"__persistence_queue__"})
        assert service.health().state is ServiceState.FAILED
    finally:
        await _shutdown_leaked_resources(service)


async def test_stop_reports_persistence_queue_when_drain_times_out(tmp_path: Path) -> None:
    service = _service(tmp_path, journal_cls=_AppendFailsRepository, grace=1.0)
    await service.start()
    try:
        # 直接走控制面受理：T1/保守终态事件入内存队列，后台落盘持续失败、
        # 看门狗降级；RR-01 门禁在 accept_commit_timeout 处抛 TimeoutError。
        with pytest.raises(TimeoutError):
            await service.control.accept(
                [CommandSpec("WT01", "setpoint_power", 1.0, "ref-not-checked")],
                caller_id="op",
                request_id="req-health-drain-timeout",
            )
        await _wait_state(service, ServiceState.DEGRADED)
        # 排空在 grace 预算内不可能成功：stop 必须明确报告，绝不伪装干净停机。
        stopped = await service.stop()
        assert stopped == frozenset({"__persistence_queue__"})
        assert service.health().state is ServiceState.FAILED
    finally:
        await _shutdown_leaked_resources(service)


async def test_cold_native_route_stays_unready_without_authority(tmp_path: Path) -> None:
    """已装配且设备配置许可，仍须独立核对启动时的原生控制权。"""
    service = _service(tmp_path)
    manager = service._injected_configuration_manager
    manager.snapshot.site.devices["WT01"] = SimpleNamespace(enabled=True)
    service.enable_startup_fencing()
    await service.start()
    try:
        assert service.startup_native_devices() == (("WT01", "persistence-fixture"),)
        spec = CommandSpec("WT01", "setpoint_power", 1.0, "persistence-fixture")
        assert manager.authorized(spec)
        for phase in ("startup", "watchdog"):
            if phase == "watchdog":
                await _wait_state(service, ServiceState.DEGRADED)
            assert not service.health().ready
            with pytest.raises(PermissionError, match="not authorized"):
                await service.executor.accept([spec], caller_id="op", request_id=phase)
            assert not await service.control.get_request(phase, "op")
            assert service.executor.in_flight_native() == 0
    finally:
        assert await service.stop() == frozenset()


@pytest.mark.asyncio
async def test_task_management_rpc_and_restart(tmp_path: Path) -> None:
    """用真实 SQLite 日志与回环 RPC 验证启停权限、重启和旧请求重放。"""
    import grpc

    from commander.infrastructure.adapters.inbound.grpc.server import CommanderRpc, _Authorized
    from contracts import commander_pb2 as pb
    from contracts import commander_pb2_grpc as rpc

    manager = (("authorization", "Bearer task"),)
    control = (("authorization", "Bearer control"),)
    service = _service(tmp_path)
    await service.start()
    server = grpc.aio.server()
    boundary = _Authorized(
        service,
        {
            "task": ("manager", frozenset({"query", "task"})),
            "control": ("controller", frozenset({"query", "control"})),
        },
    )
    rpc.add_CommanderServiceServicer_to_server(CommanderRpc(boundary), server)
    port = server.add_insecure_port("127.0.0.1:0")
    await server.start()
    try:
        async with grpc.aio.insecure_channel(f"127.0.0.1:{port}") as channel:
            client = rpc.CommanderServiceStub(channel)
            key = pb.CommandTaskKey(task_id="task")
            action = pb.CommandTaskAction(
                task_id="task", request_id="start", config_hash="persistence-fixture"
            )
            status = await client.GetTaskState(key, metadata=control, timeout=5)
            assert status.enabled and not status.desired and status.actual == "STOPPED"
            with pytest.raises(grpc.aio.AioRpcError) as error:
                await client.SetTaskState(action, metadata=manager, timeout=5)
            assert error.value.code() == grpc.StatusCode.INVALID_ARGUMENT
            action.running = True
            with pytest.raises(grpc.aio.AioRpcError) as error:
                await client.SetTaskState(action, metadata=control, timeout=5)
            assert error.value.code() == grpc.StatusCode.PERMISSION_DENIED
            started = await client.SetTaskState(action, metadata=manager, timeout=5)
            assert started.desired and started.actual == "RUNNING"
            action.running = False
            with pytest.raises(grpc.aio.AioRpcError) as error:
                await client.SetTaskState(action, metadata=manager, timeout=5)
            assert error.value.code() == grpc.StatusCode.ALREADY_EXISTS
    finally:
        await server.stop(0)
        await service.stop()

    service = _service(tmp_path)
    await service.start()
    try:
        assert service.task_state("task")[:4] == (True, True, "RUNNING", 0)
        with pytest.raises(RuntimeError, match="revision"):
            await service.set_task_state("task", False, "stop", "stale", "manager")
        await service.set_task_state("task", False, "stop", "persistence-fixture", "manager")
        await service.set_task_state("task", True, "start", "persistence-fixture", "manager")
        assert service.task_state("task")[:4] == (True, False, "STOPPED", 0)
        with pytest.raises(PermissionError):
            await service.executor.accept(
                [CommandSpec("WT01", "setpoint_power", 1.0, "persistence-fixture")],
                caller_id="controller",
                request_id="no-dispatch",
            )
    finally:
        await service.stop()
