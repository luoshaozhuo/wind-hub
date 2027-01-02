"""Current-configuration Gateway Common RPC without legacy ConfigSnapshots."""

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
from industrial_gateway.domain.entities.server_lifecycle import ActualState
from industrial_gateway.infrastructure.adapters.inbound.grpc.data_server import (
    _authorize,
)
from industrial_gateway.infrastructure.adapters.inbound.grpc.diagnostics import (
    GatewayDiagnostics,
)
from industrial_gateway.infrastructure.runtime import GatewayRuntime


class GatewayCommonService(common_rpc.CommonServiceServicer):
    """Expose actual Gateway process health and active configuration only."""

    def __init__(
        self,
        runtime: GatewayRuntime,
        manager: RuntimeReloadManager[Any],
        service_id: str,
    ) -> None:
        self._runtime = runtime
        self._manager = manager
        self._watch_slots = asyncio.Semaphore(8)
        self._identity = ProcessIdentity(
            service_id=service_id,
            process_role="gateway",
            software_version="0.1.0",
            contract_version="1",
        )
        self._diagnostics = GatewayDiagnostics(runtime)

    async def GetServiceInfo(  # noqa: N802
        self, request: common.Empty, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.GetServiceInfoResponse:
        await _authorize(context, self._runtime, "read")
        return self._identity.as_response()

    async def GetServiceStatus(  # noqa: N802
        self, request: common.Empty, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.GetServiceStatusResponse:
        await _authorize(context, self._runtime, "read")
        source = self._manager.current.source.config.gateway
        if not source.service.enabled or not source.farm.enabled:
            state = common.RUNTIME_DISABLED
        else:
            unhealthy = any(
                instance.lifecycle.status.actual
                is not (
                    ActualState.RUNNING
                    if instance.lifecycle.status.desired.value == "START"
                    and instance.store.source_available()
                    else ActualState.STOPPED
                )
                for instance in self._runtime.instances.values()
            )
            state = common.RUNTIME_DEGRADED if unhealthy else common.RUNTIME_READY
        response = effective_status(self._manager, state)
        for identifier, instance in sorted(self._runtime.instances.items()):
            observed = instance.lifecycle.status
            healthy = (
                observed.actual is ActualState.RUNNING
                if self._runtime.desired_state(identifier) == "START"
                else observed.actual is ActualState.STOPPED
            )
            dependency = response.dependencies.add(
                name=identifier,
                dependency_type="industrial_listener",
                health="READY" if healthy else "DEGRADED",
                detail="SOURCE_UNAVAILABLE"
                if self._runtime.desired_state(identifier) == "START"
                and not instance.store.source_available()
                else observed.actual.value,
            )
            dependency.observed_at.CopyFrom(timestamp(datetime.now(UTC)))
        return response

    async def GetCapabilities(  # noqa: N802
        self, request: common.Empty, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.GetCapabilitiesResponse:
        await _authorize(context, self._runtime, "read")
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
                "ListGateways",
                "GetGateway",
                "StartGateway",
                "StopGateway",
                "ListVariables",
                "ReadVariables",
            ],
            protocols=["modbus_tcp", "ads", "iec104"],
            features=[
                "watch:service.status",
                "current-runtime",
                "role-scoped-bearer",
                "control-forwarding",
            ],
        )

    async def GetMetrics(  # noqa: N802
        self, request: common.GetMetricsRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.GetMetricsResponse:
        await _authorize(context, self._runtime, "read")
        if request.scope and request.scope not in self._runtime.instances:
            await context.abort(grpc.StatusCode.NOT_FOUND, "unknown Gateway metric scope")
        try:
            snapshot = self._runtime.observability.metrics(request.scope, request.window_ms)
        except ValueError as exc:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(exc))
            raise AssertionError("unreachable") from exc
        reply = common.GetMetricsResponse()
        for item in snapshot.metrics:
            metric = reply.metrics.add(
                name=item.name,
                value=item.value,
                unit=item.unit,
                window_ms=item.window_ms,
            )
            metric.sampled_at.CopyFrom(timestamp(item.sampled_at))
        return reply

    async def GetEvents(  # noqa: N802
        self, request: common.GetEventsRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.GetEventsResponse:
        await _authorize(context, self._runtime, "read")
        try:
            page = self._runtime.observability.query_events(
                filter_text=request.filter,
                page_size=request.page_size,
                page_token=request.page_token,
                from_time=(
                    request.from_time.ToDatetime(tzinfo=UTC)
                    if request.HasField("from_time")
                    else None
                ),
                to_time=(
                    request.to_time.ToDatetime(tzinfo=UTC) if request.HasField("to_time") else None
                ),
            )
        except ValueError as exc:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(exc))
            raise AssertionError("unreachable") from exc
        reply = common.GetEventsResponse(next_page_token=page.next_page_token)
        for item in page.events:
            event = reply.events.add(
                event_id=item.event_id,
                severity=item.severity,
                source=item.source,
                error_code=item.error_code,
                message=item.message,
            )
            event.timestamp.CopyFrom(timestamp(item.timestamp))
        return reply

    async def Diagnose(  # noqa: N802
        self, request: common.DiagnoseRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.DiagnoseResponse:
        await _authorize(context, self._runtime, "diagnose")
        try:
            if request.target_id == self._identity.service_id:
                scoped = common.DiagnoseRequest()
                scoped.CopyFrom(request)
                scoped.target_id = ""
                return await self._diagnostics.diagnose(scoped)
            return await self._diagnostics.diagnose(request)
        except KeyError:
            await context.abort(grpc.StatusCode.NOT_FOUND, "unknown Gateway diagnostic target")
        except ValueError as exc:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(exc))
        raise AssertionError("unreachable")

    async def GetConfig(  # noqa: N802
        self, request: common.Empty, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.GetConfigResponse:
        await _authorize(context, self._runtime, "read")
        return active_config(self._manager)

    async def ReloadConfig(  # noqa: N802
        self,
        request: common.ReloadConfigRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> common.ReloadConfigResponse:
        await _authorize(context, self._runtime, "lifecycle")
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
