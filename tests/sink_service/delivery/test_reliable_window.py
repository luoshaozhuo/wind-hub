"""有界拉取、按设备聚合和逐源消息确认。"""

import asyncio
import json
import time
from contextlib import AsyncExitStack
from datetime import timedelta
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import nats
import pytest
from nats.aio.client import Client
from nats.js.api import ConsumerConfig, DiscardPolicy, StorageType

from contracts import acquisition_frame as frame
from contracts.ordered_values import micros
from core.domain.ordered_record import OrderedRecord
from sink_service.domain.value_objects.outcome import BatchOutcome
from sink_service.infrastructure.adapters.inbound.reliable_message import BoundedPull
from tests.sink_service.kafka.kafka_producer_fake import build_producer_env
from tests.sink_service.kafka.test_iec104_reliable_projection import _batch, _runtime, _table
from tests.sink_service.test_p1_idempotence_and_redis_db import _worker
from tests.support.frame import layout, route, wire

pytestmark = [pytest.mark.module, pytest.mark.functional]


@pytest.fixture
def engine(tmp_path, monkeypatch):
    monkeypatch.setenv("WIND_HUB_SINK_SEMANTICS_DIR", str(tmp_path))
    runtime = _worker()._reliable["delivery-rel"]
    binding = _runtime(_table())
    runtime._archive = binding._archive
    runtime._data_level = "protocol"
    source = _batch()
    runtime._selector.update(
        collector_task_id=source.task_id,
        layouts={route(source): layout(source)},
        wind_farm_id="simulation",
        collector_id="collector",
        points_by_device={"WTG_I104_SIM": {"power", "running", "frequency"}},
    )
    runtime._adapter.topic_identity = AsyncMock(return_value=("cluster", "topic-id"))
    return runtime


def _source(index, *, redelivery=False):
    batch = _batch().model_copy(update={"batch_id": f"window-{index}"})
    return SimpleNamespace(
        data=wire(batch),
        subject=route(batch),
        metadata=SimpleNamespace(
            num_pending=0, num_delivered=2 if redelivery else 1, timestamp=batch.sample_time
        ),
        ack=AsyncMock(),
        retry=AsyncMock(),
        extend=AsyncMock(),
    )


async def test_one_device_one_submit_partial_confirmations(engine):
    engine._selector["collector_task_id"] = _batch().task_id
    messages = [_source(i, redelivery=True) for i in range(3)]
    engine._adapter.write_encoded_batch = AsyncMock(
        return_value=BatchOutcome((0, 2), (0, 2), "missing 1")
    )
    engine._reliable["replay_max_rate_per_second"] = 3
    started = time.monotonic()
    assert not await engine._process_window(messages, 0.25)
    assert engine._next_replay_at >= started + 1
    writer = engine._adapter.write_encoded_batch
    writer.assert_awaited_once()
    records = writer.await_args.args[0]
    assert len(records) == 3
    assert [OrderedRecord.decode(record).at for record in records] == [
        micros(msg.metadata.timestamp) for msg in messages
    ]
    assert [item.ack.await_count for item in messages] == [1, 0, 1]
    messages[1].retry.assert_awaited_once_with(delay=0.25)
    assert engine.acknowledged_batches_total == 2 and engine.retry_total == 1
    assert engine.delivered_total == 2 and len(engine._confirmed_samples) == 2


async def test_timeout_renews_whole_window_without_releasing_owner(engine):
    gate = asyncio.Event()

    async def held(*args, **kwargs):
        await gate.wait()
        return BatchOutcome((0, 1), (0, 1))

    engine._adapter.write_encoded_batch = held
    engine._reliable.update(write_timeout_ms=5, ack_wait_seconds=0.09)
    messages = [_source(i) for i in range(2)]
    task = asyncio.create_task(engine._process_window(messages, 0.25))
    try:
        async with asyncio.timeout(1):
            while not all(item.extend.await_count for item in messages):
                if task.done():
                    await task
                    pytest.fail("inflight owner was released")
                await asyncio.sleep(0.005)
        assert engine.io_inflight and "UNKNOWN" in engine.last_error
        assert all(not m.ack.called and not m.retry.called for m in messages)
    finally:
        gate.set()
        await task
    assert engine.acknowledged_batches_total == 2 and not engine.io_inflight


