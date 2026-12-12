"""Commander process using typed Configuration and the existing durable command core."""

from __future__ import annotations

import asyncio
import hmac
import logging
import os
import signal
from datetime import UTC, datetime
from pathlib import Path

import grpc

from commander.assembly import build_commander
from commander.infrastructure.adapters.inbound.grpc.server import (
    CommanderRpc,
    _Authorized,
)
from commander.infrastructure.adapters.inbound.grpc.service import (
    CommanderCommonService,
)
from commander.infrastructure.adapters.outbound.recovery_authority import IsolationAuthorityClient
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
_RECOVERY_ENV = (
    "WIND_HUB_COMMANDER_RECOVERY_AUTHORITY_URL",
    "WIND_HUB_COMMANDER_RECOVERY_CA_CERT",
    "WIND_HUB_COMMANDER_RECOVERY_CLIENT_CERT",
    "WIND_HUB_COMMANDER_RECOVERY_CLIENT_KEY",
    "WIND_HUB_COMMANDER_RECOVERY_AUTHORITY_TOKEN",
    "WIND_HUB_COMMANDER_RECOVERY_OPERATOR_TOKEN",
)


def _recovery_settings() -> tuple[str, Path, Path, Path, str] | None:
    """只有证书、独立权威 Bearer 和恢复操作令牌齐备才启用外部恢复。"""
    values = tuple(os.environ.get(name, "") for name in _RECOVERY_ENV)
    if not any(values):
        return None
    if not all(values):
        raise ValueError("incomplete external Commander recovery configuration")
    for raw in values[1:4]:
        path = Path(raw)
        if not path.is_absolute() or path.is_symlink() or not path.is_file():
            raise ValueError("Commander recovery certificate paths must be regular absolute files")
    return values[0], Path(values[1]), Path(values[2]), Path(values[3]), values[4]


def _permissions(*, recovery_enabled: bool = False) -> dict[str, tuple[str, frozenset[str]]]:
    """Bind a distinct token to each fixed Commander caller role."""
    roles: list[tuple[str, str, tuple[str, ...]]] = [
        ("cli", "WIND_HUB_COMMANDER_CLI_TOKEN", ("query", "reload")),
        ("gateway", "WIND_HUB_COMMANDER_GATEWAY_TOKEN", ("query", "control")),
        ("energy_manager", "WIND_HUB_COMMANDER_ENERGY_MANAGER_TOKEN", ("query", "control")),
    ]
    if recovery_enabled:
        roles.append(
            ("recovery_operator", "WIND_HUB_COMMANDER_RECOVERY_OPERATOR_TOKEN", ("recover",))
        )
    result: dict[str, tuple[str, frozenset[str]]] = {}
    for caller, reference, grants in roles:
        token = os.environ.get(reference, "")
        # No implicit EnergyManager identity before deployment has provisioned
        # its own token. Existing Commander roles remain operational.
        if caller == "energy_manager" and not token:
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


async def serve() -> None:
    bootstrap = RuntimeBootstrap.from_environment()
    initial = await get_runtime_config(bootstrap, config_pb.SERVICE_COMMANDER)
    plan = commander_plan(initial)
    service, _typed_manager = build_commander(initial)
    recovery = _recovery_settings()
    permissions = _permissions(recovery_enabled=recovery is not None)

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
    authority = (
        IsolationAuthorityClient(
            url=recovery[0],
            ca_cert=recovery[1],
            client_cert=recovery[2],
            client_key=recovery[3],
            bearer_token=recovery[4],
            instance_id=common_service.runtime_instance_id,
        )
        if recovery is not None
        else None
    )
    max_rpcs = int(dict(plan.settings)["max_active_rpcs"])
    server = grpc.aio.server(maximum_concurrent_rpcs=max_rpcs)
    commander_pb2_grpc.add_CommanderServiceServicer_to_server(
        CommanderRpc(boundary, authority=authority), server
    )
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
    try:
        await service.start()
        service_started = True
        service.enable_startup_fencing()
        # This generation routes all enabled devices through the authorized
        # Gateway session. Native direct device control requires an independent
        # isolation proof and remains unavailable here.
        if service.startup_native_devices():
            raise RuntimeError("unfenced native control is forbidden")
        service.require_all_startup_fences()
        await server.start()
        grpc_started = True
        _LOG.info("Commander started with durable journal: %s", bootstrap.service_id)
        await stop.wait()
    finally:
        if grpc_started:
            await server.stop(grace=5)
        if service_started:
            unresolved = await service.stop()
            if unresolved:
                _LOG.error("Commander has unresolved in-flight device I/O: %s", unresolved)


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
