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
from sink_service.infrastructure.runtime import SinkRuntime
from sink_service.infrastructure.service import (
    SinkCommonService,
    SinkRpcService,
)

_LOG = logging.getLogger(__name__)


def _max_active_rpcs(fields: Iterable[config_pb.ScalarField]) -> int:
    """Require exactly one bounded typed Configuration gRPC concurrency setting."""
    values = [decode_scalar(item.value) for item in fields if item.column == "max_active_rpcs"]
    if len(values) != 1 or type(values[0]) is not int or not 1 <= values[0] <= 512:
        raise ValueError("Sink max_active_rpcs must be one integer in 1..512")
    return values[0]


async def serve() -> None:
    bootstrap = RuntimeBootstrap.from_environment()
    source = await get_runtime_config(bootstrap, config_pb.SERVICE_SINK)
    runtime = SinkRuntime(source)

    async def fetch() -> CurrentRuntimeConfig:
        return await get_runtime_config(bootstrap, config_pb.SERVICE_SINK)

    async def prepare(candidate: CurrentRuntimeConfig) -> Any:
        # Validate and resolve configuration without building or replacing
        # any live Kafka/NATS/industrial target lease or ACK owner.
        from sink_service.infrastructure.runtime_config import sink_plan

        sink_plan(candidate)
        raise RestartRequiredError(
            "Sink source, target and Delivery changes require safe drain and restart"
        )

    async def activate(_candidate: Any) -> None:
        raise AssertionError("Sink I/O ownership cannot be switched in-place")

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
        "windhub.sink.v1.SinkService",
        set(["ListDeliveries","GetDelivery"]),
        set(["StartDelivery","StopDelivery"]),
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
    running = False
    bound = False
    try:
        await runtime.start()
        running = True
        await grpc_server.start()
        bound = True
        _LOG.info("Sink started: %s", bootstrap.service_id)
        await stopped.wait()
    finally:
        if bound:
            await grpc_server.stop(grace=5)
        if running:
            await runtime.stop()


def main() -> int:
    logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(serve())
    except (ValueError, RuntimeError, OSError, grpc.RpcError) as exc:
        _LOG.error("Sink process stopped: %s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
