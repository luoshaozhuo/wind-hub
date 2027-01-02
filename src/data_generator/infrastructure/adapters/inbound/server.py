"""Public Data Generator and Common unary gRPC services."""

from __future__ import annotations

import hashlib
import hmac
import os
from datetime import UTC, datetime
from functools import lru_cache
from typing import Any, cast

import grpc
from google.protobuf.timestamp_pb2 import Timestamp

from contracts import common_pb2 as common
from contracts import data_generator_pb2 as dg
from contracts import data_generator_pb2_grpc as dg_rpc
from contracts.scalar_codec import decode_scalar
from core.domain import DeviceId
from data_generator.application.runtime import GenerationState, Runtime
from data_generator.domain.model import GeneratorError, Scalar
from data_generator.domain.services.inputs import PV_STIMULI, WEATHER_INPUTS, writable_inputs


async def _authorize_variables(context: Any, runtime: Runtime, permission: str) -> str:
    """Validate one Bearer identity and the exact model permission."""
    metadata = context.invocation_metadata()
    supplied = (
        [value for key, value in metadata if key.lower() == "authorization"] if metadata else []
    )
    if len(supplied) != 1 or not isinstance(supplied[0], str):
        await context.abort(grpc.StatusCode.UNAUTHENTICATED, "one Bearer token required")
        raise RuntimeError("gRPC abort returned")
    authorization = supplied[0]
    token = authorization[7:] if authorization.startswith("Bearer ") else ""
    if not token:
        await context.abort(grpc.StatusCode.UNAUTHENTICATED, "Bearer token required")
        raise RuntimeError("gRPC abort returned")
    security = runtime.settings.service["security"]
    matched: dict[str, Any] | None = None
    for caller in security["callers"]:
        secret = os.environ.get(caller["token_env"], "")
        if len(secret) >= 32 and hmac.compare_digest(token, secret):
            matched = caller
    if matched is None:
        await context.abort(grpc.StatusCode.UNAUTHENTICATED, "unknown Bearer token")
        raise RuntimeError("gRPC abort returned")
    if permission not in matched["permissions"]:
        await context.abort(grpc.StatusCode.PERMISSION_DENIED, "caller lacks model permission")
        raise RuntimeError("gRPC abort returned")
    return cast(str, matched["caller_id"])


def runtime_error_code(error: GeneratorError) -> str:
    """Stable RPC classification without changing the frozen protobuf schema."""
    detail = str(error).lower()
    if "revision" in detail or "version unavailable" in detail:
        return "REVISION_CONFLICT"
    if "not found" in detail:
        return "NOT_FOUND"
    if "ownership" in detail or "unsettled" in detail or "conflict" in detail:
        return "RESOURCE_BUSY"
    if (
        "expected writable" in detail
        or "type mismatch" in detail
        or "missing targets" in detail
        or "repeated target" in detail
    ):
        return "TARGET_VALIDATION_FAILED"
    if (
        "preflight" in detail
        or "catalog page limit" in detail
        or "lease acquisition unavailable" in detail
    ):
        return "GATEWAY_UNAVAILABLE"
    return "INVALID_STATE"


def stamp(moment: datetime | None = None) -> Timestamp:
    result = Timestamp()
    result.FromDatetime(moment or datetime.now(UTC))
    return result


def generation_proto(state: GenerationState) -> dg.Generation:
    result = dg.Generation(
        generation_id=state.generation_id,
        scenario_id=state.scenario.scenario_id,
        scenario_version=state.scenario.version,
        desired_state=state.desired_state,
        actual_state=state.actual_state,
        last_error=state.last_error,
    )
    if state.started_at is not None:
        result.started_at.CopyFrom(stamp(state.started_at))
    return result


@lru_cache(maxsize=32)
def _catalog(points: tuple[str, ...], weather: tuple[str, ...]) -> tuple[tuple[str, bool], ...]:
    """按只读点表及天气扩展共享目录，不缓存状态或权限。"""
    return tuple(sorted([(key, False) for key in points] + [(key, True) for key in weather]))


