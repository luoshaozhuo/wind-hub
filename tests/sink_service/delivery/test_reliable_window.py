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
    runtime._adapter.open = AsyncMock()
    runtime._adapter.topic_identity = AsyncMock(return_value=("cluster", "topic-id"))
    return runtime


def _source(index, *, redelivery=False):
    batch = _batch().model_copy(update={"batch_id": f"window-{index}"})
    return SimpleNamespace(
        data=wire(batch),
        subject=route(batch),
        metadata=SimpleNamespace(
            stream_sequence=index + 1,
            num_pending=0,
            num_delivered=2 if redelivery else 1,
            timestamp=batch.sample_time,
        ),
        ack=AsyncMock(),
        retry=AsyncMock(),
        extend=AsyncMock(),
    )


async def send_one(engine):
    replay = engine.buffer.take(time.monotonic(), time.time(), draining=True)
    assert engine.buffer.flight
    return await engine._send(replay)


async def test_one_device_one_submit_partial_confirmations(engine):
    messages = [_source(i) for i in range(3)]
    engine._adapter.write_encoded_batch = AsyncMock(
        return_value=BatchOutcome((0, 2), (0, 2), "missing 1")
    )
    assert await engine._process_window(messages, 0.1)
    assert all(m.ack.await_count == 0 and not m.retry.called for m in messages)
    assert engine.delivered_total == 0
    assert not await send_one(engine)
    assert engine.delivered_total == 2 and len(engine.buffer.history) == 1
    assert len(engine._confirmed_samples) == 2
    assert [m.ack.await_count for m in messages] == [1, 0, 1]
    engine._adapter.write_encoded_batch.return_value = BatchOutcome((0,), (0,))
    assert await send_one(engine)
    assert not engine.buffer and engine.delivered_total == 3
    assert [m.ack.await_count for m in messages] == [1, 1, 1]


async def test_held_write_does_not_block_new_source(engine):
    gate = asyncio.Event()
    entered = asyncio.Event()

    async def held(*args, **kwargs):
        entered.set()
        await gate.wait()
        return BatchOutcome((0,), (0,))

    engine._adapter.write_encoded_batch = AsyncMock(side_effect=held)
    first = _source(0)
    await engine._process_window([first], 0.1)
    task = asyncio.create_task(send_one(engine))
    try:
        await asyncio.wait_for(entered.wait(), 1)
        second = _source(1)
        assert await asyncio.wait_for(engine._process_window([second], 0.1), 1)
        assert engine.io_inflight and engine.delivered_total == 0
        for m in (first, second):
            m.ack.assert_not_awaited()
            m.extend.assert_not_awaited()
        assert len(engine.buffer.current) == 1
    finally:
        gate.set()
        await task
    assert engine.delivered_total == 1


async def test_ack_loss_does_not_repeat_kafka(engine):
    msg = _source(1)
    msg.metadata.stream_sequence = 7
    msg.ack.side_effect = [TimeoutError(), None]
    engine._adapter.write_encoded_batch = AsyncMock(return_value=BatchOutcome((0,), (0,)))
    assert await engine._process_window([msg], 0.1)
    assert not await send_one(engine)
    assert await engine._process_window([msg], 0.1)
    assert await send_one(engine)
    assert not engine.buffer and engine.acknowledged_batches_total == 1
    engine._adapter.write_encoded_batch.assert_awaited_once()


async def test_failed_dead_letter_preserves_source(engine):
    msg = _source(1)
    msg.data = b"invalid"
    engine._dead_letter = AsyncMock(side_effect=TimeoutError)
    assert not await engine._process_window([msg], 0.1)
    msg.ack.assert_not_awaited()
    msg.retry.assert_awaited_once()
    assert engine.rejected_batches_total == 1 and not engine.buffer
    assert not engine.delivered_total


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


async def test_unknown_result_is_not_resent_or_reported_success(engine):
    m = _source(0)
    engine._adapter.write_encoded_batch = AsyncMock(
        return_value=BatchOutcome((), (), "lost", native_unknown=True)
    )
    assert await engine._process_window([m], 0.1)
    assert not await send_one(engine)
    assert not engine.buffer and engine.buffer.returned["unknown"] == 1
    assert not engine.buffer.loss and not engine.buffer.dropped_points
    assert not engine.delivered_total and not engine._confirmed_samples
    m.ack.assert_not_awaited()
    assert await engine._process_window([m], 0.1)
    assert not await send_one(engine)
    engine._adapter.write_encoded_batch.assert_awaited_once()
    m.ack.assert_not_awaited()


