"""Current Storage process: exact semantic Kafka ingestion and safe TDengine ACK."""

from __future__ import annotations

import asyncio
import faulthandler
import logging
import os
import signal
from contextlib import suppress
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import grpc

from contracts import common_pb2_grpc, storage_service_pb2_grpc
from contracts import configuration_pb2 as config_pb
from core.application.runtime_reload import (
    EffectiveConfiguration,
    RestartRequiredError,
    RuntimeReloadManager,
)
from core.infrastructure.record_runtime import background
from core.infrastructure.runtime_config import (
    CurrentRuntimeConfig,
    RuntimeBootstrap,
    get_runtime_config,
)
from storage_service.application.config import StorageConfig
from storage_service.application.metrics import StorageRuntimeMetrics
from storage_service.application.runtime_config import CurrentStoragePlan
from storage_service.application.tasks import AsyncStorageTasks
from storage_service.application.wide_aggregate import WideAggregationService
from storage_service.application.wide_group_query import WideGroupedHistoryService
from storage_service.application.wide_ingestion import WideIngestionService
from storage_service.application.wide_query import WideCursorCodec, WideHistoryQueryService
from storage_service.infrastructure.adapters.inbound.config_adapter import current_storage_config
from storage_service.infrastructure.adapters.inbound.grpc_server import (
    AuthorizationPolicy,
    StorageServicer,
)
from storage_service.infrastructure.adapters.inbound.timing_consumer import run_consumer
from storage_service.infrastructure.adapters.outbound.kafka_consumer import KafkaStorageConsumer
from storage_service.infrastructure.adapters.outbound.metadata_store import MetadataStore
from storage_service.infrastructure.adapters.outbound.tdengine_backend import TDengineBackend
from storage_service.infrastructure.adapters.outbound.tdengine_backup import NativeTDengineBackup
from storage_service.infrastructure.adapters.outbound.trace_periods import Periods, resolve_periods
from storage_service.infrastructure.run_records import consume
from storage_service.infrastructure.schema_resolver import CurrentStorageResolver
from storage_service.infrastructure.service import StorageCommonService

_LOG = logging.getLogger(__name__)


def _reload_requires_restart(
    candidate: CurrentRuntimeConfig,
    config: StorageConfig,
    plan: CurrentStoragePlan,
    data_root: Path,
) -> bool:
    """Compare operational settings, ignoring global Hash-only changes."""
    candidate_config, candidate_plan, candidate_root = current_storage_config(candidate)
    normalized = replace(
        candidate_plan,
        config_hash=plan.config_hash,
    )
    return candidate_config != config or normalized != plan or candidate_root != data_root


def _reload_manager(
    bootstrap: RuntimeBootstrap,
    initial: CurrentRuntimeConfig,
    config: StorageConfig,
    plan: CurrentStoragePlan,
    data_root: Path,
    resolver: CurrentStorageResolver,
    periods: Periods | None = None,
) -> RuntimeReloadManager[CurrentRuntimeConfig]:
    """在线仅追加语义绑定，物理连接及存储目录变化须重启。"""

    async def fetch() -> CurrentRuntimeConfig:
        return await get_runtime_config(bootstrap, config_pb.SERVICE_STORAGE)

    async def prepare(candidate: CurrentRuntimeConfig) -> CurrentRuntimeConfig:
        if _reload_requires_restart(candidate, config, plan, data_root):
            raise RestartRequiredError(
                "Storage consumer, TDengine, Farm, or service settings changed"
            )
        resolver.validate_current(
            candidate.config.storage.devices,
            candidate.config.storage.point_tables,
            frozenset(plan.farms),
            tuple(candidate.config.storage.projections),
        )
        return candidate

    async def activate(candidate: CurrentRuntimeConfig) -> None:
        # Only additive immutable semantic pins are safe to apply live.
        # Existing Kafka partitions and TDengine statements remain owned
        # by this process; old identity bindings are never replaced.
        updated = (
            await resolve_periods(
                bootstrap,
                candidate,
                os.getenv("WIND_HUB_TRACE_EM_ID", ""),
                os.getenv("WIND_HUB_TRACE_FARM_ID", ""),
            )
            if periods is not None
            else {}
        )
        resolver.pin_current(
            candidate.config.storage.devices,
            candidate.config.storage.point_tables,
            frozenset(plan.farms),
            tuple(candidate.config.storage.projections),
        )

        if periods is not None:
            periods.update(updated)

    async def discard(_candidate: CurrentRuntimeConfig) -> None:
        return None

    async def close_old(_previous: CurrentRuntimeConfig) -> None:
        return None

    return RuntimeReloadManager(
        EffectiveConfiguration(
            source=initial,
            resource=initial,
            loaded_at=datetime.now(UTC),
        ),
        fetch=fetch,
        prepare=prepare,
        activate=activate,
        discard=discard,
        close_old=close_old,
    )