class DataGeneratorService(dg_rpc.DataGeneratorServiceServicer):
    def __init__(self, runtime: Runtime) -> None:
        self.runtime = runtime

    def _devices(self, selected: str | None = None) -> dict[str, dg.Device]:
        devices: dict[str, dg.Device] = {}
        for scenario in self.runtime.settings.scenarios.values():
            for device_id in scenario.devices:
                if selected is not None and selected != device_id:
                    continue
                devices[device_id] = dg.Device(
                    device_id=device_id,
                    protocol="virtual",
                    actual_state="STOPPED",
                )
        for state in self.runtime.generations.values():
            if state.actual_state in ("STARTING", "RUNNING", "STOPPING"):
                for device_id in state.scenario.devices:
                    if selected is not None and selected != device_id:
                        continue
                    if device_id not in devices:
                        # Existing Generation retains its original configuration binding.
                        devices[device_id] = dg.Device(
                            device_id=device_id,
                            protocol="virtual",
                        )
                    devices[device_id].generation_id = state.generation_id
                    devices[device_id].actual_state = state.actual_state
        return devices

    async def ListDevices(
        self,
        request: dg.ListDevicesRequest,
        context: Any,
    ) -> dg.ListDevicesResponse:
        filtered = [
            device
            for device_id, device in sorted(self._devices().items())
            if request.filter in device_id
        ]
        try:
            offset = int(request.page_token or "0")
            if offset < 0 or offset > len(filtered):
                raise ValueError("invalid offset")
        except ValueError:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid page token")
            raise RuntimeError("gRPC abort returned") from None
        size = min(request.page_size or 100, 1000)
        end = offset + size
        return dg.ListDevicesResponse(
            devices=filtered[offset:end],
            next_page_token=str(end) if end < len(filtered) else "",
        )

    async def GetDevice(
        self,
        request: common.ObjectId,
        context: Any,
    ) -> dg.GetDeviceResponse:
        device = self._devices(request.id).get(request.id)
        if device is None:
            await context.abort(grpc.StatusCode.NOT_FOUND, "device not found")
            raise RuntimeError("gRPC abort returned")
        return dg.GetDeviceResponse(device=device)

    async def ListScenarios(
        self, request: dg.ListScenariosRequest, context: Any
    ) -> dg.ListScenariosResponse:
        scenarios = [
            dg.Scenario(
                scenario_id=s.scenario_id,
                active_version=s.version,
                available_versions=[s.version],
                device_ids=list(s.devices),
                description=s.description,
            )
            for s in sorted(
                self.runtime.settings.scenarios.values(), key=lambda item: item.scenario_id
            )
        ]
        try:
            offset = int(request.page_token or "0")
            if offset < 0 or offset > len(scenarios):
                raise ValueError("invalid offset")
        except ValueError:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid page token")
            raise RuntimeError("unreachable") from None
        size = min(request.page_size or 100, 1000)
        end = offset + size
        return dg.ListScenariosResponse(
            scenarios=scenarios[offset:end],
            next_page_token=str(end) if end < len(scenarios) else "",
        )

    async def GetGeneration(
        self, request: common.ObjectId, context: Any
    ) -> dg.GetGenerationResponse:
        state = await self.runtime.get_generation(request.id)
        if state is None:
            await context.abort(grpc.StatusCode.NOT_FOUND, "generation not found")
            raise RuntimeError("unreachable")
        return dg.GetGenerationResponse(generation=generation_proto(state))

    async def StartGeneration(
        self, request: dg.StartGenerationRequest, context: Any
    ) -> dg.StartGenerationResponse:
        try:
            state = await self.runtime.start(
                request.scenario_id,
                request.scenario_version if request.HasField("scenario_version") else None,
                request.expected_revision,
            )
        except GeneratorError as exc:
            return dg.StartGenerationResponse(
                accepted=False,
                actual_state="REJECTED",
                error_code=runtime_error_code(exc),
                message=str(exc),
            )
        return dg.StartGenerationResponse(
            generation_id=state.generation_id, accepted=True, actual_state=state.actual_state
        )

    async def StopGeneration(
        self, request: dg.StopGenerationRequest, context: Any
    ) -> dg.StopGenerationResponse:
        try:
            state = await self.runtime.stop(request.generation_id, request.expected_revision)
        except GeneratorError as exc:
            return dg.StopGenerationResponse(
                accepted=False,
                actual_state="REJECTED",
                error_code=runtime_error_code(exc),
                message=str(exc),
            )
        return dg.StopGenerationResponse(accepted=True, actual_state=state.actual_state)

    async def ListVariables(
        self, request: dg.ListVariablesRequest, context: Any
    ) -> dg.ListVariablesResponse:
        await _authorize_variables(context, self.runtime, "variables_read")
        state = await self.runtime.get_generation(request.generation_id)
        if state is None:
            await context.abort(grpc.StatusCode.NOT_FOUND, "generation not found")
            raise RuntimeError("gRPC abort returned")
        if not request.device_id or request.device_id not in state.scenario.devices:
            await context.abort(grpc.StatusCode.NOT_FOUND, "device not in generation")
            raise RuntimeError("gRPC abort returned")
        shared = state.bound_settings.shared
        device = shared.site.devices[DeviceId(request.device_id)]
        model = shared.device_models[device.device_model_id]
        table = shared.point_tables[model.point_table_id]
        physical = state.physical_engine
        kind = physical.kinds.get(request.device_id, "") if physical else ""
        writable = writable_inputs(kind)
        ppc_owned = (
            physical is not None and physical.controller_modes.get(request.device_id) == "ppc"
        )
        # 二次分页通常只含少量天气输入。先取有序键，再构造当前页的消息。
        weather = WEATHER_INPUTS if physical and request.device_id in physical.weather_refs else {}
        if kind == "pv":
            weather = {
                **weather,
                **{key: spec for key, spec in PV_STIMULI.items() if key not in table.points},
            }
        keys = _catalog(tuple(map(str, table.points)), tuple(weather))
        digest = hashlib.sha256(
            f"{request.generation_id}:{request.device_id}:{state.bound_settings.revision}".encode()
        ).hexdigest()[:20]
        try:
            if request.page_token:
                version, offset_text = request.page_token.split(":", 1)
                if version != digest:
                    raise ValueError("stale page token")
                offset = int(offset_text)
            else:
                offset = 0
            if offset < 0 or offset > len(keys):
                raise ValueError("invalid page offset")
        except ValueError:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid page token")
            raise RuntimeError("gRPC abort returned") from None
        limit = min(request.page_size or 100, 500)
        end = min(offset + limit, len(keys))
        response = dg.ListVariablesResponse(
            next_page_token=f"{digest}:{end}" if end < len(keys) else "",
            point_table_version=str(model.point_table_id).rsplit("@", 1)[-1],
            generation_state=state.actual_state,
        )
        for point_id, is_weather in keys[offset:end]:
            if is_weather:
                name = point_id
                weather_input = weather[name]
                item = response.variables.add(
                    point_id=name,
                    data_type=weather_input.data_type,
                    unit=weather_input.unit,
                    role="INPUT",
                    writable=(state.actual_state == "RUNNING" and name != "turbulence_intensity"),
                    source="WEATHER_INPUT",
                    description=weather_input.description,
                )
                if weather_input.minimum is not None:
                    item.minimum = weather_input.minimum
                if weather_input.maximum is not None:
                    item.maximum = weather_input.maximum
                continue
            point = table.points[point_id]
            business = shared.business_points[point.business_point_id]
            # 点名与物理模型输入键的桥接（与 update_inputs 一致）。
            variable_id = str(
                state.scenario.points.get((request.device_id, point_id), {}).get(
                    "variable_id", point_id
                )
            )
            spec = writable.get(variable_id)
            can_write = (
                spec is not None
                and state.actual_state == "RUNNING"
                and not (
                    ppc_owned
                    and variable_id in {"active_power_setpoint", "reactive_power_setpoint"}
                )
            )
            item = response.variables.add(
                point_id=point_id,
                business_point_id=str(point.business_point_id),
                data_type=business.data_type.value,
                unit=point.source_unit.unit_id,
                role="INPUT" if spec is not None else "OUTPUT",
                writable=can_write,
                description=point.description or "",
                source="POINT_TABLE",
            )
            if spec is not None:
                if spec.minimum is not None:
                    item.minimum = spec.minimum
                if spec.maximum is not None:
                    item.maximum = spec.maximum
        return response

    async def UpdateVariables(
        self, request: dg.UpdateVariablesRequest, context: Any
    ) -> dg.UpdateVariablesResponse:
        caller = await _authorize_variables(context, self.runtime, "variables_update")
        if not request.generation_id or not request.device_id or not request.request_id:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "required input identity missing")
            raise RuntimeError("gRPC abort returned")
        if not request.values or len(request.values) > 100:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid input batch size")
            raise RuntimeError("gRPC abort returned")
        values: dict[str, Scalar] = {}
        for item in request.values:
            if not item.point_id or item.point_id in values or not item.HasField("value"):
                await context.abort(
                    grpc.StatusCode.INVALID_ARGUMENT, "invalid or duplicate point ID"
                )
                raise RuntimeError("gRPC abort returned")
            if item.value.WhichOneof("kind") is None:
                await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "scalar value absent")
                raise RuntimeError("gRPC abort returned")
            try:
                value = decode_scalar(item.value)
            except ValueError:
                await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid scalar value")
                raise RuntimeError("gRPC abort returned") from None
            if value is None:
                await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "null input not allowed")
                raise RuntimeError("gRPC abort returned")
            values[item.point_id] = value
        deadlines = [
            v for k, v in context.invocation_metadata() if k.lower() == "x-windhub-expires-ns"
        ]
        if (
            len(deadlines) != 1
            or not isinstance(deadlines[0], str)
            or not deadlines[0].isascii()
            or not deadlines[0].isdigit()
            or len(deadlines[0]) > 19
            or not 0 < int(deadlines[0]) < 2**63
        ):
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid execution deadline")
            raise RuntimeError("gRPC abort returned")
        expires_ns = int(deadlines[0])
        fingerprint = hashlib.sha256(request.SerializeToString(deterministic=True)).digest()
        try:
            step = await self.runtime.update_inputs(
                request.generation_id,
                request.device_id,
                caller,
                request.request_id,
                fingerprint,
                values,
                expires_ns=expires_ns,
            )
        except GeneratorError as exc:
            if "request_id already" in str(exc):
                await context.abort(grpc.StatusCode.ALREADY_EXISTS, str(exc))
                raise RuntimeError("gRPC abort returned") from None
            return dg.UpdateVariablesResponse(
                accepted=False,
                error_code="EXPIRED" if str(exc) == "execution expired" else "INPUT_REJECTED",
                message=str(exc),
                request_id=request.request_id,
            )
        return dg.UpdateVariablesResponse(
            accepted=True,
            effective_step=step,
            request_id=request.request_id,
        )

    async def GetInputExecution(
        self, request: dg.GetInputExecutionRequest, context: Any
    ) -> dg.GetInputExecutionResponse:
        caller = await _authorize_variables(context, self.runtime, "variables_update")
        if not request.generation_id.strip() or not request.request_id.strip():
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "request identity required")
            raise RuntimeError("gRPC abort returned")
        state, step = await self.runtime.get_input_execution(
            request.generation_id, caller, request.request_id
        )
        return dg.GetInputExecutionResponse(
            request_id=request.request_id, state=state, effective_step=step
        )
