"""gRPC transport adapter for Data Generator Gateway variable output."""

from __future__ import annotations

import math
from collections import OrderedDict
from functools import lru_cache

import grpc

from contracts import common_pb2, industrial_gateway_pb2
from contracts import industrial_gateway_pb2_grpc as gateway_rpc
from contracts.scalar_codec import encode_scalar
from data_generator.application.ports.gateway_rpc import (
    Columns,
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


@lru_cache(maxsize=4096)
def _success(variable_id: str) -> GatewayVariableResult:
    """仅复用本次已确认成功的不可变空诊断对象，不缓存执行结论。"""
    return GatewayVariableResult(variable_id, True, "", "")


class _NumericRequest:
    """仅在 RPC 结算后归还。租约、点名或顺序变化时重新构造。"""

    def __init__(self, gateway_id: str, token: str, names: tuple[str, ...]) -> None:
        self.request = industrial_gateway_pb2.UpdateVariablesRequest(
            gateway_id=gateway_id, lease_token=token
        )
        self.fields: tuple[common_pb2.ScalarValue, ...] = tuple(
            self.request.values.add(variable_id=name).value for name in names
        )
        self.names = names
        expected = industrial_gateway_pb2.UpdateVariablesResponse()
        for name in names:
            expected.results.add(variable_id=name, success=True)
        self.expected = expected.SerializeToString()
        self.success = tuple(_success(name) for name in names)


class GatewayRpcClient:
    """Own exactly one authenticated Channel per explicitly configured endpoint."""

    def __init__(self, token_env: str) -> None:
        self._idle: OrderedDict[tuple[str, str], _NumericRequest] = OrderedDict()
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
        if reply.accepted and action == "RELEASE":
            self._idle.pop((endpoint, gateway_id), None)
        return GatewayLease(reply.accepted, reply.lease_token, reply.error_code)

    async def update(
        self,
        endpoint: str,
        gateway_id: str,
        token: str,
        values: tuple[tuple[str, Scalar], ...] | Columns,
        timeout: float,
    ) -> tuple[GatewayVariableResult, ...]:
        key = (endpoint, gateway_id)
        template = self._idle.pop(key, None)
        if isinstance(values, Columns) and all(
            type(v) in (float, int, bool) for v in values.values
        ):
            names = values.names
            if template is None or template.names != names or template.request.lease_token != token:
                template = _NumericRequest(gateway_id, token, names)
            request = template.request
            for slot, number in zip(template.fields, values.values, strict=True):
                if type(number) is float:
                    if not math.isfinite(number):
                        raise ValueError("scalar float must be finite")
                    slot.double_value = number
                elif type(number) is bool:
                    slot.bool_value = number
                elif type(number) is int and -(2**63) <= number < 2**63:
                    slot.sint64_value = number
                else:
                    slot.CopyFrom(encode_scalar(number))
        else:
            template = None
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
        if template is not None:
            if len(self._idle) >= 384:
                self._idle.popitem(last=False)
            self._idle[key] = template
            if result.SerializeToString() == template.expected:
                return template.success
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
        self._idle.clear()
