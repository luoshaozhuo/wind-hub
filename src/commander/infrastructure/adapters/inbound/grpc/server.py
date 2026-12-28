"""Typed gRPC adapters for the frozen Common and Commander contracts."""

from __future__ import annotations

import hashlib
import hmac
from datetime import UTC, datetime
from importlib.metadata import PackageNotFoundError, version
from time import perf_counter, time_ns
from typing import Any

import grpc
from google.protobuf.timestamp_pb2 import Timestamp

from commander.application.admission import (
    AdmissionDeniedError,
    AdmissionExpiredError,
    AdmissionFullError,
    AdmissionUnavailableError,
)
from commander.application.service_lifecycle import CommanderService
from commander.application.submission import CommanderSubmission, request_state
from commander.domain.command import (
    CommandResult,
    CommandSpec,
)
from contracts import commander_pb2, commander_pb2_grpc, common_pb2
from contracts.scalar_codec import encode_scalar
from core.application.errors import ConfigError
from core.domain import DeviceId, PointAccess
from core.infrastructure.control_archive import timing_sink


def _software_version() -> str:
    try:
        return version("wind-hub")
    except PackageNotFoundError:
        return "unknown"


def _timestamp(value: datetime) -> Timestamp:
    timestamp = Timestamp()
    timestamp.FromDatetime(value.astimezone(UTC))
    return timestamp


def _page(page_size: int, token: str, count: int) -> tuple[int, int, str]:
    if page_size > 1000:
        raise ValueError("page_size must be <= 1000")
    if token:
        try:
            offset = int(token)
        except ValueError as exc:
            raise ValueError("invalid page_token") from exc
        if str(offset) != token or offset < 0 or offset > count:
            raise ValueError("invalid page_token")
    else:
        offset = 0
    limit = page_size or 100
    end = min(offset + limit, count)
    return offset, end, str(end) if end < count else ""


def _scalar(value: common_pb2.ScalarValue) -> bool | int | float | str:
    field = value.WhichOneof("kind")
    if field is None:
        raise ValueError("ScalarValue.kind is required")
    if field == "bool_value":
        return value.bool_value
    if field == "sint64_value":
        return value.sint64_value
    if field == "uint64_value":
        return value.uint64_value
    if field == "double_value":
        return value.double_value
    if field == "string_value":
        return value.string_value
    raise ValueError("bytes control is not supported by the Commander core")


class _Authorized:
    def __init__(
        self,
        service: CommanderService,
        permissions: dict[str, tuple[str, frozenset[str]]],
    ) -> None:
        self.service = service
        self.permissions = permissions

    async def require(self, context: grpc.aio.ServicerContext[Any, Any], scope: str) -> str:
        metadata = context.invocation_metadata()
        supplied = (
            [item[1] for item in metadata if item[0].lower() == "authorization"] if metadata else []
        )
        if len(supplied) != 1 or not isinstance(supplied[0], str):
            await context.abort(grpc.StatusCode.UNAUTHENTICATED, "one Bearer token required")
            raise RuntimeError("unreachable")
        authorization = supplied[0]
        token = authorization[7:] if authorization.startswith("Bearer ") else ""
        if not token:
            await context.abort(grpc.StatusCode.UNAUTHENTICATED, "Bearer token required")
            raise RuntimeError("unreachable")
        matched: tuple[str, frozenset[str]] | None = None
        for expected, identity in self.permissions.items():
            if hmac.compare_digest(token, expected):
                matched = identity
        if matched is None:
            await context.abort(grpc.StatusCode.UNAUTHENTICATED, "unknown Bearer token")
            raise RuntimeError("unreachable")
        caller_id, grants = matched
        if scope not in grants:
            await context.abort(grpc.StatusCode.PERMISSION_DENIED, "caller lacks permission")
            raise RuntimeError("unreachable")
        return caller_id

    async def invalid(self, context: grpc.aio.ServicerContext[Any, Any], exc: Exception) -> None:
        if isinstance(exc, FileExistsError):
            code = grpc.StatusCode.ALREADY_EXISTS
        elif isinstance(exc, TimeoutError):
            code = grpc.StatusCode.DEADLINE_EXCEEDED
        elif isinstance(exc, OverflowError):
            code = grpc.StatusCode.RESOURCE_EXHAUSTED
        elif isinstance(exc, ValueError | TypeError | ConfigError):
            code = grpc.StatusCode.INVALID_ARGUMENT
        elif isinstance(exc, KeyError | FileNotFoundError):
            code = grpc.StatusCode.NOT_FOUND
        elif isinstance(exc, PermissionError):
            code = grpc.StatusCode.PERMISSION_DENIED
        elif isinstance(exc, RuntimeError) and "revision" in str(exc):
            code = grpc.StatusCode.ABORTED
        elif isinstance(exc, RuntimeError):
            code = grpc.StatusCode.FAILED_PRECONDITION
        else:
            code = grpc.StatusCode.INTERNAL
        await context.abort(code, str(exc))