@pytest.mark.parametrize("changed", [("other", "topic-id"), ("cluster", "new-id")])
async def test_replaced_target_blocks_send_without_blocking_source(engine, changed):
    engine._target_epoch = ("cluster", "topic-id")
    engine._adapter.topic_identity.return_value = changed
    engine._adapter.write_encoded_batch = AsyncMock()
    msg = _source(0)
    assert await engine._process_window([msg], 0.1)
    assert not await send_one(engine)
    engine._adapter.write_encoded_batch.assert_not_awaited()
    assert len(engine.buffer.history) == 1
    msg.ack.assert_not_awaited()


@pytest.mark.real_service
async def test_full_window_jetstream_to_producer_confirmation(engine, nats_service, monkeypatch):
    """真实源与 ACK，Kafka 用可控制确认时机的 Producer 验证跨 Builder 归属。"""

    del engine._adapter.open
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

        from dataclasses import replace

        engine.buffer.budget = replace(engine.buffer.budget, count=1024)
        assert await engine._process_window(messages, 0.2)
        before = await js.consumer_info(name, "window")
        assert before.num_ack_pending == 1024 and before.ack_floor.stream_seq == 0
        assert engine.acknowledged_batches_total == 0 and not engine.delivered_total
        gate.set()
        while engine.buffer:
            assert await send_one(engine)
        ids = [
            OrderedRecord.decode(record).at
            for builder, _, _ in env["producer"].submissions
            for _, record in builder.records
        ]
        assert ids == [micros(source.sample_time) - (1024 - i) * 1000 for i in range(1024)]
        assert engine.delivered_total == engine.acknowledged_batches_total == 1024
        assert (await js.consumer_info(name, "window")).ack_floor.stream_seq == 1024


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


async def test_late_pong_after_client_flush_timeout(monkeypatch):
    """真实 flush 自身超时后，迟到 PONG 仍不能中断后续读循环。"""
    from nats.errors import FlushTimeoutError

    client = Client()
    current = asyncio.current_task()
    monkeypatch.setattr(client, "_reading_task", current)
    monkeypatch.setattr(client, "_flusher_task", current)

    async def send_ping(future):
        client._pongs.append(future)

    monkeypatch.setattr(client, "_send_ping", send_ping)
    with pytest.raises(FlushTimeoutError):
        await client.flush(timeout=0.01)
    assert client._pongs[0].cancelled()
    next_ping = asyncio.get_running_loop().create_future()
    client._pongs.append(next_ping)
    await client._process_pong()
    assert not next_ping.done()
    await client._process_pong()
    assert next_ping.result() is True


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

    # 独立历史证据的核验不再依赖运行中的遥测队列。
    records = [
        {
            "delivery": "delivery-rel",
            "durable": "reader",
            "stream": "history",
            "source_epoch": "stream-created/durable-created",
            "cluster_id": "cluster",
            "topic_id": "topic-id",
            "sequence": seq,
            "config_hash": engine._config_hash,
            "sink": "target",
            "topic": "events",
            "batch_id": str(seq),
            "record_id": "rec_" + hashlib.sha256(str(seq).encode()).hexdigest(),
            "sha256": hashlib.sha256(str(seq).encode()).hexdigest(),
        }
        for seq in (5988, 5989)
    ]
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
    matches = load_matches(tmp_path, "s")
    ledger = next(tmp_path.glob("*.settled.json"))
    original = ledger.read_bytes()
    ledger.write_text(json.dumps({**json.loads(original), "matches": {}}))
    with pytest.raises(RuntimeError, match="checksum"):
        load_matches(tmp_path, "s")
    ledger.write_bytes(original)
    row = next(iter(matches.values()))
    from sink_service.infrastructure.recovery_window import _validate_positions

    key = next(iter(matches))
    for field in ("sequence", "partition", "offset"):
        with pytest.raises(ValueError):
            _validate_positions({key: {**row, field: True}})
    from sink_service.infrastructure.recovery_window import retire_confirmed

    retire_confirmed(tmp_path, "s", {"other"})
    assert load_matches(tmp_path, "s") == matches
    retire_confirmed(tmp_path, "s", set(matches))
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
                assert await engine._process_window([msg], 0.1)
                assert not await send_one(engine)

            if index == 1:
                await msg.retry(delay=0.01)
                (again,) = await pull.fetch()
                assert await engine._process_window([again], 0.1)
                assert await send_one(engine)
            assert engine._adapter.write_encoded_batch.await_count == index
            check = await js.consumer_info(name, durable)
            assert check.ack_floor.stream_seq == index and check.num_ack_pending == 0
        assert engine.acknowledged_batches_total == 1