async def test_ack_loss_does_not_confirm_neighbour_or_repeat_kafka(engine):
    items = [_source(i) for i in range(2)]
    engine._adapter.write_encoded_batch = AsyncMock(return_value=BatchOutcome((0, 1), (0, 1)))
    items[0].ack.side_effect = TimeoutError("lost")
    assert not await engine._process_window(items, 0.1)
    assert engine.acknowledged_batches_total == 1 and engine.retry_total == 1
    assert len(engine._confirmed_samples) == 1
    engine._adapter.write_encoded_batch.assert_awaited_once()
    items[0].retry.assert_not_awaited()
    assert len(engine._unresolved) == 1


async def test_checkpoint_failure_stops_before_kafka(engine):
    items = [_source(1)]
    engine.checkpoint = AsyncMock(side_effect=OSError("window not durable"))
    engine._adapter.write_encoded_batch = AsyncMock()
    assert not await engine._process_window(items, 0.1)
    engine.checkpoint.assert_awaited_once()
    engine._adapter.write_encoded_batch.assert_not_awaited()
    items[0].ack.assert_not_awaited()


@pytest.mark.real_service
async def test_pull_count_bytes_deadline_and_discard_old(nats_service):
    """真实 JetStream 按容量淘汰最老消息，字节截断后的下一条仍须可读。"""
    name = f"RQ_{uuid4().hex}"
    async with AsyncExitStack() as stack:
        client = await nats.connect(nats_service, max_reconnect_attempts=0)
        stack.push_async_callback(client.close)
        js = client.jetstream()
        await js.add_stream(
            name=name,
            subjects=[name],
            storage=StorageType.FILE,
            discard=DiscardPolicy.OLD,
            max_msgs=5,
            max_bytes=100000,
            max_age=300,
        )
        stack.push_async_callback(js.delete_stream, name)
        await js.add_consumer(
            name, config=ConsumerConfig(durable_name="window", max_ack_pending=10)
        )
        for i in range(6):
            await js.publish(name, bytes([i]) * 900)

        async def fetch(count, size, wait):
            pull = BoundedPull(client, name, "window", messages=count, size=size, wait_ms=wait)
            messages = await pull.fetch()
            for m in messages:
                await m.ack(timeout=2)
            return [m.data[0] for m in messages]

        async with asyncio.timeout(0.75):
            assert await fetch(2, 10000, 1000) == [1, 2]
            assert await fetch(10, 1400, 1000) == [3]
        async with asyncio.timeout(0.5):
            assert await fetch(10, 10000, 100) == [4, 5]
            assert await fetch(10, 10000, 100) == []
        info = await js.consumer_info(name, "window")
        assert info.num_pending == info.num_ack_pending == 0


@pytest.mark.real_service
async def test_existing_durable_preserves_cursor_and_rejects_wrong_discard(engine, nats_service):
    """先按旧额度确认第一条，原位升级后只允许把第二条坏消息移入死信。"""
    name = f"RQ_{uuid4().hex}"
    dlq = f"DLQ_{name}"
    durable = engine._durable_id(engine._definition.delivery_id)
    prefix = f"{name}.simulation.collector.{engine._selector['collector_task_id']}"
    subject = f"{prefix}.WTG_I104_SIM"
    async with AsyncExitStack() as stack:
        client = await nats.connect(nats_service, max_reconnect_attempts=0)
        stack.push_async_callback(client.close)
        js = client.jetstream()
        history = await js.add_stream(
            name=name,
            subjects=[f"{name}.>"],
            storage=StorageType.FILE,
            discard=DiscardPolicy.NEW,
            max_bytes=1000000,
            max_age=300,
        )
        stack.push_async_callback(js.delete_stream, name)
        await js.add_stream(
            name=dlq,
            subjects=[dlq],
            storage=StorageType.FILE,
            discard=DiscardPolicy.NEW,
            max_bytes=1000000,
            max_age=300,
        )
        stack.push_async_callback(js.delete_stream, dlq)
        await js.add_consumer(
            name,
            config=ConsumerConfig(
                durable_name=durable,
                filter_subject=f"{prefix}.*",
                max_ack_pending=1,
                ack_wait=30,
                max_deliver=-1,
            ),
        )
        for payload in (b"first", b"second"):
            await js.publish(subject, payload)
        first = await BoundedPull(client, name, durable, messages=1, size=4096, wait_ms=500).fetch()
        await first[0].ack(timeout=2)
        before = await js.consumer_info(name, durable)
        assert before.ack_floor.stream_seq == 1
        engine._nats.update(
            servers=[nats_service],
            reliable_stream=name,
            reliable_subject=name,
            dead_letter_stream=dlq,
            dead_letter_subject=dlq,
            dlq_max_bytes=1000000,
            dlq_max_age_seconds=300,
        )
        engine._adapter = AsyncMock()
        engine._adapter.topic_identity.return_value = ("cluster", "topic-id")
        with pytest.raises(ValueError, match="DiscardOld"):
            await engine.start()
        await js.update_stream(config=history.config.evolve(discard=DiscardPolicy.OLD))
        await engine.start()
        stack.push_async_callback(engine.stop)
        async with asyncio.timeout(3):
            while not engine.acknowledged_batches_total:
                await asyncio.sleep(0.01)
        info = await js.consumer_info(name, durable)
        assert info.created == before.created
        assert info.config.max_ack_pending == 1024
        assert info.ack_floor.stream_seq == 2
        assert engine.received_batches_total == engine.dlq_invalid_batches_total == 1
        assert (await js.stream_info(dlq)).state.messages == 1
        engine._adapter.write_encoded_batch.assert_not_awaited()


