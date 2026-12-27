"""IndustrialGatewayService: device management and independent variable updates."""

from __future__ import annotations

import hmac
import logging
import os
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter, time_ns
from typing import Any
from uuid import uuid4

import grpc
from google.protobuf.timestamp_pb2 import Timestamp

from contracts import common_pb2 as common
from contracts import industrial_gateway_pb2 as pb
from contracts import industrial_gateway_pb2_grpc as rpc
from contracts.scalar_codec import decode_scalar, encode_scalar
from core.infrastructure.control_archive import timing_sink
from industrial_gateway.application.ports.simulation import SimulationInputPort
from industrial_gateway.application.runtime import GatewayInstance
from industrial_gateway.application.simulation import (
    SimulationCommand,
    SimulationController,
    SimulationOutcome,
)
from industrial_gateway.application.variable_leases import ClaimRequest, LeaseError
from industrial_gateway.infrastructure.adapters.outbound.grpc.generator_client import (
    GeneratorRpcClient,
)
from industrial_gateway.infrastructure.execution_journal import SQLiteExecutionJournal
from industrial_gateway.infrastructure.runtime import GatewayRuntime

_PAGE_LIMIT = 500
_LOGGER = logging.getLogger(__name__)


def _caller_identity(
    context: grpc.aio.ServicerContext[Any, Any],
    runtime: GatewayRuntime,
) -> tuple[str, frozenset[str]] | None:
    """Match exactly one authenticated loopback caller and its grants."""
    # Management gRPC is deployed on the shared private Bridge; authorization
    # is based on the verified role-specific Bearer token, not loopback origin.
    metadata = context.invocation_metadata()
    values = (
        [value for key, value in metadata if key.lower() == "authorization"] if metadata else []
    )
    if len(values) != 1 or not isinstance(values[0], str):
        return None
    authorization = values[0]
    candidate = authorization[7:] if authorization.startswith("Bearer ") else ""
    if not candidate:
        return None
    found: tuple[str, frozenset[str]] | None = None
    for caller in runtime.config.service.security.callers:
        expected = os.environ.get(caller.token_env, "")
        if len(expected) >= 32 and hmac.compare_digest(candidate, expected):
            if found is not None:
                return None  # Ambiguous identities must fail closed after token rotation.
            found = (caller.caller_id, frozenset(caller.permissions))
    return found


async def _authorize(
    context: grpc.aio.ServicerContext[Any, Any],
    runtime: GatewayRuntime,
    permission: str,
) -> None:
    """Reject anonymous or unauthorized calls even from the loopback interface."""
    caller = _caller_identity(context, runtime)
    if caller is None:
        await context.abort(grpc.StatusCode.UNAUTHENTICATED, "valid Bearer token required")
        raise RuntimeError("gRPC abort returned")
    if permission not in caller[1]:
        await context.abort(grpc.StatusCode.PERMISSION_DENIED, "caller lacks permission")
        raise RuntimeError("gRPC abort returned")


def _trusted_identity(
    context: grpc.aio.ServicerContext[Any, Any],
    runtime: GatewayRuntime,
) -> str:
    """Return the caller identity established by the authoritative token table."""
    caller = _caller_identity(context, runtime)
    if caller is None:
        raise PermissionError("verified caller identity missing")
    return caller[0]


def _timestamp(value: datetime) -> Timestamp:
    result = Timestamp()
    result.FromDatetime(value)
    return result


def _page(keys: list[str], page_size: int, page_token: str) -> tuple[list[str], str]:
    if page_token:
        try:
            start = int(page_token)
        except ValueError as exc:
            raise ValueError("page_token must be an integer offset") from exc
    else:
        start = 0
    if start < 0 or start > len(keys):
        raise ValueError("page_token out of range")
    limit = min(page_size or 100, _PAGE_LIMIT)
    end = min(start + limit, len(keys))
    return keys[start:end], str(end) if end < len(keys) else ""


