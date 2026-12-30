"""gRPC transport adapter for Data Generator Gateway variable output."""

from __future__ import annotations

from functools import lru_cache

import grpc

from contracts import industrial_gateway_pb2
from contracts import industrial_gateway_pb2_grpc as gateway_rpc
from contracts.scalar_codec import encode_scalar
from data_generator.application.ports.gateway_rpc import (
    GatewayCallError,
    GatewayLease,
    GatewayVariable,
    GatewayVariableResult,
    VariablePage,
)
from data_generator.domain.model import Scalar
from data_generator.infrastructure.gateway_auth import (
    create_gateway_channel,
    gateway_metadata,
)


@lru_cache
def _success(variable_id: str) -> GatewayVariableResult:
    """仅复用本次已确认成功的不可变空诊断对象，不缓存执行结论。"""
    return GatewayVariableResult(variable_id, True, "", "")


class GatewayRpcClient:
    """Own exactly one authenticated Channel per explicitly configured endpoint."""

    def __init__(self, token_env: str) -> None:
        self._metadata = gateway_metadata(token_env)
        self._channels: dict[
            str, tuple[grpc.aio.Channel, gateway_rpc.IndustrialGatewayServiceAsyncStub]
        ] = {}

    def _stub(self, endpoint: str) -> gateway_rpc.IndustrialGatewayServiceAsyncStub:
        if endpoint not in self._channels:
            channel = create_gateway_channel(endpoint)
            stub = gateway_rpc.IndustrialGatewayServiceStub(channel)
            self._channels[endpoint] = (channel, stub)
        return self._channels[endpoint][1]

    @staticmethod
    def _error(exc: grpc.RpcError) -> GatewayCallError:
        code = exc.code()
        return GatewayCallError(code.name if isinstance(code, grpc.StatusCode) else str(code))

    async def list_variables(
        self, endpoint: str, gateway_id: str, page_token: str, timeout: float
    ) -> VariablePage:
        try:
            result = await self._stub(endpoint).ListVariables(
                industrial_gateway_pb2.ListVariablesRequest(
                    gateway_id=gateway_id,
                    page_token=page_token,
                    page_size=1000,
                ),
                timeout=timeout,
                metadata=self._metadata,
            )
        except grpc.RpcError as exc:
            raise self._error(exc) from exc
        return VariablePage(
            tuple(
                GatewayVariable(item.variable_id, item.data_type, item.writable)
                for item in result.variables
            ),
            result.next_page_token,
        )

    async def claim(
        self,
        endpoint: str,
        gateway_id: str,
        owner_id: str,
        names: tuple[str, ...],
        action: str,
        token: str,
        lease_ms: int,
        timeout: float,
    ) -> GatewayLease:
        try:
            reply = await self._stub(endpoint).ClaimTargets(
                industrial_gateway_pb2.ClaimTargetsRequest(
                    gateway_id=gateway_id,
                    owner_id=owner_id,
                    variable_ids=names,
                    action=action,
                    lease_token=token,
                    lease_ms=lease_ms,
                ),
                timeout=timeout,
                metadata=self._metadata,
            )
        except grpc.RpcError as exc:
            raise self._error(exc) from exc
        return GatewayLease(reply.accepted, reply.lease_token, reply.error_code)

    async def update(
        self,
        endpoint: str,
        gateway_id: str,
        token: str,
        values: tuple[tuple[str, Scalar], ...],
        timeout: float,
    ) -> tuple[GatewayVariableResult, ...]:
        request = industrial_gateway_pb2.UpdateVariablesRequest(
            gateway_id=gateway_id, lease_token=token
        )
        for variable_id, value in values:
            request.values.add(variable_id=variable_id, value=encode_scalar(value))
        try:
            result = await self._stub(endpoint).UpdateVariables(
                request,
                timeout=timeout,
                metadata=self._metadata,
            )
        except grpc.RpcError as exc:
            raise self._error(exc) from exc
        return tuple(
            _success(item.variable_id)
            if item.success and not item.error_code and not item.message
            else GatewayVariableResult(
                item.variable_id, item.success, item.error_code, item.message
            )
            for item in result.results
        )

    async def close(self) -> None:
        for channel, _ in self._channels.values():
            await channel.close()
        self._channels.clear()
