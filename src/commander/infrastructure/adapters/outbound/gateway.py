"""Commander outbound simulation adapter using the official Gateway execution RPCs."""

from __future__ import annotations

import asyncio
import os
import time
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

import grpc
from google.protobuf.timestamp_pb2 import Timestamp

from commander.application.ports.write import BeforeSend
from commander.application.settings import SimulationGatewayTarget
from commander.domain.command import AcceptedCommand
from contracts import common_pb2
from contracts import industrial_gateway_pb2 as gateway
from contracts import industrial_gateway_pb2_grpc as gateway_rpc
from contracts.execution_identity import expected_execution
from contracts.scalar_codec import encode_scalar
from core.application.protocol_contract import (
    ProtocolCapability,
    ProtocolWrite,
    ProtocolWriteResult,
    WriteOutcome,
)
from core.infrastructure.control_archive import timing_sink
from core.infrastructure.service_endpoint import validate_service_endpoint

_CONFIRMED_GATEWAY_REJECTIONS = frozenset(
    {
        grpc.StatusCode.INVALID_ARGUMENT,
        grpc.StatusCode.PERMISSION_DENIED,
        grpc.StatusCode.UNAUTHENTICATED,
        grpc.StatusCode.FAILED_PRECONDITION,
        grpc.StatusCode.ABORTED,
        grpc.StatusCode.ALREADY_EXISTS,
        grpc.StatusCode.NOT_FOUND,
    }
)


def _rpc_error_result(point_id: str, exc: grpc.aio.AioRpcError) -> ProtocolWriteResult:
    outcome = (
        WriteOutcome.CONFIRMED_FAILURE
        if exc.code() in _CONFIRMED_GATEWAY_REJECTIONS
        else WriteOutcome.UNKNOWN
    )
    return ProtocolWriteResult(point_id, outcome, exc.code().name)


