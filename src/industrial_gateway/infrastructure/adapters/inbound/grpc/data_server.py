"""IndustrialGatewayService: device management and read-only measurements."""

from __future__ import annotations

import hmac
import logging
import os
from datetime import UTC, datetime
from time import time_ns
from typing import Any
from uuid import uuid4

import grpc
from google.protobuf.timestamp_pb2 import Timestamp

from contracts import common_pb2 as common
from contracts import industrial_gateway_pb2 as pb
from contracts import industrial_gateway_pb2_grpc as rpc
from contracts.scalar_codec import encode_scalar
from industrial_gateway.application.ports.simulation import SimulationInputPort
from industrial_gateway.application.runtime import GatewayApplicationRuntime, GatewayInstance
from industrial_gateway.application.simulation import (
    SimulationCommand,
    SimulationController,
    SimulationOutcome,
)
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
        time_ns()
        outcome = await self._simulation.execute(command)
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
            desired_state=self._runtime.desired_state(gateway_id),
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
                desired_state=self._runtime.desired_state(request.id),
                actual_state=instance.lifecycle.status.actual.value,
                revision=self._runtime.config.revision,
                error_code="START_FAILED",
                message=str(exc),
            )
        return common.OperationResult(
            operation_id=uuid4().hex,
            accepted=True,
            desired_state=self._runtime.desired_state(request.id),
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
                desired_state=self._runtime.desired_state(request.id),
                actual_state=instance.lifecycle.status.actual.value,
                revision=self._runtime.config.revision,
                error_code="STOP_FAILED",
                message=str(exc),
            )
        return common.OperationResult(
            operation_id=uuid4().hex,
            accepted=True,
            desired_state=self._runtime.desired_state(request.id),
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
            variables.append(
                pb.Variable(
                    variable_id=variable_id,
                    name=variable_id,
                    data_type=variable.data_type,
                    readable=True,
                    writable=False,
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