async def test_slow_snapshot_validation_allows_current_output(engine):
    entered = asyncio.Event()
    release = asyncio.Event()
    written = asyncio.Event()

    async def slow():
        entered.set()
        await release.wait()
        return None

    async def output(*args, **kwargs):
        written.set()
        return BatchOutcome((0,), (0,))

    engine._read_snapshot = slow
    engine._adapter.write_encoded_batch = output
    task = asyncio.create_task(engine._write_loop())
    try:
        await asyncio.wait_for(entered.wait(), 2)
        message = _source(0)
        await engine._process_window([message], 0.1)
        await asyncio.wait_for(written.wait(), 2)
        async with asyncio.timeout(2):
            while not message.ack.await_count:
                await asyncio.sleep(0)
        message.ack.assert_awaited_once()
        assert not release.is_set()
    finally:
        release.set()
        engine._stop.set()
        engine._wake.set()
        await asyncio.wait_for(task, 2)


async def test_offline_exit_uses_only_existing_verified_destination(engine, tmp_path):
    from sink_service.application.history_buffer import Record
    from sink_service.infrastructure.history_snapshot import HistorySnapshot
    from sink_service.infrastructure.recovery_window import verify_target_binding

    engine.target_binding = (tmp_path, "service")
    engine._source_epoch = "stream/durable"
    engine.scope = "frozen-route"
    item = Record(b"k", 0, b"value", time.time(), "device", "sample", 1)
    assert engine.buffer.admit(item, time.time())
    await engine.save_remaining(time.monotonic() + 3)
    assert not list(tmp_path.glob("history-*"))
    verify_target_binding(
        tmp_path, "service", engine._definition.sink_id, engine._topic, ("cluster", "topic-id")
    )
    await engine.save_remaining(time.monotonic() + 3)
    assert engine._target_epoch is None and engine.snapshot is None
    path = HistorySnapshot.location(tmp_path, "service/" + engine._definition.delivery_id)
    assert path.is_file()
    engine._adapter.topic_identity.return_value = ("cluster", "replacement")
    with pytest.raises(RuntimeError, match="generation mismatch"):
        await engine._verify_target()
    assert path.is_file() and await engine._read_snapshot() is None
    engine._adapter.topic_identity.return_value = ("cluster", "topic-id")
    await engine._verify_target()
    assert await engine._read_snapshot() == item


async def test_snapshot_preload_cannot_evict_live_input(engine, tmp_path):
    from dataclasses import replace

    from sink_service.application.history_buffer import Record

    engine.target_binding = (tmp_path, "service")
    engine._source_epoch = "stream/durable"
    await engine._verify_target()
    buf = engine.buffer
    buf.budget = replace(buf.budget, count=1)
    now = time.time()
    item = Record(b"k", 0, b"value", now, "device", "sample", 1)
    snap = engine._snapshot_file()
    snap.save([item], time.monotonic() + 3)
    assert buf.admit(replace(item, sample="live"), now)
    assert await engine._read_snapshot() is None
    assert snap.offset == 0 and not buf.loss
    assert not buf.take(time.monotonic(), now)
    assert next(iter(buf.flight.values())).sample == "live"
    buf.finish({0}, replay=False)
    assert await engine._read_snapshot() == item


