"""Fail-closed, scoped Bearer authorization for host-owned aio gRPC services."""

from __future__ import annotations

import hmac
import os
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping
from typing import Any, Never, cast

import grpc

_COMMON_READ = frozenset(
    {
        "GetServiceInfo",
        "GetServiceStatus",
        "GetCapabilities",
        "GetMetrics",
        "GetEvents",
        "Diagnose",
        "GetConfig",
        "Watch",
    }
)


async def inactive_rpc(
    self: object, request: object, context: grpc.aio.ServicerContext[Any, Any]
) -> Never:
    """未启用的接口不发布能力，也不能转入已有业务路径。"""
    await context.abort(grpc.StatusCode.UNIMPLEMENTED, "RPC not enabled on this instance")
    raise AssertionError("abort must terminate RPC")


async def inactive_stream(
    self: object, request: object, context: grpc.aio.ServicerContext[Any, Any]
) -> AsyncIterator[Never]:
    """使用异步生成器注册响应流，首帧之前即中止，不能把未启用的流误判为空文件。"""
    yield await inactive_rpc(self, request, context)


def method_scopes(business_service: str, read: set[str], control: set[str]) -> dict[str, str]:
    """Whitelist each registered Common and business RPC explicitly."""
    common = {f"/windhub.common.v1.CommonService/{name}": "query" for name in _COMMON_READ}
    common["/windhub.common.v1.CommonService/ReloadConfig"] = "config"
    for name in read:
        common[f"/{business_service}/{name}"] = "query"
    for name in control:
        common[f"/{business_service}/{name}"] = "control"
    return common


def load_role_tokens(prefix: str, roles: tuple[str, ...]) -> dict[str, frozenset[str]]:
    """Fail closed if any independent deployment role token is absent or reused."""
    tokens: dict[str, frozenset[str]] = {}
    for role in roles:
        env_name = f"WIND_HUB_{prefix}_{role.upper()}_TOKEN"
        secret = os.environ.get(env_name, "")
        if (
            len(secret) < 32
            or not secret.isascii()
            or any(not 33 <= ord(ch) <= 126 for ch in secret)
        ):
            raise ValueError(f"{env_name} requires a strong printable Bearer token")
        if any(hmac.compare_digest(secret, token) for token in tokens):
            raise ValueError(f"{prefix} management role tokens must differ")
        tokens[secret] = frozenset({role})
    return tokens


class ScopedBearerInterceptor(grpc.aio.ServerInterceptor):
    """Authenticate each unary call and each emitted stream frame.

    A managed role map supports explicit in-process revocation and rotation.
    Never treat self-declared identity or request payload as the access grant.
    """

    def __init__(
        self,
        identities: Mapping[str, frozenset[str]],
        methods: Mapping[str, str],
    ) -> None:
        if not identities or not methods:
            raise ValueError("management identities and RPC scopes are required")
        self._identities = dict(identities)
        self._methods = dict(methods)

    def replace_identities(self, identities: Mapping[str, frozenset[str]]) -> None:
        """Replace active grants atomically; streams recheck on every frame."""
        if not identities:
            raise ValueError("cannot remove all configured management identities")
        self._identities = dict(identities)

    async def intercept_service(
        self,
        continuation: Callable[
            [grpc.HandlerCallDetails],
            Awaitable[grpc.RpcMethodHandler[Any, Any] | None],
        ],
        handler_call_details: grpc.HandlerCallDetails,
    ) -> grpc.RpcMethodHandler[Any, Any] | None:
        handler = await continuation(handler_call_details)
        if handler is None:
            return None
        required = self._methods.get(handler_call_details.method, "")

        async def authorize(context: grpc.aio.ServicerContext[Any, Any]) -> None:
            if not required:
                await context.abort(grpc.StatusCode.PERMISSION_DENIED, "unknown RPC scope")
                raise RuntimeError("unreachable")
            supplied = [
                value
                for key, value in (context.invocation_metadata() or ())
                if key.lower() == "authorization"
            ]
            if len(supplied) != 1 or not isinstance(supplied[0], str):
                await context.abort(grpc.StatusCode.UNAUTHENTICATED, "one Bearer token required")
                raise RuntimeError("unreachable")
            bearer = supplied[0]
            token = bearer[7:] if bearer.startswith("Bearer ") else ""
            grants: frozenset[str] | None = None
            if token:
                for candidate, candidate_grants in self._identities.items():
                    if hmac.compare_digest(candidate, token):
                        grants = candidate_grants
            if grants is None:
                await context.abort(grpc.StatusCode.UNAUTHENTICATED, "invalid Bearer token")
                raise RuntimeError("unreachable")
            if required not in grants:
                await context.abort(grpc.StatusCode.PERMISSION_DENIED, "insufficient RPC scope")
                raise RuntimeError("unreachable")

        unary = handler.unary_unary
        if unary is not None:

            async def checked_unary(
                request: Any,
                context: grpc.aio.ServicerContext[Any, Any],
            ) -> Any:
                await authorize(context)
                return await unary(request, cast(grpc.ServicerContext, context))

            return grpc.unary_unary_rpc_method_handler(
                checked_unary,
                request_deserializer=handler.request_deserializer,
                response_serializer=handler.response_serializer,
            )
        stream = handler.unary_stream
        if stream is not None:

            async def checked_stream(
                request: Any,
                context: grpc.aio.ServicerContext[Any, Any],
            ) -> AsyncIterator[Any]:
                await authorize(context)
                items = stream(request, cast(grpc.ServicerContext, context))
                async for item in cast(AsyncIterator[Any], items):
                    await authorize(context)
                    yield item

            return grpc.unary_stream_rpc_method_handler(
                checked_stream,
                request_deserializer=handler.request_deserializer,
                response_serializer=handler.response_serializer,
            )
        raise ValueError("unsupported management RPC streaming shape")
