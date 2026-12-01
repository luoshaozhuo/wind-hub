"""System E2E 共享 fixture——把 subprocess harness 组装成测试可直接消费的形态。

约定：

- 每个测试的 Collector 使用独立配置目录（``tmp_path``）与独立 gRPC 端口，
  互不共享进程与状态；
- fixture 结束一律走 :meth:`CollectorProcess.terminate` 优雅停机；
  已异常退出的进程跳过 terminate，只回收日志；
- 协议 server fixture 复用 ``tests/fixtures/servers`` 的真实协议栈实现。
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path

import httpx
import pytest

from tests.commander.grpc_harness import build_pki
from tests.fixtures.servers.modbus_server import ModbusMockServer
from tests.support.collector_config_tree import SYSTEM_ADMIN_TOKEN, write_collector_modbus_tree
from tests.support.commander_mtls import (
    commander_client_env,
    start_commander_fencing,
    write_commander_service,
)
from tests.support.functional_config import write_functional_config
from tests.support.process import (
    CollectorProcess,
    free_port,
    start_sink_service_from_root,
    start_web_server,
)
from tests.support.sink_harness import (
    DEFAULT_COLLECTOR_ID,
    DEFAULT_NAMESPACE,
    TEST_SINK_CLI_TOKEN,
    write_sink_root,
)
from tests.support.wait import wait_tcp_port, wait_until

#: full_stack 现场的稳定身份：collector_id 由本 fixture 显式指定，
#: task id 来自 write_functional_config 的默认任务（见 functional_config）。
SYSTEM_COLLECTOR_ID = "collector"
SYSTEM_TASK_ID = "modbus-telemetry"


@pytest.fixture
async def modbus_server() -> AsyncIterator[ModbusMockServer]:
    """独立空闲端口的真实 Modbus 从站（覆盖根 conftest 的固定端口版本）。

    System 测试的 Collector 是独立 subprocess，配置必须引用实际端口；
    每测试一个空闲端口，避免与并行的其他套件争用固定端口。
    """
    server = ModbusMockServer(port=free_port())
    await server.start()
    try:
        yield server
    finally:
        await server.stop()


#: write_config_tree / write_functional_config 的默认站点身份；sink_service
#: 的 --wind-farm-id 必须与 site_id 一致才能订阅到本现场的 realtime subject。
SITE_ID = "test"


@pytest.fixture
async def sink_service_factory(
    tmp_path: Path,
    nats_service: str,
    redis_service: str,
) -> AsyncIterator[Callable[..., Awaitable[CollectorProcess]]]:
    """启动真实 ``wind-hub-sink-service`` 子进程（消费侧），结束时优雅回收。

    新架构下 Collector 只向 NATS 发布，Sink Service 只接受 ``--config-root``
    的 canonical 单 Main 文档树（mTLS 管理面 + Delivery 过滤全部来自配置根，
    不再有 ``--delivery`` / ``--realtime-sink`` 服务选择参数）；连接地址取自
    真实 Redis/NATS fixture，采集身份与 ``start_collector`` 缺省值对齐。
    先于 Collector 启动以避免首拍丢失；跨 Collector 重启的用例复用同一个
    sink 句柄即可（消费侧独立存活）。
    """
    started: list[CollectorProcess] = []

    async def _start(
        *,
        namespace: str = DEFAULT_NAMESPACE,
        collector_id: str = DEFAULT_COLLECTOR_ID,
        deployment_id: str | None = None,
    ) -> CollectorProcess:
        """启动一个 Sink Service；``collector_id`` 须与 Collector 进程身份一致。"""
        grpc_port = free_port()
        root = write_sink_root(
            tmp_path / f"sink-root-{grpc_port}",
            nats_url=nats_service,
            redis_address=redis_service,
            wind_farm_id=SITE_ID,
            collector_id=collector_id,
            grpc_port=grpc_port,
            namespace=namespace,
            deployment_id=deployment_id or f"sys-{grpc_port}",
        )
        proc = start_sink_service_from_root(
            root,
            grpc_port=grpc_port,
            log_dir=tmp_path,
            env_extra={"WIND_HUB_SINK_CLI_TOKEN": TEST_SINK_CLI_TOKEN},
        )
        started.append(proc)
        try:
            # 管理面无健康 RPC；gRPC 端口可连即装配完成，端到端就绪由
            # 后续 Redis 出数轮询保证。
            await wait_tcp_port("127.0.0.1", grpc_port)
            if not proc.is_running():
                raise RuntimeError(f"sink_service exited early; see {proc.log_path}")
        except BaseException:
            proc.kill_tree()
            proc.close_log()
            started.remove(proc)
            raise
        return proc

    yield _start

    for proc in started:
        try:
            if proc.is_running():
                proc.terminate()
        except BaseException:
            proc.kill_tree()
        finally:
            proc.close_log()


@dataclass
class FullStack:
    """完整系统现场：Modbus 从站 + Collector(v2) + Commander + Web Server + REST。"""

    modbus: ModbusMockServer
    collector: CollectorProcess
    commander: CollectorProcess
    server: CollectorProcess
    http: httpx.AsyncClient
    config_dir: Path
    v2_tree: Path


@pytest.fixture
async def full_stack(
    modbus_server: ModbusMockServer,
    collector_factory: Callable[..., Awaitable[CollectorProcess]],
    commander_factory: Callable[..., Awaitable[CollectorProcess]],
    tmp_path: Path,
) -> AsyncIterator[FullStack]:
    """REST → Server → Commander → Modbus 全链路真实进程现场。

    Commander 消费正式三路径配置和 mTLS 服务 YAML；Web Server
    保留测试用站点配置，Collector 使用同一 Modbus 端口的三路径配置树。
    Web Server 与 Collector 共享同一
    管理员令牌（设备级 START/STOP 的 fail-closed 元数据）。Server 以独立
    HTTP 端口启动，REST 客户端确认就绪；结束后先关客户端再优雅停机。
    """
    config_dir = write_functional_config(tmp_path / "cfg", modbus_server.port)
    v2_tree = write_collector_modbus_tree(tmp_path / "v2cfg", modbus_server.port)
    collector = await collector_factory(v2_tree, collector_id="collector")
    pki_dir = tmp_path / "pki"
    pki_dir.mkdir()
    pki = build_pki(pki_dir)
    commander_port = free_port()
    # 原生 Modbus 控制设备：启动边界要求外部 fencing 证明。
    fencing, recovery = start_commander_fencing(tmp_path, pki)
    service_file = write_commander_service(
        tmp_path, v2_tree, pki, grpc_port=commander_port, recovery=recovery
    )
    commander = await commander_factory(service_file, grpc_port=commander_port, pki=pki)

    http_port = free_port()
    server = start_web_server(
        config_dir,
        http_port=http_port,
        collectors=(f"collector={collector.grpc_target}",),
        commander=commander.grpc_target,
        log_dir=tmp_path,
        env_extra={
            "WIND_HUB_COLLECTOR_ADMIN_TOKEN": SYSTEM_ADMIN_TOKEN,
            **commander_client_env(pki),
        },
    )
    url = f"http://127.0.0.1:{http_port}"

    async def _http_ready() -> bool | None:
        try:
            async with httpx.AsyncClient(base_url=url, timeout=2.0) as probe:
                return (await probe.get("/openapi.json")).status_code == 200 or None
        except httpx.HTTPError:
            return None

    try:
        await wait_until(_http_ready, timeout=30.0, interval=0.3)
    except BaseException:
        server.kill_tree()
        server.close_log()
        raise

    http = httpx.AsyncClient(base_url=url, timeout=10.0)
    try:
        yield FullStack(
            modbus=modbus_server,
            collector=collector,
            commander=commander,
            server=server,
            http=http,
            config_dir=config_dir,
            v2_tree=v2_tree,
        )
    finally:
        await http.aclose()
        try:
            if server.is_running():
                server.terminate()
        except BaseException:
            server.kill_tree()
        finally:
            server.close_log()
        fencing.close()