async def test_group_size_rejection_isolates_only_confirmed_oversize_record(engine):
    items = [_source(i) for i in range(2)]
    too_large = BatchOutcome((), (), "PERMANENT_KAFKA_RECORD_TOO_LARGE")
    engine._adapter.write_encoded_batch = AsyncMock(
        side_effect=[too_large, too_large, BatchOutcome((0,), (0,))]
    )
    engine._dead_letter = AsyncMock()
    assert await engine._process_window(items, 0.1)
    assert engine._dead_letter.await_args.args[0] is items[0]
    assert engine.rejected_batches_total == engine.delivered_total == 1
    assert len(engine._confirmed_samples) == 1
    assert [m.ack.await_count for m in items] == [1, 1]


async def test_failed_window_backs_off_before_next_pull(engine):
    messages = [_source(0), _source(1)]
    engine._last_capacity_check = time.monotonic()
    engine._adapter.write_encoded_batch = AsyncMock(
        return_value=BatchOutcome((), (), "not available")
    )

    async def pause(seconds):
        assert seconds == engine._reliable["retry_base_ms"] / 1000
        assert engine._fetch_messages.await_count == 1
        assert all(m.retry.await_count == 1 and not m.ack.called for m in messages)
        engine._stop.set()

    engine._fetch_messages = AsyncMock(return_value=messages)
    engine._retry_pause = pause
    await asyncio.wait_for(engine._run(), 1)
    assert engine.retry_total == 2 and engine.acknowledged_batches_total == 0


@pytest.mark.real_service
async def test_full_window_jetstream_to_producer_confirmation(engine, nats_service, monkeypatch):
    """真实源与 ACK，Kafka 用可控制确认时机的 Producer 验证跨 Builder 归属。"""

    env = build_producer_env(monkeypatch)
    env["capacity"]["value"] = 128
    gate = asyncio.Event()
    env["gates"]["confirm_gate"] = gate
    name = f"RQ_{uuid4().hex}"
    engine._selector["collector_id"] = name
    source = _batch().model_copy(update={"collector_id": name})
    route = frame.subject(source.wind_farm_id, name, source.task_id, source.device_id)
    layout = frame.Layout(
        source.device_type,
        source.device_config_id,
        source.point_table_id,
        tuple(sorted(x.point_id for x in source.samples)),
    )
    engine._selector["layouts"] = {route: layout}
    engine._selector["collector_task_id"] = source.task_id
    async with AsyncExitStack() as stack:
        client = await nats.connect(nats_service, max_reconnect_attempts=0)
        stack.push_async_callback(client.close)
        js = client.jetstream()
        await js.add_stream(
            name=name,
            subjects=[route],
            storage=StorageType.FILE,
            discard=DiscardPolicy.OLD,
            max_bytes=16777216,
            max_age=300,
        )
        stack.push_async_callback(js.delete_stream, name)
        await js.add_consumer(
            name, config=ConsumerConfig(durable_name="window", max_ack_pending=1024)
        )
        for i in range(1024):
            stamp = source.sample_time - timedelta(milliseconds=1024 - i)
            points = tuple(
                point.model_copy(
                    update={"sample_id": f"{point.point_id}-{i}", "sample_time": stamp}
                )
                for point in source.samples
            )
            batch = source.model_copy(
                update={"batch_id": f"source-{i}", "sample_time": stamp, "samples": points}
            )
            ordered = batch.model_copy(
                update={"samples": tuple(sorted(points, key=lambda x: x.point_id))}
            )
            await client.publish(
                route, frame.encode(ordered, max_samples=100, max_bytes=100000, ttl=500)
            )
        await client.flush()
        pull = BoundedPull(client, name, "window", messages=1024, size=16777216, wait_ms=1000)
        messages = await pull.fetch()
        assert len(messages) == 1024
        await engine._adapter.open()
        stack.push_async_callback(engine._adapter.close)
        task = asyncio.create_task(engine._process_window(messages, 0.2))
        try:
            async with asyncio.timeout(5):
                while env["producer"].send_attempts < 8:
                    if task.done():
                        await task
                        pytest.fail("Kafka window ended before confirmations")
                    await asyncio.sleep(0.005)
            ids = [
                OrderedRecord.decode(record).at
                for builder, _, _ in env["producer"].submissions
                for _, record in builder.records
            ]
            assert ids == [micros(source.sample_time) - (1024 - i) * 1000 for i in range(1024)]
            before = await js.consumer_info(name, "window")
            assert before.num_ack_pending == 1024 and before.ack_floor.stream_seq == 0
        finally:
            gate.set()
            await asyncio.wait_for(task, 10)
        assert task.result() and engine.acknowledged_batches_total == 1024
        assert engine.reliable_write_operations_total == 1 and engine.write_success_total == 8
        after = await js.consumer_info(name, "window")
        assert (
            after.num_pending == after.num_ack_pending == 0 and after.ack_floor.stream_seq == 1024
        )


