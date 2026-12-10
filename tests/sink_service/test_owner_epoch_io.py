"""Unit proof: stale owner epoch is rejected before Sink Kafka physical admission."""

from __future__ import annotations

import pytest

from core.infrastructure.owner_epoch import OwnerEpochError
from sink_service.infrastructure.adapters.outbound.realtime_adapters import KafkaOutput

pytestmark = [pytest.mark.module, pytest.mark.functional, pytest.mark.safety]


class RejectedGuard:
    checked = 0
    closed = 0

    async def open(self) -> None:
        self.checked += 1
        raise OwnerEpochError("stale Kafka writer")

    async def require(self) -> None:
        self.checked += 1
        raise OwnerEpochError("stale Kafka writer")

    async def close(self) -> None:
        self.closed += 1


@pytest.mark.asyncio
async def test_stale_owner_cannot_open_kafka_producer() -> None:
    writer = KafkaOutput(servers=["broker:9092"], topic="history", timeout_ms=3000)
    guard = RejectedGuard()
    writer._owner_guard = guard
    with pytest.raises(OwnerEpochError, match="stale Kafka writer"):
        await writer.open()
    assert guard.checked == 1
    assert writer._producer is None


@pytest.mark.asyncio
async def test_stale_owner_cannot_enqueue_kafka_record() -> None:
    writer = KafkaOutput(servers=["broker:9092"], topic="history", timeout_ms=3000)
    guard = RejectedGuard()
    writer._owner_guard = guard
    with pytest.raises(OwnerEpochError, match="stale Kafka writer"):
        await writer.write_encoded_batch((b"payload",), key=b"device", stripe=0)
    assert guard.checked == 1
    assert writer._producer is None


@pytest.mark.asyncio
async def test_producer_start_failure_releases_owner_guard(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import sink_service.infrastructure.adapters.outbound.realtime_adapters as adapters

    class Guard:
        opened = False
        closed = False

        async def open(self) -> None:
            self.opened = True

        async def require(self) -> None:
            return None

        async def close(self) -> None:
            self.closed = True

    class Producer:
        def __init__(self, **_kwargs: object) -> None:
            pass

        async def start(self) -> None:
            raise RuntimeError("broker refused connection")

        async def stop(self) -> None:
            return None

    class Module:
        AIOKafkaProducer = Producer

    monkeypatch.setattr(adapters, "import_module", lambda _name: Module)
    writer = KafkaOutput(servers=["broker:9092"], topic="history", timeout_ms=3000)
    guard = Guard()
    writer._owner_guard = guard
    with pytest.raises(RuntimeError, match="broker refused"):
        await writer.open()
    assert guard.opened and guard.closed
