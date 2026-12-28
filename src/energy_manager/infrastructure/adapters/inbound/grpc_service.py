"""EnergyManager 公共服务与已启用的控制接口，能力声明只列实际实现的方法。"""

from __future__ import annotations

import asyncio
import math
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any, cast

import grpc

from contracts import common_pb2 as common
from contracts import common_pb2_grpc, energy_manager_pb2_grpc
from contracts import energy_manager_pb2 as em
from core.infrastructure.common_config import active_config, reload_config, watch_status
from core.infrastructure.common_runtime import ProcessIdentity, timestamp
from energy_manager.application.dto.control_input import Mode
from energy_manager.infrastructure.service import EnergyService

_MODE_LOOKUP = {
    em.CONTROL_MODE_AGC: Mode.AGC,
    em.CONTROL_MODE_PFR: Mode.PFR,
    em.CONTROL_MODE_INR: Mode.INR,
    em.CONTROL_MODE_AVC: Mode.AVC,
    em.CONTROL_MODE_PVR: Mode.PVR,
}
_TARGETS = {
    "p_agc_kw": (Mode.AGC, "absolute"),
    "p_pfr_kw": (Mode.PFR, "absolute"),
    "delta_p_pfr_kw": (Mode.PFR, "increment"),
    "p_inr_kw": (Mode.INR, "absolute"),
    "delta_p_inr_kw": (Mode.INR, "increment"),
    "q_avc_kvar": (Mode.AVC, "reactive"),
    "u_ref_v": (Mode.AVC, "voltage"),
    "power_factor_ref": (Mode.AVC, "power_factor"),
    "q_pvr_kvar": (Mode.PVR, "reactive"),
}


async def _reject(context: grpc.aio.ServicerContext[Any, Any], exc: Exception) -> None:
    if isinstance(exc, FileExistsError):
        code = grpc.StatusCode.ALREADY_EXISTS
    elif isinstance(exc, KeyError):
        code = grpc.StatusCode.NOT_FOUND
    elif isinstance(exc, PermissionError):
        code = grpc.StatusCode.PERMISSION_DENIED
    elif isinstance(exc, ValueError | TypeError):
        code = grpc.StatusCode.INVALID_ARGUMENT
    elif isinstance(exc, RuntimeError):
        code = grpc.StatusCode.FAILED_PRECONDITION
    else:
        code = grpc.StatusCode.INTERNAL
    await context.abort(code, str(exc))


def _processed() -> Any:
    return timestamp(datetime.now(UTC))