async def test_expired_pull_cannot_ack_late_response_or_reuse_inbox():
    """首窗超时后，迟到消息仍归 Broker，后续独立拉取按实际投递逐条确认。"""

    late = SimpleNamespace(
        data=b"old",
        subject="x",
        headers={},
        reply="old",
        ack_sync=AsyncMock(),
        metadata=SimpleNamespace(num_pending=0, num_delivered=2, timestamp=None),
    )
    fresh = SimpleNamespace(
        data=b"new",
        subject="x",
        headers={},
        reply="new",
        ack_sync=AsyncMock(),
        metadata=SimpleNamespace(num_pending=0, num_delivered=1, timestamp=None),
    )
    first = AsyncMock()
    first.next_msg.side_effect = TimeoutError()
    second = AsyncMock()
    second.next_msg.side_effect = [fresh, late]
    client = Mock(
        spec=Client,
        is_connected=True,
        flush=AsyncMock(),
        new_inbox=Mock(side_effect=["i1", "i2"]),
        subscribe=AsyncMock(side_effect=[first, second]),
        publish=AsyncMock(),
    )
    pull = BoundedPull(client, "history", "consumer", messages=2, size=4096, wait_ms=100)
    assert await pull.fetch() == []
    first.unsubscribe.assert_awaited_once()
    messages = await pull.fetch()
    assert [m.data for m in messages] == [b"new", b"old"]
    assert [c.kwargs["reply"] for c in client.publish.await_args_list] == ["i1", "i2"]
    await messages[0].ack(1)
    late.ack_sync.assert_not_awaited()
    await messages[1].ack(1)
    late.ack_sync.assert_awaited_once()


async def test_pull_owns_buffered_delivery_at_deadline():
    msg = SimpleNamespace(
        data=b"sample",
        subject="x",
        headers={},
        reply="ack",
        metadata=SimpleNamespace(num_pending=0, num_delivered=1, timestamp=None),
        ack_sync=AsyncMock(),
    )
    sub = SimpleNamespace(
        pending_msgs=1,
        next_msg=AsyncMock(side_effect=[TimeoutError(), msg]),
        unsubscribe=AsyncMock(),
    )
    client = Mock(
        spec=Client,
        is_connected=True,
        flush=AsyncMock(),
        new_inbox=lambda: "inbox",
        subscribe=AsyncMock(return_value=sub),
        publish=AsyncMock(),
    )
    pull = BoundedPull(client, "s", "d", messages=1, size=4096, wait_ms=100)
    (delivery,) = await pull.fetch()
    assert delivery.data == b"sample"
    msg.ack_sync.assert_not_awaited()
    await delivery.ack(1)
    msg.ack_sync.assert_awaited_once()
    sub.unsubscribe.assert_awaited_once()


