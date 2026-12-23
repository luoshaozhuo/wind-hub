"""EE 独立进程装配。只读获取业务配置，部署环境提供身份与基础设施关联。"""

import asyncio
import logging
import os
import signal
from contextlib import ExitStack, closing
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import grpc

from contracts import common_pb2_grpc, configuration_pb2, energy_evaluator_pb2_grpc
from core.infrastructure.common_runtime import ProcessIdentity
from core.infrastructure.rpc_auth import ScopedBearerInterceptor, load_role_tokens, method_scopes
from core.infrastructure.runtime_config import RuntimeBootstrap, get_runtime_config
from energy_evaluator.application.use_cases.access import Grant
from energy_evaluator.infrastructure.adapters.inbound.common import Common
from energy_evaluator.infrastructure.adapters.inbound.rpc import Access, EvaluationRpc
from energy_evaluator.infrastructure.adapters.outbound.execution import ExecutionFeed
from energy_evaluator.infrastructure.adapters.outbound.history import History
from energy_evaluator.infrastructure.adapters.outbound.ledger import Ledger
from energy_evaluator.infrastructure.replay import Replays
from energy_evaluator.infrastructure.service import Service, load

_RPC = "windhub.energy_evaluator.v1.EnergyEvaluatorService"


def build_server(
    service: Service, identity: ProcessIdentity, replay: Replays | None = None
) -> grpc.aio.Server:
    """部署角色只访问配置任务明确列出的对象，新增授权不能由在线重载隐式扩大。"""
    roles = {
        "query": {"ListEvents", "GetEvent", "GetStatistics", "GetTaskState"},
        "task": {"SetTaskState"},
        "delete": {"DeleteResults", "CancelOperation"},
        "config": set(),
    }
    roles["query"].update({"ListOperations", "GetOperation"})
    if replay and replay.history is not None:
        roles["replay"] = {"StartReplay", "CancelOperation"}
    tokens = load_role_tokens("ENERGY_EVALUATOR", tuple(roles))
    dto = service.tasks.config
    targets = frozenset(
        (task.options.target_scope.upper(), target)
        for task in dto.tasks
        for target in task.options.target_ids
    )
    access = {}
    identities = {}
    for token, permissions in tokens.items():
        role = next(iter(permissions))
        grant = Grant(f"{identity.service_id}/{role}", dto.farm_id, targets)
        access[token] = Access(grant, frozenset(roles[role]))
        identities[token] = permissions | frozenset(
            {"cancel"} if role in {"replay", "delete"} else set()
        )
    scopes = method_scopes(_RPC, roles["query"], set())
    scopes[f"/{_RPC}/SetTaskState"] = "task"
    scopes[f"/{_RPC}/DeleteResults"] = "delete"
    scopes[f"/{_RPC}/CancelOperation"] = "cancel"
    scopes["/windhub.common.v1.CommonService/GetConfig"] = "config"
    if "replay" in roles:
        scopes[f"/{_RPC}/StartReplay"] = "replay"
    methods = set().union(*roles.values())
    server = grpc.aio.server(interceptors=(ScopedBearerInterceptor(identities, scopes),))
    common_pb2_grpc.add_CommonServiceServicer_to_server(Common(service, identity, methods), server)
    energy_evaluator_pb2_grpc.add_EnergyEvaluatorServiceServicer_to_server(
        EvaluationRpc(service.tasks, access, replay), server
    )
    return server


async def serve() -> None:
    boot = RuntimeBootstrap.from_environment()
    domain = os.environ["WIND_HUB_DEPLOYMENT_DOMAIN"]
    sinks = tuple(x.strip() for x in os.getenv("WIND_HUB_EE_SINK_IDS", "").split(",") if x.strip())
    stop = asyncio.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        asyncio.get_running_loop().add_signal_handler(sig, stop.set)
    source = await get_runtime_config(boot, configuration_pb2.SERVICE_ENERGY_EVALUATOR)
    first = await load(boot, source, domain, sinks)
    path = Path(first.config.options.result_path)
    if not path.is_absolute() or ".." in path.parts or path.is_symlink():
        raise ValueError("评价结果库路径无效")
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        software_version = version("wind-hub")
    except PackageNotFoundError:
        software_version = "unknown"
    identity = ProcessIdentity(boot.service_id, "energy_evaluator", software_version, "1")
    with closing(Ledger(path)) as ledger, ExitStack() as resources:
        service = Service(boot, source, first, ledger, domain, sinks)
        history = None
        if first.config.options.HasField("storage_id"):
            origin = RuntimeBootstrap(first.config.options.storage_id, boot.configuration_endpoint)
            storage = await get_runtime_config(origin, configuration_pb2.SERVICE_STORAGE)
            if storage.config_hash != source.config_hash:
                raise ValueError("历史服务配置已改变")
            target = storage.config.storage.service
            history = History(
                f"{target.hostname}:{target.port}",
                os.environ["WIND_HUB_STORAGE_EE_TOKEN"],
                control=first.config.options.HasField("energy_manager_id"),
            )
        replay = resources.enter_context(closing(Replays(service, history)))
        execution = None
        if first.config.options.HasField("energy_manager_id"):
            manager_id = first.config.options.energy_manager_id
            origin = RuntimeBootstrap(manager_id, boot.configuration_endpoint)
            manager = await get_runtime_config(origin, configuration_pb2.SERVICE_ENERGY_MANAGER)
            if (
                manager.config_hash != source.config_hash
                or manager.config.energy_manager.farm_id != first.config.farm_id
                or manager.config.energy_manager.service_id != manager_id
            ):
                raise ValueError("EM 风场或版本不一致")
            execution = ExecutionFeed(
                os.environ["WIND_HUB_EE_EM_ENDPOINT"],
                os.environ["WIND_HUB_ENERGY_MANAGER_QUERY_TOKEN"],
                manager_id,
                first.config.farm_id,
                first.config.options.queue_limit,
            )
            service.ingestion.execution = execution
        server = build_server(service, identity, replay)
        host = first.config.bind_host
        address = f"[{host}]" if ":" in host else host
        if (
            not host
            or not first.config.port
            or not server.add_insecure_port(f"{address}:{first.config.port}")
        ):
            raise RuntimeError("EE 服务监听地址无效")
        await server.start()
        monitor = asyncio.create_task(service.monitor())
        observer = asyncio.create_task(execution.observe(service.record)) if execution else None
        try:
            await stop.wait()
        finally:
            service.stopping = True
            if observer:
                observer.cancel()
                await asyncio.gather(observer, return_exceptions=True)
            await server.stop(5)
            await monitor


def main() -> int:
    try:
        asyncio.run(serve())
    except (ValueError, RuntimeError, OSError, grpc.RpcError, KeyError) as exc:
        logging.getLogger(__name__).error("EE 进程无法运行，错误类型 %s", type(exc).__name__)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
