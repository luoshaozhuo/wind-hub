"""FIND-S: read-only dependency preflight must precede Sink I/O ownership."""

from __future__ import annotations

import pytest

from contracts import configuration_pb2 as config_pb
from core.infrastructure.runtime_config import CurrentRuntimeConfig
from sink_service.infrastructure.worker_process import (
    _preflight_dependencies,
    _preflight_kafka_topics,
)
from tests.sink_service.test_worker_process_ipc import _sink_config

pytestmark = [pytest.mark.module, pytest.mark.reliability]


def _enabled_reliable_config() -> bytes:
    cfg = _sink_config()
    cfg.sink.targets[1].enabled = True
    cfg.sink.deliveries[1].point_group = "group-a"
    cfg.sink.deliveries[1].effective_enabled = True
    for column, value in (
        ("bootstrap_servers", '["127.0.0.1:19092"]'),
        ("topic", "windhub-history"),
    ):
        field = cfg.sink.targets[1].target_parameters.add()
        field.column = column
        field.value.string_value = value
    return cfg.SerializeToString(deterministic=True)


async def _ready_kafka(*_args: object) -> None:
    return


class _JetStream:
    def __init__(self, failures: int) -> None:
        self.failures = failures
        self.queries: list[str] = []

    async def stream_info(self, name: str) -> object:
        self.queries.append(name)
        if self.failures > 0:
            self.failures -= 1
            raise RuntimeError("stream not found")
        return object()


class _Connection:
    def __init__(self, jetstream: _JetStream) -> None:
        self._jetstream = jetstream
        self.closed = False

    def jetstream(self) -> _JetStream:
        return self._jetstream

    async def close(self) -> None:
        self.closed = True


async def test_reliable_preflight_retries_missing_stream_without_target_io(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stream = _JetStream(failures=1)
    clients: list[_Connection] = []

    async def connect(**kwargs: object) -> _Connection:
        assert kwargs["allow_reconnect"] is False
        client = _Connection(stream)
        clients.append(client)
        return client

    monkeypatch.setattr("sink_service.infrastructure.worker_process.nats.connect", connect)
    monkeypatch.setattr(
        "sink_service.infrastructure.worker_process._preflight_kafka_topics", _ready_kafka
    )
    await _preflight_dependencies(
        "reliable",
        _enabled_reliable_config(),
        "a" * 64,
        (),
    )
    assert stream.queries == ["WH_HIST", "WH_HIST", "WH_HIST_DLQ"]
    assert len(clients) == 2
    assert all(client.closed for client in clients)


async def test_no_active_reliable_tasks_skip_network_preflight(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    async def forbidden(**kwargs: object) -> None:
        calls.append(str(kwargs))
        raise AssertionError("network must not be touched")

    monkeypatch.setattr("sink_service.infrastructure.worker_process.nats.connect", forbidden)
    await _preflight_dependencies(
        "reliable",
        _enabled_reliable_config(),
        "a" * 64,
        ("delivery-rel",),
    )
    await _preflight_dependencies(
        "realtime",
        _enabled_reliable_config(),
        "a" * 64,
        (),
    )
    assert not calls


@pytest.mark.slow
async def test_missing_stream_fails_before_worker_activation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stream = _JetStream(failures=10_000)
    clients: list[_Connection] = []

    async def connect(**_kwargs: object) -> _Connection:
        client = _Connection(stream)
        clients.append(client)
        return client

    monkeypatch.setattr("sink_service.infrastructure.worker_process.nats.connect", connect)
    monkeypatch.setattr(
        "sink_service.infrastructure.worker_process._preflight_kafka_topics", _ready_kafka
    )
    with pytest.raises(RuntimeError, match="preflight timed out"):
        await _preflight_dependencies("reliable", _enabled_reliable_config(), "a" * 64, ())
    assert clients
    assert all(client.closed for client in clients)


async def test_kafka_preflight_reads_topic_metadata_without_producer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from aiokafka import admin as kafka_admin

    clients: list[object] = []

    class _Admin:
        def __init__(self, **kwargs: object) -> None:
            assert kwargs["bootstrap_servers"] == ["127.0.0.1:19092"]
            clients.append(self)
            self.closed = False

        async def start(self) -> None:
            return

        async def list_topics(self) -> list[str]:
            return ["windhub-history"]

        async def close(self) -> None:
            self.closed = True

    monkeypatch.setattr(kafka_admin, "AIOKafkaAdminClient", _Admin)
    config = config_pb.ServiceRuntimeConfigResponse.FromString(_enabled_reliable_config())
    source = CurrentRuntimeConfig(config_hash="a" * 64, config=config)
    await _preflight_kafka_topics(source, ())
    assert len(clients) == 1
    assert all(client.closed for client in clients)


async def test_kafka_preflight_rejects_missing_topic(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from aiokafka import admin as kafka_admin

    class _Admin:
        def __init__(self, **_kwargs: object) -> None:
            return

        async def start(self) -> None:
            return

        async def list_topics(self) -> list[str]:
            return []

        async def close(self) -> None:
            return

    monkeypatch.setattr(kafka_admin, "AIOKafkaAdminClient", _Admin)
    config = config_pb.ServiceRuntimeConfigResponse.FromString(_enabled_reliable_config())
    source = CurrentRuntimeConfig(config_hash="a" * 64, config=config)
    with pytest.raises(RuntimeError, match="Kafka topics unavailable"):
        await _preflight_kafka_topics(source, ())


async def test_late_kafka_topic_is_retried_before_prepared(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stream = _JetStream(failures=0)
    checks = 0

    async def connect(**_kwargs: object) -> _Connection:
        return _Connection(stream)

    async def kafka_check(*_args: object) -> None:
        nonlocal checks
        checks += 1
        if checks == 1:
            raise RuntimeError("Kafka topics unavailable")

    monkeypatch.setattr("sink_service.infrastructure.worker_process.nats.connect", connect)
    monkeypatch.setattr(
        "sink_service.infrastructure.worker_process._preflight_kafka_topics",
        kafka_check,
    )
    await _preflight_dependencies("reliable", _enabled_reliable_config(), "a" * 64, ())
    assert checks == 2
    assert stream.queries == ["WH_HIST", "WH_HIST_DLQ"] * 2


@pytest.mark.asyncio
async def test_gateway_application_ready_before_claim(monkeypatch: pytest.MonkeyPatch) -> None:
    import asyncio

    import grpc

    from contracts import industrial_gateway_pb2 as gateway
    from contracts import industrial_gateway_pb2_grpc as rpc
    from sink_service.infrastructure.worker_process import _gateway_ready

    calls = []

    class ReadOnly(rpc.IndustrialGatewayServiceServicer):
        async def GetGateway(self, request, context):  # noqa: N802
            calls.append(request.id)
            assert dict(context.invocation_metadata())["authorization"] == "Bearer " + "x" * 32
            return gateway.GetGatewayResponse(
                gateway=gateway.Gateway(
                    gateway_id=request.id,
                    actual_state="STARTING" if len(calls) == 1 else "RUNNING",
                    revision="r1",
                )
            )

    monkeypatch.setenv("WIND_HUB_GATEWAY_SINK_TOKEN", "x" * 32)
    server = grpc.aio.server()
    rpc.add_IndustrialGatewayServiceServicer_to_server(ReadOnly(), server)
    port = server.add_insecure_port("127.0.0.1:0")
    await server.start()
    try:
        await asyncio.wait_for(_gateway_ready("127.0.0.1", port, "target"), 3)
        assert calls == ["target", "target"]
    finally:
        await server.stop(0)