@pytest.mark.parametrize("submitted", [False, True])
async def test_shutdown_freezes_only_unsent_history(engine, tmp_path, submitted):
    """另一路未决或本任务卡在验代、原生确认时，已知未发记录仍应可恢复。"""
    from dataclasses import replace

    from sink_service.application.history_buffer import Record
    from sink_service.infrastructure.history_snapshot import HistorySnapshot
    from sink_service.infrastructure.worker_process import SinkDataWorker

    engine.target_binding = (tmp_path, "service")
    engine._source_epoch = "stream/durable"
    engine.scope = "frozen-route"
    await engine._verify_target()
    engine._snapshot_read = False
    engine.buffer.budget = replace(engine.buffer.budget, drain_ms=30)
    first, second = [
        Record(b"k", 0, name.encode(), time.time(), "device", name, 1)
        for name in ("first", "second")
    ]
    entered = asyncio.Event()
    release = asyncio.Event()

    async def held(*args, **kwargs):
        entered.set()
        await release.wait()
        return BatchOutcome((0,), (0,)) if submitted else ("cluster", "topic-id")

    engine._adapter.write_encoded_batch = AsyncMock(side_effect=held if submitted else None)
    if not submitted:
        engine._adapter.topic_identity = AsyncMock(side_effect=held)
    assert engine.buffer.admit(first, time.time())
    engine._task = asyncio.create_task(engine._write_loop())
    worker = object.__new__(SinkDataWorker)
    worker._reliable_quota = None
    worker._producers = {}
    sibling = Mock(_task=None, save_remaining=AsyncMock())
    sibling.buffer.budget.drain_ms = 30
    worker._reliable = {"blocked": engine, "sibling": sibling}
    try:
        await asyncio.wait_for(entered.wait(), 2)
        assert engine.buffer.admit(second, time.time())
        with pytest.raises(RuntimeError, match="UNSETTLED"):
            await worker.drain_reliable(tmp_path / "owner", time.monotonic() + 0.5)
        assert worker._shutdown_failed and not engine._task.done()
        sibling.save_remaining.assert_awaited_once()
        snapshot = engine._snapshot_file()
        assert snapshot is not None and snapshot.path.exists()
        cold = HistorySnapshot(
            tmp_path, "service/" + engine._definition.delivery_id, snapshot.binding, snapshot.limit
        )
        records = []
        while (record := cold.peek()) is not None:
            records.append(record)
            cold.advance()
        assert records == ([second] if submitted else [first, second])
    finally:
        release.set()
        await asyncio.wait_for(engine._task, 2)
    assert engine._adapter.write_encoded_batch.await_count == int(submitted)


@pytest.mark.parametrize("result", ["success", "retry", "cancel"])
async def test_snapshot_during_native_settlement(engine, tmp_path, result):
    """冷读应保留旧快照未读段和当前队列，仅合并迟到的可重试失败。"""
    from sink_service.application.history_buffer import Record

    engine.target_binding = (tmp_path, "service")
    engine._source_epoch = "stream/durable"
    engine.scope = "frozen-route"
    await engine._verify_target()
    old, unread, active, queued = [
        Record(b"k", 0, name.encode(), time.time(), "device", name, 1)
        for name in ("old", "unread", "active", "queued")
    ]
    snapshot = engine._snapshot_file()
    snapshot.save((old, unread), time.monotonic() + 3)
    await engine._prefetch()
    assert list(engine.buffer.history.values()) == [old]
    engine._adapter.write_encoded_batch = AsyncMock(return_value=BatchOutcome((0,), (0,)))
    assert await send_one(engine)
    assert engine.snapshot_admitted == engine.snapshot_confirmed == 1
    entered = asyncio.Event()
    release = asyncio.Event()

    async def write(*args, **kwargs):
        entered.set()
        await release.wait()
        if result == "retry":
            return BatchOutcome((), (), "not submitted")
        return BatchOutcome((0,), (0,))

    engine._adapter.write_encoded_batch = write
    assert engine.buffer.admit(active, time.time())
    engine._task = asyncio.create_task(send_one(engine))
    await asyncio.wait_for(entered.wait(), 2)
    assert engine.buffer.admit(queued, time.time())
    engine._stop.set()
    saving = asyncio.create_task(engine.save_remaining(time.monotonic() + 3))
    try:
        async with asyncio.timeout(2):
            while engine.snapshot is not None:
                await asyncio.sleep(0.005)
        if result == "cancel":
            engine._task.cancel()
        release.set()
        assert await saving
    finally:
        release.set()
        await asyncio.gather(engine._task, return_exceptions=True)
    cold = engine._snapshot_file()
    records = []
    while (record := cold.peek()) is not None:
        records.append(record)
        cold.advance()
    assert records == [unread, queued] + ([active] if result == "retry" else [])
    assert engine.buffer.loss["unknown"] == int(result == "cancel")


