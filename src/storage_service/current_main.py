"""Current Storage process: exact semantic Kafka ingestion and safe TDengine ACK."""

from __future__ import annotations

import asyncio
import logging
import os
import signal
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import grpc

from contracts import common_pb2_grpc, configuration_pb2 as config_pb
from contracts import service_config_control_pb2_grpc, storage_service_pb2_grpc
from core.application.runtime_reload import (
    EffectiveConfiguration,
    RestartRequired,
    RuntimeReloadManager,
)
from core.infrastructure.runtime_config import (
    CurrentRuntimeConfig,
    RuntimeBootstrap,
    get_runtime_config,
)
from core.infrastructure.runtime_control import ServiceRuntimeControl
from storage_service.application.current_config import current_storage_config
from storage_service.application.metrics import StorageRuntimeMetrics
from storage_service.application.tasks import AsyncStorageTasks
from storage_service.application.wide_aggregate import WideAggregationService
from storage_service.application.wide_group_query import WideGroupedHistoryService
from storage_service.application.wide_ingestion import WideIngestionService
from storage_service.application.wide_query import WideCursorCodec, WideHistoryQueryService
from storage_service.infrastructure.adapters.inbound.grpc_server import StorageServicer
from storage_service.infrastructure.adapters.outbound.kafka_consumer import KafkaStorageConsumer
from storage_service.infrastructure.adapters.outbound.metadata_store import MetadataStore
from storage_service.infrastructure.adapters.outbound.tdengine_backend import TDengineBackend
from storage_service.infrastructure.adapters.outbound.tdengine_backup import NativeTDengineBackup
from storage_service.infrastructure.current_schema_resolver import CurrentStorageResolver
from storage_service.infrastructure.current_service import StorageCurrentCommon


_LOG = logging.getLogger(__name__)


async def serve() -> None:
    bootstrap = RuntimeBootstrap.from_environment()
    initial = await get_runtime_config(bootstrap, config_pb.SERVICE_STORAGE)
    config, plan, data_root = current_storage_config(initial)
    data_root.mkdir(parents=True, exist_ok=True, mode=0o700)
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
        )
        metrics = StorageRuntimeMetrics()
        backend = TDengineBackend(config=config, metadata=metadata)
        await backend.open()
        try:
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
            )
            consumer = KafkaStorageConsumer(
                configuration=config,
                bootstrap_servers=config.kafka.bootstrap_servers,
                ingestion=ingestion,
                metadata=metadata,
                metrics=metrics,
            )
            secret = os.getenv("WIND_HUB_STORAGE_CURSOR_SECRET", "").encode()
            if len(secret) < 32:
                raise RuntimeError("Storage pagination cursor requires 32+ secret bytes")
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
                history=query, secret=secret,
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
                    config=config, metadata=metadata, archive=resolver.archive,
                ),
            )

            async def fetch() -> CurrentRuntimeConfig:
                return await get_runtime_config(bootstrap, config_pb.SERVICE_STORAGE)

            async def prepare(candidate: CurrentRuntimeConfig) -> Any:
                current_storage_config(candidate)
                # Kafka partition ownership, TDengine STMT2 statements and
                # historic semantic pins must not be reconfigured while ACKs
                # are pending. Explicit restart preserves old effective state.
                raise RestartRequired(
                    "Storage consumer/TDengine or Farm changes require drain and restart"
                )

            async def activate(_candidate: Any) -> None:
                raise AssertionError("Storage live consumer replacement is disabled")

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
            server = grpc.aio.server(
                maximum_concurrent_rpcs=config.grpc.max_active_rpcs,
                options=[
                    ("grpc.max_receive_message_length", 4 * 1024 * 1024),
                    ("grpc.max_send_message_length", 4 * 1024 * 1024),
                ],
            )
            storage_service_pb2_grpc.add_StorageServiceServicer_to_server(
                StorageServicer(
                    config=config,
                    metadata=metadata,
                    wide_query=query,
                    wide_aggregation=aggregate,
                    grouped_query=grouped,
                    jobs=tasks,
                    point_tables=resolver,
                    consumer=consumer,
                    cursor_secret=secret,
                    config_status=lambda: (
                        "RECOVERING" if consumer.recovering else "READY"
                    ),
                    metrics=metrics,
                ),
                server,
            )
            common_pb2_grpc.add_CommonServiceServicer_to_server(
                StorageCurrentCommon(bootstrap.service_id, manager, consumer, metrics),
                server,
            )
            service_config_control_pb2_grpc.add_ServiceConfigControlServicer_to_server(
                ServiceRuntimeControl(manager), server
            )
            host = config.grpc.listen_host
            endpoint = f"[{host}]:{config.grpc.listen_port}" if ":" in host else f"{host}:{config.grpc.listen_port}"
            if server.add_insecure_port(endpoint) == 0:
                raise RuntimeError("Storage management gRPC bind failed")
            await consumer.start()
            server_started = False
            ingestion_task: asyncio.Task[None] | None = None
            waiter: asyncio.Task[bool] | None = None
            try:
                await server.start()
                server_started = True
                ingestion_task = asyncio.create_task(
                    consumer.run(), name="storage-kafka-consumer"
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
                consumer.request_stop()
                if server_started:
                    await server.stop(grace=3)
                if waiter is not None:
                    waiter.cancel()
                    await asyncio.gather(waiter, return_exceptions=True)
                if ingestion_task is not None:
                    # Native TDengine statements may remain unresolved under
                    # shutdown; never pretend that a Kafka offset was ACKed.
                    try:
                        await asyncio.wait_for(
                            asyncio.shield(ingestion_task),
                            timeout=config.kafka.shutdown_drain_timeout_ms / 1000,
                        )
                    except TimeoutError:
                        _LOG.error("Storage ingest drain exceeded deadline")
                        raise RuntimeError("Storage unconfirmed write could not drain")
                else:
                    await consumer.stop()
                await tasks.close()
        finally:
            await backend.close()


def main() -> int:
    logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(serve())
    except (ValueError, OSError, RuntimeError, grpc.RpcError) as exc:
        _LOG.error("Storage failed closed: %s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
