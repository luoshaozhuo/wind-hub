"""Sink process: typed Configuration Service, one realtime and one reliable runtime."""

from __future__ import annotations

import asyncio
import logging
import signal
from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Any

import grpc

from contracts import common_pb2_grpc, sink_service_pb2_grpc
from contracts import configuration_pb2 as config_pb
from contracts.scalar_codec import decode_scalar
from core.application.runtime_reload import (
    EffectiveConfiguration,
    RestartRequiredError,
    RuntimeReloadManager,
)
from core.infrastructure.process_gc import freeze_startup_objects
from core.infrastructure.record_runtime import background
from core.infrastructure.rpc_auth import (
    ScopedBearerInterceptor,
    load_role_tokens,
    method_scopes,
)
from core.infrastructure.runtime_config import (
    CurrentRuntimeConfig,
    RuntimeBootstrap,
    get_runtime_config,
)
from sink_service.infrastructure.record_bridge import bridge
from sink_service.infrastructure.runtime import SinkRuntime
from sink_service.infrastructure.runtime_config import sink_plan
from sink_service.infrastructure.service import (
    SinkCommonService,
    SinkRpcService,
)
from sink_service.infrastructure.timing_bridge import run_bridge

_LOG = logging.getLogger(__name__)


def _max_active_rpcs(fields: Iterable[config_pb.ScalarField]) -> int:
    """Require exactly one bounded typed Configuration gRPC concurrency setting."""
    values = [decode_scalar(item.value) for item in fields if item.column == "max_active_rpcs"]
    if len(values) != 1 or type(values[0]) is not int or not 1 <= values[0] <= 512:
        raise ValueError("Sink max_active_rpcs must be one integer in 1..512")
    return values[0]


async def serve() -> None:
    bootstrap = RuntimeBootstrap.from_environment()
    delay = 0.5
    failures = 0
    while True:
        try:
            source = await get_runtime_config(bootstrap, config_pb.SERVICE_SINK)
            break
        except (grpc.RpcError, OSError, TimeoutError) as exc:
            _LOG.warning("Sink WAITING_CONFIG: %s", exc)
            failures += 1
            await asyncio.sleep(delay)
            delay = min(10.0, delay * 2)
    # Deterministically malformed DTO is not a temporary network outage.
    runtime = SinkRuntime(source)

    async def fetch() -> CurrentRuntimeConfig:
        return await get_runtime_config(bootstrap, config_pb.SERVICE_SINK)

    async def prepare(candidate: CurrentRuntimeConfig) -> CurrentRuntimeConfig:
        # Complete DTO validation cannot mutate a child process or consume an
        # ACK. An unrelated global View change needs only a hash repin.
        await asyncio.to_thread(sink_plan, candidate)
        old_service = runtime.source.config.sink.service
        new_service = candidate.config.sink.service
        if (
            candidate.config.service_id != runtime.source.config.service_id
            or candidate.config.sink.farm.farm_id != runtime.source.config.sink.farm.farm_id
            or (old_service.bind_host, old_service.port)
            != (new_service.bind_host, new_service.port)
            or _max_active_rpcs(candidate.config.sink.service_parameters.fields)
            != _max_active_rpcs(runtime.source.config.sink.service_parameters.fields)
        ):
            raise RestartRequiredError(
                "Sink identity, Farm, management endpoint or RPC quota requires restart"
            )
        return candidate

    async def activate(candidate: CurrentRuntimeConfig) -> None:
        # After the first destructive handoff to child resources, a cancelled
        # gRPC request must not strand the new process ownership while
        # RuntimeReloadManager still advertises the previous global Hash.
        transition = asyncio.create_task(runtime.apply_configuration(candidate))
        try:
            await asyncio.shield(transition)
        except asyncio.CancelledError:
            # Commit or roll back exactly once even when the caller disconnects.
            current = asyncio.current_task()
            if current is not None:
                current.uncancel()
            await transition

    async def discard(_candidate: Any) -> None:
        return None

    async def close_old(_previous: Any) -> None:
        return None

    manager: RuntimeReloadManager[Any] = RuntimeReloadManager(
        EffectiveConfiguration(
            source=source,
            resource=runtime,
            loaded_at=datetime.now(UTC),
        ),
        fetch=fetch,
        prepare=prepare,
        activate=activate,
        discard=discard,
        close_old=close_old,
    )
    sink_service = source.config.sink.service
    scopes = method_scopes(
        "windhub.sink.SinkService",
        {"ListDeliveries", "GetDelivery"},
        {"StartDelivery", "StopDelivery"},
    )
    authorizer = ScopedBearerInterceptor(
        load_role_tokens("SINK", ("query", "control", "config")),
        scopes,
    )
    grpc_server = grpc.aio.server(
        interceptors=[authorizer],
        maximum_concurrent_rpcs=_max_active_rpcs(source.config.sink.service_parameters.fields),
        options=[
            ("grpc.max_receive_message_length", 16 * 1024 * 1024),
        ],
    )
    sink_service_pb2_grpc.add_SinkServiceServicer_to_server(SinkRpcService(runtime), grpc_server)
    common_pb2_grpc.add_CommonServiceServicer_to_server(
        SinkCommonService(runtime, manager, bootstrap.service_id), grpc_server
    )
    endpoint = (
        f"[{sink_service.bind_host}]:{sink_service.port}"
        if ":" in sink_service.bind_host
        else f"{sink_service.bind_host}:{sink_service.port}"
    )
    if grpc_server.add_insecure_port(endpoint) == 0:
        raise RuntimeError("Sink management gRPC bind failed")

    stopped = asyncio.Event()
    loop = asyncio.get_running_loop()
    for signum in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(signum, stopped.set)
    timing = asyncio.create_task(run_bridge(source.config.sink.farm.farm_id), name="timing-bridge")
    bound = False
    try:
        await runtime.start()
        await grpc_server.start()
        bound = True
        _LOG.info("Sink started: %s", bootstrap.service_id)
        if failures:
            _LOG.info(
                "%s CONFIGURATION_RECOVERED service=%s failures=%d config_hash=%s",
                "Sink",
                bootstrap.service_id,
                failures,
                source.config_hash,
            )
        del source, sink_service  # 热更新后由运行时持有当前配置。
        await stopped.wait()
    finally:
        timing.cancel()
        try:
            if bound:
                await grpc_server.stop(grace=5)
        finally:
            # Runtime.start() may have launched one child before raising.
            # Always settle any owned process, even after partial startup.
            await runtime.stop()
            await asyncio.wait({timing}, timeout=0.1)


@background(bridge)
def main() -> int:
    freeze_startup_objects()
    logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(serve())
    except (ValueError, RuntimeError, OSError, grpc.RpcError) as exc:
        _LOG.error("Sink process stopped: %s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
