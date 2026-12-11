"""FIND-S: read-only dependency preflight must precede Sink I/O ownership."""

from __future__ import annotations

import pytest

from sink_service.infrastructure.worker_process import _preflight_dependencies
from tests.sink_service.test_worker_process_ipc import _sink_config

pytestmark = [pytest.mark.module, pytest.mark.reliability]



def _enabled_reliable_config() -> bytes:
    cfg = _sink_config()
    cfg.sink.targets[1].enabled = True
    cfg.sink.deliveries[1].point_group = "group-a"
    cfg.sink.deliveries[1].effective_enabled = True
    return cfg.SerializeToString(deterministic=True)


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
    with pytest.raises(RuntimeError, match="preflight timed out"):
        await _preflight_dependencies("reliable", _enabled_reliable_config(), "a" * 64, ())
    assert clients
    assert all(client.closed for client in clients)