class EnergyRpc(energy_manager_pb2_grpc.EnergyManagerServiceServicer):
    """A control request changes only process runtime inputs, never a PLC directly."""

    def __init__(self, runtime: EnergyService):
        self._runtime = runtime
        self._request_lock = asyncio.Lock()
        self._completed: dict[
            str, tuple[str, bytes, em.SetControlEnabledResponse | em.SetControlTargetResponse]
        ] = {}

    async def StartTrial(  # noqa: N802
        self, request: em.TrialStart, context: grpc.aio.ServicerContext[Any, Any]
    ) -> em.TrialStatus:
        """Admit a configured plan against the live generation."""
        try:
            return await self._runtime.start_trial(request)
        except (ValueError, PermissionError, RuntimeError, KeyError, FileExistsError) as exc:
            await _reject(context, exc)
            raise AssertionError("abort must terminate RPC") from exc

    async def AbortTrial(  # noqa: N802
        self, request: em.TrialAbort, context: grpc.aio.ServicerContext[Any, Any]
    ) -> em.TrialStatus:
        """Record the stop intent before reconciling outstanding commands."""
        try:
            return await self._runtime.abort_trial(request)
        except (ValueError, PermissionError, RuntimeError, KeyError, FileExistsError) as exc:
            await _reject(context, exc)
            raise AssertionError("abort must terminate RPC") from exc

    async def GetTrial(  # noqa: N802
        self, request: em.TrialLookup, context: grpc.aio.ServicerContext[Any, Any]
    ) -> em.TrialStatus:
        try:
            book = self._runtime.trials.book
            return await book.call(book.get, request)
        except (ValueError, PermissionError, RuntimeError, KeyError) as exc:
            await _reject(context, exc)
            raise AssertionError("unreachable") from exc

    async def ListTrialRounds(  # noqa: N802
        self, request: em.TrialPageRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> em.TrialPage:
        try:
            book = self._runtime.trials.book
            return await book.call(book.page, "query", request)
        except (ValueError, PermissionError, RuntimeError, KeyError) as exc:
            await _reject(context, exc)
            raise AssertionError("unreachable") from exc

    async def SetControlEnabled(  # noqa: N802
        self,
        request: em.SetControlEnabledRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> em.SetControlEnabledResponse:
        if not request.request_id or len(request.request_id.encode()) > 256:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "request_id required")
        async with self._request_lock:
            fingerprint = request.SerializeToString(deterministic=True)
            previous = self._completed.get(request.request_id)
            if previous is not None:
                if previous[0] != "enabled" or previous[1] != fingerprint:
                    await context.abort(
                        grpc.StatusCode.ALREADY_EXISTS, "request_id reused with different content"
                    )
                assert isinstance(previous[2], em.SetControlEnabledResponse)
                return previous[2]
            if len(self._completed) >= 8192:
                await context.abort(grpc.StatusCode.RESOURCE_EXHAUSTED, "idempotency ledger full")
            return await self._apply_enabled(request, context, fingerprint)

    async def _apply_enabled(
        self,
        request: em.SetControlEnabledRequest,
        context: grpc.aio.ServicerContext[Any, Any],
        fingerprint: bytes,
    ) -> em.SetControlEnabledResponse:
        try:
            if request.scope == em.CONTROL_SCOPE_SERVICE:
                if (
                    request.control_mode
                    or request.device_id
                    or request.channel
                    not in (em.CONTROL_CHANNEL_UNSPECIFIED, em.CONTROL_CHANNEL_BOTH)
                ):
                    raise ValueError("service scope has unexpected device or mode")
                effective = self._runtime.set_service_enabled(request.enabled)
            elif request.scope == em.CONTROL_SCOPE_MODE:
                mode = _MODE_LOOKUP.get(request.control_mode)
                if mode is None or request.device_id:
                    raise ValueError("unknown mode or invalid mode scope")
                if request.channel not in (
                    em.CONTROL_CHANNEL_UNSPECIFIED,
                    em.CONTROL_CHANNEL_P if mode.channel == "p" else em.CONTROL_CHANNEL_Q,
                ):
                    raise ValueError("mode channel mismatch")
                effective = self._runtime.set_mode_enabled(mode, request.enabled)
            elif request.scope == em.CONTROL_SCOPE_DEVICE:
                if not request.device_id or request.control_mode:
                    raise ValueError("invalid device scope")
                channels = {
                    em.CONTROL_CHANNEL_P: ("p",),
                    em.CONTROL_CHANNEL_Q: ("q",),
                    em.CONTROL_CHANNEL_BOTH: ("p", "q"),
                }.get(request.channel)
                if channels is None:
                    raise ValueError("device control channel required")
                # Validate all intended scope objects before applying either channel.
                if request.enabled and self._runtime.state != common.RUNTIME_READY:
                    raise RuntimeError("EnergyManager is not ready for device control")
                for item in channels:
                    self._runtime.assert_device_binding(request.device_id, item)
                results = [
                    self._runtime.set_device_enabled(request.device_id, item, request.enabled)
                    for item in channels
                ]
                effective = all(results)
            else:
                raise ValueError("control scope is unspecified")
        except (ValueError, RuntimeError, KeyError) as exc:
            await _reject(context, exc)
            raise AssertionError("unreachable") from exc
        response = em.SetControlEnabledResponse(
            request_id=request.request_id,
            accepted=True,
            effective_enabled=effective,
            processed_at=_processed(),
        )
        self._completed[request.request_id] = ("enabled", fingerprint, response)
        return response

    async def SetControlTarget(  # noqa: N802
        self,
        request: em.SetControlTargetRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> em.SetControlTargetResponse:
        if not request.request_id or len(request.request_id.encode()) > 256:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "request_id required")
        if request.HasField("device_id") or request.release:
            return await self._device_target(request, context)
        if not request.HasField("target_timestamp") or not request.HasField("expires_at"):
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "source and expiry time required")
        field = request.target.WhichOneof("value") if request.HasField("target") else None
        if field not in _TARGETS:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "target type required")
        assert field is not None
        mode, kind = _TARGETS[field]
        if request.control_mode not in _MODE_LOOKUP or _MODE_LOOKUP[request.control_mode] != mode:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "target/mode mismatch")
        value = float(getattr(request.target, field))
        if not math.isfinite(value):
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "nonfinite target")
        if field == "power_factor_ref" and not 0 < abs(value) <= 1:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid target power factor")
        now = datetime.now(UTC).timestamp()
        async with self._request_lock:
            fingerprint = request.SerializeToString(deterministic=True)
            previous = self._completed.get(request.request_id)
            if previous is not None:
                if previous[0] != "target" or previous[1] != fingerprint:
                    await context.abort(
                        grpc.StatusCode.ALREADY_EXISTS, "request_id reused with different content"
                    )
                assert isinstance(previous[2], em.SetControlTargetResponse)
                return previous[2]
            if len(self._completed) >= 8192:
                await context.abort(grpc.StatusCode.RESOURCE_EXHAUSTED, "idempotency ledger full")
            return await self._apply_target(request, context, mode, kind, value, now, fingerprint)

    async def _device_target(
        self, request: em.SetControlTargetRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> em.SetControlTargetResponse:
        mode = _MODE_LOOKUP.get(request.control_mode)
        device = request.device_id
        if (
            not device
            or device.strip() != device
            or mode is None
            or request.action_active
            or request.event_id
        ):
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid device target scope")
        assert mode is not None
        if not request.HasField("target_timestamp") or not request.HasField("expires_at"):
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "source and expiry time required")
        value = None
        if request.release:
            if request.HasField("target"):
                await context.abort(
                    grpc.StatusCode.INVALID_ARGUMENT, "release cannot carry a value"
                )
        else:
            field = request.target.WhichOneof("value")
            if not field or _TARGETS.get(field) != (
                mode,
                "absolute" if mode.channel == "p" else "reactive",
            ):
                await context.abort(
                    grpc.StatusCode.INVALID_ARGUMENT, "device power target required"
                )
            assert field
            value = float(getattr(request.target, field))
            if not math.isfinite(value):
                await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "nonfinite device target")
        async with self._request_lock:
            fingerprint = request.SerializeToString(deterministic=True)
            previous = self._completed.get(request.request_id)
            if previous:
                if previous[:2] != ("target", fingerprint):
                    await context.abort(grpc.StatusCode.ALREADY_EXISTS, "request_id conflict")
                assert isinstance(previous[2], em.SetControlTargetResponse)
                return previous[2]
            if len(self._completed) >= 8192:
                await context.abort(grpc.StatusCode.RESOURCE_EXHAUSTED, "idempotency ledger full")
            response = em.SetControlTargetResponse(
                request_id=request.request_id,
                accepted=True,
                target_valid=not request.release,
                processed_at=_processed(),
            )
            if not request.release:
                response.accepted_target.CopyFrom(request.target)
            try:
                stored = await self._runtime.accept_device_target(
                    receipt=response.SerializeToString(deterministic=True),
                    device=device,
                    mode=mode,
                    value=value,
                    source=request.target_timestamp.ToDatetime(tzinfo=UTC).timestamp(),
                    expiry=request.expires_at.ToDatetime(tzinfo=UTC).timestamp(),
                    request_id=request.request_id,
                    fingerprint=fingerprint,
                )
                response = em.SetControlTargetResponse.FromString(stored)
            except FileExistsError:
                await context.abort(grpc.StatusCode.ALREADY_EXISTS, "request_id conflict")
            except (ValueError, PermissionError, RuntimeError, KeyError, OverflowError) as exc:
                await _reject(context, exc)
            except grpc.RpcError:
                await context.abort(grpc.StatusCode.UNAVAILABLE, "Commander result unavailable")
            self._completed[request.request_id] = ("target", fingerprint, response)
            return response

    async def _apply_target(
        self,
        request: em.SetControlTargetRequest,
        context: grpc.aio.ServicerContext[Any, Any],
        mode: Mode,
        kind: str,
        value: float,
        now: float,
        fingerprint: bytes,
    ) -> em.SetControlTargetResponse:
        try:
            self._runtime.accept_control_target(
                request_id=request.request_id,
                mode=mode,
                target_kind=kind,
                value=value,
                now_utc=now,
                source_timestamp=request.target_timestamp.ToDatetime(tzinfo=UTC).timestamp(),
                expires_at=request.expires_at.ToDatetime(tzinfo=UTC).timestamp(),
                event_id=request.event_id,
                action_active=request.action_active,
            )
        except (ValueError, RuntimeError, KeyError) as exc:
            await _reject(context, exc)
            raise AssertionError("unreachable") from exc
        response = em.SetControlTargetResponse(
            request_id=request.request_id,
            accepted=True,
            target_valid=True,
            processed_at=_processed(),
            accepted_target=request.target,
        )
        self._completed[request.request_id] = ("target", fingerprint, response)
        return response