async def test_first_delivery_arriving_during_pull_flush():
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from sink_service.infrastructure.adapters.inbound.reliable_message import BoundedPull

    raw = SimpleNamespace(
        data=b"first",
        subject="s",
        headers={},
        reply="r",
        ack_sync=AsyncMock(),
        metadata=SimpleNamespace(num_pending=0, num_delivered=1, timestamp=None),
    )
    sub = SimpleNamespace(
        pending_msgs=0,
        next_msg=AsyncMock(side_effect=[TimeoutError(), raw]),
        unsubscribe=AsyncMock(),
    )

    async def flush(*, timeout):
        assert timeout == 1
        sub.unsubscribe.assert_not_awaited()
        sub.pending_msgs = 1

    client = Mock(
        spec=Client,
        is_connected=True,
        new_inbox=lambda: "i",
        subscribe=AsyncMock(return_value=sub),
        publish=AsyncMock(),
        flush=flush,
    )
    (delivery,) = await BoundedPull(client, "s", "d", messages=1, size=4096, wait_ms=50).fetch()
    raw.ack_sync.assert_not_awaited()
    assert delivery.data == b"first"
    sub.unsubscribe.assert_awaited_once()


async def test_late_pong_after_pull_deadline_keeps_reader_alive(monkeypatch):
    """本地收件截止后，迟到 PONG 仍须能完成客户端的原始等待对象。"""
    client = Client()
    current = asyncio.current_task()
    monkeypatch.setattr(client, "_reading_task", current)
    monkeypatch.setattr(client, "_flusher_task", current)
    monkeypatch.setattr(type(client), "is_connected", property(lambda self: True))
    sub = SimpleNamespace(
        pending_msgs=0, next_msg=AsyncMock(side_effect=TimeoutError), unsubscribe=AsyncMock()
    )
    monkeypatch.setattr(client, "subscribe", AsyncMock(return_value=sub))
    monkeypatch.setattr(client, "publish", AsyncMock())

    async def send_ping(future):
        client._pongs.append(future)

    monkeypatch.setattr(client, "_send_ping", send_ping)
    pull = BoundedPull(client, "s", "d", messages=1, size=4096, wait_ms=20)
    assert await pull.fetch() == []
    assert await pull.fetch() == []
    assert len(client._pongs) == 1
    await client._process_pong()
    await asyncio.sleep(0)
    assert client._pongs_received == 1
    assert sub.unsubscribe.await_count == 2


