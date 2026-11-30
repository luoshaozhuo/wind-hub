"""Data Generator service entrypoint."""

from __future__ import annotations

import argparse
import asyncio
import logging
import os
import signal
from pathlib import Path

from core.configuration.local_selection import select_local_service
from core.infrastructure.configuration_cache import (
    load_active_bundle,
    mark_active_bundle,
    stage_selected_bundle,
)
from core.infrastructure.configuration_repository import DeploymentObserver, SelectedBundle
from data_generator.application.config_policy import requires_service_restart
from data_generator.application.runtime import Runtime
from data_generator.infrastructure.adapters.inbound.server import make_server
from data_generator.infrastructure.adapters.outbound.csv_history import CsvHistoryReader
from data_generator.infrastructure.adapters.outbound.gateway import GatewayWriter
from data_generator.infrastructure.adapters.outbound.recording import JsonlRecordWriter
from data_generator.infrastructure.config.service_settings import load_settings
from data_generator.infrastructure.gateway_auth import gateway_metadata
from data_generator.infrastructure.logging import configure_logging
from data_generator.infrastructure.persistence.snapshots import recover_transaction

logger = logging.getLogger(__name__)


async def run(config_path: Path) -> None:
    recover_transaction(config_path.absolute().parent.parent)
    endpoint = os.environ.get("WIND_HUB_CONFIGURATION_ENDPOINT", "")
    observer: DeploymentObserver | None = None
    background: asyncio.Task[None] | None = None
    observer_stop = asyncio.Event()
    initial_bundle: SelectedBundle | None = None
    effective_path = config_path
    if endpoint:
        selection = select_local_service(config_path)
        observer = DeploymentObserver(
            deployment_id=selection.deployment_id,
            service_id=selection.service_id,
            endpoint=endpoint,
            token_env="WIND_HUB_CONFIGURATION_TOKEN",
            nats_servers=list(
                filter(None, os.environ.get("WIND_HUB_CONFIGURATION_NATS_SERVERS", "").split(","))
            ),
        )
        cache_root = Path(
            os.environ.get(
                "WIND_HUB_CONFIGURATION_CACHE",
                str(
                    config_path.absolute().parent.parent.parent
                    / "state"
                    / "data-generator-configuration-cache"
                ),
            )
        )
        try:
            initial_bundle = await observer.fetch()
            effective_path = await asyncio.to_thread(
                stage_selected_bundle,
                initial_bundle,
                cache_root,
                observer.deployment_id,
                observer.service_id,
            )
        except Exception as exc:
            logger.warning("Data Generator Repository startup selection unavailable: %s", exc)
            effective_path, initial_bundle = await asyncio.to_thread(
                load_active_bundle,
                cache_root,
                observer.deployment_id,
                observer.service_id,
            )
    settings = load_settings(effective_path)
    output = settings.service.get("output", {})
    buffer = settings.service.get("buffer", {})
    writer = GatewayWriter(
        timeout=float(output.get("grpc_timeout_seconds", 3.0)),
        max_points=int(buffer.get("max_points_per_batch", 1000)),
        max_inflight=int(output.get("max_inflight", 1)),
        gateway_token_env=output["gateway_token_env"],
    )
    runtime = Runtime(
        settings, writer, recorder=JsonlRecordWriter(), history_reader=CsvHistoryReader()
    )
    if observer is not None:
        selected_observer = observer

        async def apply_selected(bundle: SelectedBundle) -> bool:
            cached = await asyncio.to_thread(
                stage_selected_bundle,
                bundle,
                cache_root,
                selected_observer.deployment_id,
                selected_observer.service_id,
            )
            candidate = await asyncio.to_thread(load_settings, cached)
            if requires_service_restart(runtime.settings.service, candidate.service):
                return False
            # Do not publish a new active identity while a running generation
            # would still be bound to a conflicting previous Scenario.
            active_states = {"STARTING", "RUNNING", "STOPPING"}
            if any(
                state.actual_state in active_states
                and state.scenario != candidate.scenarios.get(state.scenario.scenario_id)
                for state in runtime.generations.values()
            ):
                return False
            await runtime.commit_configuration(lambda: (candidate, False))
            await asyncio.to_thread(
                mark_active_bundle,
                cache_root,
                selected_observer.deployment_id,
                selected_observer.service_id,
                bundle,
            )
            return True

    bind = settings.service.get("service", {}).get("grpc_bind", "127.0.0.1:50061")
    server = make_server(runtime, bind, observer)
    shutdown = asyncio.Event()
    loop = asyncio.get_running_loop()
    for signum in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(signum, shutdown.set)
        except NotImplementedError:
            logger.warning("signal handler unavailable: %s", signum)
    try:
        await server.start()
        if observer is not None and initial_bundle is not None:
            await asyncio.to_thread(
                mark_active_bundle,
                cache_root,
                observer.deployment_id,
                observer.service_id,
                initial_bundle,
            )
            observer.active_revision = initial_bundle.target_revision
            observer.target_revision = initial_bundle.target_revision
        if observer is not None:
            background = asyncio.create_task(observer.run(observer_stop, apply_selected))
        await shutdown.wait()
    finally:
        observer_stop.set()
        if background is not None:
            await background
        await server.stop(grace=3.0)
        await runtime.shutdown()


def main() -> int:
    parser = argparse.ArgumentParser(prog="wind-hub-data-generator")
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        recover_transaction(args.config.absolute().parent.parent)
        settings = load_settings(args.config)
        # --check also proves that outbound Gateway credentials are provisioned.
        gateway_metadata(settings.service["output"]["gateway_token_env"])
        return 0
    configure_logging()
    asyncio.run(run(args.config))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