class CommanderRpc(commander_pb2_grpc.CommanderServiceServicer):
    def __init__(self, boundary: _Authorized) -> None:
        self._boundary = boundary
        self._submission = CommanderSubmission(boundary.service)

    def _task_state(self, task_id: str) -> commander_pb2.CommandTaskState:
        enabled, desired, actual, pending, reason = self._boundary.service.task_state(task_id)
        return commander_pb2.CommandTaskState(
            task_id=task_id,
            enabled=enabled,
            desired=desired,
            actual=actual,
            pending=pending,
            reason=reason,
        )

    async def GetTaskState(
        self, request: commander_pb2.CommandTaskKey, context: grpc.aio.ServicerContext[Any, Any]
    ) -> commander_pb2.CommandTaskState:
        await self._boundary.require(context, "query")
        try:
            return self._task_state(request.task_id)
        except Exception as exc:
            await self._boundary.invalid(context, exc)
            raise

    async def SetTaskState(
        self, request: commander_pb2.CommandTaskAction, context: grpc.aio.ServicerContext[Any, Any]
    ) -> commander_pb2.CommandTaskState:
        caller = await self._boundary.require(context, "task")
        if not request.HasField("running"):
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "running is required")
        try:
            await self._boundary.service.set_task_state(
                request.task_id, request.running, request.request_id, request.config_hash, caller
            )
            return self._task_state(request.task_id)
        except Exception as exc:
            await self._boundary.invalid(context, exc)
            raise

    def _devices(self) -> list[commander_pb2.Device]:
        config = self._boundary.service.config_manager
        snapshot = config.snapshot
        devices: list[commander_pb2.Device] = []
        blocked = self._boundary.service.health().blocked_devices
        for device_id, device in sorted(snapshot.site.devices.items()):
            model = snapshot.device_models[device.device_model_id]
            table = snapshot.point_tables[model.point_table_id]
            devices.append(
                commander_pb2.Device(
                    device_id=str(device_id),
                    protocol=table.protocol.name,
                    endpoint=f"{device.endpoint.host}:{device.endpoint.port}",
                    revision=config.device_revision(str(device_id)) or "",
                    availability="DISABLED"
                    if not device.enabled
                    else "BLOCKED"
                    if str(device_id) in blocked
                    else "CONFIGURED",
                )
            )
        return devices

    async def ListDevices(self, request: Any, context: Any) -> Any:
        await self._boundary.require(context, "query")
        try:
            devices = self._devices()
            if request.filter:
                devices = [device for device in devices if request.filter in device.device_id]
            start, end, token = _page(request.page_size, request.page_token, len(devices))
            return commander_pb2.ListDevicesResponse(
                devices=devices[start:end], next_page_token=token
            )
        except Exception as exc:
            await self._boundary.invalid(context, exc)

    async def GetDevice(self, request: Any, context: Any) -> Any:
        await self._boundary.require(context, "query")
        try:
            return commander_pb2.GetDeviceResponse(
                device=next(item for item in self._devices() if item.device_id == request.id)
            )
        except StopIteration:
            await context.abort(grpc.StatusCode.NOT_FOUND, "device not found")
        except Exception as exc:
            await self._boundary.invalid(context, exc)

    async def ListPoints(self, request: Any, context: Any) -> Any:
        await self._boundary.require(context, "query")
        try:
            config = self._boundary.service.config_manager
            snapshot = config.snapshot
            device = snapshot.site.devices.get(DeviceId(request.device_id))
            if device is None:
                raise KeyError(request.device_id)
            model = snapshot.device_models[device.device_model_id]
            table = snapshot.point_tables[model.point_table_id]
            points: list[common_pb2.PointMetadata] = []
            for point_id, point in sorted(table.points.items()):
                business = snapshot.business_points[point.business_point_id]
                address = []
                for key, value in sorted(point.ext.items()):
                    scalar = common_pb2.ScalarValue()
                    if type(value) is bool:
                        scalar.bool_value = value
                    elif type(value) is int:
                        if value < 0:
                            scalar.sint64_value = value
                        else:
                            scalar.uint64_value = value
                    elif isinstance(value, float):
                        scalar.double_value = value
                    elif isinstance(value, str):
                        scalar.string_value = value
                    else:
                        continue
                    address.append(common_pb2.AddressField(key=key, value=scalar))
                points.append(
                    common_pb2.PointMetadata(
                        point_id=point_id,
                        data_type=business.data_type.value,
                        unit=business.standard_unit.unit_id,
                        readable=point.access in (PointAccess.READ, PointAccess.READ_WRITE),
                        writable=config.point_writable(request.device_id, point_id),
                        address=address,
                        revision=config.device_revision(request.device_id) or "",
                    )
                )
            start, end, token = _page(request.page_size, request.page_token, len(points))
            return commander_pb2.ListPointsResponse(points=points[start:end], next_page_token=token)
        except Exception as exc:
            await self._boundary.invalid(context, exc)

    @staticmethod
    def _command_spec(item: Any) -> CommandSpec:
        if not item.device_id or not item.point_id or not item.expected_revision:
            raise ValueError("device_id, point_id, expected_revision are required")
        if not item.HasField("value"):
            raise ValueError("value is required")
        expires = item.expires_at.ToDatetime(tzinfo=UTC) if item.HasField("expires_at") else None
        return CommandSpec(
            device_id=item.device_id,
            point_id=item.point_id,
            value=_scalar(item.value),
            config_reference=item.expected_revision,
            expires_at=expires,
            operation_id=item.operation_id if item.HasField("operation_id") else None,
        )

    async def _command_result(self, result: CommandResult) -> Any:
        settled = self._boundary.service.executor.io_settled(
            result.command.command_id, result.state, result.error_code
        )
        if not settled and result.state.value == "UNKNOWN":
            settled = await self._boundary.service.control.has_settlement(result.command.command_id)
        feedback = None
        observes = bool(
            result.dispatched_at
            and (result.command.spec.operation_id or result.command.automatic_feedback)
        )
        if observes:
            feedback = await self._boundary.service.control.feedback(result.command.command_id)
        return commander_pb2.GetCommandResultResponse(
            feedback_state=feedback.state if feedback else ("PENDING" if observes else ""),
            feedback_at=_timestamp(feedback.at) if feedback and feedback.at else None,
            feedback_value=encode_scalar(feedback.value)
            if feedback and feedback.value is not None
            else None,
            command_id=result.command.command_id,
            state=result.state.value,
            outcome=result.outcome.value if result.outcome is not None else "",
            error_code=result.error_code or "",
            message=result.error_message or "",
            device_id=result.command.spec.device_id,
            point_id=result.command.spec.point_id,
            updated_at=_timestamp(
                result.updated_at or result.completed_at or result.command.received_at
            ),
            io_settled=settled,
            dispatched_at=_timestamp(result.dispatched_at) if result.dispatched_at else None,
        )

    async def SubmitCommand(self, request: Any, context: Any) -> Any:
        received_ns = time_ns()
        started = perf_counter()
        caller = await self._boundary.require(context, "control")
        try:
            receipt = await self._submission.submit(
                (self._command_spec(request),),
                caller=caller,
                request_id=request.request_id,
            )
            if archive := timing_sink("COMMANDER"):
                for item, ident in zip((request,), receipt.command_ids, strict=False):
                    archive.timing(
                        device=item.device_id,
                        signal="admission",
                        at=received_ns,
                        request=request.request_id,
                        command=ident,
                        revision=item.expected_revision or "unknown",
                        detail={"T19": str(received_ns), "admission_return_ns": str(time_ns())},
                    )
            return commander_pb2.SubmitCommandResponse(
                command_id=receipt.command_ids[0],
                accepted=True,
                state=receipt.state,
                request_id=receipt.request_id,
            )
        except (
            AdmissionDeniedError,
            AdmissionFullError,
            AdmissionUnavailableError,
            AdmissionExpiredError,
        ) as exc:
            fingerprint = hashlib.sha256(request.SerializeToString(deterministic=True)).hexdigest()
            context.set_trailing_metadata((("windhub-admission-denied", fingerprint),))
            await self._boundary.invalid(context, exc)
        except Exception as exc:
            await self._boundary.invalid(context, exc)
        finally:
            self._boundary.service.metrics.accept_latency((perf_counter() - started) * 1000)

    async def SubmitCommands(self, request: Any, context: Any) -> Any:
        received_ns = time_ns()
        started = perf_counter()
        caller = await self._boundary.require(context, "control")
        try:
            receipt = await self._submission.submit(
                tuple(self._command_spec(item) for item in request.commands),
                caller=caller,
                request_id=request.request_id,
            )
            if archive := timing_sink("COMMANDER"):
                for item, ident in zip(request.commands, receipt.command_ids, strict=False):
                    archive.timing(
                        device=item.device_id,
                        signal="admission",
                        at=received_ns,
                        request=request.request_id,
                        command=ident,
                        revision=item.expected_revision or "unknown",
                        detail={"T19": str(received_ns), "admission_return_ns": str(time_ns())},
                    )
            return commander_pb2.SubmitCommandsResponse(
                request_id=receipt.request_id,
                accepted=True,
                command_ids=receipt.command_ids,
                state=receipt.state,
            )
        except (
            AdmissionDeniedError,
            AdmissionFullError,
            AdmissionUnavailableError,
            AdmissionExpiredError,
        ) as exc:
            fingerprint = hashlib.sha256(request.SerializeToString(deterministic=True)).hexdigest()
            context.set_trailing_metadata((("windhub-admission-denied", fingerprint),))
            await self._boundary.invalid(context, exc)
        except Exception as exc:
            await self._boundary.invalid(context, exc)
        finally:
            self._boundary.service.metrics.accept_latency((perf_counter() - started) * 1000)

    async def GetRequestResult(self, request: Any, context: Any) -> Any:
        started = perf_counter()
        caller = await self._boundary.require(context, "query")
        try:
            if not request.request_id.strip():
                raise ValueError("request_id is required")
            results = await self._boundary.service.control.get_request(request.request_id, caller)
            if not results:
                raise KeyError(request.request_id)
            children = [await self._command_result(item) for item in results]
            updated = max(
                item.updated_at or item.completed_at or item.command.received_at for item in results
            )
            return commander_pb2.GetRequestResultResponse(
                request_id=request.request_id,
                state=request_state(results),
                commands=children,
                updated_at=_timestamp(updated),
                io_settled=all(child.io_settled for child in children),
            )
        except Exception as exc:
            await self._boundary.invalid(context, exc)
        finally:
            self._boundary.service.metrics.query_latency((perf_counter() - started) * 1000)

    async def GetCommandResult(self, request: Any, context: Any) -> Any:
        started = perf_counter()
        caller = await self._boundary.require(context, "query")
        try:
            if not request.command_id:
                raise ValueError("command_id is required")
            result = await self._boundary.service.control.get_command(request.command_id)
            if result is None or result.command.caller_id != caller:
                raise KeyError(request.command_id)
            return await self._command_result(result)
        except Exception as exc:
            await self._boundary.invalid(context, exc)
        finally:
            self._boundary.service.metrics.query_latency((perf_counter() - started) * 1000)
