"""EnergyManager gRPC process entry point and fail-closed lifecycle."""

from __future__ import annotations

import asyncio
import logging
import os
import signal
from importlib.metadata import PackageNotFoundError, version

import grpc

from contracts import common_pb2_grpc, configuration_pb2, energy_manager_pb2_grpc
from core.infrastructure.common_runtime import ProcessIdentity
from core.infrastructure.rpc_auth import (
    ScopedBearerInterceptor, load_role_tokens, method_scopes,
)
from core.infrastructure.runtime_config import RuntimeBootstrap, get_runtime_config
from energy_manager.infrastructure.grpc_service import EnergyCommonRpc, EnergyRpc
from energy_manager.infrastructure.service import EnergyService

_LOG = logging.getLogger(__name__)


def _software_version() -> str:
    try:
        return version("wind-hub")
    except PackageNotFoundError:
        return "unknown"


async def serve() -> None:
    bootstrap = RuntimeBootstrap.from_environment()
    identity = ProcessIdentity(
        service_id=bootstrap.service_id,
        process_role="energy_manager",
        software_version=_software_version(),
        contract_version="1",
    )
    # Each role has a different secret and an explicit method allowlist.
    tokens = load_role_tokens("ENERGY_MANAGER", ("query", "control", "config"))
    scopes = method_scopes(
        "windhub.energy_manager.v1.EnergyManagerService",
        read=set(),
        control={"SetControlEnabled", "SetControlTarget"},
    )
    interceptor = ScopedBearerInterceptor(tokens, scopes)

    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)

    # Missing Configuration or invalid typed model cannot make the process READY.
    # A clean bootstrap retry does not create an uncontrolled local fallback.
    runtime: EnergyService | None = None
    while not stop.is_set():
        try:
            source = await get_runtime_config(
                bootstrap, configuration_pb2.SERVICE_ENERGY_MANAGER
            )
        except (OSError, grpc.RpcError, TimeoutError) as exc:
            _LOG.warning("Waiting for authoritative EnergyManager config: %s", exc)
        else:
            # A structurally invalid or unresolved model is NOT a temporary
            # connection error. Fail visibly; never retry it as a valid config.
            runtime = EnergyService(bootstrap, source)
            break
            try:
                await asyncio.wait_for(stop.wait(), timeout=2)
            except TimeoutError:
                continue
    if runtime is None:
        return

    if not os.environ.get("WIND_HUB_COMMANDER_ENERGY_MANAGER_TOKEN"):
        raise ValueError("missing dedicated Commander EnergyManager caller credential")

    host = runtime.prepared.dto.service.bind_host
    port = runtime.prepared.dto.service.port
    address = f"[{host}]:{port}" if ":" in host else f"{host}:{port}"
    server = grpc.aio.server(interceptors=(interceptor,))
    common_pb2_grpc.add_CommonServiceServicer_to_server(
        EnergyCommonRpc(runtime, identity), server
    )
    energy_manager_pb2_grpc.add_EnergyManagerServiceServicer_to_server(
        EnergyRpc(runtime), server
    )
    if server.add_insecure_port(address) == 0:
        raise RuntimeError("unable to bind EnergyManager management endpoint")

    started = False
    try:
        await runtime.open(
            identity=identity.runtime_instance_id,
            commander_token=os.environ["WIND_HUB_COMMANDER_ENERGY_MANAGER_TOKEN"],
        )
        await server.start()
        started = True
        _LOG.info("EnergyManager service started: %s", bootstrap.service_id)
        await stop.wait()
    finally:
        if started:
            await server.stop(grace=5)
        await runtime.close()


def main() -> int:
    logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(serve())
    except (ValueError, OSError, RuntimeError, grpc.RpcError) as exc:
        _LOG.error("EnergyManager startup/operation failed: %s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