class GatewaySimulationSession:
    """A command-aware write session; never exposes raw protocol writing."""

    def __init__(self, device_id: str, target: SimulationGatewayTarget) -> None:
        self._device_id = device_id
        self._target = target
        self._channel: grpc.aio.Channel | None = None
        self._client: gateway_rpc.IndustrialGatewayServiceAsyncStub | None = None
        self._metadata: tuple[tuple[str, str], ...] = ()

    async def connect(self) -> None:
        if self._client is not None:
            return
        validate_service_endpoint(self._target.endpoint)
        token = os.environ.get(self._target.token_env, "")
        if len(token) < 32 or not token.isascii() or any(not 33 <= ord(ch) <= 126 for ch in token):
            raise ValueError("simulation Gateway token is missing or invalid")
        channel = grpc.aio.insecure_channel(self._target.endpoint)
        try:
            await asyncio.wait_for(channel.channel_ready(), timeout=3.0)
        except BaseException:
            await channel.close()
            raise
        self._channel = channel
        self._metadata = (("authorization", f"Bearer {token}"),)
        self._client = gateway_rpc.IndustrialGatewayServiceStub(channel)

    def is_open(self) -> bool:
        return self._client is not None

    def capabilities(self) -> frozenset[ProtocolCapability]:
        return frozenset({ProtocolCapability.WRITE})

    async def write_one(self, write: ProtocolWrite) -> ProtocolWriteResult:
        raise RuntimeError("simulation writes require a durable command identity")

    async def write_many(self, writes: Sequence[ProtocolWrite]) -> tuple[ProtocolWriteResult, ...]:
        raise RuntimeError("simulation writes require per-command identities")

    async def write_authorized(
        self, command: AcceptedCommand, *, before_send: BeforeSend | None = None
    ) -> ProtocolWriteResult:
        """Return success only with confirmed APPLIED evidence, never on acceptance."""
        client = self._client
        if client is None or command.spec.device_id != self._device_id:
            raise RuntimeError("simulation session is not connected to the command device")
        spec = command.spec
        expiry = spec.expires_at or datetime.now(UTC) + timedelta(seconds=3)
        if expiry <= datetime.now(UTC):
            return ProtocolWriteResult(spec.point_id, WriteOutcome.CONFIRMED_FAILURE, "EXPIRED")
        # Gateway is the authority for its running configuration revision.
        try:
            gateway_info = await client.GetGateway(
                common_pb2.ObjectId(id=self._target.gateway_id),
                timeout=min(3.0, max(0.001, (expiry - datetime.now(UTC)).total_seconds())),
                metadata=self._metadata,
            )
        except grpc.aio.AioRpcError as exc:
            # GetGateway 只读，尚未发起写入，远端不会有可供结算的执行记录。
            return ProtocolWriteResult(
                spec.point_id, WriteOutcome.CONFIRMED_FAILURE, exc.code().name
            )
        revision = gateway_info.gateway.revision
        if not revision.strip():
            return ProtocolWriteResult(
                spec.point_id, WriteOutcome.CONFIRMED_FAILURE, "GATEWAY_NO_REVISION"
            )
        if expiry <= datetime.now(UTC):
            return ProtocolWriteResult(spec.point_id, WriteOutcome.CONFIRMED_FAILURE, "EXPIRED")
        if before_send is not None:
            await before_send()
        elif spec.operation_id or command.caller_id == "web_operator":
            return ProtocolWriteResult(
                spec.point_id, WriteOutcome.CONFIRMED_FAILURE, "POLICY_REQUIRED"
            )
        if expiry <= datetime.now(UTC):
            return ProtocolWriteResult(spec.point_id, WriteOutcome.CONFIRMED_FAILURE, "EXPIRED")
        timestamp = Timestamp()
        timestamp.FromDatetime(expiry)
        try:
            request = gateway.SimulationCommandRequest(
                gateway_id=self._target.gateway_id,
                device_id=spec.device_id,
                point_id=spec.point_id,
                value=encode_scalar(spec.value),
                request_id=command.command_id,
                expected_revision=revision,
                expires_at=timestamp,
            )
            # T22 记录交付尝试。RPC 失败保留错误，不伪造 T23 或执行结果。
            sent = datetime.now(UTC)
            begin = time.monotonic_ns()
            response = await client.ExecuteSimulationCommand(
                request,
                timeout=max(0.001, (expiry - datetime.now(UTC)).total_seconds()),
                metadata=self._metadata,
            )
        except grpc.aio.AioRpcError as exc:
            if archive := timing_sink("COMMANDER"):
                at = int(sent.timestamp()) * 10**9 + sent.microsecond * 1000
                archive.timing(
                    device=spec.device_id,
                    signal="gateway_rpc",
                    at=at,
                    revision=revision,
                    command=command.command_id,
                    request=command.request_id,
                    detail={
                        "T22": str(at),
                        "rpc_error": exc.code().name,
                        "duration_ns": time.monotonic_ns() - begin,
                    },
                    abnormal=True,
                )
            # Deterministic Gateway rejections are failures; I/O stays UNKNOWN.
            return _rpc_error_result(spec.point_id, exc)
        if archive := timing_sink("COMMANDER"):
            end = time.time_ns()
            at = int(sent.timestamp()) * 10**9 + sent.microsecond * 1000
            archive.timing(
                device=spec.device_id,
                signal="gateway_rpc",
                at=at,
                revision=revision,
                command=command.command_id,
                request=command.request_id,
                detail={
                    "T22": str(at),
                    "T23": str(end),
                    "duration_ns": time.monotonic_ns() - begin,
                    "execution_id": response.execution_id,
                    "state": response.state,
                },
            )
        if response.request_id != command.command_id:
            return ProtocolWriteResult(
                spec.point_id, WriteOutcome.UNKNOWN, "SIMULATION_REQUEST_ID_MISMATCH"
            )
        expected = expected_execution(command.command_id, self._target.gateway_id)
        if expected and response.execution_id != expected:
            return ProtocolWriteResult(
                spec.point_id, WriteOutcome.UNKNOWN, "SIMULATION_EXECUTION_ID_MISMATCH"
            )
        if not response.accepted and response.state == "REJECTED":
            return ProtocolWriteResult(
                spec.point_id, WriteOutcome.CONFIRMED_FAILURE, response.error_code
            )
        if not response.accepted or response.state == "UNKNOWN":
            return ProtocolWriteResult(
                spec.point_id, WriteOutcome.UNKNOWN, response.error_code or response.state
            )

        execution_id = response.execution_id
        if not execution_id.strip():
            return ProtocolWriteResult(
                spec.point_id, WriteOutcome.UNKNOWN, "SIMULATION_EXECUTION_ID_MISSING"
            )

        def confirmed_handoff(
            point: str, outcome: WriteOutcome, message: str | None = None
        ) -> ProtocolWriteResult:
            return ProtocolWriteResult(point, outcome, message, dispatched_at=sent)

        # Acceptance reserves a future model step; poll only for execution proof.
        # Query failure is ambiguous. Never resubmit with a new request identity.
        while response.state in {"ACCEPTED", "PENDING"}:
            remaining = (expiry - datetime.now(UTC)).total_seconds()
            if remaining <= 0:
                return confirmed_handoff(
                    spec.point_id, WriteOutcome.UNKNOWN, "EXECUTION_CONFIRMATION_TIMEOUT"
                )
            await asyncio.sleep(min(0.05, remaining))
            remaining = (expiry - datetime.now(UTC)).total_seconds()
            if remaining <= 0:
                return confirmed_handoff(
                    spec.point_id, WriteOutcome.UNKNOWN, "EXECUTION_CONFIRMATION_TIMEOUT"
                )
            try:
                response = await client.GetSimulationExecutionResult(
                    gateway.SimulationExecutionQuery(
                        gateway_id=self._target.gateway_id,
                        request_id=command.command_id,
                    ),
                    timeout=remaining,
                    metadata=self._metadata,
                )
            except grpc.aio.AioRpcError as exc:
                # Once accepted, a query failure cannot prove command rejection.
                message = (
                    "EXECUTION_CONFIRMATION_TIMEOUT"
                    if exc.code() == grpc.StatusCode.DEADLINE_EXCEEDED
                    and datetime.now(UTC) >= expiry
                    else exc.code().name
                )
                return confirmed_handoff(spec.point_id, WriteOutcome.UNKNOWN, message)
            if response.request_id != command.command_id:
                return confirmed_handoff(
                    spec.point_id, WriteOutcome.UNKNOWN, "SIMULATION_REQUEST_ID_MISMATCH"
                )
            if response.execution_id != execution_id:
                return confirmed_handoff(
                    spec.point_id, WriteOutcome.UNKNOWN, "SIMULATION_EXECUTION_ID_MISMATCH"
                )
        if response.accepted and response.state == "APPLIED":
            return confirmed_handoff(spec.point_id, WriteOutcome.CONFIRMED_SUCCESS)
        if not response.accepted and response.state == "REJECTED":
            return confirmed_handoff(
                spec.point_id, WriteOutcome.CONFIRMED_FAILURE, response.error_code
            )
        return confirmed_handoff(
            spec.point_id, WriteOutcome.UNKNOWN, response.error_code or response.state
        )

    async def write_settled(self, command_id: str) -> bool:
        """只查询原命令。接收、未找到、超时均不能排除模型稍后执行。"""
        if self._client is None:
            return False
        response = await self._client.GetSimulationExecutionResult(
            gateway.SimulationExecutionQuery(
                gateway_id=self._target.gateway_id, request_id=command_id
            ),
            timeout=3.0,
            metadata=self._metadata,
        )
        expected = expected_execution(command_id, self._target.gateway_id)
        if expected is None or response.execution_id != expected:
            return False
        return response.request_id == command_id and (
            (
                response.accepted
                and response.state == "APPLIED"
                and bool(response.execution_id.strip())
            )
            or (not response.accepted and response.state == "REJECTED")
        )

    async def close(self) -> None:
        channel, self._channel = self._channel, None
        self._client = None
        self._metadata = ()
        if channel is not None:
            await channel.close()