class GatewayGrpcService(rpc.IndustrialGatewayServiceServicer):
    """The ten canonical Gateway RPCs, including authorized simulation commands."""

    def __init__(self, runtime: GatewayRuntime) -> None:
        self._runtime = runtime
        directory = os.getenv("WIND_HUB_GATEWAY_EXECUTION_DIR")
        if not directory and "WIND_HUB_GATEWAY_EXECUTION_ID" in os.environ:
            raise ValueError("gateway execution volume required")
        self._simulation = SimulationController(
            self._simulation_client,
            journal=SQLiteExecutionJournal(
                Path(directory), os.getenv("WIND_HUB_GATEWAY_EXECUTION_ID")
            )
            if directory
            else None,
        )

    def _simulation_client(self, gateway_id: str) -> SimulationInputPort:
        instance = self._runtime.instances[gateway_id]
        target = instance.config.settings.control.simulation
        if target is None:
            raise ValueError("Gateway has no authorized simulation binding")
        return GeneratorRpcClient(
            endpoint=target.endpoint,
            token_env=target.token_env,
            scenario_id=target.scenario_id,
        )

    @staticmethod
    def _simulation_response(outcome: SimulationOutcome) -> pb.SimulationCommandResponse:
        return pb.SimulationCommandResponse(
            request_id=outcome.request_id,
            accepted=outcome.accepted,
            execution_id=outcome.execution_id,
            state=outcome.state,
            error_code=outcome.error_code,
            message=outcome.message,
            effective_step=outcome.effective_step,
        )

    async def _instance(
        self, gateway_id: str, context: grpc.aio.ServicerContext[Any, Any]
    ) -> GatewayInstance:
        instance = self._runtime.instances.get(gateway_id)
        if instance is None:
            await context.abort(grpc.StatusCode.NOT_FOUND, "unknown gateway_id")
            raise RuntimeError("abort unexpectedly returned") from None
        return instance

    def _gateway(self, gateway_id: str, instance: GatewayInstance) -> pb.Gateway:
        config = instance.config
        status = instance.lifecycle.status
        return pb.Gateway(
            gateway_id=gateway_id,
            endpoint=(f"{config.settings.listen_host}:{config.settings.listen_port}"),
            mapping_summary=f"{len(config.variables)} variables",
            desired_state=status.desired.value,
            actual_state=status.actual.value,
            revision=self._runtime.config.revision,
            last_error=status.last_error,
        )

    async def ListGateways(
        self,
        request: pb.ListGatewaysRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> pb.ListGatewaysResponse:
        await _authorize(context, self._runtime, "read")
        ids = sorted(
            gateway_id
            for gateway_id in self._runtime.instances
            if not request.filter or request.filter in gateway_id
        )
        try:
            selected, next_token = _page(ids, request.page_size, request.page_token)
        except ValueError as exc:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(exc))
            raise RuntimeError("abort unexpectedly returned") from exc
        return pb.ListGatewaysResponse(
            gateways=[self._gateway(key, self._runtime.instances[key]) for key in selected],
            next_page_token=next_token,
        )

    async def GetGateway(
        self,
        request: common.ObjectId,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> pb.GetGatewayResponse:
        await _authorize(context, self._runtime, "read")
        instance = await self._instance(request.id, context)
        return pb.GetGatewayResponse(gateway=self._gateway(request.id, instance))

    async def StartGateway(
        self,
        request: common.OperationRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> common.OperationResult:
        await _authorize(context, self._runtime, "lifecycle")
        instance = await self._instance(request.id, context)
        if not request.expected_revision:
            await context.abort(
                grpc.StatusCode.INVALID_ARGUMENT,
                "expected_revision is required",
            )
        if request.expected_revision != self._runtime.config.revision:
            await context.abort(grpc.StatusCode.ABORTED, "revision mismatch")
        try:
            await self._runtime.start_requested(request.id, request.expected_revision)
        except ValueError as exc:
            await context.abort(grpc.StatusCode.ABORTED, str(exc))
            raise RuntimeError("abort unexpectedly returned") from exc
        except (RuntimeError, OSError) as exc:
            return common.OperationResult(
                operation_id=uuid4().hex,
                accepted=False,
                desired_state=instance.lifecycle.status.desired.value,
                actual_state=instance.lifecycle.status.actual.value,
                revision=self._runtime.config.revision,
                error_code="START_FAILED",
                message=str(exc),
            )
        return common.OperationResult(
            operation_id=uuid4().hex,
            accepted=True,
            desired_state=instance.lifecycle.status.desired.value,
            actual_state=instance.lifecycle.status.actual.value,
            revision=self._runtime.config.revision,
        )

    async def StopGateway(
        self,
        request: common.OperationRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> common.OperationResult:
        await _authorize(context, self._runtime, "lifecycle")
        instance = await self._instance(request.id, context)
        if not request.expected_revision:
            await context.abort(
                grpc.StatusCode.INVALID_ARGUMENT,
                "expected_revision is required",
            )
        if request.expected_revision != self._runtime.config.revision:
            await context.abort(grpc.StatusCode.ABORTED, "revision mismatch")
        try:
            await self._runtime.stop_requested(request.id, request.expected_revision)
        except ValueError as exc:
            await context.abort(grpc.StatusCode.ABORTED, str(exc))
            raise RuntimeError("abort unexpectedly returned") from exc
        except (RuntimeError, OSError) as exc:
            return common.OperationResult(
                operation_id=uuid4().hex,
                accepted=False,
                desired_state=instance.lifecycle.status.desired.value,
                actual_state=instance.lifecycle.status.actual.value,
                revision=self._runtime.config.revision,
                error_code="STOP_FAILED",
                message=str(exc),
            )
        return common.OperationResult(
            operation_id=uuid4().hex,
            accepted=True,
            desired_state=instance.lifecycle.status.desired.value,
            actual_state=instance.lifecycle.status.actual.value,
            revision=self._runtime.config.revision,
        )

    async def ListVariables(
        self,
        request: pb.ListVariablesRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> pb.ListVariablesResponse:
        await _authorize(context, self._runtime, "read")
        instance = await self._instance(request.gateway_id, context)
        ids = sorted(
            variable_id
            for variable_id in instance.config.variables
            if not request.filter or request.filter in variable_id
        )
        try:
            selected, next_token = _page(ids, request.page_size, request.page_token)
        except ValueError as exc:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(exc))
            raise RuntimeError("abort unexpectedly returned") from exc
        variables: list[pb.Variable] = []
        for variable_id in selected:
            variable = instance.config.variables[variable_id]
            # writable describes gRPC injection, not industrial protocol FC writes.
            writable = True
            variables.append(
                pb.Variable(
                    variable_id=variable_id,
                    name=variable_id,
                    data_type=variable.data_type,
                    readable=True,
                    writable=writable,
                    address=[
                        common.AddressField(key=key, value=encode_scalar(value))
                        for key, value in variable.address.items()
                        if value is not None
                    ],
                )
            )
        return pb.ListVariablesResponse(
            variables=variables,
            next_page_token=next_token,
        )

    async def ReadVariables(
        self,
        request: pb.ReadVariablesRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> pb.ReadVariablesResponse:
        await _authorize(context, self._runtime, "read")
        instance = await self._instance(request.gateway_id, context)
        ids = list(request.variable_ids) or list(instance.config.variables)
        now = datetime.now(UTC)
        queried_at = _timestamp(now)
        stale_after_ms = instance.config.settings.read_stale_after_ms
        samples: list[common.Sample] = []
        for variable_id in ids:
            try:
                snapshot = instance.store.read(variable_id)
            except KeyError:
                samples.append(
                    common.Sample(
                        point_id=variable_id,
                        quality="BAD",
                        freshness="UNKNOWN",
                        error_code="NOT_FOUND",
                        error_message="unknown variable",
                        queried_at=queried_at,
                    )
                )
                continue
            stale = (
                snapshot.value is not None
                and stale_after_ms is not None
                and (
                    snapshot.updated_at is None
                    or (now - snapshot.updated_at).total_seconds() * 1000 >= stale_after_ms
                )
            )
            sample = common.Sample(
                point_id=variable_id,
                quality=("BAD" if stale else "GOOD" if snapshot.value is not None else "UNKNOWN"),
                freshness=(
                    "STALE"
                    if stale
                    else "CURRENT"
                    if snapshot.value is not None
                    else "UNINITIALIZED"
                ),
                error_code="STALE_VALUE" if stale else "",
                queried_at=queried_at,
            )
            if snapshot.value is not None:
                sample.value.CopyFrom(encode_scalar(snapshot.value))
            if snapshot.updated_at is not None:
                sample.sample_timestamp.CopyFrom(_timestamp(snapshot.updated_at))
            samples.append(sample)
        return pb.ReadVariablesResponse(
            gateway_id=request.gateway_id,
            values=samples,
        )

    async def ClaimTargets(
        self,
        request: pb.ClaimTargetsRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> pb.ClaimTargetsResponse:
        """Acquire, renew, or release source target ownership without PLC I/O."""
        await _authorize(context, self._runtime, "inject")
        await self._instance(request.gateway_id, context)
        principal = _trusted_identity(context, self._runtime)
        try:
            result = await self._runtime.claim_targets(
                ClaimRequest(
                    gateway_id=request.gateway_id,
                    owner_id=request.owner_id,
                    principal=principal,
                    variable_ids=tuple(request.variable_ids),
                    action=request.action,
                    lease_token=request.lease_token,
                    lease_ms=request.lease_ms,
                )
            )
            _LOGGER.info(
                "ClaimTargets gateway=%r principal=%r owner=%r action=%r variables=%r "
                "accepted=%s error_code=%r",
                request.gateway_id,
                principal,
                request.owner_id,
                request.action,
                list(request.variable_ids),
                result.accepted,
                result.error_code,
            )
            return pb.ClaimTargetsResponse(
                accepted=result.accepted,
                lease_token=result.lease_token,
                error_code=result.error_code,
                message=result.message,
            )
        except KeyError:
            await context.abort(grpc.StatusCode.NOT_FOUND, "Gateway no longer exists")
            raise RuntimeError("abort unexpectedly returned") from None

    async def UpdateVariables(
        self,
        request: pb.UpdateVariablesRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> pb.UpdateVariablesResponse:
        await _authorize(context, self._runtime, "inject")
        await self._instance(request.gateway_id, context)
        start = perf_counter()
        values = [
            (
                item.variable_id,
                decode_scalar(item.value)
                if item.HasField("value") and item.value.WhichOneof("kind") is not None
                else None,
            )
            for item in request.values
        ]
        try:
            outcomes = await self._runtime.update_variables(
                request.gateway_id,
                values,
                request.lease_token,
                _trusted_identity(context, self._runtime),
            )
        except LeaseError as exc:
            await context.abort(grpc.StatusCode.FAILED_PRECONDITION, str(exc))
            raise RuntimeError("abort unexpectedly returned") from exc
        except ValueError as exc:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(exc))
            raise RuntimeError("abort unexpectedly returned") from exc
        except KeyError:
            await context.abort(grpc.StatusCode.NOT_FOUND, "Gateway no longer exists")
            raise RuntimeError("abort unexpectedly returned") from None
        results = [
            pb.VariableUpdateResult(
                variable_id=item.variable_id,
                success=item.success,
                error_code=item.error_code,
                message=item.message,
            )
            for item in outcomes
        ]
        observations = self._runtime.observability
        observations.record(request.gateway_id, "update_batches_total")
        failed = sum(not item.success for item in results)
        if failed:
            observations.event(
                request.gateway_id,
                f"UpdateVariables completed with {failed} failed items",
                severity="WARNING",
                error_code="PARTIAL_UPDATE_FAILED",
            )
        successes = sum(item.success for item in results)
        if successes:
            observations.record(request.gateway_id, "updated_variables_total", successes)
        observations.latency(request.gateway_id, (perf_counter() - start) * 1000)
        return pb.UpdateVariablesResponse(results=results)

    async def ExecuteSimulationCommand(
        self,
        request: pb.SimulationCommandRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> pb.SimulationCommandResponse:
        """Allow only Commander to request a model-input change."""
        received_ns = time_ns()
        await _authorize(context, self._runtime, "simulation_execute")
        instance = await self._instance(request.gateway_id, context)
        control = instance.config.settings.control
        if (
            not request.request_id.strip()
            or not request.device_id.strip()
            or not request.point_id.strip()
            or request.device_id != instance.config.settings.device_id
            or not request.HasField("value")
            or request.value.WhichOneof("kind") is None
            or not request.HasField("expires_at")
        ):
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid simulation command")
            raise RuntimeError("abort unexpectedly returned") from None
        expires_at = request.expires_at.ToDatetime(tzinfo=UTC)
        command = SimulationCommand(
            caller=_trusted_identity(context, self._runtime),
            gateway_id=request.gateway_id,
            device_id=request.device_id,
            point_id=request.point_id,
            value=decode_scalar(request.value),
            request_id=request.request_id,
            expected_revision=request.expected_revision,
            expires_at=expires_at,
        )
        # Exact prior acceptance wins over changed runtime revision, STOP, or
        # elapsed expiry; this must never submit the model input twice.
        replay = await self._simulation.replay(command)
        if replay is not None:
            return self._simulation_response(replay)
        async with self._runtime.simulation_slot(instance) as accepting:
            if not accepting:
                await context.abort(grpc.StatusCode.UNAVAILABLE, "Gateway stopping")
                raise RuntimeError("abort unexpectedly returned") from None
            # 等待同设备前驱期间可能切换了授权表，不沿用排队前的调用权限。
            await _authorize(context, self._runtime, "simulation_execute")
            if _trusted_identity(context, self._runtime) != command.caller:
                await context.abort(grpc.StatusCode.PERMISSION_DENIED, "Gateway caller changed")
                raise RuntimeError("abort unexpectedly returned") from None
            # Reconfiguration may have replaced the previously resolved instance
            # while replay evidence was queried. Never admit into an old epoch.
            if self._runtime.instances.get(request.gateway_id) is not instance:
                await context.abort(grpc.StatusCode.ABORTED, "Gateway instance changed")
                raise RuntimeError("abort unexpectedly returned") from None
            if not control.enabled or control.simulation is None:
                await context.abort(
                    grpc.StatusCode.FAILED_PRECONDITION, "simulation not configured"
                )
                raise RuntimeError("abort unexpectedly returned") from None
            if request.expected_revision != self._runtime.config.revision:
                await context.abort(grpc.StatusCode.ABORTED, "Gateway revision changed")
                raise RuntimeError("abort unexpectedly returned") from None
            if instance.lifecycle.status.actual.value != "RUNNING":
                await context.abort(grpc.StatusCode.FAILED_PRECONDITION, "Gateway not running")
                raise RuntimeError("abort unexpectedly returned") from None
            if request.point_id not in {mapping.target_point_id for mapping in control.mappings}:
                await context.abort(grpc.StatusCode.PERMISSION_DENIED, "control point not mapped")
                raise RuntimeError("abort unexpectedly returned") from None
            # 由控制器在设备锁内检查截止时间，过期拒绝也须保留原身份供只读复核。
            validated = time_ns()
            outcome = await self._simulation.execute(command)
            if archive := timing_sink("GATEWAY"):
                archive.timing(
                    device=request.device_id,
                    signal="simulation",
                    at=received_ns,
                    revision=request.expected_revision,
                    command=request.request_id,
                    detail={
                        "G01": str(received_ns),
                        "G02": str(validated),
                        "execution_id": outcome.execution_id,
                        "generation_id": outcome.generation_id,
                        "step": outcome.effective_step,
                        "state": outcome.state,
                        "returned_ns": str(time_ns()),
                    },
                )
            return self._simulation_response(outcome)

    async def GetSimulationExecutionResult(
        self,
        request: pb.SimulationExecutionQuery,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> pb.SimulationCommandResponse:
        """Query known execution evidence; absent records remain UNKNOWN."""
        await _authorize(context, self._runtime, "simulation_execute")
        await self._instance(request.gateway_id, context)
        if not request.request_id.strip():
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "request_id is required")
            raise RuntimeError("abort unexpectedly returned") from None
        outcome = await self._simulation.result(
            caller=_trusted_identity(context, self._runtime),
            gateway_id=request.gateway_id,
            request_id=request.request_id,
        )
        return self._simulation_response(outcome)