async def test_snapshot_failure_is_not_a_clean_worker_exit(engine, tmp_path):
    """离线且无已核验的原目标时不写无绑定快照，也不返回正常退出。"""
    from sink_service.application.history_buffer import Record
    from sink_service.infrastructure.worker_process import SinkDataWorker

    engine.target_binding = (tmp_path, "service")
    engine._source_epoch = "stream/durable"
    engine.scope = "frozen-route"
    assert engine.buffer.admit(Record(b"k", 0, b"data", time.time(), "d", "s", 1), time.time())
    worker = object.__new__(SinkDataWorker)
    worker._reliable_quota = None
    worker._producers = {}
    worker._reliable = {"offline": engine}
    worker.stop = AsyncMock()
    with pytest.raises(RuntimeError, match="snapshot incomplete"):
        await worker.drain_reliable(tmp_path / "owner", time.monotonic() + 3)
    worker.stop.assert_awaited_once()
    assert worker._shutdown_failed
    assert not list(tmp_path.glob("history-*"))


async def test_offline_probe_at_shutdown_keeps_unsent(engine):
    await engine._process_window([_source(1)], 0.1)

    async def blocked():
        await asyncio.Event().wait()

    engine._adapter.topic_identity.side_effect = blocked
    engine._adapter.write_encoded_batch = AsyncMock()
    engine._stop.set()
    engine._drain_until = time.monotonic() + 0.05
    async with asyncio.timeout(1):
        assert not await send_one(engine)
    assert not engine._submitted and len(engine.buffer) == 1
    assert "preflight timeout" in engine._writer_error
    engine._drain_until = time.monotonic() + 5
    await engine._write_loop()
    assert engine._adapter.topic_identity.await_count == 1
    engine._adapter.write_encoded_batch.assert_not_awaited()


async def test_stop_does_not_take_another_source_window(engine):
    messages = [_source(i) for i in range(33)]
    original = engine._admit

    async def stop_after_first(message):
        engine._stop.set()
        return await original(message)

    engine._admit = stop_after_first
    assert not await engine._process_window(messages, 0.1)
    assert all(m.ack.await_count == 0 for m in messages[:32])
    messages[32].ack.assert_not_awaited()
    assert len(engine.buffer.current) == 32


@pytest.mark.parametrize(("recover", "handoff"), [(True, False), (False, False), (False, True)])
async def test_shutdown_isolates_quota_waiters_from_pending_batch(
    tmp_path, monkeypatch, recover, handoff
):
    """同一 Kafka 出口 17 路争用四份额度，冷读不得遗漏等待者或重投已提交项。"""
    from dataclasses import replace

    from sink_service.application.history_buffer import Record
    from sink_service.infrastructure.adapters.outbound.kafka_pool import SharedKafkaOutput

    monkeypatch.setenv("WIND_HUB_SINK_SEMANTICS_DIR", str(tmp_path))
    worker = _worker()
    worker._reliable.clear()
    quota = worker._reliable_quota
    writer = AsyncMock()
    writer.topic_identity.return_value = ("cluster", "topic")
    shared = SharedKafkaOutput(writer, quota=quota, sink_id="kafka-main")
    release = asyncio.Event()
    sent = []

    async def hold(payloads, **kwargs):
        sent.extend(payloads)
        await release.wait()
        return BatchOutcome((0,), (0,))

    writer.write_encoded_batch.side_effect = hold
    for i in range(17):
        r = _worker()._reliable["delivery-rel"]
        key = f"run-{i}"
        r._definition = replace(r._definition, delivery_id=key)
        r._adapter = shared.handle()
        r.output_quota = quota
        r.scope = "route"
        r.target_binding = (tmp_path, "service")
        r._source_epoch = "stream/durable"
        r.replay_unconfirmed = handoff
        r.buffer.budget = replace(r.buffer.budget, drain_ms=30)
        worker._reliable[key] = r
        await r._verify_target()
        assert r.buffer.admit(
            Record(key.encode(), i, key.encode(), time.time(), key, key, 1), time.time()
        )
        r._task = asyncio.create_task(send_one(r))
    runtimes = list(worker._reliable.values())
    try:
        async with asyncio.timeout(3):
            while len(sent) != 4 or not all(r._submitted for r in runtimes):
                await asyncio.sleep(0.005)
        shutdown = asyncio.create_task(
            worker.drain_reliable(tmp_path / "marker", time.monotonic() + (2 if recover else 0.5))
        )
        async with asyncio.timeout(1):
            while sum(r._task.done() for r in runtimes) < 13:
                await asyncio.sleep(0.005)
        assert quota.in_flight == len(sent) == 4
        if recover:
            release.set()
            await shutdown
        elif handoff:
            await shutdown
            assert worker.handoff_count == 4
        else:
            with pytest.raises(RuntimeError, match="UNSETTLED"):
                await shutdown
            assert quota.in_flight == 4
        saved = []
        uncertain = []
        for r in runtimes:
            cold = r._snapshot_file()
            while (item := cold.peek()) is not None:
                if item.unconfirmed:
                    uncertain.append(item.payload)
                else:
                    saved.append(item.payload)
                cold.advance()
        assert sorted(uncertain) == (sorted(sent) if handoff else [])
        assert len(saved) == 13
        assert sorted(saved + sent) == sorted(k.encode() for k in worker._reliable)
    finally:
        release.set()
        await asyncio.gather(*(r._task for r in runtimes if r._task is not None))
        if not recover:
            await worker.stop()


