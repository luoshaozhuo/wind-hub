"""KafkaOutput device-lock stripe concurrency semantics (unit, fake producer).

Covers design §6.3.3: the same device stripe serializes while distinct
partitions overlap; a hash collision only reduces parallelism; a mid-batch failure still
awaits the in-flight confirmation (no orphan future); close/reopen leaves no
pending confirmation and unopened writes fail closed.

The durable Kafka boundary is ``write_encoded_batch`` (one pre-encoded record
batch per device key/stripe); the fake producer implements the batch-builder
API the production adapter drives.
"""

from __future__ import annotations

import asyncio
from collections import OrderedDict
from datetime import UTC, datetime
from typing import Any
from zlib import crc32

import aiokafka
import pytest

from contracts.sample_batch import SampleBatch, SampleItem
from sink_service.application.delivery_point import project_cycle
from sink_service.infrastructure.adapters.outbound.kafka_wire import (
    encode_kafka_wide,
)
from sink_service.infrastructure.adapters.outbound.realtime_adapters import (
    KafkaOutput,
)

pytestmark = [pytest.mark.module, pytest.mark.reliability, pytest.mark.mock_service]

FARM = "farm-a"
COLLECTOR = "collector-1"
# 合成语义身份：线协议只接受内容哈希 ID，不使用已退役的版本字符串。
POINT_TABLE = "pt_" + "a" * 64
DEVICE_CONFIG = "dev_" + "b" * 64
TOPIC = "qa-topic"
STRIPES = 128


class _Cluster:
    def __init__(self) -> None:
        self.listeners: list[Any] = []

    def add_listener(self, listener: Any) -> None:
        self.listeners.append(listener)

    def remove_listener(self, listener: Any) -> None:
        self.listeners.remove(listener)


class _Client:
    def __init__(self) -> None:
        self.cluster = _Cluster()

    async def _wait_on_metadata(self, topic: str) -> set[int]:
        return {0, 1, 2}


class _BatchBuilder:
    def __init__(self) -> None:
        self.records: list[tuple[bytes, bytes]] = []
        self.closed = False

    def append(self, *, key: bytes, value: bytes, timestamp: Any) -> object:
        self.records.append((key, value))
        return object()  # truthy: record accepted into the current batch

    def close(self) -> None:
        self.closed = True


class _Future:
    def __init__(self) -> None:
        self.awaited = 0
        self._event = asyncio.Event()

    def set_result(self) -> None:
        self._event.set()

    def __await__(self) -> Any:
        self.awaited += 1
        yield from self._event.wait().__await__()


class _BatchProducer:
    """Gated batch producer tracking in-flight send_batch calls per stripe."""

    def __init__(
        self,
        *,
        gate: asyncio.Event | None = None,
        fail_after: int | None = None,
    ) -> None:
        self.client = _Client()
        self.gate = gate
        self.fail_after = fail_after
        self.inflight = 0
        self.max_inflight = 0
        self.send_order: list[str] = []
        self.futures: list[_Future] = []
        self._sends = 0
        self.stopped = False
        self.partitions: dict[bytes, int] = {}

    async def start(self) -> None:
        return None

    async def stop(self) -> None:
        self.stopped = True

    async def _wait_on_metadata(self, topic: str) -> set[int]:
        return {0, 1, 2}

    def _partition(
        self,
        topic: str,
        partition: Any,
        key: bytes,
        value: Any,
        serialized_key: bytes,
        serialized_value: Any,
    ) -> int:
        return self.partitions.get(serialized_key, 0)

    def create_batch(self) -> _BatchBuilder:
        return _BatchBuilder()

    async def send_batch(self, builder: _BatchBuilder, topic: str, partition: Any) -> _Future:
        assert all(key is None for key, _ in builder.records)
        device = ("DEV-A", "DEV-B")[partition]
        self._sends += 1
        if self.fail_after is not None and self._sends > self.fail_after:
            raise RuntimeError("produce refused")
        future = _Future()
        self.futures.append(future)
        self.send_order.append(device)
        self.inflight += 1
        self.max_inflight = max(self.max_inflight, self.inflight)
        try:
            if self.gate is not None:
                await self.gate.wait()
            future.set_result()
            return future
        finally:
            self.inflight -= 1