async def test_fenced_window_requires_independent_exact_reconciliation(
    engine, tmp_path, monkeypatch
):
    import hashlib

    from sink_service.infrastructure import reliable_runtime
    from sink_service.infrastructure.recovery_window import (
        approve_window,
        load_matches,
        save_window,
    )

    token = uuid4().hex
    marker = tmp_path / "test.owner"
    marker.write_text(
        json.dumps(
            {
                "service_id": "s",
                "role": "reliable",
                "phase": "active",
                "token": token,
                "config_hash": engine._config_hash,
            }
        )
    )
    pending = asyncio.Event()
    release = asyncio.Event()

    async def blocked(payloads, **kwargs):
        pending.set()
        await release.wait()
        return BatchOutcome((0,), (0,), "partial")

    engine._adapter.write_encoded_batch = AsyncMock(side_effect=blocked)
    messages = [_source(i) for i in range(2)]
    for seq, msg in enumerate(messages, 5988):
        msg.metadata.stream_sequence = seq
    task = asyncio.create_task(engine._process_window(messages, 0))
    await asyncio.wait_for(pending.wait(), 3)
    engine._source_epoch = "stream-created/durable-created"
    records = engine.stop_window()
    release.set()
    await task
    assert [x["sequence"] for x in records] == [5988, 5989]
    path = save_window(marker, records)
    evidence = tmp_path / "decisions.json"
    proof: dict[str, Any] = {
        "window_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "ticket": "INC-100",
        "decisions": [
            {
                "record": records[0],
                "state": "MATCHED",
                "partition": 3,
                "offset": 17,
                "reference": "readback",
            },
            {"record": records[1], "state": "UNKNOWN", "reference": "blocked"},
        ],
    }

    def approve():
        approve_window(tmp_path, "s", token, engine._config_hash, evidence, "INC-100")

    evidence.write_text(json.dumps(proof))
    with pytest.raises(ValueError, match="unknown reliable"):
        approve()
    assert not load_matches(tmp_path, "s")
    partial = tmp_path / f"{token}.partial.json"
    assert json.loads(partial.read_text()) == proof
    assert marker.exists() and not (tmp_path / f"{token}.decisions.json").exists()
    with pytest.raises(ValueError, match="unknown reliable"):
        approve()
    proof["decisions"][0]["offset"] = 18
    evidence.write_text(json.dumps(proof))
    with pytest.raises(ValueError, match="conflicting reliable"):
        approve()
    assert not load_matches(tmp_path, "s")
    proof["decisions"][0]["offset"] = 17
    for extra in (
        {"state": "NOT_WRITTEN", "confirmed_not_written": True, "offset": 0},
        {"state": "MATCHED", "partition": 0, "offset": 1, "confirmed_not_written": True},
    ):
        bad = [proof["decisions"][0], {**proof["decisions"][1], **extra}]
        evidence.write_text(json.dumps({**proof, "decisions": bad}))
        with pytest.raises(ValueError, match="unexpected reliable|contradictory reliable"):
            approve()
        assert not load_matches(tmp_path, "s")
    proof["decisions"][1].update(state="NOT_WRITTEN", confirmed_not_written=True)
    evidence.write_text(json.dumps(proof))
    approve()
    engine.recovery_matches = load_matches(tmp_path, "s")
    ledger = next(tmp_path.glob("*.settled.json"))
    original = ledger.read_bytes()
    ledger.write_text(json.dumps({**json.loads(original), "matches": {}}))
    with pytest.raises(RuntimeError, match="checksum"):
        load_matches(tmp_path, "s")
    ledger.write_bytes(original)
    row = next(iter(engine.recovery_matches.values()))
    created, durable_created = row["source_epoch"].split("/")
    floor = row["sequence"]
    assert not engine.acknowledged_matches(created, "other", floor)
    assert not engine.acknowledged_matches(created, durable_created, floor - 1)
    assert not engine.acknowledged_matches(created, durable_created, True)
    assert engine.acknowledged_matches(created, durable_created, floor) == {
        next(iter(engine.recovery_matches))
    }
    assert engine.acknowledged_matches(created, durable_created, floor + 1) == set(
        engine.recovery_matches
    )
    from sink_service.infrastructure.recovery_window import _validate_positions

    key = next(iter(engine.recovery_matches))
    for field in ("sequence", "partition", "offset"):
        with pytest.raises(ValueError):
            _validate_positions({key: {**row, field: True}})
    engine._stop.clear()
    readback = AsyncMock(side_effect=TimeoutError)
    monkeypatch.setattr(reliable_runtime, "confirm_offset", readback)
    engine._adapter.write_encoded_batch.reset_mock()
    messages[0].ack.reset_mock()
    await engine._process_window(messages, 0)
    messages[0].ack.assert_not_awaited()
    damaged = _source(0)
    damaged.metadata.stream_sequence = 5988
    damaged.data = b"bad"
    await engine._process_window([damaged], 0)
    damaged.ack.assert_not_awaited()
    damaged.retry.assert_awaited_once()
    engine._adapter.write_encoded_batch.assert_not_awaited()
    readback.side_effect = None
    await engine._process_window(messages, 0)
    messages[0].ack.assert_awaited_once()
    messages[1].ack.assert_awaited_once()
    assert len(engine._adapter.write_encoded_batch.await_args.args[0]) == 1
    from sink_service.infrastructure.recovery_window import retire_confirmed

    retire_confirmed(tmp_path, "s", {"other"})
    assert load_matches(tmp_path, "s") == engine.recovery_matches
    retire_confirmed(tmp_path, "s", set(engine.recovery_matches))
    assert not load_matches(tmp_path, "s")
    assert (tmp_path / f"{token}.decisions.json").exists()


@pytest.mark.parametrize(
    "offset,body,valid", [(22, b"same", True), (23, b"same", False), (22, b"other", False)]
)
async def test_recovery_reads_exact_kafka_position_without_committing(
    monkeypatch, offset, body, valid
):
    import aiokafka

    from sink_service.infrastructure.recovery_window import confirm_offset

    client = Mock(
        start=AsyncMock(),
        stop=AsyncMock(),
        getone=AsyncMock(
            return_value=SimpleNamespace(topic="t", partition=1, offset=offset, value=body)
        ),
    )
    factory = Mock(return_value=client)
    monkeypatch.setattr(aiokafka, "AIOKafkaConsumer", factory)
    monkeypatch.setattr(
        "sink_service.infrastructure.adapters.outbound.kafka_identity.topic_identity",
        AsyncMock(return_value=("cluster", "topic-id")),
    )
    operation = confirm_offset(
        ["server"],
        {
            "cluster_id": "cluster",
            "topic_id": "topic-id",
            "topic": "t",
            "partition": 1,
            "offset": 22,
        },
        b"same",
    )
    if valid:
        await operation
    else:
        with pytest.raises(RuntimeError, match="mismatch"):
            await operation
    assert factory.call_args.kwargs["group_id"] is None
    assert factory.call_args.kwargs["enable_auto_commit"] is False
    client.commit.assert_not_called()
    client.stop.assert_awaited_once()


