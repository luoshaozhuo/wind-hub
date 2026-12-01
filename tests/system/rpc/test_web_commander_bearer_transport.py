"""Web Commander transport must match loopback + Bearer, not legacy mTLS."""

from __future__ import annotations

import grpc
import pytest

from web_server.adapter.outbound.grpc.commander import CommanderGrpcClient


@pytest.mark.asyncio
async def test_commander_client_injects_bearer_into_real_loopback_rpc(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = "web-commander-" + "a" * 40
    monkeypatch.setenv("WIND_HUB_COMMANDER_TOKEN", token)
    observed: list[str] = []

    async def ping(data: bytes, context: grpc.aio.ServicerContext) -> bytes:
        observed.extend(
            value for key, value in context.invocation_metadata() if key == "authorization"
        )
        return data

    server = grpc.aio.server()
    server.add_generic_rpc_handlers(
        (
            grpc.method_handlers_generic_handler(
                "test.Auth",
                {
                    "Ping": grpc.unary_unary_rpc_method_handler(
                        ping,
                        request_deserializer=lambda data: data,
                        response_serializer=lambda data: data,
                    )
                },
            ),
        )
    )
    port = server.add_insecure_port("127.0.0.1:0")
    assert port > 0
    await server.start()
    client = CommanderGrpcClient(f"127.0.0.1:{port}")
    try:
        call = client._channel.unary_unary(
            "/test.Auth/Ping",
            request_serializer=lambda data: data,
            response_deserializer=lambda data: data,
        )
        assert await call(b"probe", timeout=3) == b"probe"
        assert observed == [f"Bearer {token}"]
    finally:
        await client.close()
        await server.stop(grace=0)


def test_commander_client_refuses_missing_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("WIND_HUB_COMMANDER_TOKEN", raising=False)
    with pytest.raises(RuntimeError, match="Bearer"):
        CommanderGrpcClient("127.0.0.1:12345")


@pytest.mark.asyncio
async def test_request_id_is_propagated_alongside_bearer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Request-ID 与 Bearer 同时保持传递：服务端观察到两份 metadata。"""
    from web_server.infra.correlation import REQUEST_ID_HEADER, request_id_var

    token = "web-commander-" + "b" * 40
    monkeypatch.setenv("WIND_HUB_COMMANDER_TOKEN", token)
    observed: dict[str, str] = {}

    async def ping(data: bytes, context: grpc.aio.ServicerContext) -> bytes:
        for key, value in context.invocation_metadata():
            if key in ("authorization", REQUEST_ID_HEADER):
                observed[key] = value
        return data

    server = grpc.aio.server()
    server.add_generic_rpc_handlers(
        (
            grpc.method_handlers_generic_handler(
                "test.Auth",
                {
                    "Ping": grpc.unary_unary_rpc_method_handler(
                        ping,
                        request_deserializer=lambda data: data,
                        response_serializer=lambda data: data,
                    )
                },
            ),
        ),
    )
    port = server.add_insecure_port("127.0.0.1:0")
    assert port > 0
    await server.start()
    client = CommanderGrpcClient(f"127.0.0.1:{port}")
    context_token = request_id_var.set("trace-d6r4-0001")
    try:
        call = client._channel.unary_unary(
            "/test.Auth/Ping",
            request_serializer=lambda data: data,
            response_deserializer=lambda data: data,
        )
        assert await call(b"probe", timeout=3) == b"probe"
        assert observed["authorization"] == f"Bearer {token}"
        assert observed[REQUEST_ID_HEADER] == "trace-d6r4-0001"
    finally:
        request_id_var.reset(context_token)
        await client.close()
        await server.stop(grace=0)


def test_commander_client_refuses_remote_plaintext(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("WIND_HUB_COMMANDER_TOKEN", "a" * 40)
    with pytest.raises(ValueError, match="loopback"):
        CommanderGrpcClient("192.0.2.5:12345")