def _patch_producer(monkeypatch: pytest.MonkeyPatch, producer: _BatchProducer) -> None:
    monkeypatch.setattr(aiokafka, "AIOKafkaProducer", lambda **options: producer)


def _output() -> KafkaOutput:
    return KafkaOutput(servers=["127.0.0.1:9092"], topic=TOPIC, timeout_ms=10000)


def _encoded(device: str, count: int = 1) -> tuple[bytes, ...]:
    """Build independent complete device cycles for Kafka adapter fault tests."""
    now = datetime.now(UTC)
    records: list[bytes] = []
    for index in range(count):
        item = SampleItem(
            point_id="power",
            sample_id=f"s-{device}-{index}",
            value=float(index + 1),
            quality="good",
            sample_time=now,
        )
        batch = SampleBatch(
            batch_id=f"b-stripe-{index}",
            mode="reliable",
            wind_farm_id=FARM,
            collector_id=COLLECTOR,
            task_id="task-1",
            device_type="wind_turbine",
            device_id=device,
            point_table_id=POINT_TABLE,
            device_config_id=DEVICE_CONFIG,
            sample_time=now,
            publish_time=now,
            samples=(item,),
        )
        records.append(
            encode_kafka_wide(
                project_cycle(batch, batch.samples, "protocol"),
                delivery_id="history",
                device_index=0,
                device_config_id=DEVICE_CONFIG,
                physical_points=("power",),
                point_types={"power": "float64"},
            )
        )
    return tuple(records)


def _route(device: str) -> tuple[bytes, int]:
    key = (int(device == "DEV-B")).to_bytes(2, "big")
    return key, crc32(key) % STRIPES


def test_device_locks_are_bounded_stripes() -> None:
    output = _output()
    assert len(output._device_locks) == STRIPES  # noqa: SLF001
    assert all(isinstance(lock, asyncio.Lock) for lock in output._device_locks)  # noqa: SLF001


