"""Industrial Gateway process driven solely by current Configuration RuntimeConfig."""

from __future__ import annotations

import asyncio
import gc
import hmac
import importlib.util
import logging
import os
import signal
from datetime import UTC, datetime

import grpc

from contracts import common_pb2_grpc, industrial_gateway_pb2_grpc
from contracts import configuration_pb2 as config_pb
from core.application.runtime_reload import (
    EffectiveConfiguration,
    RestartRequiredError,
    RuntimeReloadManager,
)
from core.infrastructure.process_gc import freeze_startup_objects
from core.infrastructure.runtime_config import (
    CurrentRuntimeConfig,
    RuntimeBootstrap,
    get_runtime_config,
)
from industrial_gateway.infrastructure.adapters.inbound.grpc.data_server import (
    GatewayGrpcService,
)
from industrial_gateway.infrastructure.adapters.inbound.grpc.service import (
    GatewayCommonService,
)
from industrial_gateway.infrastructure.config.resolution import ResolvedGateway
from industrial_gateway.infrastructure.redis_input import GatewayInput, SimulationInput
from industrial_gateway.infrastructure.runtime import GatewayRuntime
from industrial_gateway.infrastructure.runtime_config import build_gateway_runtime

_LOG = logging.getLogger(__name__)


def _validate_tokens(runtime: GatewayRuntime) -> None:
    """Fail before binding if role Bearer credentials are missing or ambiguous."""
    known: list[str] = []
    for caller in runtime.config.service.security.callers:
        token = os.environ.get(caller.token_env, "")
        if (
            len(token) < 32
            or not token.isascii()
            or any(not 33 <= ord(character) <= 126 for character in token)
        ):
            raise ValueError(f"Gateway requires valid role token {caller.token_env}")
        if any(hmac.compare_digest(token, existing) for existing in known):
            raise ValueError("Gateway role Bearer tokens must be distinct")
        known.append(token)


async def serve() -> None:
    bootstrap = RuntimeBootstrap.from_environment()
    initial = await get_runtime_config(bootstrap, config_pb.SERVICE_GATEWAY)
    configuration = build_gateway_runtime(initial)
    runtime = GatewayRuntime(configuration)
    _validate_tokens(runtime)
    inputs = [
        GatewayInput(runtime, item, initial.config_hash) for item in initial.config.gateway.inputs
    ]

    async def fetch() -> CurrentRuntimeConfig:
        return await get_runtime_config(bootstrap, config_pb.SERVICE_GATEWAY)

    async def prepare(source: CurrentRuntimeConfig) -> ResolvedGateway:
        # Rebinding a listening industrial socket and changing control routing
        # cannot be proven atomic while Commander holds in-flight commands.
        # A new container generation is required; old resources keep serving.
        build_gateway_runtime(source)
        raise RestartRequiredError(
            "Gateway changes require controlled listener/control-route restart"
        )

    async def activate(_candidate: ResolvedGateway) -> None:
        raise AssertionError("Gateway live listener switch is not supported")

    async def discard(_candidate: ResolvedGateway) -> None:
        return None

    async def close_old(_previous: ResolvedGateway) -> None:
        return None

    manager: RuntimeReloadManager[ResolvedGateway] = RuntimeReloadManager(
        EffectiveConfiguration(
            source=initial,
            resource=configuration,
            loaded_at=datetime.now(UTC),
        ),
        fetch=fetch,
        prepare=prepare,
        activate=activate,
        discard=discard,
        close_old=close_old,
    )
    grpc_settings = configuration.service.grpc
    server = grpc.aio.server(
        maximum_concurrent_rpcs=grpc_settings.max_active_rpcs,
        options=[
            ("grpc.max_receive_message_length", grpc_settings.request_max_bytes),
        ],
    )
    gateway_service = GatewayGrpcService(runtime)
    industrial_gateway_pb2_grpc.add_IndustrialGatewayServiceServicer_to_server(
        gateway_service, server
    )
    common_pb2_grpc.add_CommonServiceServicer_to_server(
        GatewayCommonService(runtime, manager, bootstrap.service_id), server
    )

    host = initial.config.gateway.service.bind_host
    port = initial.config.gateway.service.port
    endpoint = f"[{host}]:{port}" if ":" in host else f"{host}:{port}"
    if server.add_insecure_port(endpoint) == 0:
        raise RuntimeError("Gateway management listener bind failed")
    stopped = asyncio.Event()
    loop = asyncio.get_running_loop()
    for signum in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(signum, stopped.set)
    grpc_started = False
    try:
        # 点表、变量槽和监听对象已构造，在开始受理前完成一次全代扫描。
        # 不冻结可重配对象，也不改变运行期的自动回收策略。
        if gc.isenabled():
            gc.collect(2)
        simulation = None
        if "WIND_HUB_DG_REDIS_ENDPOINT" in os.environ or bootstrap.service_id == "gateway-g2":
            if inputs:
                raise ValueError("multiple Redis sources for Gateway")
            simulation = SimulationInput(runtime, initial.config.gateway.farm.farm_id)
        await runtime.start()
        await server.start()
        grpc_started = True
        _LOG.info("Gateway started: %s", bootstrap.service_id)
        async with asyncio.TaskGroup() as group:
            tasks = [
                group.create_task(item.run(), name=f"gateway:redis:{item.server}")
                for item in inputs
            ]
            if simulation is not None:
                tasks.append(group.create_task(simulation.run()))
            tasks.append(group.create_task(runtime.watch_sources()))
            await stopped.wait()
            for task in tasks:
                task.cancel()
    finally:
        try:
            try:
                if grpc_started:
                    await server.stop(grace=5)
            finally:
                await runtime.stop()
        finally:
            await gateway_service.close()


def main() -> int:
    freeze_startup_objects()
    logging.basicConfig(level=logging.INFO)
    try:
        # 仅对 G2 使用 Linux 镜像现有的 uvloop，不改变 G1 的控制事件循环。
        if (
            os.environ.get("SERVICE_ID") == "gateway-g2"
            and importlib.util.find_spec("uvloop") is not None
        ):
            import uvloop

            _LOG.info("G2 event loop: uvloop")
            asyncio.run(serve(), loop_factory=uvloop.new_event_loop)
        else:
            _LOG.info("Gateway event loop: asyncio")
            asyncio.run(serve())
    except (ValueError, RuntimeError, grpc.RpcError, OSError) as exc:
        _LOG.error("Gateway stopped: %s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