async def test_unknown_after_window_retains_source_for_shutdown(engine):
    msg = _source(1)
    msg.metadata.stream_sequence = 5988
    engine._adapter.write_encoded_batch = AsyncMock(
        return_value=BatchOutcome((), (), "lost reply", native_unknown=True)
    )
    assert not await engine._process_window([msg], 0)
    assert not engine._window
    msg.ack.assert_not_awaited()
    assert [row["sequence"] for row in engine.stop_window()] == [5988]


@pytest.mark.parametrize("changed", [("other", "topic-id"), ("cluster", "new-id")])
async def test_generation_change_after_submit_retains_owner(engine, changed):
    message = _source(0)
    message.metadata.stream_sequence = 9
    engine._source_epoch = "s/d"
    engine._adapter.write_encoded_batch = AsyncMock(return_value=BatchOutcome((0,), (0,)))
    engine._adapter.topic_identity.side_effect = [("cluster", "topic-id"), changed]
    assert not await engine._process_window([message], 0)
    message.ack.assert_not_awaited()
    assert engine._unresolved
    (record,) = engine.stop_window()
    assert (record["cluster_id"], record["topic_id"]) == ("cluster", "topic-id")


async def test_pre_submit_generation_change_blocks_write(engine):
    message = _source(0)
    engine._target_epoch = ("cluster", "previous")
    engine._adapter.write_encoded_batch = AsyncMock()
    assert not await engine._process_window([message], 0)
    engine._adapter.write_encoded_batch.assert_not_awaited()
    message.ack.assert_not_awaited()


@pytest.mark.parametrize("after", [False, True])
async def test_exact_record_on_replaced_topic_cannot_be_confirmed(monkeypatch, after):
    import aiokafka

    from sink_service.infrastructure.recovery_window import confirm_offset

    consumer = Mock(
        start=AsyncMock(),
        stop=AsyncMock(),
        getone=AsyncMock(
            return_value=SimpleNamespace(topic="t", partition=0, offset=0, value=b"same")
        ),
    )
    monkeypatch.setattr(aiokafka, "AIOKafkaConsumer", Mock(return_value=consumer))
    old = ("cluster", "old")
    probe = AsyncMock(side_effect=([old] if after else []) + [("cluster", "recreated")])
    monkeypatch.setattr(
        "sink_service.infrastructure.adapters.outbound.kafka_identity.topic_identity", probe
    )
    with pytest.raises(RuntimeError, match="generation mismatch"):
        await confirm_offset(
            ["broker"],
            {"topic": "t", "partition": 0, "offset": 0, "cluster_id": "cluster", "topic_id": "old"},
            b"same",
        )
    assert consumer.getone.await_count == int(after)
    consumer.stop.assert_awaited_once()
    consumer.commit.assert_not_called()


@pytest.mark.parametrize("replace_target", [False, True])
async def test_not_written_retry_cannot_survive_new_ack_loss_or_generation(engine, replace_target):
    """授权重投必须仍为同代，写后丢失源 ACK 不得沿用旧证明再次写入。"""
    msg = _source(4)
    msg.metadata.stream_sequence = 73
    engine._source_epoch = "stream/consumer"
    engine._adapter.write_encoded_batch = AsyncMock(
        return_value=BatchOutcome((), (), "unknown", native_unknown=True)
    )
    assert not await engine._process_window([msg], 0)
    (record,) = engine.stop_window()
    engine._unresolved.clear()
    engine._stop.clear()
    key = f"{record['durable']}/{record['stream']}/73"
    engine.recovery_matches = {key: {**record, "state": "NOT_WRITTEN"}}
    writer = engine._adapter.write_encoded_batch = AsyncMock(
        return_value=BatchOutcome((0,), (0,), "")
    )
    if replace_target:
        engine._adapter.topic_identity.return_value = ("cluster", "replacement")
    msg.ack.side_effect = TimeoutError
    assert not await engine._process_window([msg], 0)
    if replace_target:
        writer.assert_not_awaited()
        msg.ack.assert_not_awaited()
    else:
        writer.assert_awaited_once()
        msg.ack.assert_awaited_once()
        assert engine.stop_window() == [record]