async def test_distinct_partitions_overlap_and_each_fully_settles(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    gate = asyncio.Event()
    producer = _BatchProducer(gate=gate)
    _patch_producer(monkeypatch, producer)
    output = _output()
    await output.open()
    try:
        key_a, stripe_a = _route("DEV-A")
        key_b, stripe_b = _route("DEV-B")
        producer.partitions[key_b] = 1
        task_a = asyncio.create_task(
            output.write_encoded_batch(_encoded("DEV-A", 3), key=key_a, stripe=stripe_a)
        )
        task_b = asyncio.create_task(
            output.write_encoded_batch(_encoded("DEV-B", 3), key=key_b, stripe=stripe_b)
        )
        for _ in range(40):
            await asyncio.sleep(0.005)
            if producer.max_inflight == 2:
                break
        assert producer.max_inflight == 2  # distinct partitions overlap
        gate.set()
        outcome_a, outcome_b = await asyncio.gather(task_a, task_b)
        # One batch confirmation settles all three encoded records.
        assert outcome_a.delivered == (0, 1, 2)
        assert outcome_b.delivered == (0, 1, 2)
        assert sorted(producer.send_order) == ["DEV-A", "DEV-B"]
        assert all(future.awaited == 1 for future in producer.futures)
    finally:
        await output.close()


async def test_stripe_hash_collision_serializes_without_corruption(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("tests.sink_service.kafka.test_kafka_device_stripes.crc32", lambda _key: 0)
    gate = asyncio.Event()
    producer = _BatchProducer(gate=gate)
    _patch_producer(monkeypatch, producer)
    output = _output()
    await output.open()
    try:
        key_a, stripe_a = _route("DEV-A")
        key_b, stripe_b = _route("DEV-B")
        task_a = asyncio.create_task(
            output.write_encoded_batch(_encoded("DEV-A"), key=key_a, stripe=stripe_a)
        )
        for _ in range(40):
            await asyncio.sleep(0.005)
            if producer.inflight == 1:
                break
        task_b = asyncio.create_task(
            output.write_encoded_batch(_encoded("DEV-B"), key=key_b, stripe=stripe_b)
        )
        await asyncio.sleep(0.05)
        assert producer.max_inflight == 1  # collision: parallelism degrades to 1
        gate.set()
        outcome_a, outcome_b = await asyncio.gather(task_a, task_b)
        assert outcome_a.delivered == (0,) and outcome_b.delivered == (0,)
        assert all(future.awaited == 1 for future in producer.futures)
    finally:
        await output.close()


async def test_send_failure_reports_error_without_false_success(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    producer = _BatchProducer(fail_after=1)
    _patch_producer(monkeypatch, producer)
    output = _output()
    await output.open()
    try:
        key, stripe = _route("DEV-A")
        first = await output.write_encoded_batch(_encoded("DEV-A"), key=key, stripe=stripe)
        assert first.delivered == (0,)
        # Second batch fails at enqueue; no success is fabricated.
        failed = await output.write_encoded_batch(_encoded("DEV-A"), key=key, stripe=stripe)
        assert failed.delivered == ()
        assert "not queued" in failed.error
    finally:
        await output.close()


async def test_close_reopen_leaves_no_unconfirmed_future(monkeypatch: pytest.MonkeyPatch) -> None:
    producers: list[_BatchProducer] = []
    monkeypatch.setattr(
        aiokafka,
        "AIOKafkaProducer",
        lambda **options: producers.append(_BatchProducer()) or producers[-1],
    )
    output = _output()
    await output.open()
    try:
        key, stripe = _route("DEV-A")
        outcome = await output.write_encoded_batch(_encoded("DEV-A"), key=key, stripe=stripe)
        assert outcome.delivered == (0,)
        assert all(future.awaited == 1 for future in producers[0].futures)
    finally:
        await output.close()
    assert producers[0].stopped
    closed_key, closed_stripe = _route("DEV-A")
    closed = await output.write_encoded_batch(
        _encoded("DEV-A"), key=closed_key, stripe=closed_stripe
    )
    assert closed.delivered == () and "not connected" in closed.error
    await output.open()
    try:
        assert output._producer is not None  # noqa: SLF001
        key, stripe = _route("DEV-A")
        reopened = await output.write_encoded_batch(_encoded("DEV-A"), key=key, stripe=stripe)
        assert reopened.delivered == (0,)
        assert all(future.awaited == 1 for future in producers[1].futures)
    finally:
        await output.close()


async def test_write_encoded_batch_without_open_fails_closed() -> None:
    output = _output()
    key, stripe = _route("DEV-A")
    outcome = await output.write_encoded_batch(_encoded("DEV-A"), key=key, stripe=stripe)
    assert outcome.delivered == ()
    assert "not connected" in outcome.error


def test_partition_cache_is_an_ordered_dict() -> None:
    # The LRU structure used by write_encoded_batch remains an OrderedDict.
    output = _output()
    assert isinstance(output._partition_cache, OrderedDict)  # noqa: SLF001


@pytest.mark.asyncio
async def test_prequeue_timeout_is_not_a_native_confirmation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from unittest.mock import AsyncMock

    from aiokafka.errors import KafkaTimeoutError

    producer = _BatchProducer()
    _patch_producer(monkeypatch, producer)
    writer = _output()
    await writer.open()
    original = producer.send_batch
    try:
        monkeypatch.setattr(producer, "send_batch", AsyncMock(side_effect=KafkaTimeoutError()))
        outcome = await writer.write_encoded_batch((b"a",), key=b"\0\1", stripe=1)
        assert outcome.error and not outcome.delivered and not outcome.native_unknown
        result = asyncio.get_running_loop().create_future()
        result.set_exception(KafkaTimeoutError())
        monkeypatch.setattr(producer, "send_batch", AsyncMock(return_value=result))
        outcome = await writer.write_encoded_batch((b"b",), key=b"\0\1", stripe=1)
        assert outcome.native_unknown and not outcome.delivered
    finally:
        monkeypatch.setattr(producer, "send_batch", original)
        await writer.close()


@pytest.mark.asyncio
async def test_owned_late_confirmation_refreshes_route_without_resubmit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from unittest.mock import AsyncMock, Mock

    producer = _BatchProducer()
    _patch_producer(monkeypatch, producer)
    writer = KafkaOutput(servers=["localhost:9092"], topic=TOPIC, timeout_ms=100)
    await writer.open()
    future = asyncio.get_running_loop().create_future()
    submitted = AsyncMock(return_value=future)
    refreshed = asyncio.Event()
    monkeypatch.setattr(producer, "send_batch", submitted)
    monkeypatch.setattr(
        producer.client, "force_metadata_update", Mock(side_effect=refreshed.set), raising=False
    )
    task = asyncio.create_task(writer.write_encoded_batch((b"data",), key=b"\0\1", stripe=1))
    try:
        await asyncio.wait_for(refreshed.wait(), 2)
        assert not task.done() and not future.cancelled()
        future.set_result(None)
        result = await asyncio.wait_for(task, 2)
        assert result.delivered == (0,) and not result.native_unknown
        submitted.assert_awaited_once()
    finally:
        if not future.done():
            future.set_result(None)
        await writer.close()


@pytest.mark.asyncio
async def test_leader_outage_before_enqueue_retains_retry_eligibility(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    from unittest.mock import AsyncMock, Mock

    producer = _BatchProducer()
    factory = Mock(return_value=producer)
    monkeypatch.setattr(aiokafka, "AIOKafkaProducer", factory)
    monkeypatch.setattr(
        producer.client.cluster, "leader_for_partition", Mock(side_effect=[-1, 1]), raising=False
    )
    refresh = Mock()
    monkeypatch.setattr(producer.client, "force_metadata_update", refresh, raising=False)
    confirmed = asyncio.get_running_loop().create_future()
    confirmed.set_result(Mock(offset=123))
    monkeypatch.setenv("WIND_HUB_LOG_ACK", "1")
    caplog.set_level("INFO")
    send = AsyncMock(return_value=confirmed)
    monkeypatch.setattr(producer, "send_batch", send)
    writer = _output()
    await writer.open()
    try:
        assert factory.call_args.kwargs["request_timeout_ms"] >= 40000
        refused = await writer.write_encoded_batch((b"data",), key=b"\0\1", stripe=1)
        assert not refused.native_unknown and not refused.delivered and refused.error
        refresh.assert_called_once()
        send.assert_not_awaited()
        settled = await writer.write_encoded_batch((b"data",), key=b"\0\1", stripe=1)
        assert settled.delivered == (0,)
        assert caplog.text.count("Kafka confirmed") == 1
        assert "base_offset=123 sha256=3a6eb0790f39" in caplog.text
        send.assert_awaited_once()
    finally:
        await writer.close()


@pytest.mark.parametrize("changed", [False, True])
async def test_route_lost_between_identity_and_native_enqueue(monkeypatch, changed):
    from unittest.mock import AsyncMock, Mock

    producer = _BatchProducer()
    monkeypatch.setattr(aiokafka, "AIOKafkaProducer", Mock(return_value=producer))
    probe = AsyncMock(
        side_effect=[("cluster", "original"), ("cluster", "new") if changed else TimeoutError()]
    )
    monkeypatch.setattr(
        "sink_service.infrastructure.adapters.outbound.kafka_identity.topic_identity", probe
    )
    send = AsyncMock(side_effect=AssertionError("must not enqueue"))
    monkeypatch.setattr(producer, "send_batch", send)
    writer = _output()
    await writer.open()
    try:
        assert await writer.topic_identity() == ("cluster", "original")
        result = await writer.write_encoded_batch((b"one",), key=b"\0\1", stripe=1)
        send.assert_not_awaited()
        assert result.error and not result.delivered and not result.native_unknown
    finally:
        await writer.close()
