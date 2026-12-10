"""Data Generator current Common and explicit, authorized Reload RPC."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

import grpc

from contracts import common_pb2 as common
from contracts import common_pb2_grpc as common_rpc
from core.application.runtime_reload import RuntimeReloadManager
from core.infrastructure.common_config import active_config, reload_config, watch_status
from core.infrastructure.common_runtime import (
    ProcessIdentity,
    effective_status,
    timestamp,
)
from data_generator.application.runtime import Runtime


class GeneratorCommonService(common_rpc.CommonServiceServicer):
    """Use actual simulation and output state, not Configuration availability."""

    def __init__(
        self,
        runtime: Runtime,
        manager: RuntimeReloadManager[Any],
        service_id: str,
    ) -> None:
        self._runtime = runtime
        self._manager = manager
        self._watch_slots = asyncio.Semaphore(8)
        self._identity = ProcessIdentity(
            service_id=service_id,
            process_role="data_generator",
            software_version="0.1.0",
            contract_version="1",
        )

    async def GetServiceInfo(  # noqa: N802
        self, request: common.Empty, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.GetServiceInfoResponse:
        return self._identity.as_response()

    async def GetServiceStatus(  # noqa: N802
        self, request: common.Empty, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.GetServiceStatusResponse:
        dto = self._manager.current.source.config.data_generator
        if not dto.service.enabled or not dto.farm.enabled:
            state = common.RUNTIME_DISABLED
        else:
            failed = any(
                item.actual_state in {"FAILED", "UNKNOWN", "STOPPING"}
                for item in self._runtime.generations.values()
            )
            state = common.RUNTIME_DEGRADED if failed else common.RUNTIME_READY
        reply = effective_status(self._manager, state)
        for name, generation in sorted(self._runtime.generations.items()):
            stage = reply.dependencies.add(
                name=name,
                dependency_type="simulation_generation",
                health=(
                    "DEGRADED"
                    if generation.actual_state in {"FAILED", "UNKNOWN", "STOPPING"}
                    else "READY"
                ),
                detail=generation.actual_state,
            )
            stage.observed_at.CopyFrom(timestamp(datetime.now(UTC)))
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
                "ListDevices",
                "GetDevice",
                "ListScenarios",
                "GetGeneration",
                "StartGeneration",
                "StopGeneration",
                "ListVariables",
                "UpdateVariables",
                "GetInputExecution",
            ],
            features=[
                "watch:service.status",
                "physical-engine",
                "random-simulation",
                "replay",
                "recording",
                "gateway-output",
                "current-configuration",
            ],
        )

    async def GetMetrics(  # noqa: N802
        self, request: common.GetMetricsRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.GetMetricsResponse:
        if request.window_ms:
            await context.abort(
                grpc.StatusCode.INVALID_ARGUMENT,
                "Data Generator has no retained counter window for this process",
            )
        now = timestamp(datetime.now(UTC))
        return common.GetMetricsResponse(
            metrics=[
                common.Metric(name=name, value=float(value), sampled_at=now)
                for name, value in sorted(self._runtime.counters.items())
            ]
        )

    async def GetEvents(  # noqa: N802
        self, request: common.GetEventsRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.GetEventsResponse:
        if request.page_size > 500:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "page size exceeds 500")
        start = request.from_time.ToDatetime(tzinfo=UTC) if request.HasField("from_time") else None
        end = request.to_time.ToDatetime(tzinfo=UTC) if request.HasField("to_time") else None
        if start is not None and end is not None and start > end:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid event window")
        events = [
            item
            for item in self._runtime.events
            if (start is None or item.timestamp >= start)
            and (end is None or item.timestamp <= end)
            and (
                not request.filter
                or request.filter in item.source
                or request.filter in item.error_code
                or request.filter in item.message
            )
        ]
        if request.page_token and not request.page_token.isdecimal():
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid event page token")
        offset = int(request.page_token) if request.page_token else 0
        if offset > len(events):
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "event page token out of range")
        chosen = events[offset : offset + (request.page_size or 100)]
        next_index = offset + len(chosen)
        response = common.GetEventsResponse(
            next_page_token=str(next_index) if next_index < len(events) else "",
        )
        for entry in chosen:
            item = response.events.add(
                event_id=entry.event_id,
                severity=entry.severity,
                source=entry.source,
                error_code=entry.error_code,
                message=entry.message,
            )
            item.timestamp.CopyFrom(timestamp(entry.timestamp))
        return response

    async def Diagnose(  # noqa: N802
        self, request: common.DiagnoseRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.DiagnoseResponse:
        target_id = "" if request.target_id == self._identity.service_id else request.target_id
        if target_id and target_id not in self._runtime.generations:
            await context.abort(grpc.StatusCode.NOT_FOUND, "unknown Generator generation")
        reply = common.DiagnoseResponse(overall_status="READY")
        for task_id, item in sorted(self._runtime.generations.items()):
            if target_id and target_id != task_id:
                continue
            passed = item.actual_state not in {"FAILED", "UNKNOWN"}
            stage = reply.stages.add(
                stage=task_id,
                status="PASS" if passed else "FAIL",
                error_code="" if passed else "GENERATION_UNHEALTHY",
                message=item.last_error,
            )
            stage.observed_at.CopyFrom(timestamp(datetime.now(UTC)))
            if not passed:
                reply.overall_status = "DEGRADED"
        return reply

    async def GetConfig(  # noqa: N802
        self, request: common.Empty, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.GetConfigResponse:
        return active_config(self._manager)

    async def ReloadConfig(  # noqa: N802
        self,
        request: common.ReloadConfigRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> common.ReloadConfigResponse:
        return await reload_config(self._manager, request, context)

    async def Watch(  # noqa: N802
        self,
        request: common.WatchRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> AsyncIterator[common.WatchFrame]:
        async for frame in watch_status(
            request,
            context,
            runtime_instance_id=self._identity.runtime_instance_id,
            read_status=self.GetServiceStatus,
            slots=self._watch_slots,
        ):
            yield frame