async def test_snapshot_retry_shares_memory_replay_and_preserves_file(
    engine, tmp_path, monkeypatch
):
    from sink_service.application.history_buffer import Record

    engine.target_binding = (tmp_path, "service")
    engine._source_epoch = "stream/durable"
    await engine._verify_target()
    file = engine._snapshot_file()
    now = time.time()
    stored = Record(b"k", 0, b"stored", now, "device", "disk", 1)
    live = Record(b"m", 0, b"live", now, "device", "memory", 1)
    file.save([stored], time.monotonic() + 3)
    with monkeypatch.context() as patch:
        patch.setattr(file, "peek", Mock(side_effect=OSError("transient")))
        await engine._prefetch()
        assert not file.offset and engine._snapshot_read and not engine._snapshot_error
    assert engine.buffer.admit(live, now, late=True)
    await engine._prefetch()
    assert file.path.exists()
    assert engine.snapshot_admitted == 1 and engine.snapshot_confirmed == 0
    assert list(engine.buffer.history.values()) == [stored, live]
    engine._adapter.write_encoded_batch = AsyncMock(return_value=BatchOutcome((0,), (0,)))
    assert await send_one(engine)
    assert engine.snapshot_confirmed == 1
    assert list(engine.buffer.history.values()) == [live]


@pytest.mark.parametrize("handoff", [False, True])
async def test_producer_close_respects_settlement_ownership(handoff):
    from sink_service.infrastructure.adapters.outbound.realtime_adapters import KafkaOutput

    output = KafkaOutput(servers=["127.0.0.1:9092"], topic="test", timeout_ms=1000)
    producer = Mock(stop=AsyncMock())
    output._producer = producer
    released = asyncio.Event()
    settlement = asyncio.create_task(released.wait())
    output._settlements.add(settlement)
    closing = asyncio.create_task(output.close_after_handoff() if handoff else output.close())
    try:
        await asyncio.sleep(0)
        assert producer.stop.await_count == int(handoff)
        assert not settlement.done() and not closing.done()
    finally:
        released.set()
        await asyncio.wait_for(closing, 1)
    producer.stop.assert_awaited_once()
    assert output._producer is None


async def test_interleaved_device_window_is_ordered_and_settled_per_key(engine):
    from sink_service.application.history_buffer import Record

    entered = asyncio.Event()
    calls = {}

    async def write(payloads, *, key, stripe):
        calls[key] = payloads
        if len(calls) == 2:
            entered.set()
        await asyncio.wait_for(entered.wait(), 2)
        if key == b"a":
            return BatchOutcome((0, 1), (0, 1))
        return BatchOutcome((), (), "temporarily unavailable")

    engine._adapter.write_encoded_batch = write
    for i, key in enumerate((b"a", b"b", b"a")):
        record = Record(key, int(key == b"b"), bytes([i]), time.time(), key.decode(), str(i), 1)
        assert engine.buffer.admit(record, time.monotonic())
    assert not await send_one(engine)
    assert calls == {b"a": (bytes([0]), bytes([2])), b"b": (bytes([1]),)}
    assert [r.sample for r in engine.buffer.history.values()] == ["1"]
    assert engine.delivered_total == 2


