"""Commander process using typed Configuration and the existing durable command core."""

from __future__ import annotations

import asyncio
import hmac
import logging
import os
import signal
from datetime import UTC, datetime

import grpc

from commander.application.feedback import observe_feedback
from commander.application.service_lifecycle import CommanderService
from commander.assembly import build_commander
from commander.infrastructure.adapters.inbound.grpc.server import (
    CommanderRpc,
    _Authorized,
)
from commander.infrastructure.adapters.inbound.grpc.service import (
    CommanderCommonService,
)
from commander.infrastructure.adapters.outbound.operations import load_operations
from commander.infrastructure.control_archive import start_archive
from commander.infrastructure.runtime_config import commander_plan
from contracts import commander_pb2_grpc, common_pb2_grpc
from contracts import configuration_pb2 as config_pb
from core.application.runtime_reload import (
    EffectiveConfiguration,
    RestartRequiredError,
    RuntimeReloadManager,
)
from core.infrastructure.runtime_config import (
    CurrentRuntimeConfig,
    RuntimeBootstrap,
    get_runtime_config,
)

_LOG = logging.getLogger(__name__)


def _permissions() -> dict[str, tuple[str, frozenset[str]]]:
    """Bind a distinct token to each fixed Commander caller role."""
    roles: list[tuple[str, str, tuple[str, ...]]] = [
        ("cli", "WIND_HUB_COMMANDER_CLI_TOKEN", ("query", "reload")),
        ("web_operator", "WIND_HUB_COMMANDER_OPERATOR_TOKEN", ("query", "control")),
        ("task_manager", "WIND_HUB_COMMANDER_TASK_TOKEN", ("query", "task")),
        ("gateway", "WIND_HUB_COMMANDER_GATEWAY_TOKEN", ("query", "control")),
        ("energy_manager", "WIND_HUB_COMMANDER_ENERGY_MANAGER_TOKEN", ("query", "control")),
    ]
    result: dict[str, tuple[str, frozenset[str]]] = {}
    for caller, reference, grants in roles:
        token = os.environ.get(reference, "")
        # No implicit EnergyManager identity before deployment has provisioned
        # its own token. Existing Commander roles remain operational.
        if caller in {"energy_manager", "task_manager", "web_operator"} and not token:
            continue
        if (
            len(token) < 32
            or not token.isascii()
            or any(not 33 <= ord(character) <= 126 for character in token)
        ):
            raise ValueError(f"Commander role Bearer token is missing: {reference}")
        if any(hmac.compare_digest(token, previous) for previous in result):
            raise ValueError("Commander Bearer role tokens must be unique")
        result[token] = caller, frozenset(grants)
    return result


async def _shutdown(
    service: CommanderService, archive: asyncio.Task[None] | None, finish: asyncio.Event
) -> None:
    """先结算命令，归档最后一次事务。未证明释放时以失败退出。"""
    try:
        unresolved = await service.stop()
        if unresolved:
            raise RuntimeError(
                f"Commander has unresolved in-flight device I/O: {sorted(unresolved)}"
            )
    finally:
        if archive is not None:
            finish.set()
            try:
                await asyncio.wait_for(archive, timeout=8.0)
            except TimeoutError as exc:
                raise RuntimeError("Commander final archive did not drain") from exc


async def serve() -> None:
    bootstrap = RuntimeBootstrap.from_environment()
    initial = await get_runtime_config(bootstrap, config_pb.SERVICE_COMMANDER)
    plan = commander_plan(initial)
    sink_ids = tuple(
        filter(None, (s.strip() for s in os.getenv("WIND_HUB_COMMANDER_SINK_IDS", "").split(",")))
    )
    guard = await load_operations(bootstrap, initial, plan, sink_ids)
    service, _typed_manager = build_commander(initial, operation_check=guard.check)
    permissions = _permissions()

    async def fetch() -> CurrentRuntimeConfig:
        return await get_runtime_config(bootstrap, config_pb.SERVICE_COMMANDER)

    async def prepare(source: CurrentRuntimeConfig) -> object:
        commander_plan(source)
        # Existing authorized commands and journal are pinned to an exact
        # generation; no unproven partial control route updates are allowed.
        raise RestartRequiredError(
            "Commander Task, protocol and command-route changes require restart"
        )

    async def activate(_candidate: object) -> None:
        raise AssertionError("in-place Commander control-route switch is not enabled")

    async def discard(_candidate: object) -> None:
        return None

    async def close_old(_previous: object) -> None:
        return None

    manager: RuntimeReloadManager[object] = RuntimeReloadManager(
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

    boundary = _Authorized(service, permissions)
    common_service = CommanderCommonService(boundary, manager, bootstrap.service_id)
    max_rpcs = int(dict(plan.settings)["max_active_rpcs"])
    server = grpc.aio.server(maximum_concurrent_rpcs=max_rpcs)
    commander_pb2_grpc.add_CommanderServiceServicer_to_server(CommanderRpc(boundary), server)
    common_pb2_grpc.add_CommonServiceServicer_to_server(common_service, server)
    host = initial.config.commander.service.bind_host
    port = initial.config.commander.service.port
    address = f"[{host}]:{port}" if ":" in host else f"{host}:{port}"
    if server.add_insecure_port(address) == 0:
        raise RuntimeError("Commander cannot bind the management endpoint")

    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for signum in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(signum, stop.set)
    service_started = False
    grpc_started = False
    finish_archive = asyncio.Event()
    archive: asyncio.Task[None] | None = None
    feedback: asyncio.Task[None] | None = None
    try:
        await service.start()
        service_started = True
        service.enable_startup_fencing()
        # Production routes use the configured authorized Gateway exclusively.
        if service.startup_native_devices():
            raise RuntimeError("unfenced native control is forbidden")
        if os.getenv("WIND_HUB_STORAGE_COMMANDER_TOKEN"):
            archive = await start_archive(plan, common_service.runtime_instance_id, finish_archive)
        feedback = asyncio.create_task(observe_feedback(service.control, guard.observe))
        await server.start()
        grpc_started = True
        _LOG.info("Commander started with durable journal: %s", bootstrap.service_id)
        await stop.wait()
    finally:
        if grpc_started:
            await server.stop(grace=5)
        if feedback:
            feedback.cancel()
            await asyncio.gather(feedback, return_exceptions=True)
        if service_started:
            await _shutdown(service, archive, finish_archive)


def main() -> int:
    logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(serve())
    except (ValueError, OSError, RuntimeError, grpc.RpcError) as exc:
        _LOG.error("Commander startup/operation failed: %s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
