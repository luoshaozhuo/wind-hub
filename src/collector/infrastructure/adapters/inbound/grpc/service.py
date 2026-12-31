"""Collector RPC adapters for a single typed current runtime configuration."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import secrets
import time
import uuid
from collections import defaultdict
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

import grpc
from google.protobuf.timestamp_pb2 import Timestamp

from collector.application.acquisition import CollectorAcquisition, DeviceWorker
from collector.application.telemetry import CollectorTelemetry
from collector.infrastructure.adapters.outbound.publisher import CollectorPublisher
from contracts import collector_pb2 as collector_pb
from contracts import collector_pb2_grpc as collector_rpc
from contracts import common_pb2 as common
from contracts import common_pb2_grpc as common_rpc
from contracts.scalar_codec import encode_scalar
from core.application import InterrogationRequest, ProtocolSample
from core.application.errors import ProtocolError
from core.application.runtime_reload import RuntimeReloadManager
from core.domain import PointAccess
from core.infrastructure.common_config import active_config, reload_config, watch_status
from core.infrastructure.common_runtime import ProcessIdentity, effective_status


def _time(value: datetime) -> Timestamp:
    result = Timestamp()
    result.FromDatetime(value)
    return result


def _metric_unit(name: str) -> str:
    """Return the unit of a measured Collector metric, never a made-up value."""
    if name.endswith((".p95", ".p99", "_ms", ".latency_ms")):
        return "ms"
    if name.endswith(("_seconds", ".uptime_seconds")):
        return "s"
    if name.endswith((".queue_depth", ".pending_batches")):
        return "batch"
    return "count"


def _sample(item: ProtocolSample) -> common.Sample:
    result = common.Sample(
        point_id=item.point_id,
        quality=item.quality.value,
        freshness="LIVE",
    )
    result.sample_timestamp.CopyFrom(_time(item.timestamp))
    result.queried_at.CopyFrom(_time(datetime.now(UTC)))
    if item.value is not None:
        result.value.CopyFrom(encode_scalar(item.value))
    return result


def _page[T](items: list[T], size: int, token: str) -> tuple[list[T], str]:
    if token and not token.isdecimal():
        raise ValueError("invalid pagination token")
    offset = int(token) if token else 0
    if offset < 0 or offset > len(items):
        raise ValueError("pagination token outside collection")
    end = min(offset + min(size or 100, 500), len(items))
    return items[offset:end], str(end) if end < len(items) else ""


class CollectorCommonService(common_rpc.CommonServiceServicer):
    """Report the actually effective Collector service and dependency state."""

    def __init__(
        self,
        service_id: str,
        manager: RuntimeReloadManager[Any],
        acquisition: CollectorAcquisition,
        publisher: CollectorPublisher,
        telemetry: CollectorTelemetry,
    ) -> None:
        self._service_id = service_id
        self._manager = manager
        self._watch_slots = asyncio.Semaphore(8)
        self._window_query = asyncio.Lock()
        self._event_cursor_key = secrets.token_bytes(32)
        self._acquisition = acquisition
        self._publisher = publisher
        self._telemetry = telemetry
        self._identity = ProcessIdentity(
            service_id=service_id,
            process_role="collector",
            software_version="0.1.0",
            contract_version="1",
        )

    async def GetServiceInfo(
        self, request: common.Empty, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.GetServiceInfoResponse:  # noqa: N802
        return self._identity.as_response()

    async def GetServiceStatus(
        self, request: common.Empty, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.GetServiceStatusResponse:  # noqa: N802
        effective = self._manager.current
        source = effective.source.config.collector
        workers = self._acquisition.workers.values()
        enabled = source.service.enabled and source.farm.enabled
        need_nats = bool(
            source.live_tasks
            or any(t.requires_ack for t in source.tasks)
            or not source.redis_deliveries
        )
        redis_health = self._publisher.redis_health
        if not enabled:
            state = common.RUNTIME_DISABLED
        elif (
            self._acquisition.errors
            or self._publisher.reliable_rejected
            or any(not healthy for _, healthy in redis_health)
            or any(
                worker.desired_state == "START" and worker.actual_state != "RUNNING"
                for worker in workers
            )
            or (
                any(task.effective_enabled for task in source.tasks)
                and need_nats
                and not self._publisher.connected
            )
        ):
            state = common.RUNTIME_DEGRADED
        else:
            state = common.RUNTIME_READY
        result = effective_status(self._manager, state)
        for host, healthy in redis_health:
            dependency = result.dependencies.add(
                name=host, dependency_type="redis", health="READY" if healthy else "DEGRADED"
            )
            dependency.observed_at.CopyFrom(_time(datetime.now(UTC)))
        if need_nats and any(task.effective_enabled for task in source.tasks):
            dependency = result.dependencies.add()
            dependency.name = source.broker.hostname
            dependency.dependency_type = "nats"
            dependency.health = "READY" if self._publisher.connected else "DEGRADED"
            dependency.observed_at.CopyFrom(_time(datetime.now(UTC)))
        return result

    async def GetCapabilities(
        self, request: common.Empty, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.GetCapabilitiesResponse:  # noqa: N802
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
                "ListPoints",
                "GetPoint",
                "ReadPoints",
                "ListTasks",
                "GetTask",
                "StartTask",
                "StopTask",
                "GetPublishingStatus",
                "InterrogateDevice",
            ],
            protocols=["ads", "iec104", "modbus"],
            features=["watch:service.status", "current-configuration", "explicit-reload"],
        )

    async def GetMetrics(
        self, request: common.GetMetricsRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.GetMetricsResponse:  # noqa: N802
        try:
            scope = request.scope
            if scope not in ("", "service") and not (
                scope.startswith("device:") or scope.startswith("task:")
            ):
                raise ValueError("unsupported metric scope")
            if scope.startswith("device:") and not any(
                str(worker.plan.device.device_id) == scope.removeprefix("device:")
                for worker in self._acquisition.workers.values()
            ):
                raise ValueError("unknown metric device scope")
            if scope.startswith("task:") and not any(
                task.id == scope.removeprefix("task:")
                for task in self._manager.current.source.config.collector.tasks
            ):
                raise ValueError("unknown metric Task scope")
            prefix = ""
            if scope.startswith("device:"):
                prefix = f"collector.device.{scope.removeprefix('device:')}."
            elif scope.startswith("task:"):
                prefix = f"collector.task.{scope.removeprefix('task:')}."
            if request.window_ms:
                if request.window_ms % 1000 != 0:
                    raise ValueError("metrics window must be whole seconds")
                # 仅串行化窗口查询，避免并发复制历史数据。采集和发布无需此锁。
                async with self._window_query:
                    sampled_at = _time(datetime.now(UTC))
                    values = await self._telemetry.window_metrics(request.window_ms // 1000, prefix)
            else:
                sampled_at = _time(datetime.now(UTC))
                values = self._telemetry.metrics()
                if prefix:
                    values = {key: value for key, value in values.items() if key.startswith(prefix)}
        except ValueError as exc:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(exc))
            raise AssertionError("unreachable") from exc
        return common.GetMetricsResponse(
            metrics=[
                common.Metric(
                    name=name,
                    value=value,
                    unit=_metric_unit(name),
                    window_ms=request.window_ms,
                    sampled_at=sampled_at,
                )
                for name, value in sorted(values.items())
            ]
        )

    async def GetEvents(
        self, request: common.GetEventsRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.GetEventsResponse:  # noqa: N802
        try:
            if request.page_size > 500 or len(request.filter) > 128:
                raise ValueError("invalid Collector event query limits")
            since = (
                request.from_time.ToDatetime(tzinfo=UTC) if request.HasField("from_time") else None
            )
            until = request.to_time.ToDatetime(tzinfo=UTC) if request.HasField("to_time") else None
            if since is not None and until is not None and since > until:
                raise ValueError("invalid event time window")
            scope = (
                request.from_time.SerializeToString(deterministic=True).hex()
                if request.HasField("from_time")
                else "",
                request.to_time.SerializeToString(deterministic=True).hex()
                if request.HasField("to_time")
                else "",
                request.filter,
            )
            events = list(
                self._telemetry.events(since=since, until=until, filter_text=request.filter)
            )
            if request.page_token:
                if len(request.page_token) > 2048:
                    raise ValueError("oversized Collector event cursor")
                try:
                    raw = base64.b64decode(request.page_token, altchars=b"-_", validate=True)
                    if len(raw) < 33:
                        raise ValueError("truncated Collector event cursor")
                    payload, signature = raw[:-32], raw[-32:]
                    digest = hmac.new(self._event_cursor_key, payload, hashlib.sha256).digest()
                    if not hmac.compare_digest(signature, digest):
                        raise ValueError("event cursor authentication failed")
                    cursor = json.loads(payload)
                    if cursor["scope"] != list(scope):
                        raise ValueError("event cursor filter mismatch")
                    anchor = cursor["anchor"]
                    after = cursor["after"]
                    if not isinstance(anchor, str) or not isinstance(after, str):
                        raise ValueError("invalid event cursor identities")
                except (KeyError, TypeError, UnicodeError) as exc:
                    raise ValueError("invalid Collector event cursor") from exc
                indices = {item.event_id: index for index, item in enumerate(events)}
                if anchor not in indices or after not in indices:
                    raise ValueError("Collector event cursor expired")
                if indices[after] >= indices[anchor]:
                    raise ValueError("event cursor beyond snapshot")
                events = events[indices[after] + 1 : indices[anchor] + 1]
            else:
                anchor = events[-1].event_id if events else ""
            size = request.page_size or 100
            selected = events[:size]
            response = common.GetEventsResponse()
            for entry in selected:
                item = response.events.add(
                    event_id=entry.event_id,
                    severity=entry.severity,
                    source=entry.source,
                    error_code=entry.error_code,
                    message=entry.message,
                )
                item.timestamp.CopyFrom(_time(entry.timestamp))
            if len(events) > size:
                payload = json.dumps(
                    {
                        "scope": scope,
                        "anchor": anchor,
                        "after": selected[-1].event_id,
                    },
                    separators=(",", ":"),
                ).encode("utf-8")
                digest = hmac.new(self._event_cursor_key, payload, hashlib.sha256).digest()
                response.next_page_token = base64.urlsafe_b64encode(payload + digest).decode(
                    "ascii"
                )
            return response
        except (ValueError, OverflowError) as exc:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(exc))
            raise AssertionError("unreachable") from exc

    async def Diagnose(
        self, request: common.DiagnoseRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.DiagnoseResponse:  # noqa: N802
        allowed = {
            "NATS_CONNECTION",
            "NATS_PUBLISH",
            "DEVICE_HEALTH",
            "POINT_READ",
            "ENCODING",
        }
        target_id = "" if request.target_id == self._service_id else request.target_id
        requested = tuple(request.stages) or (
            ("DEVICE_HEALTH", "POINT_READ", "ENCODING") if target_id else ()
        ) + ("NATS_CONNECTION", "NATS_PUBLISH")
        if len(requested) != len(set(requested)) or any(
            stage not in allowed for stage in requested
        ):
            await context.abort(
                grpc.StatusCode.INVALID_ARGUMENT, "unknown/duplicate diagnosis stage"
            )
        if request.timeout_ms > 120_000:
            await context.abort(
                grpc.StatusCode.INVALID_ARGUMENT, "diagnosis deadline exceeds limit"
            )
        deadline = time.monotonic() + (request.timeout_ms or 5_000) / 1000
        workers = (
            [
                worker
                for (device_id, _), worker in self._acquisition.workers.items()
                if device_id == target_id
            ]
            if target_id
            else []
        )
        if target_id and not workers:
            await context.abort(grpc.StatusCode.NOT_FOUND, "unknown diagnostic device")
        if len(workers) > 1:
            await context.abort(grpc.StatusCode.FAILED_PRECONDITION, "ambiguous device ownership")
        worker = workers[0] if workers else None
        response = common.DiagnoseResponse(overall_status="UNKNOWN")
        observed_samples: tuple[ProtocolSample, ...] | None = None

        def record(name: str, state: str, *, error: str = "", message: str = "") -> None:
            item = response.stages.add(
                stage=name,
                status=state,
                error_code=error,
                message=message,
                source="collector",
            )
            item.observed_at.CopyFrom(_time(datetime.now(UTC)))
            if state == "NOT_RUN":
                response.limitations.append(f"{name}: {message or 'not verified'}")

        for name in requested:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                record(name, "UNKNOWN", error="TIMEOUT", message="diagnostic deadline expired")
                continue
            if name == "NATS_CONNECTION":
                if self._publisher.connected:
                    record(name, "PASS")
                else:
                    record(name, "FAIL", error="NATS_CONNECTION", message="not connected")
            elif name == "NATS_PUBLISH":
                record(
                    name,
                    "NOT_RUN",
                    message="no authorized isolated diagnostic Subject is configured",
                )
            elif worker is None:
                record(name, "NOT_RUN", message="target_id required for device diagnosis")
            elif name == "DEVICE_HEALTH":
                try:
                    healthy = await asyncio.wait_for(
                        worker.probe_health(
                            deadline=min(deadline, time.monotonic() + worker.timeout)
                        ),
                        min(worker.timeout, remaining),
                    )
                    record(
                        name,
                        "PASS" if healthy else "FAIL",
                        error="" if healthy else "PROTOCOL",
                        message="" if healthy else "protocol health check failed",
                    )
                except TimeoutError:
                    record(name, "UNKNOWN", error="TIMEOUT", message="health I/O unsettled")
                except Exception as exc:
                    record(name, "FAIL", error="PROTOCOL", message=str(exc))
            elif name == "POINT_READ":
                readable = tuple(
                    item.point_id
                    for item in worker.plan.point_table.points.values()
                    if item.access in {PointAccess.READ, PointAccess.READ_WRITE}
                )
                if not readable:
                    record(name, "NOT_RUN", message="device has no readable diagnostic points")
                    continue
                try:
                    observed_samples = await asyncio.wait_for(
                        worker.read(
                            readable[:500],
                            deadline=min(deadline, time.monotonic() + worker.timeout),
                        ),
                        min(worker.timeout, remaining),
                    )
                    failures = sum(
                        item.value is None or item.quality.value.lower() != "good"
                        for item in observed_samples
                    )
                    record(
                        name,
                        "PASS"
                        if len(observed_samples) == min(len(readable), 500) and not failures
                        else "FAIL",
                        error="" if not failures else "POINT",
                        message="" if not failures else "unreadable or invalid point samples",
                    )
                except TimeoutError:
                    record(name, "UNKNOWN", error="TIMEOUT", message="read I/O unsettled")
                except Exception as exc:
                    record(name, "FAIL", error="POINT", message=str(exc))
            else:
                if not observed_samples:
                    record(name, "NOT_RUN", message="no fresh protocol samples for encoding")
                    continue
                try:
                    self._publisher.validate_encoding(
                        str(worker.plan.device.device_id),
                        observed_samples[0],
                        device_type=worker.plan.device_type,
                        point_table_id=worker.plan.point_table_id,
                        task_id=worker.plan.task_id,
                        device_config_id=worker.plan.device_config_id,
                        sample_time=datetime.now(UTC),
                        expected_point_ids=tuple(worker.plan.point_table.points),
                    )
                    record(name, "PASS")
                except (ValueError, TypeError) as exc:
                    record(name, "FAIL", error="NORMALIZATION", message=str(exc))
        states = {entry.status for entry in response.stages}
        response.overall_status = (
            "FAIL"
            if "FAIL" in states
            else "UNKNOWN"
            if states & {"NOT_RUN", "UNKNOWN"}
            else "PASS"
            if states
            else "UNKNOWN"
        )
        return response

    async def GetConfig(
        self, request: common.Empty, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.GetConfigResponse:
        return active_config(self._manager)

    async def ReloadConfig(
        self,
        request: common.ReloadConfigRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> common.ReloadConfigResponse:
        return await reload_config(self._manager, request, context)

    async def Watch(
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


class CollectorRpcService(collector_rpc.CollectorServiceServicer):
    """Read-only device RPCs; Task enable is owned by Configuration SQLite."""

    def __init__(
        self,
        manager: RuntimeReloadManager[Any],
        acquisition: CollectorAcquisition,
        publisher: CollectorPublisher,
    ) -> None:
        self._manager = manager
        self._acquisition = acquisition
        self._publisher = publisher

    def _device_workers(self, device_id: str) -> tuple[DeviceWorker, ...]:
        workers = tuple(
            worker
            for (candidate, _), worker in sorted(self._acquisition.workers.items())
            if candidate == device_id
        )
        if not workers:
            raise LookupError(f"unknown Collector device {device_id}")
        return workers

    def _worker(self, device_id: str, point_id: str | None = None) -> DeviceWorker:
        workers = self._device_workers(device_id)
        if point_id is not None:
            workers = tuple(
                worker for worker in workers if point_id in worker.plan.point_table.points
            )
            if not workers:
                raise LookupError(f"unknown point {point_id} for device {device_id}")
        if len(workers) != 1:
            raise ValueError("device has multiple Collector Tasks; select an unambiguous point")
        return workers[0]

    @staticmethod
    async def _abort(context: grpc.aio.ServicerContext[Any, Any], exc: Exception) -> None:
        if isinstance(exc, LookupError):
            code = grpc.StatusCode.NOT_FOUND
        elif isinstance(exc, ProtocolError):
            code = grpc.StatusCode.FAILED_PRECONDITION
        elif isinstance(exc, TimeoutError):
            code = grpc.StatusCode.DEADLINE_EXCEEDED
        else:
            code = grpc.StatusCode.INVALID_ARGUMENT
        await context.abort(code, str(exc))

    @staticmethod
    def _device(worker: DeviceWorker) -> collector_pb.Device:
        entry = worker.plan.device
        return collector_pb.Device(
            device_id=str(entry.device_id),
            protocol=worker.plan.point_table.protocol.name,
            endpoint=f"{entry.endpoint.host}:{entry.endpoint.port or 0}",
            task_id=worker.plan.task_id,
            actual_state=worker.actual_state,
            revision=worker.applied_revision,
        )

    @staticmethod
    def _point(worker: DeviceWorker, point_id: str) -> common.PointMetadata:
        point = worker.plan.point_table.points[point_id]
        entry = common.PointMetadata(
            point_id=point_id,
            data_type=worker.plan.data_types.get(point_id, ""),
            unit=point.source_unit.symbol,
            readable=point.access in {PointAccess.READ, PointAccess.READ_WRITE},
            writable=point.access in {PointAccess.WRITE, PointAccess.READ_WRITE},
            revision=worker.applied_revision,
        )
        for key, value in sorted(point.ext.items()):
            if value is not None:
                field = entry.address.add(key=key)
                field.value.CopyFrom(encode_scalar(value))
        return entry

    async def ListDevices(
        self, request: collector_pb.ListDevicesRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> collector_pb.ListDevicesResponse:  # noqa: N802
        try:
            selected_devices: dict[str, list[DeviceWorker]] = defaultdict(list)
            for (device_id, _), worker in sorted(self._acquisition.workers.items()):
                selected_devices[device_id].append(worker)
            selected, token = _page(
                [name for name in selected_devices if request.filter in name],
                request.page_size,
                request.page_token,
            )
            items = []
            for device_id in selected:
                workers = selected_devices[device_id]
                device = self._device(workers[0])
                if len(workers) != 1:
                    device.task_id = ""
                    device.actual_state = (
                        next(iter({worker.actual_state for worker in workers}))
                        if len({worker.actual_state for worker in workers}) == 1
                        else "PARTIAL"
                    )
                items.append(device)
            return collector_pb.ListDevicesResponse(devices=items, next_page_token=token)
        except (ValueError, LookupError) as exc:
            await self._abort(context, exc)
            raise AssertionError("unreachable") from exc

    async def GetDevice(
        self, request: collector_pb.DeviceQuery, context: grpc.aio.ServicerContext[Any, Any]
    ) -> collector_pb.GetDeviceResponse:  # noqa: N802
        try:
            workers = self._device_workers(request.device_id)
            item = self._device(workers[0])
            if len(workers) != 1:
                item.task_id = ""
            return collector_pb.GetDeviceResponse(device=item)
        except (LookupError, ValueError) as exc:
            await self._abort(context, exc)
            raise AssertionError("unreachable") from exc

    async def ListPoints(
        self, request: collector_pb.ListPointsRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> collector_pb.ListPointsResponse:  # noqa: N802
        try:
            points: dict[str, DeviceWorker] = {}
            for worker in self._device_workers(request.device_id):
                for point_id in worker.plan.point_table.points:
                    if request.filter and request.filter not in point_id:
                        continue
                    if point_id in points:
                        raise ValueError("same device point belongs to multiple Collector Tasks")
                    points[point_id] = worker
            selected, token = _page(
                sorted(points),
                request.page_size,
                request.page_token,
            )
            return collector_pb.ListPointsResponse(
                points=[self._point(points[name], name) for name in selected], next_page_token=token
            )
        except (ValueError, LookupError) as exc:
            await self._abort(context, exc)
            raise AssertionError("unreachable") from exc

    async def GetPoint(
        self, request: collector_pb.PointQuery, context: grpc.aio.ServicerContext[Any, Any]
    ) -> collector_pb.GetPointResponse:  # noqa: N802
        try:
            worker = self._worker(request.device_id, request.point_id)
            return collector_pb.GetPointResponse(point=self._point(worker, request.point_id))
        except (LookupError, ValueError) as exc:
            await self._abort(context, exc)
            raise AssertionError("unreachable") from exc

    async def ReadPoints(
        self, request: collector_pb.ReadPointsRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> collector_pb.ReadPointsResponse:  # noqa: N802
        try:
            workers = self._device_workers(request.device_id)
            owners: dict[str, DeviceWorker] = {}
            for worker in workers:
                for point_id in worker.plan.point_table.points:
                    if point_id in owners:
                        raise ValueError("ambiguous point belongs to multiple Collector Tasks")
                    owners[point_id] = worker
            names = tuple(request.point_ids) or tuple(sorted(owners))
            if not names or len(names) > 500 or len(names) != len(set(names)):
                raise ValueError("ReadPoints requires 1..500 distinct points")
            by_task: dict[str, list[str]] = defaultdict(list)
            for point_id in names:
                if point_id not in owners:
                    raise LookupError(f"unknown point: {point_id}")
                by_task[owners[point_id].plan.task_id].append(point_id)
            received: dict[str, ProtocolSample] = {}
            timeouts: set[str] = set()
            # One RPC deadline, not a fresh timeout budget for each Task.
            budget = (
                request.timeout_ms / 1000
                if request.timeout_ms
                else max(worker.timeout for worker in workers)
            )
            deadline = time.monotonic() + budget
            for task_id, points in sorted(by_task.items()):
                worker = next(worker for worker in workers if worker.plan.task_id == task_id)
                remaining = min(worker.timeout, deadline - time.monotonic())
                if remaining <= 0:
                    timeouts.update(points)
                    continue
                try:
                    samples = await asyncio.wait_for(
                        worker.read(
                            tuple(points), deadline=min(deadline, time.monotonic() + remaining)
                        ),
                        remaining,
                    )
                    received.update({sample.point_id: sample for sample in samples})
                except TimeoutError:
                    timeouts.update(points)
            reply = collector_pb.ReadPointsResponse(device_id=request.device_id)
            reply.queried_at.CopyFrom(_time(datetime.now(UTC)))
            for name in names:
                if name in received:
                    reply.samples.append(_sample(received[name]))
                else:
                    failure = reply.samples.add(
                        point_id=name,
                        quality="bad",
                        freshness="LIVE",
                        error_code=(
                            "TIMEOUT_UNCONFIRMED" if name in timeouts else "POINT_NOT_RETURNED"
                        ),
                    )
                    failure.queried_at.CopyFrom(reply.queried_at)
            return reply
        except (LookupError, ValueError, RuntimeError, ProtocolError) as exc:
            await self._abort(context, exc)
            raise AssertionError("unreachable") from exc

    async def ListTasks(
        self, request: collector_pb.ListTasksRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> collector_pb.ListTasksResponse:  # noqa: N802
        try:
            mapping: dict[str, list[DeviceWorker]] = defaultdict(list)
            for worker in self._acquisition.workers.values():
                mapping[worker.plan.task_id].append(worker)
            selected, token = _page(
                [
                    task
                    for task in self._manager.current.source.config.collector.tasks
                    if request.filter in task.id
                ],
                request.page_size,
                request.page_token,
            )
            items = []
            for task in selected:
                workers = mapping.get(task.id, [])
                states = {worker.actual_state for worker in workers}
                items.append(
                    collector_pb.Task(
                        task_id=task.id,
                        desired_state=self._acquisition.task_intent(task.id),
                        actual_state=next(iter(states))
                        if len(states) == 1
                        else ("PARTIAL" if states else "STOPPED"),
                        revision=self._acquisition.task_revision(task.id),
                    )
                )
            return collector_pb.ListTasksResponse(tasks=items, next_page_token=token)
        except (ValueError, LookupError) as exc:
            await self._abort(context, exc)
            raise AssertionError("unreachable") from exc

    async def GetTask(
        self, request: common.ObjectId, context: grpc.aio.ServicerContext[Any, Any]
    ) -> collector_pb.GetTaskResponse:  # noqa: N802
        source = self._manager.current.source.config.collector
        task = next((item for item in source.tasks if item.id == request.id), None)
        if task is None:
            await context.abort(grpc.StatusCode.NOT_FOUND, "unknown Collector task")
            raise AssertionError("unreachable")
        workers = [
            worker
            for worker in self._acquisition.workers.values()
            if worker.plan.task_id == task.id
        ]
        states = {worker.actual_state for worker in workers}
        actual = next(iter(states)) if len(states) == 1 else ("PARTIAL" if states else "STOPPED")
        return collector_pb.GetTaskResponse(
            task=collector_pb.Task(
                task_id=task.id,
                desired_state=self._acquisition.task_intent(task.id),
                actual_state=actual,
                revision=self._acquisition.task_revision(task.id),
            )
        )

    async def _change_task(
        self,
        request: common.OperationRequest,
        context: grpc.aio.ServicerContext[Any, Any],
        desired: str,
    ) -> common.OperationResult:
        task = next(
            (
                item
                for item in self._manager.current.source.config.collector.tasks
                if item.id == request.id
            ),
            None,
        )
        if task is None:
            await context.abort(grpc.StatusCode.NOT_FOUND, "unknown Collector Task")
            raise AssertionError("unreachable")
        operation_id = uuid.uuid4().hex
        try:
            state, actual, revision = await self._acquisition.set_task_intent(
                request.id,
                desired,
                request.expected_revision,
            )
        except PermissionError as exc:
            await context.abort(grpc.StatusCode.FAILED_PRECONDITION, str(exc))
            raise AssertionError("unreachable") from exc
        except RuntimeError as exc:
            await context.abort(grpc.StatusCode.ABORTED, str(exc))
            raise AssertionError("unreachable") from exc
        except (LookupError, ValueError) as exc:
            await self._abort(context, exc)
            raise AssertionError("unreachable") from exc
        return common.OperationResult(
            operation_id=operation_id,
            accepted=True,
            desired_state=state,
            actual_state=actual,
            revision=revision,
            message="runtime intent accepted; device convergence is asynchronous",
        )

    async def StartTask(
        self, request: common.OperationRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.OperationResult:  # noqa: N802
        return await self._change_task(request, context, "START")

    async def StopTask(
        self, request: common.OperationRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> common.OperationResult:  # noqa: N802
        return await self._change_task(request, context, "STOP")

    async def GetPublishingStatus(
        self,
        request: collector_pb.GetPublishingStatusRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> collector_pb.GetPublishingStatusResponse:  # noqa: N802
        item = collector_pb.PublishingStatus(
            channel=self._publisher.delivery_mode,
            nats_connected=self._publisher.connected,
            published=self._publisher.published,
            failed=self._publisher.failed,
            backpressure=self._publisher.backpressure,
            last_error=self._publisher.last_error,
            **self._publisher.transport_status(),
        )
        if request.channel and request.channel != item.channel:
            return collector_pb.GetPublishingStatusResponse()
        return collector_pb.GetPublishingStatusResponse(channels=[item])

    async def InterrogateDevice(
        self,
        request: collector_pb.InterrogateDeviceRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> collector_pb.InterrogateDeviceResponse:  # noqa: N802
        try:
            workers = self._device_workers(request.device_id)
            if any(worker.plan.point_table.protocol.name != "iec104" for worker in workers):
                raise ValueError("interrogation is IEC104 only")
            address = request.common_address if request.HasField("common_address") else None
            readings: dict[str, ProtocolSample] = {}
            expected: set[str] = set()
            timed_out: set[str] = set()
            budget = (
                request.timeout_ms / 1000
                if request.timeout_ms
                else max(worker.timeout for worker in workers)
            )
            deadline = time.monotonic() + budget
            for worker in workers:
                names = set(worker.plan.point_table.points)
                if not expected.isdisjoint(names):
                    raise ValueError("overlapping IEC104 PointGroups cannot be interrogated twice")
                expected.update(names)
                remaining = min(worker.timeout, deadline - time.monotonic())
                if remaining <= 0:
                    timed_out.update(names)
                    continue
                try:
                    samples = await asyncio.wait_for(
                        worker.interrogate(
                            InterrogationRequest(common_address=address),
                            deadline=min(deadline, time.monotonic() + remaining),
                        ),
                        remaining,
                    )
                    for sample in samples:
                        if sample.point_id in readings:
                            raise ValueError("duplicate IEC104 interrogation response")
                        readings[sample.point_id] = sample
                except TimeoutError:
                    timed_out.update(names)
            if timed_out:
                return collector_pb.InterrogateDeviceResponse(
                    status="UNKNOWN",
                    samples=[_sample(readings[key]) for key in sorted(readings)],
                    missing_point_ids=sorted(expected - readings.keys()),
                    error_code="TIMEOUT_UNCONFIRMED",
                    error_message="IEC104 interrogation has unsettled I/O",
                )
            missing = sorted(expected - readings.keys())
            return collector_pb.InterrogateDeviceResponse(
                status="PARTIAL" if missing else "SUCCESS",
                samples=[_sample(readings[key]) for key in sorted(readings)],
                missing_point_ids=missing,
            )
        except (LookupError, ValueError, RuntimeError, ProtocolError) as exc:
            await self._abort(context, exc)
            raise AssertionError("unreachable") from exc
