"""Commander current Common and Reload control over the durable service."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

import grpc

from commander.application.service_lifecycle import ServiceState
from commander.infrastructure.adapters.inbound.grpc.server import _Authorized
from contracts import common_pb2 as common
from contracts import common_pb2_grpc as common_rpc
from core.application.runtime_reload import RuntimeReloadManager
from core.infrastructure.common_config import active_config, reload_config, watch_status
from core.infrastructure.common_runtime import ProcessIdentity, effective_status, timestamp


class CommanderCommonService(common_rpc.CommonServiceServicer):
    """Report only actually committed configuration and durable execution health."""

    def __init__(
        self,
        authorization: _Authorized,
        manager: RuntimeReloadManager[Any],
        service_id: str,
    ) -> None:
        self._authorization = authorization
        self._manager = manager
        self._watch_slots = asyncio.Semaphore(8)
        self._identity = ProcessIdentity(
            service_id=service_id,
            process_role="commander",
            software_version="0.1.0",
            contract_version="1",
        )

    @property
    def runtime_instance_id(self) -> str:
        """与外部恢复权威证明绑定的当前进程实例身份。"""
        return self._identity.runtime_instance_id

    async def GetServiceInfo(  # noqa: N802
        self, request: common.Empty, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.GetServiceInfoResponse:
        await self._authorization.require(context, "query")
        return self._identity.as_response()

    async def GetServiceStatus(  # noqa: N802
        self, request: common.Empty, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.GetServiceStatusResponse:
        await self._authorization.require(context, "query")
        service = self._authorization.service
        health = service.health()
        statuses = {
            ServiceState.READY: common.RUNTIME_READY,
            ServiceState.DEGRADED: common.RUNTIME_DEGRADED,
            ServiceState.FAILED: common.RUNTIME_FAILED,
            ServiceState.STOPPING: common.RUNTIME_STOPPING,
            ServiceState.STARTING: common.RUNTIME_STARTING,
            ServiceState.STOPPED: common.RUNTIME_DISABLED,
        }
        status = (
            statuses[health.state]
            if health.ready or health.state is not ServiceState.READY
            else common.RUNTIME_DEGRADED
        )
        response = effective_status(self._manager, status)
        dependencies = (
            ("journal", health.journal_operational),
            ("audit", health.audit_operational),
            ("dispatcher", health.dispatcher_operational),
            ("persistence", health.persistence_operational),
        )
        for name, ready in dependencies:
            dependency = response.dependencies.add(
                name=name,
                dependency_type="commander_runtime",
                health="READY" if ready else "DEGRADED",
            )
            dependency.observed_at.CopyFrom(timestamp(datetime.now(UTC)))
        return response

    async def GetCapabilities(  # noqa: N802
        self, request: common.Empty, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.GetCapabilitiesResponse:
        await self._authorization.require(context, "query")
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
                "SetTaskState",
                "GetTaskState",
                "ListDevices",
                "GetDevice",
                "ListPoints",
                "SubmitCommand",
                "SubmitCommands",
                "GetRequestResult",
                "GetCommandResult",
            ],
            features=[
                "watch:service.status",
                "durable-command-journal",
                "unknown-result-fencing",
                "current-configuration",
                "gateway-only-command-routing",
            ],
        )

    async def GetMetrics(  # noqa: N802
        self, request: common.GetMetricsRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.GetMetricsResponse:
        await self._authorization.require(context, "query")
        service = self._authorization.service
        try:
            counters = service.metrics.counters(request.window_ms)
            latencies = service.metrics.latencies(request.window_ms)
        except (ValueError, RuntimeError) as exc:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(exc))
            raise AssertionError("unreachable") from exc
        now = timestamp(datetime.now(UTC))
        return common.GetMetricsResponse(
            metrics=[
                common.Metric(
                    name=key,
                    value=float(value),
                    window_ms=request.window_ms,
                    sampled_at=now,
                )
                for key, value in sorted({**counters, **latencies}.items())
            ]
        )

    async def GetEvents(  # noqa: N802
        self, request: common.GetEventsRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.GetEventsResponse:
        await self._authorization.require(context, "query")
        if request.page_size > 500:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "page_size exceeds 500")
        service = self._authorization.service
        start = request.from_time.ToDatetime(tzinfo=UTC) if request.HasField("from_time") else None
        end = request.to_time.ToDatetime(tzinfo=UTC) if request.HasField("to_time") else None
        if start is not None and end is not None and start > end:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid event window")
        events = [
            entry
            for entry in service.events()
            if (start is None or entry.timestamp >= start)
            and (end is None or entry.timestamp <= end)
            and (not request.filter or request.filter in entry.message)
        ]
        if request.page_token and not request.page_token.isdecimal():
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid event token")
        offset = int(request.page_token) if request.page_token else 0
        if offset > len(events):
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "event token out of range")
        limit = request.page_size or 100
        selected = events[offset : offset + limit]
        next_offset = offset + len(selected)
        reply = common.GetEventsResponse(
            next_page_token=str(next_offset) if next_offset < len(events) else "",
        )
        for entry in selected:
            item = reply.events.add(
                event_id=entry.event_id,
                severity=entry.severity,
                source=entry.source,
                error_code=entry.error_code,
                message=entry.message,
            )
            item.timestamp.CopyFrom(timestamp(entry.timestamp))
        return reply

    async def Diagnose(  # noqa: N802
        self, request: common.DiagnoseRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.DiagnoseResponse:
        await self._authorization.require(context, "query")
        health = self._authorization.service.health()
        stages = (
            ("command_journal", health.journal_operational),
            ("audit_publisher", health.audit_operational),
            ("control_dispatcher", health.dispatcher_operational),
            ("persistence", health.persistence_operational),
        )
        result = common.DiagnoseResponse(
            overall_status="READY" if health.ready else "DEGRADED",
        )
        for name, ready in stages:
            if request.stages and name not in request.stages:
                continue
            item = result.stages.add(
                stage=name,
                status="PASS" if ready else "FAIL",
            )
            item.observed_at.CopyFrom(timestamp(datetime.now(UTC)))
        return result

    async def GetConfig(  # noqa: N802
        self, request: common.Empty, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.GetConfigResponse:
        await self._authorization.require(context, "query")
        return active_config(self._manager)

    async def ReloadConfig(  # noqa: N802
        self,
        request: common.ReloadConfigRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> common.ReloadConfigResponse:
        await self._authorization.require(context, "reload")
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
