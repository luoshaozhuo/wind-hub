"""Current Sink Common and Delivery gRPC with immutable effective config state."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

import grpc

from contracts import common_pb2 as common
from contracts import common_pb2_grpc as common_rpc
from contracts import sink_service_pb2 as sink
from contracts import sink_service_pb2_grpc as sink_rpc
from core.application.runtime_reload import RuntimeReloadManager
from core.infrastructure.common_config import active_config, reload_config, watch_status
from core.infrastructure.common_runtime import ProcessIdentity, effective_status, timestamp
from sink_service.infrastructure.runtime import SinkRuntime


def _page(items: list[Any], size: int, token: str) -> tuple[list[Any], str]:
    if size > 500 or token and not token.isdecimal():
        raise ValueError("invalid page_size or page_token")
    offset = int(token) if token else 0
    if offset > len(items):
        raise ValueError("page_token exceeds current object count")
    selected = items[offset : offset + (size or 100)]
    end = offset + len(selected)
    return selected, str(end) if end < len(items) else ""


class SinkRpcService(sink_rpc.SinkServiceServicer):
    """Control one Delivery, not an obsolete Snapshot generation."""

    def __init__(self, runtime: SinkRuntime) -> None:
        self._runtime = runtime

    def _item(self, item: Any) -> sink.Delivery:
        actual = self._runtime.actual_state(item.delivery_id)
        return sink.Delivery(
            delivery_id=item.delivery_id,
            channel=item.mode,
            sink_id=item.sink_id,
            process_role=item.mode,
            desired_state=self._runtime.desired_state(item.delivery_id),
            actual_state=actual,
            revision=self._runtime.plan.config_hash,
            last_error=self._runtime.last_error(item.delivery_id),
        )

    async def ListDeliveries(  # noqa: N802
        self, request: sink.ListDeliveriesRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> sink.ListDeliveriesResponse:
        if request.channel not in ("", "realtime", "reliable"):
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid Delivery channel")
        ordered = [
            item
            for item in sorted(self._runtime.plan.deliveries, key=lambda value: value.delivery_id)
            if not request.channel or request.channel == item.mode
        ]
        try:
            selected, token = _page(ordered, request.page_size, request.page_token)
        except ValueError as exc:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(exc))
            raise AssertionError("unreachable") from exc
        return sink.ListDeliveriesResponse(
            deliveries=[self._item(item) for item in selected],
            next_page_token=token,
        )

    async def GetDelivery(  # noqa: N802
        self, request: common.ObjectId, context: grpc.aio.ServicerContext[Any, Any]
    ) -> sink.GetDeliveryResponse:
        item = next(
            (item for item in self._runtime.plan.deliveries if item.delivery_id == request.id),
            None,
        )
        if item is None:
            await context.abort(grpc.StatusCode.NOT_FOUND, "unknown Delivery ID")
            raise AssertionError("unreachable")
        return sink.GetDeliveryResponse(delivery=self._item(item))

    async def _operate(
        self,
        request: common.OperationRequest,
        context: grpc.aio.ServicerContext[Any, Any],
        *,
        start: bool,
    ) -> common.OperationResult:
        if (
            request.expected_revision
            and request.expected_revision != self._runtime.plan.config_hash
        ):
            await context.abort(grpc.StatusCode.ABORTED, "effective Revision mismatch")
            raise AssertionError("unreachable")
        try:
            state = await self._runtime.set_delivery(request.id, start=start)
        except LookupError as exc:
            await context.abort(grpc.StatusCode.NOT_FOUND, str(exc))
            raise AssertionError("unreachable") from exc
        except ValueError as exc:
            await context.abort(grpc.StatusCode.FAILED_PRECONDITION, str(exc))
            raise AssertionError("unreachable") from exc
        except (RuntimeError, OSError) as exc:
            await context.abort(grpc.StatusCode.UNAVAILABLE, str(exc))
            raise AssertionError("unreachable") from exc
        return common.OperationResult(
            operation_id=uuid.uuid4().hex,
            accepted=True,
            desired_state="START" if start else "STOP",
            actual_state=state,
            revision=self._runtime.plan.config_hash,
        )

    async def StartDelivery(  # noqa: N802
        self, request: common.OperationRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.OperationResult:
        return await self._operate(request, context, start=True)

    async def StopDelivery(  # noqa: N802
        self, request: common.OperationRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.OperationResult:
        return await self._operate(request, context, start=False)


class SinkCommonService(common_rpc.CommonServiceServicer):
    """Expose actual NATS, Kafka and target-worker health, not disk config state."""

    def __init__(
        self,
        runtime: SinkRuntime,
        manager: RuntimeReloadManager[Any],
        service_id: str,
    ) -> None:
        self._runtime = runtime
        self._manager = manager
        self._watch_slots = asyncio.Semaphore(8)
        self._identity = ProcessIdentity(
            service_id=service_id,
            process_role="sink",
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
        dto = self._manager.current.source.config.sink
        if not dto.service.enabled or not dto.farm.enabled:
            state = common.RUNTIME_DISABLED
        else:
            state = (
                common.RUNTIME_READY if self._runtime.ready
                else common.RUNTIME_DEGRADED
            )
            for task in self._runtime.plan.deliveries:
                actual = self._runtime.actual_state(task.delivery_id)
                if (
                    self._runtime.desired_state(task.delivery_id) == "START"
                    and actual != "RUNNING"
                ):
                    state = common.RUNTIME_DEGRADED
                    break
        result = effective_status(self._manager, state)
        for task in self._runtime.plan.deliveries:
            actual = self._runtime.actual_state(task.delivery_id)
            item = result.dependencies.add(
                name=task.delivery_id,
                dependency_type=f"delivery_{task.mode}",
                health=actual,
                detail=self._runtime.last_error(task.delivery_id),
            )
            item.observed_at.CopyFrom(timestamp(datetime.now(UTC)))
        return result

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
                "ListDeliveries",
                "GetDelivery",
                "StartDelivery",
                "StopDelivery",
            ],
            protocols=[
                "nats_core", "nats_jetstream", "redis",
                "modbus_tcp", "kafka", "gateway",
            ],
            features=[
                "watch:service.status",
                "current-configuration",
                "typed-delivery",
                "durable-dlq",
                "kafka-broker-ack",
                "exact-semantic-pin",
                "explicit-reload",
            ],
        )

    async def GetMetrics(  # noqa: N802
        self, request: common.GetMetricsRequest, context: grpc.aio.ServicerContext[Any, Any],
    ) -> common.GetMetricsResponse:
        settings = self._runtime.plan.service_settings
        configured_window = int(settings["metrics_window_ms"])
        if request.window_ms not in (0, configured_window):
            await context.abort(
                grpc.StatusCode.INVALID_ARGUMENT, "unsupported Sink metrics window"
            )
        allowed = {"", "service"} | {
            f"delivery:{task.delivery_id}" for task in self._runtime.plan.deliveries
        }
        if request.scope not in allowed:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "unknown metrics scope")
        items = self._runtime.metrics()
        if request.scope.startswith("delivery:"):
            prefix = request.scope.removeprefix("delivery:")
            items = {
                name: metric for name, metric in items.items()
                if name.startswith(f"delivery.{prefix}.")
            }
        reply = common.GetMetricsResponse()
        for name, metric in sorted(items.items()):
            window_ms = int(metric["window_ms"])
            if request.window_ms and window_ms not in (0, request.window_ms):
                continue
            entry = reply.metrics.add(
                name=name,
                value=float(metric["value"]),
                unit=str(metric["unit"]),
                window_ms=window_ms,
            )
            observed = datetime.fromtimestamp(float(metric["sampled_at"]), tz=UTC)
            entry.sampled_at.CopyFrom(timestamp(observed))
        return reply

    async def GetEvents(  # noqa: N802
        self, request: common.GetEventsRequest, context: grpc.aio.ServicerContext[Any, Any],
    ) -> common.GetEventsResponse:
        if request.page_size > 500 or len(request.filter) > 256:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid Sink event query")
        if request.page_token and not request.page_token.isascii():
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid Sink event cursor")
        try:
            first_id = int(request.page_token) if request.page_token else 1
        except ValueError:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid Sink event cursor")
            raise AssertionError("unreachable")
        if first_id <= 0 or len(request.page_token) > 20:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid Sink event cursor")
        since = request.from_time.ToDatetime(tzinfo=UTC) if request.HasField("from_time") else None
        until = request.to_time.ToDatetime(tzinfo=UTC) if request.HasField("to_time") else None
        if since is not None and until is not None and since > until:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid Sink event window")
        retained = self._runtime.events()
        if retained and request.page_token and first_id < retained[0].event_id:
            await context.abort(
                grpc.StatusCode.FAILED_PRECONDITION,
                "Sink event cursor expired from bounded journal",
            )
        found = [
            item for item in retained
            if item.event_id >= first_id
            and (since is None or item.occurred_at >= since)
            and (until is None or item.occurred_at <= until)
            and (not request.filter
                 or request.filter in item.code or request.filter in item.detail)
        ]
        limit = request.page_size or 100
        selected = found[:limit]
        reply = common.GetEventsResponse(
            next_page_token=str(selected[-1].event_id + 1)
            if len(found) > len(selected) else ""
        )
        for event in selected:
            reply.events.add(
                event_id=str(event.event_id),
                timestamp=timestamp(event.occurred_at),
                severity=event.severity,
                source="sink.main",
                error_code=event.code,
                message=event.detail,
            )
        return reply

    async def Diagnose(  # noqa: N802
        self, request: common.DiagnoseRequest, context: grpc.aio.ServicerContext[Any, Any],
    ) -> common.DiagnoseResponse:
        selected = [
            task for task in self._runtime.plan.deliveries
            if not request.target_id or request.target_id == task.delivery_id
        ]
        if request.target_id and not selected:
            await context.abort(grpc.StatusCode.NOT_FOUND, "unknown Sink Delivery")
        if request.timeout_ms > 60_000:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "diagnostic timeout invalid")
        evidence = await self._runtime.diagnose(request.target_id)
        if request.stages:
            allowed = set(evidence)
            if any(name not in allowed for name in request.stages):
                await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "unknown diagnostic stage")
            evidence = {
                name: item for name, item in evidence.items()
                if name in request.stages
            }
        reply = common.DiagnoseResponse(overall_status="UNKNOWN")
        for name, observation in sorted(evidence.items()):
            status = observation["status"]
            item = reply.stages.add(
                stage=name,
                status=status,
                message=observation["detail"],
                source="sink.worker.read_only",
                error_code="DEPENDENCY_UNAVAILABLE" if status == "FAIL" else "",
            )
            item.observed_at.CopyFrom(timestamp(datetime.now(UTC)))
            if status == "FAIL":
                reply.overall_status = "FAIL"
        if not evidence:
            reply.limitations.append("No source or target stages were verifiably observed")
        if any(
            item.status in ("UNKNOWN", "NOT_RUN") for item in reply.stages
        ):
            reply.limitations.append(
                "No active target test write or Broker ACK probe was executed"
            )
        if (
            reply.stages
            and all(item.status == "PASS" for item in reply.stages)
        ):
            reply.overall_status = "PASS"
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
