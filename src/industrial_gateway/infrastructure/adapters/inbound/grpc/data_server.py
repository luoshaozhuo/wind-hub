"""IndustrialGatewayService: device management and independent variable updates."""

from __future__ import annotations

import hmac
import logging
import os
from datetime import UTC, datetime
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
from industrial_gateway.application.runtime import GatewayApplicationRuntime, GatewayInstance
from industrial_gateway.application.simulation import (
    SimulationCommand,
    SimulationController,
    SimulationOutcome,
)
from industrial_gateway.application.variable_leases import ClaimRequest, LeaseError
from industrial_gateway.infrastructure.adapters.outbound.grpc.generator_client import (
    GeneratorChannels,
    GeneratorRpcClient,
)

_PAGE_LIMIT = 500
_LOGGER = logging.getLogger(__name__)


def _caller_identity(
    context: grpc.aio.ServicerContext[Any, Any],
    runtime: GatewayApplicationRuntime,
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
    runtime: GatewayApplicationRuntime,
    permission: str,
) -> str:
    """Reject anonymous or unauthorized calls even from the loopback interface."""
    caller = _caller_identity(context, runtime)
    if caller is None:
        await context.abort(grpc.StatusCode.UNAUTHENTICATED, "valid Bearer token required")
        raise RuntimeError("gRPC abort returned")
    if permission not in caller[1]:
        await context.abort(grpc.StatusCode.PERMISSION_DENIED, "caller lacks permission")
        raise RuntimeError("gRPC abort returned")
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
    """网关管理和设备模拟输入。"""

    def __init__(self, runtime: GatewayApplicationRuntime) -> None:
        self._runtime = runtime
        self._channels = GeneratorChannels()
        self._simulation = SimulationController(self._simulation_client)
        runtime.protocol_input = self._submit_input
        runtime.protocol_result = lambda command: self._simulation.result(
            caller=command.caller, gateway_id=command.gateway_id, request_id=command.request_id
        )

    async def _submit_input(self, command: SimulationCommand) -> SimulationOutcome:
        begin = time_ns()
        outcome = await self._simulation.execute(command)
        if archive := timing_sink("GATEWAY"):
            archive.timing(
                device=command.device_id,
                signal="simulation",
                at=begin,
                command=command.request_id,
                revision=command.expected_revision,
                detail={
                    "G01": str(begin),
                    "G02": str(time_ns()),
                    "point": command.point_id,
                    "step": outcome.effective_step,
                    "generation_id": outcome.generation_id,
                },
                abnormal=not outcome.accepted,
            )
        return outcome

    async def close(self) -> None:
        """所有协议监听器停止后，关闭共享的模拟输入通道。"""
        await self._channels.close()

    def _simulation_client(self, gateway_id: str) -> SimulationInputPort:
        instance = self._runtime.instances[gateway_id]
        target = instance.config.settings.control.simulation
        if target is None:
            raise ValueError("Gateway has no authorized simulation binding")
        return GeneratorRpcClient(
            endpoint=target.endpoint,
            token_env=target.token_env,
            scenario_id=target.scenario_id,
            channels=self._channels,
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
            stale = snapshot.value is not None and snapshot.stale(now, stale_after_ms)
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
        principal = await _authorize(context, self._runtime, "inject")
        await self._instance(request.gateway_id, context)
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
        principal = await _authorize(context, self._runtime, "inject")
        await self._instance(request.gateway_id, context)
        start = perf_counter()
        # 缺失字段和空 oneof 均由共享解码器返回 None，逐项拒绝。
        values = [(item.variable_id, decode_scalar(item.value)) for item in request.values]
        try:
            outcomes = await self._runtime.update_variables(
                request.gateway_id,
                values,
                request.lease_token,
                principal,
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
        # 与更新处于同一事件循环，不再让出执行权。保留未被任何轮询读到的版本。
        archive = timing_sink("GATEWAY")
        if archive is not None and archive.mode != "basic":
            instance = self._runtime.instances[request.gateway_id]
            config = instance.config
            if config.protocol == "modbus" and config.settings.control.simulation is not None:
                updated = {item.variable_id for item in outcomes if item.success}
                versions: list[tuple[int, int, str]] = []
                for mapping in config.registers:
                    if mapping.area == "input" and mapping.point_id in updated:
                        snapshot = instance.store.read(mapping.point_id)
                        if snapshot.updated_at is not None:
                            versions.append(
                                (mapping.address, snapshot.version, snapshot.updated_at.isoformat())
                            )
                for offset in range(0, len(versions), 32):
                    archive.timing(
                        device=config.settings.device_id,
                        signal="modbus_publish",
                        at=time_ns(),
                        revision=instance.store.revision,
                        detail={"address_version_updated_at": versions[offset : offset + 32]},
                        verbose=True,
                    )
        response = pb.UpdateVariablesResponse()
        failed = 0
        for item in outcomes:
            response.results.add(
                variable_id=item.variable_id,
                success=item.success,
                error_code=item.error_code,
                message=item.message,
            )
            if not item.success:
                failed += 1
        observations = self._runtime.observability
        observations.record(request.gateway_id, "update_batches_total")
        if failed:
            observations.event(
                request.gateway_id,
                f"UpdateVariables completed with {failed} failed items",
                severity="WARNING",
                error_code="PARTIAL_UPDATE_FAILED",
            )
        successes = len(outcomes) - failed
        if successes:
            observations.record(request.gateway_id, "updated_variables_total", successes)
        observations.latency(request.gateway_id, (perf_counter() - start) * 1000)
        return response