async def serve() -> None:
    bootstrap = RuntimeBootstrap.from_environment()
    initial = await get_runtime_config(bootstrap, config_pb.SERVICE_STORAGE)
    config, plan, data_root = current_storage_config(initial)
    data_root.mkdir(parents=True, exist_ok=True, mode=0o700)
    # An offline restore is published only after the whole file set is
    # durable. Never open a partially installed identity/semantic history.
    recovery_state = data_root / "recovery_state"
    if recovery_state.is_symlink():
        raise RuntimeError("Storage recovery state is untrusted")
    if recovery_state.exists():
        if recovery_state.read_bytes() != b"READY\n":
            raise RuntimeError("Storage recovery data root is not published")
        endpoint = data_root / "recovery_target_endpoint"
        if (
            endpoint.is_symlink()
            or not endpoint.is_file()
            or endpoint.read_text(encoding="utf-8") != config.tdengine.endpoint
        ):
            raise RuntimeError("Storage restored data root targets a different TDengine")
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for signum in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(signum, stop.set)

    with MetadataStore(data_root / "storage_metadata.sqlite3") as metadata:
        metadata.interrupt_unfinished()
        resolver = CurrentStorageResolver(data_root / "semantic-bindings", metadata)
        resolver.pin_current(
            initial.config.storage.devices,
            initial.config.storage.point_tables,
            frozenset(plan.farms),
            tuple(initial.config.storage.projections),
        )
        metrics = StorageRuntimeMetrics()
        backend = TDengineBackend(config=config, metadata=metadata)
        # SIGTERM may arrive while the native connector is opening its pool.
        # No consumers or gRPC listeners exist yet: cancel the open lease and
        # close the adapter rather than waiting to enter the runtime drain path.
        opening = asyncio.create_task(backend.open())
        stopping = asyncio.create_task(stop.wait())
        opened = False
        try:
            completed, _ = await asyncio.wait(
                {opening, stopping}, return_when=asyncio.FIRST_COMPLETED
            )
            if stopping in completed:
                opening.cancel()
                with suppress(asyncio.CancelledError):
                    await opening
                return
            await opening
            opened = True
        finally:
            stopping.cancel()
            if not opened:
                await backend.close()
        try:

            async def refresh_semantics() -> bool:
                """缺当前语义绑定时仅执行正式原子 Reload，不绕过生效配置约束。"""
                outcome = await manager.reload()
                if outcome.result not in {"APPLIED", "UNCHANGED"}:
                    _LOG.warning(
                        "Storage semantic refresh rejected: result=%s details=%s",
                        outcome.result,
                        outcome.message,
                    )
                    return False
                return True

            ingestion = WideIngestionService(
                storage=backend,
                resolver=resolver,
                evidence=metadata,
                metrics=metrics,
                allowed_wind_farms=frozenset(plan.farms),
                type_mapping=config.tdengine.type_mapping,
                max_batch_rows=config.tdengine.ingestion.batch_max_rows,
                max_batch_bytes=config.tdengine.ingestion.batch_max_bytes,
                writer_count=config.tdengine.ingestion.writer_count,
                refresh_semantics=refresh_semantics,
            )
            secret = os.getenv("WIND_HUB_STORAGE_CURSOR_SECRET", "").encode()
            if len(secret) < 32:
                raise RuntimeError("Storage pagination cursor requires 32+ secret bytes")
            consumer = KafkaStorageConsumer(
                configuration=config,
                bootstrap_servers=config.kafka.bootstrap_servers,
                ingestion=ingestion,
                metadata=metadata,
                metrics=metrics,
            )
            query = WideHistoryQueryService(
                backend=backend,
                codec=WideCursorCodec(secret),
                max_page_size=config.query.max_page_size,
                max_range_days=config.query.max_range_days,
                max_concurrent=config.query.max_concurrent,
                timeout_ms=config.query.timeout_ms,
                read_available=lambda: not consumer.recovering,
            )
            aggregate = WideAggregationService(
                history=query,
                secret=secret,
                max_page_size=config.query.max_page_size,
            )
            grouped = WideGroupedHistoryService(
                history=query,
                aggregation=aggregate,
                resolver=resolver,
                type_mapping=config.tdengine.type_mapping,
                cursor_secret=secret,
                max_page_size=config.query.max_page_size,
            )
            tasks = AsyncStorageTasks(
                config=config,
                metadata=metadata,
                grouped_history=grouped,
                backup=NativeTDengineBackup(
                    config=config,
                    metadata=metadata,
                    archive=resolver.archive,
                ),
            )

            periods = await resolve_periods(
                bootstrap,
                initial,
                os.getenv("WIND_HUB_TRACE_EM_ID", ""),
                os.getenv("WIND_HUB_TRACE_FARM_ID", ""),
            )
            manager = _reload_manager(
                bootstrap, initial, config, plan, data_root, resolver, periods
            )
            server = grpc.aio.server(
                maximum_concurrent_rpcs=config.grpc.max_active_rpcs,
                options=[
                    ("grpc.max_receive_message_length", 4 * 1024 * 1024),
                    ("grpc.max_send_message_length", 4 * 1024 * 1024),
                ],
            )
            storage_rpc = StorageServicer(
                backend=backend,
                trace_periods=periods,
                config=config,
                metadata=metadata,
                wide_query=query,
                wide_aggregation=aggregate,
                grouped_query=grouped,
                jobs=tasks,
                point_tables=resolver,
                consumer=consumer,
                cursor_secret=secret,
                config_status=lambda: ("RECOVERING" if consumer.recovering else "READY"),
                metrics=metrics,
            )
            storage_service_pb2_grpc.add_StorageServiceServicer_to_server(storage_rpc, server)
            common_pb2_grpc.add_CommonServiceServicer_to_server(
                StorageCommonService(
                    bootstrap.service_id,
                    manager,
                    consumer,
                    metrics,
                    AuthorizationPolicy(config),
                ),
                server,
            )
            host = config.grpc.listen_host
            bind_endpoint = (
                f"[{host}]:{config.grpc.listen_port}"
                if ":" in host
                else f"{host}:{config.grpc.listen_port}"
            )
            if server.add_insecure_port(bind_endpoint) == 0:
                raise RuntimeError("Storage management gRPC bind failed")
            timing = asyncio.create_task(
                run_consumer(
                    backend,
                    storage_rpc.trace,
                    set(config.allowed_wind_farms),
                    config.service_id,
                    stop=stop,
                ),
                name="timing-consumer",
            )
            server_started = False
            ingestion_task: asyncio.Task[None] | None = None
            waiter: asyncio.Task[bool] | None = None
            try:
                await server.start()
                server_started = True
                ingestion_task = asyncio.create_task(
                    consumer.start_and_run(), name="storage-kafka-consumer"
                )
                waiter = asyncio.create_task(stop.wait(), name="storage-stop")
                completed, _ = await asyncio.wait(
                    {ingestion_task, waiter}, return_when=asyncio.FIRST_COMPLETED
                )
                if ingestion_task in completed:
                    await ingestion_task
                else:
                    await waiter
            finally:
                stop.set()
                started = loop.time()
                deadline = started + config.kafka.shutdown_drain_timeout_ms / 1000
                _LOG.info("Storage stopping consumers")
                timing.cancel()
                consumer.request_stop()
                if faulthandler.is_enabled():
                    faulthandler.dump_traceback_later(10)
                if server_started:
                    await server.stop(grace=3)
                _LOG.info("Storage RPC stopped elapsed=%.3f", loop.time() - started)
                if waiter is not None:
                    waiter.cancel()
                    await asyncio.gather(waiter, return_exceptions=True)
                if ingestion_task is not None:
                    # Native TDengine statements may remain unresolved under
                    # shutdown; never pretend that a Kafka offset was ACKed.
                    try:
                        await asyncio.wait_for(
                            asyncio.shield(ingestion_task),
                            timeout=max(0.0, deadline - loop.time()),
                        )
                    except TimeoutError as exc:
                        _LOG.error("Storage ingest drain exceeded deadline")
                        raise RuntimeError("Storage unconfirmed write could not drain") from exc
                else:
                    await consumer.stop()
                _LOG.info("Storage ingestion stopped elapsed=%.3f", loop.time() - started)
                await tasks.close()
                # 限时回收时标任务，禁止在后端关闭后重新订阅。
                _, pending = await asyncio.wait({timing}, timeout=max(0.0, deadline - loop.time()))
                if pending:
                    timing.print_stack()
                    timing.cancel()
                    raise RuntimeError("Storage timing consumer did not stop")
                await asyncio.gather(timing, return_exceptions=True)
                _LOG.info("Storage timing stopped elapsed=%.3f", loop.time() - started)
        finally:
            try:
                await backend.close()
                _LOG.info("Storage backend closed")
            finally:
                if faulthandler.is_enabled():
                    faulthandler.cancel_dump_traceback_later()


@background(consume)
def main() -> int:
    logging.basicConfig(level=logging.INFO)
    faulthandler.enable()
    try:
        asyncio.run(serve())
    except (ValueError, OSError, RuntimeError, grpc.RpcError) as exc:
        _LOG.error("Storage failed closed: %s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