class EnergyCommonRpc(common_pb2_grpc.CommonServiceServicer):
    """Expose actual active config and runtime health, not candidate DTOs."""

    def __init__(self, runtime: EnergyService, identity: ProcessIdentity):
        self._service = runtime
        self._identity = identity
        self._status_slots = asyncio.Semaphore(8)

    async def GetServiceInfo(  # noqa: N802
        self,
        request: common.Empty,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> common.GetServiceInfoResponse:
        return self._identity.as_response()

    async def GetServiceStatus(  # noqa: N802
        self,
        request: common.Empty,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> common.GetServiceStatusResponse:
        service = self._service
        outcome = service.manager.last_outcome
        current = service.manager.current
        reply = common.GetServiceStatusResponse(
            health=common.RuntimeState.Name(
                cast(common.RuntimeState.ValueType, service.state)
            ).removeprefix("RUNTIME_"),
            runtime_state=cast(common.RuntimeState.ValueType, service.state),
            config_hash=current.source.config_hash,
            config_loaded_at=timestamp(current.loaded_at),
            observed_at=_processed(),
            last_reload_result={
                "APPLIED": common.RELOAD_APPLIED,
                "UNCHANGED": common.RELOAD_UNCHANGED,
                "FAILED": common.RELOAD_FAILED,
                "RESTART_REQUIRED": common.RELOAD_RESTART_REQUIRED,
            }.get(outcome.result, common.RELOAD_RESULT_UNSPECIFIED)
            if outcome is not None
            else common.RELOAD_RESULT_UNSPECIFIED,
            last_reload_message=outcome.message if outcome is not None else "",
        )
        for name, healthy in service.health:
            reply.dependencies.add(
                name=name,
                dependency_type="external_runtime",
                health="READY" if healthy else "UNAVAILABLE",
                observed_at=_processed(),
            )
        return reply

    async def GetCapabilities(  # noqa: N802
        self,
        request: common.Empty,
        context: grpc.aio.ServicerContext[Any, Any],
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
                "SetControlEnabled",
                "SetControlTarget",
                "GetTrial",
                "ListTrialRounds",
                *(("StartTrial", "AbortTrial") if self._service.trial_enabled else ()),
            ],
            features=[
                "watch:service.status",
                "watch:energy_manager.farm_statistics",
                "watch:energy_manager.device_control",
                "watch:energy_manager.control_execution",
            ],
        )

    async def GetMetrics(  # noqa: N802
        self,
        request: common.GetMetricsRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> common.GetMetricsResponse:
        if request.scope not in ("", "service") or request.window_ms:
            await context.abort(
                grpc.StatusCode.INVALID_ARGUMENT, "unsupported metrics scope/window"
            )
        reply = common.GetMetricsResponse()
        sampled_at = _processed()
        for name, value in self._service.metrics().items():
            reply.metrics.add(
                name=name,
                value=value,
                unit="count",
                window_ms=0,
                sampled_at=sampled_at,
            )
        return reply

    async def GetEvents(  # noqa: N802
        self,
        request: common.GetEventsRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> common.GetEventsResponse:
        if request.page_size > 500 or (request.page_token and not request.page_token.isdecimal()):
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid event page")
        start = request.from_time.ToDatetime(tzinfo=UTC) if request.HasField("from_time") else None
        end = request.to_time.ToDatetime(tzinfo=UTC) if request.HasField("to_time") else None
        if start is not None and end is not None and start > end:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid event window")
        events = [
            item
            for item in self._service.events()
            if (start is None or item.observed_at >= start)
            and (end is None or item.observed_at <= end)
            and (not request.filter or request.filter in item.code or request.filter in item.detail)
        ]
        offset = int(request.page_token or "0")
        if offset > len(events):
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid event cursor")
        last = min(offset + (request.page_size or 100), len(events))
        reply = common.GetEventsResponse(
            next_page_token=str(last) if last < len(events) else "",
        )
        for index in range(offset, last):
            event = events[index]
            reply.events.add(
                event_id=event.event_id,
                timestamp=timestamp(event.observed_at),
                source="energy_manager",
                severity="INFO",
                error_code=event.code,
                message=event.detail,
            )
        return reply

    async def Diagnose(  # noqa: N802
        self,
        request: common.DiagnoseRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> common.DiagnoseResponse:
        if request.timeout_ms > 60_000:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "diagnostic timeout invalid")
        allowed = {"redis", "commander", "configuration"}
        if any(stage not in allowed for stage in request.stages):
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "unknown diagnostic stage")
        reply = common.DiagnoseResponse(
            overall_status="READY" if self._service.state == common.RUNTIME_READY else "DEGRADED",
        )
        for name, ok in self._service.health:
            if request.stages and name not in request.stages:
                continue
            reply.stages.add(
                stage=name,
                status="PASS" if ok else "FAIL",
                source="energy_manager",
                observed_at=_processed(),
            )
        return reply

    async def GetConfig(  # noqa: N802
        self,
        request: common.Empty,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> common.GetConfigResponse:
        return active_config(self._service.manager)

    async def ReloadConfig(  # noqa: N802
        self,
        request: common.ReloadConfigRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> common.ReloadConfigResponse:
        return await reload_config(self._service.manager, request, context)

    async def Watch(  # noqa: N802
        self,
        request: common.WatchRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> AsyncIterator[common.WatchFrame]:
        if request.topic == "service.status":
            async for frame in watch_status(
                request,
                context,
                runtime_instance_id=self._identity.runtime_instance_id,
                read_status=self.GetServiceStatus,
                slots=self._status_slots,
            ):
                yield frame
            return
        # Snapshot the authorization and its generation with no await between
        # them so a revoke sweep cannot slip in and leave a stale snapshot.
        prepared = self._service.prepared
        epoch = self._service.watch.authorization_epoch
        allowed = frozenset(item.device_id for item in prepared.dto.device_bindings)
        async for frame in self._service.watch.subscribe(
            request,
            context,
            allowed_farm=prepared.dto.farm_id,
            allowed_devices=allowed,
            authorization_epoch=epoch,
        ):
            yield frame
