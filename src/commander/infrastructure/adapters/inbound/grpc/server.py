"""Typed gRPC adapters for the frozen Common and Commander contracts."""

from __future__ import annotations

import hmac
from datetime import UTC, datetime
from importlib.metadata import PackageNotFoundError, version
from time import perf_counter
from typing import Any

import grpc
from google.protobuf.timestamp_pb2 import Timestamp

from commander.application.diagnostics import CommanderDiagnostics
from commander.application.service_lifecycle import CommanderService
from commander.application.submission import CommanderSubmission, request_state
from commander.domain.command import (
    CommandResult,
    CommandSpec,
)
from commander.infrastructure.adapters.outbound.recovery_authority import IsolationAuthorityClient
from commander.infrastructure.adapters.outbound.tcp_probe import TcpProbe
from contracts import commander_pb2, commander_pb2_grpc, common_pb2
from core.application.errors import ConfigError
from core.domain import DeviceId, PointAccess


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
    def __init__(
        self, boundary: _Authorized, authority: IsolationAuthorityClient | None = None
    ) -> None:
        self._boundary = boundary
        self._authority = authority
        self._submission = CommanderSubmission(boundary.service)

    def _devices(self) -> list[commander_pb2.Device]:
        config = self._boundary.service.config_manager
        snapshot = config.snapshot
        devices: list[commander_pb2.Device] = []
        for device_id, device in sorted(snapshot.site.devices.items()):
            model = snapshot.device_models[device.device_model_id]
            table = snapshot.point_tables[model.point_table_id]
            devices.append(
                commander_pb2.Device(
                    device_id=str(device_id),
                    protocol=table.protocol.name,
                    endpoint=f"{device.endpoint.host}:{device.endpoint.port}",
                    revision=config.device_revision(str(device_id)) or "",
                    availability="DISABLED" if not device.enabled else "CONFIGURED",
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
                        writable=point.access in (PointAccess.WRITE, PointAccess.READ_WRITE),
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
        )

    def _command_result(self, result: CommandResult) -> Any:
        settled = self._boundary.service.executor.io_settled(
            result.command.command_id, result.state, result.error_code
        )
        return commander_pb2.GetCommandResultResponse(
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
        )

    async def SubmitCommand(self, request: Any, context: Any) -> Any:
        started = perf_counter()
        caller = await self._boundary.require(context, "control")
        try:
            receipt = await self._submission.submit(
                (self._command_spec(request),),
                caller=caller,
                request_id=request.request_id,
            )
            return commander_pb2.SubmitCommandResponse(
                command_id=receipt.command_ids[0],
                accepted=True,
                state=receipt.state,
                request_id=receipt.request_id,
            )
        except Exception as exc:
            await self._boundary.invalid(context, exc)
        finally:
            self._boundary.service.metrics.accept_latency((perf_counter() - started) * 1000)

    async def SubmitCommands(self, request: Any, context: Any) -> Any:
        started = perf_counter()
        caller = await self._boundary.require(context, "control")
        try:
            receipt = await self._submission.submit(
                tuple(self._command_spec(item) for item in request.commands),
                caller=caller,
                request_id=request.request_id,
            )
            return commander_pb2.SubmitCommandsResponse(
                request_id=receipt.request_id,
                accepted=True,
                command_ids=receipt.command_ids,
                state=receipt.state,
            )
        except Exception as exc:
            await self._boundary.invalid(context, exc)
        finally:
            self._boundary.service.metrics.accept_latency((perf_counter() - started) * 1000)

    async def RecoverDeviceControl(self, request: Any, context: Any) -> Any:
        caller = await self._boundary.require(context, "recover")
        if (
            not request.device_id.strip()
            or not request.expected_revision.strip()
            or not request.request_id.strip()
            or not request.isolation_attestation
            or len(request.isolation_attestation) > 65536
            or len(request.request_id.encode("utf-8")) > 128
        ):
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "recovery fields are required")
        try:
            decision_id, digest = await self._boundary.service.recover_device_control(
                authority=self._authority,
                caller_id=caller,
                device_id=request.device_id,
                expected_revision=request.expected_revision,
                request_id=request.request_id,
                attestation=request.isolation_attestation,
            )
            return commander_pb2.RecoverDeviceControlResponse(
                device_id=request.device_id,
                state="UNBLOCKED",
                decision_id=decision_id,
                evidence_digest=digest,
            )
        except Exception as exc:
            # Never leak opaque attestation or remote TLS/HTTP error bodies.
            if isinstance(exc, FileExistsError):
                code = grpc.StatusCode.ALREADY_EXISTS
            elif isinstance(exc, ValueError):
                code = grpc.StatusCode.INVALID_ARGUMENT
            elif isinstance(exc, TimeoutError):
                code = grpc.StatusCode.DEADLINE_EXCEEDED
            else:
                code = grpc.StatusCode.FAILED_PRECONDITION
            await context.abort(code, "trusted recovery verification or commit failed")

    async def GetRequestResult(self, request: Any, context: Any) -> Any:
        started = perf_counter()
        caller = await self._boundary.require(context, "query")
        try:
            if not request.request_id.strip():
                raise ValueError("request_id is required")
            results = await self._boundary.service.control.get_request(request.request_id, caller)
            if not results:
                raise KeyError(request.request_id)
            children = [self._command_result(item) for item in results]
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
            return self._command_result(result)
        except Exception as exc:
            await self._boundary.invalid(context, exc)
        finally:
            self._boundary.service.metrics.query_latency((perf_counter() - started) * 1000)