@pytest.mark.asyncio
@pytest.mark.parametrize("changed", [("other", "topic-id"), ("cluster", "replacement")])
async def test_restart_checks_durable_identity_before_pull(engine, tmp_path, changed):
    engine.target_binding = (tmp_path, "sink-main")
    await engine._verify_target()
    (anchor,) = tmp_path.glob("*.target.json")
    original = anchor.read_bytes()
    fresh = _worker()._reliable["delivery-rel"]
    fresh.target_binding = engine.target_binding
    fresh._adapter.topic_identity = AsyncMock(return_value=changed)
    with pytest.raises(RuntimeError, match="persisted Kafka"):
        await fresh._verify_target()
    assert fresh._target_epoch is None and anchor.read_bytes() == original
    fresh._adapter.topic_identity.return_value = ("cluster", "topic-id")
    anchor.write_text("{")
    with pytest.raises(ValueError):
        await fresh._verify_target()
    assert anchor.read_text() == "{"


@pytest.mark.parametrize("floor", [10, 11])
async def test_recover_only_lost_source_ack(engine, floor):
    message = _source(11)
    message.metadata.stream_sequence = 11
    message.ack.side_effect = [TimeoutError("disconnected"), None]
    engine._adapter.write_encoded_batch = AsyncMock(return_value=BatchOutcome((0,), (0,)))
    assert not await engine._process_window([message], 0.1)
    js = Mock()
    js.stream_info = AsyncMock(return_value=SimpleNamespace(created="stream"))
    durable = engine._durable_id(engine._definition.delivery_id)
    info = SimpleNamespace(
        created="replaced", name=durable, ack_floor=SimpleNamespace(stream_seq=floor)
    )
    js.consumer_info = AsyncMock(return_value=info)
    engine._client = Mock(is_connected=True)
    engine._client.jetstream.return_value = js
    engine._source_epoch = "stream/original"
    assert not await engine._recover_ack()
    assert engine._unresolved and not engine.acknowledged_batches_total
    info.created = "original"
    assert await engine._recover_ack()
    assert not engine._unresolved and engine.acknowledged_batches_total == 1
    assert message.ack.await_count == (2 if floor < 11 else 1)
    engine._adapter.write_encoded_batch.assert_awaited_once()
    message.retry.assert_not_awaited()


@pytest.mark.real_service
async def test_two_ack_interruptions_against_same_durable(engine, nats_service, monkeypatch):
    """真实 JetStream 第一次未发 ACK，第二次丢回执，均不得重写目标。"""
    name = "ACK_" + uuid4().hex
    durable = engine._durable_id(engine._definition.delivery_id)
    sample = _source(1)
    async with AsyncExitStack() as stack:
        client = await nats.connect(nats_service, max_reconnect_attempts=0)
        stack.push_async_callback(client.close)
        js = client.jetstream()
        stream = await js.add_stream(
            name=name, subjects=[sample.subject], max_bytes=16777216, max_age=300
        )
        stack.push_async_callback(js.delete_stream, name)
        consumer = await js.add_consumer(
            name, config=ConsumerConfig(durable_name=durable, max_ack_pending=8)
        )
        engine._client = client
        engine._nats["reliable_stream"] = name
        engine._source_epoch = f"{stream.created}/{consumer.created}"
        engine._adapter.write_encoded_batch = AsyncMock(return_value=BatchOutcome((0,), (0,)))
        pull = BoundedPull(client, name, durable, messages=1, size=100000, wait_ms=1000)
        for index in (1, 2):
            await js.publish(sample.subject, _source(index).data)
            (msg,) = await pull.fetch()
            original = msg.ack

            async def interrupted(timeout, send=index == 2, ack=original):
                if send:
                    await ack(timeout)
                raise TimeoutError("interrupted")

            with monkeypatch.context() as patch:
                patch.setattr(msg, "ack", interrupted)
                assert not await engine._process_window([msg], 0.1)
                assert engine._unresolved
            assert await engine._recover_ack()
            assert engine._adapter.write_encoded_batch.await_count == index
            check = await js.consumer_info(name, durable)
            assert check.ack_floor.stream_seq == index and check.num_ack_pending == 0
            assert engine.acknowledged_batches_total == index
