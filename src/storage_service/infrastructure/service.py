"""Current Storage Common interface: only effective runtime and actual IO health."""

from __future__ import annotations

from collections.abc import AsyncIterator

import asyncio

from dataclasses import asdict
from datetime import UTC, datetime
from typing import Any

import grpc

from contracts import common_pb2 as common
from contracts import common_pb2_grpc as common_rpc
from core.infrastructure.common_config import active_config, reload_config, watch_status
from core.application.runtime_reload import RuntimeReloadManager
from core.infrastructure.common_runtime import ProcessIdentity, effective_status, timestamp
from storage_service.application.metrics import StorageRuntimeMetrics
from storage_service.infrastructure.adapters.outbound.kafka_consumer import KafkaStorageConsumer


class StorageCommonService(common_rpc.CommonServiceServicer):
    """Report Kafka recovery truth and never advertise uncommitted config."""

    def __init__(
        self,
        service_id: str,
        manager: RuntimeReloadManager[Any],
        consumer: KafkaStorageConsumer,
        metrics: StorageRuntimeMetrics,
    ) -> None:
        self._identity = ProcessIdentity(
            service_id=service_id,
            process_role="storage",
            software_version="0.1.0",
            contract_version="windhub.storage.v2",
        )
        self._manager = manager
        self._watch_slots = asyncio.Semaphore(8)
        self._consumer = consumer
        self._metrics = metrics

    async def GetServiceInfo(  # noqa: N802
        self, request: common.Empty, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.GetServiceInfoResponse:
        return self._identity.as_response()

    async def GetServiceStatus(  # noqa: N802
        self, request: common.Empty, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.GetServiceStatusResponse:
        dto = self._manager.current.source.config.storage
        enabled = any(farm.enabled for farm in dto.farms) and dto.service.enabled
        if not enabled:
            state = common.RUNTIME_DISABLED
        elif self._consumer.recovering:
            state = common.RUNTIME_DEGRADED
        else:
            state = common.RUNTIME_READY
        reply = effective_status(self._manager, state)
        part = reply.dependencies.add(
            name="kafka",
            dependency_type="reliable_ingestion",
            health="RECOVERING" if self._consumer.recovering else "READY",
        )
        part.observed_at.CopyFrom(timestamp(datetime.now(UTC)))
        return reply

    async def GetCapabilities(  # noqa: N802
        self, request: common.Empty, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.GetCapabilitiesResponse:
        return common.GetCapabilitiesResponse(
            rpc_names=[
                "GetServiceInfo",
                "GetServiceStatus",
                "GetCapabilities",
                "GetMetrics",
                "GetEvents",
                "Diagnose",
                "GetConfig",
                "ReloadConfig",
                "Watch",
                "QuerySamples",
                "QueryAggregates",
                "CreateExport",
                "GetExportTask",
                "CreateBackup",
                "GetBackupTask",
                "GetStorageStats",
                "ListBlockedPartitions",
                "RetryBlockedPartition",
            ],
            protocols=["kafka", "tdengine"],
            features=[
                "device-wide-ingestion",
                "broker-fenced-ack",
                "immutable-semantic-history",
                "historical-query",
                "native-backup",
                "current-configuration",
            ],
        )

    async def GetMetrics(  # noqa: N802
        self, request: common.GetMetricsRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.GetMetricsResponse:
        if request.window_ms:
            await context.abort(
                grpc.StatusCode.INVALID_ARGUMENT,
                "Storage process metrics do not retain historical windows",
            )
        values = asdict(self._metrics.snapshot())
        result = common.GetMetricsResponse()
        for name, value in sorted(values.items()):
            metric = result.metrics.add(name=name, value=float(value))
            metric.sampled_at.CopyFrom(timestamp(datetime.now(UTC)))
        return result

    async def GetEvents(  # noqa: N802
        self, request: common.GetEventsRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.GetEventsResponse:
        if request.page_token or request.page_size > 500:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "unsupported event cursor")
        return common.GetEventsResponse()

    async def Diagnose(  # noqa: N802
        self, request: common.DiagnoseRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.DiagnoseResponse:
        status = "RECOVERING" if self._consumer.recovering else "READY"
        return common.DiagnoseResponse(
            overall_status="DEGRADED" if status != "READY" else "READY",
            stages=[
                common.DiagnosticStage(
                    stage="kafka_commit_and_replay",
                    status=status,
                    observed_at=timestamp(datetime.now(UTC)),
                )
            ],
        )

    async def GetConfig(
        self, request: common.Empty, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.GetConfigResponse:
        return active_config(self._manager)

    async def ReloadConfig(
        self, request: common.ReloadConfigRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> common.ReloadConfigResponse:
        return await reload_config(self._manager, request, context)

    async def Watch(
        self, request: common.WatchRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> AsyncIterator[common.WatchFrame]:
        async for frame in watch_status(
            request, context,
            runtime_instance_id=self._identity.runtime_instance_id,
            read_status=self.GetServiceStatus,
            slots=self._watch_slots,
        ):
            yield frame