@pytest.mark.parametrize("state", ["confirmed", "pending", "corrupt", "generation"])
async def test_restart_preserves_write_responsibility(engine, tmp_path, state):
    engine.target_binding = (tmp_path, "service")
    engine._source_epoch = "stream/durable"
    msg = _source(4)
    msg.ack.side_effect = TimeoutError()
    result = (
        BatchOutcome((), (), "unknown", native_unknown=True)
        if state == "pending"
        else BatchOutcome((0,), (0,))
    )
    engine._adapter.write_encoded_batch = AsyncMock(return_value=result)
    assert await engine._process_window([msg], 0.1)
    assert not await send_one(engine)
    store = engine._receipt_store
    assert store.load()[5][0] == ("pending" if state == "pending" else "confirmed")
    if state == "corrupt":
        store.path.write_bytes(b"{}")
    if state == "generation":
        engine._source_epoch = "another/durable"
    engine._receipts.clear()
    engine._receipt_store = None
    engine._target_epoch = None
    msg.ack = AsyncMock()
    assert await engine._process_window([msg], 0.1)
    assert await send_one(engine) is (state == "confirmed")
    engine._adapter.write_encoded_batch.assert_awaited_once()
    if state == "confirmed":
        msg.ack.assert_awaited_once()
        assert not store.load()
    else:
        msg.ack.assert_not_awaited()


async def test_checkpoint_failure_blocks_dispatch(engine, tmp_path, monkeypatch):
    engine.target_binding = (tmp_path, "service")
    engine._source_epoch = "stream/durable"
    msg = _source(4)
    engine._adapter.write_encoded_batch = AsyncMock()
    await engine._verify_target()
    monkeypatch.setattr(engine._receipt_store, "save", Mock(side_effect=OSError("disk full")))
    assert await engine._process_window([msg], 0.1)
    assert not await send_one(engine)
    engine._adapter.write_encoded_batch.assert_not_awaited()
    msg.ack.assert_not_awaited()


async def test_invalid_reprojection_cannot_ack_pending_receipt(engine, tmp_path):
    engine.target_binding = (tmp_path, "service")
    engine._source_epoch = "stream/durable"
    await engine._verify_target()
    engine._receipt_store.save({5: ("pending", "a" * 64)})
    engine._receipt_store = None
    msg = _source(4)
    msg.data = b"invalid"
    engine._dead_letter = AsyncMock()
    assert not await engine._process_window([msg], 0.1)
    engine._dead_letter.assert_not_awaited()
    msg.ack.assert_not_awaited()
    msg.retry.assert_awaited_once()


@pytest.mark.parametrize("normal,corrupt", [(True, False), (False, False), (True, True)])
async def test_source_handoff_requires_durable_proof(engine, tmp_path, normal, corrupt):
    from dataclasses import replace

    worker = _worker()
    worker._reliable = {"delivery-rel": engine}
    engine.buffer.budget = replace(engine.buffer.budget, drain_ms=15)
    engine.target_binding = (tmp_path, "site")
    engine._source_epoch = "stream/durable"
    entered, release = asyncio.Event(), asyncio.Event()

    async def held(*args, **kwargs):
        entered.set()
        await release.wait()
        return BatchOutcome((0,), (0,))

    engine._adapter.write_encoded_batch = AsyncMock(side_effect=held)
    msg = _source(1)
    assert await engine._process_window([msg], 0.1)
    engine._task = asyncio.create_task(send_one(engine))
    try:
        await asyncio.wait_for(entered.wait(), 2)
        if corrupt:
            engine._receipt_store.save({})
        stopping = worker.drain_reliable(
            tmp_path / "marker", time.monotonic() + 0.4, normal_stop=normal
        )
        if normal and not corrupt:
            await stopping
            assert worker.handoff_count == 1
            assert engine._receipt_store.load()[2][0] == "pending"
        else:
            with pytest.raises(RuntimeError, match="UNSETTLED"):
                await stopping
            assert not worker.handoff_count
        msg.ack.assert_not_awaited()
    finally:
        release.set()
        await engine._task


async def test_receipt_pressure_uses_contiguous_ack_floor_only(engine, tmp_path):
    engine.target_binding = (tmp_path, "site")
    engine._source_epoch = "stream/durable"
    engine._reliable["pull_max_messages"] = 1024
    await engine._verify_target()
    rows = {seq: ("confirmed", "b" * 64) for seq in range(1, 2049)}
    engine._receipt_store.save(rows)
    engine._receipts = rows
    js = engine._client = Mock()
    js.jetstream.return_value = js
    js.stream_info = AsyncMock(return_value=SimpleNamespace(created="stream"))
    info = SimpleNamespace(created="durable", ack_floor=SimpleNamespace(stream_seq=2048))
    js.consumer_info = AsyncMock(return_value=info)
    engine._adapter.write_encoded_batch = AsyncMock(return_value=BatchOutcome((0,), (0,)))
    msg = _source(2048)
    assert await engine._process_window([msg], 0.1)
    assert await send_one(engine)
    msg.ack.assert_awaited_once()
    assert engine._receipt_store.load() == {}
    rows[7] = ("pending", "a" * 64)
    info.ack_floor.stream_seq = 2047
    assert await engine._retained(rows) == {7: rows[7], 2048: rows[2048]}
    info.created = "other"
    with pytest.raises(RuntimeError, match="generation"):
        await engine._retained(rows)


