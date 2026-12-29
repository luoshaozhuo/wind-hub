"""Data Generator process using current Task/model configuration and physical engine."""

from __future__ import annotations

import asyncio
import hmac
import logging
import os
import signal
from datetime import UTC, datetime
from typing import Any

import grpc

from contracts import common_pb2_grpc, data_generator_pb2_grpc
from contracts import configuration_pb2 as config_pb
from core.application.runtime_reload import (
    EffectiveConfiguration,
    RestartRequiredError,
    RuntimeReloadManager,
)
from core.infrastructure.control_archive import start_timing, timing_sink
from core.infrastructure.process_gc import freeze_startup_objects
from core.infrastructure.runtime_config import (
    CurrentRuntimeConfig,
    RuntimeBootstrap,
    get_runtime_config,
)
from data_generator.application.runtime import Runtime
from data_generator.application.settings import generator_settings
from data_generator.infrastructure.adapters.inbound.grpc_auth import (
    GeneratorAuthorization,
)
from data_generator.infrastructure.adapters.inbound.server import DataGeneratorService
from data_generator.infrastructure.adapters.inbound.service import (
    GeneratorCommonService,
)
from data_generator.infrastructure.adapters.outbound.csv_history import CsvHistoryReader
from data_generator.infrastructure.adapters.outbound.gateway import GatewayWriter
from data_generator.infrastructure.adapters.outbound.recording import JsonlRecordWriter
from data_generator.infrastructure.runtime_config import (
    generator_plan,
    generator_shared_domain,
)

_LOG = logging.getLogger(__name__)


def _roles() -> dict[str, tuple[str, frozenset[str]]]:
    """Validate and isolate CLI/Gateway Bearer roles before accepting requests."""
    roles = (
        (
            "cli",
            "WIND_HUB_GENERATOR_CLI_TOKEN",
            ("variables_read", "generation_manage"),
        ),
        (
            "gateway",
            "WIND_HUB_GENERATOR_GATEWAY_TOKEN",
            ("variables_read", "variables_update"),
        ),
    )
    result: dict[str, tuple[str, frozenset[str]]] = {}
    for name, env, grants in roles:
        value = os.environ.get(env, "")
        if (
            len(value) < 32
            or not value.isascii()
            or any(not 33 <= ord(character) <= 126 for character in value)
        ):
            raise ValueError(f"Data Generator caller role {name} requires a Bearer token")
        if any(hmac.compare_digest(value, old) for old in result):
            raise ValueError("Data Generator requires distinct role tokens")
        result[value] = name, frozenset(grants)
    return result


async def serve() -> None:
    bootstrap = RuntimeBootstrap.from_environment()
    initial = await get_runtime_config(bootstrap, config_pb.SERVICE_DATA_GENERATOR)
    plan = generator_plan(initial)
    settings = generator_settings(plan, generator_shared_domain(initial, plan))
    credentials = _roles()
    output = settings.service["output"]
    buffer = settings.service["buffer"]
    writer = GatewayWriter(
        timeout=float(output["grpc_timeout_seconds"]),
        max_points=int(buffer["max_points_per_batch"]),
        max_inflight=int(output["max_inflight"]),
        gateway_token_env=str(output["gateway_token_env"]),
    )

    def observe(
        generation: str, device: str, request: str, step: int, received: int, installed: int
    ) -> None:
        if trace := timing_sink("GENERATOR"):
            trace.timing(
                device=device,
                signal="model_input",
                at=received,
                revision=initial.config_hash,
                command=request,
                detail={
                    "G03": str(received),
                    "G04": str(installed),
                    "step": step,
                    "generation_id": generation,
                },
            )

    runtime = Runtime(
        settings,
        writer,
        recorder=JsonlRecordWriter(),
        history_reader=CsvHistoryReader(),
        observe_input=observe,
    )

    async def fetch() -> CurrentRuntimeConfig:
        return await get_runtime_config(bootstrap, config_pb.SERVICE_DATA_GENERATOR)

    async def prepare(candidate: CurrentRuntimeConfig) -> Any:
        candidate_plan = generator_plan(candidate)
        generator_settings(candidate_plan, generator_shared_domain(candidate, candidate_plan))
        # A model owns long-lived integration state, deterministic PRNG state
        # and pending authorized input. Never replace a running generation.
        raise RestartRequiredError("Generator scenario/model changes require safe process restart")

    async def activate(_candidate: Any) -> None:
        raise AssertionError("live physical-engine replacement is disabled")

    async def discard(_candidate: Any) -> None:
        return None

    async def close_old(_previous: Any) -> None:
        return None

    manager: RuntimeReloadManager[Any] = RuntimeReloadManager(
        EffectiveConfiguration(
            source=initial,
            resource=plan,
            loaded_at=datetime.now(UTC),
        ),
        fetch=fetch,
        prepare=prepare,
        activate=activate,
        discard=discard,
        close_old=close_old,
    )
    server = grpc.aio.server(interceptors=[GeneratorAuthorization(credentials)])
    data_generator_pb2_grpc.add_DataGeneratorServiceServicer_to_server(
        DataGeneratorService(runtime), server
    )
    common_pb2_grpc.add_CommonServiceServicer_to_server(
        GeneratorCommonService(runtime, manager, bootstrap.service_id),
        server,
    )
    host = initial.config.data_generator.service.bind_host
    port = initial.config.data_generator.service.port
    endpoint = f"[{host}]:{port}" if ":" in host else f"{host}:{port}"
    if server.add_insecure_port(endpoint) == 0:
        raise RuntimeError("Data Generator cannot bind management gRPC")

    stopped = asyncio.Event()
    loop = asyncio.get_running_loop()
    for signum in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(signum, stopped.set)
    archive = start_timing("GENERATOR")
    try:
        await server.start()
        _LOG.info("Data Generator started: %s", bootstrap.service_id)
        await stopped.wait()
    finally:
        await server.stop(grace=5)
        try:
            await runtime.shutdown()
        finally:
            if archive:
                await archive.close()


def main() -> int:
    freeze_startup_objects()
    logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(serve())
    except (ValueError, RuntimeError, OSError, grpc.RpcError) as exc:
        _LOG.error("Data Generator stopped: %s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