@pytest.mark.parametrize("valid", [True, False])
async def test_operator_readback_is_bound_and_never_republishes(
    engine, tmp_path, monkeypatch, valid
):
    import hashlib

    import aiokafka

    from sink_service.infrastructure.receipt_recovery import reconcile

    engine.scope = "route"
    engine.target_binding = (tmp_path, "farm")
    engine._source_epoch = "stream/durable"
    await engine._verify_target()
    store = engine._receipt_store
    digest = hashlib.sha256(b"record").hexdigest()
    store.save({9: ("pending", digest)})
    (tmp_path / ".ownership.lock").touch()
    proof = tmp_path / "proof.json"
    proof.write_text(
        json.dumps(
            {
                "binding": store.binding,
                "entries": [{"sequence": 9, "partition": 0, "offset": 2, "sha256": digest}],
            }
        )
    )
    kafka = Mock(
        start=AsyncMock(),
        stop=AsyncMock(),
        getone=AsyncMock(
            return_value=SimpleNamespace(
                topic=engine._topic,
                partition=0,
                offset=2,
                value=b"record" if valid else b"conflicting",
            )
        ),
    )
    monkeypatch.setattr(aiokafka, "AIOKafkaConsumer", Mock(return_value=kafka))
    monkeypatch.setattr(
        "sink_service.infrastructure.adapters.outbound.kafka_identity.topic_identity",
        AsyncMock(return_value=("cluster", "topic-id")),
    )
    args = (tmp_path, "farm", engine._definition.delivery_id, ["server"], "AR329-TEST", proof)
    marker = tmp_path / "old.owner"
    marker.touch()
    with pytest.raises(RuntimeError, match="ownership"):
        await reconcile(*args)
    marker.unlink()
    if valid:
        assert await reconcile(*args) == 1
        assert store.load() == {9: ("confirmed", digest)}
    else:
        with pytest.raises(RuntimeError, match="readback"):
            await reconcile(*args)
        assert store.load() == {9: ("pending", digest)}
    kafka.stop.assert_awaited_once()
    kafka.commit.assert_not_called()


@pytest.mark.real_service
async def test_cold_restart_reclaims_only_acknowledged_sources(engine, nats_service, tmp_path):
    """真实 Durable 用乱序 ACK 验证首次加载和后续连续下界推进。"""
    name = f"REC_{uuid4().hex}"
    durable = engine._durable_id(engine._definition.delivery_id)
    async with AsyncExitStack() as stack:
        client = await nats.connect(nats_service, max_reconnect_attempts=0)
        stack.push_async_callback(client.close)
        js = client.jetstream()
        stream = await js.add_stream(name=name, subjects=[name], storage=StorageType.FILE)
        stack.push_async_callback(js.delete_stream, name)
        consumer = await js.add_consumer(name, config=ConsumerConfig(durable_name=durable))
        engine._client = client
        engine._nats = {**engine._nats, "reliable_stream": name}
        engine._source_epoch = f"{stream.created}/{consumer.created}"
        engine.target_binding = (tmp_path, "site")
        await engine._verify_target()
        for i in range(3):
            await js.publish(name, bytes([i]))
        pull = BoundedPull(client, name, durable, messages=3, size=10000, wait_ms=1000)
        first, second, third = await pull.fetch()
        rows = {1: ("confirmed", "1" * 64), 2: ("confirmed", "2" * 64), 3: ("pending", "3" * 64)}
        engine._receipt_store.save(rows)
        await second.ack(timeout=2)
        engine._receipt_store = None
        await engine._verify_target()
        assert engine._receipts == rows
        await first.ack(timeout=2)
        await engine._reclaim_confirmed()
        assert engine._receipt_store.load() == {3: rows[3]}
        assert (await js.consumer_info(name, durable)).num_ack_pending == 1
        await third.extend()
