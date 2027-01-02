"""有界拉取、按设备聚合和逐源消息确认。"""

import asyncio
import time
from contextlib import AsyncExitStack
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import nats
import pytest
from nats.aio.client import Client
from nats.js.api import ConsumerConfig, DiscardPolicy, StorageType

from contracts import acquisition_frame as frame
from contracts.ordered_values import micros
from core.domain.history_batch import Member, unpack
from sink_service.domain.value_objects.outcome import BatchOutcome
from sink_service.infrastructure.adapters.inbound.reliable_message import BoundedPull
from tests.sink_service.delivery.ack_observation import observed_ack
from tests.sink_service.kafka.kafka_producer_fake import build_producer_env
from tests.sink_service.kafka.test_iec104_reliable_projection import _batch, _runtime, _table
from tests.sink_service.test_p1_idempotence_and_redis_db import _worker
from tests.support.frame import layout, route, wire

pytestmark = [pytest.mark.module, pytest.mark.functional]


@pytest.fixture
def engine(tmp_path, monkeypatch):
    monkeypatch.setenv("WIND_HUB_SINK_SEMANTICS_DIR", str(tmp_path))
    runtime = _worker(partitions=5)._reliable["delivery-rel"]
    binding = _runtime(_table())
    runtime._indices = binding._indices
    runtime._selector["partitions"] = {"WTG_I104_SIM": 0}
    runtime._columns = binding._columns
    runtime._sources = binding._sources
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
    engine._batch = 1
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
        repeated = _source(0, redelivery=True)
        assert await engine._process_window([repeated], 0.1)
        repeated.extend.assert_awaited_once()
        repeated.ack.assert_not_awaited()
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


async def test_ack_loss_releases_record_and_allows_redelivery(engine):
    msg = _source(1)
    msg.metadata.stream_sequence = 7
    msg.ack.side_effect = [TimeoutError(), None]
    engine._adapter.write_encoded_batch = AsyncMock(return_value=BatchOutcome((0,), (0,)))
    assert await engine._process_window([msg], 0.1)
    assert await send_one(engine)
    assert await engine._process_window([msg], 0.1)
    assert not engine.buffer and engine.acknowledged_batches_total == 1
    assert engine._adapter.write_encoded_batch.await_count == 1 and engine.source_ack_failures == 1
    assert engine.buffer.duplicate_hits == 1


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
        info = await observed_ack(js, name, "window", 5)
        assert info.num_pending == info.num_ack_pending == 0


@pytest.mark.real_service
async def test_existing_durable_preserves_cursor_and_rejects_wrong_discard(engine, nats_service):
    """先按旧额度确认第一条，原位升级后只允许把第二条坏消息移入死信。"""
    name = f"RQ_{uuid4().hex}"
    dlq = f"DLQ_{name}"
    durable = engine._durable_id(engine._definition.delivery_id)
    prefix = f"{name}.{engine._selector['collector_task_id']}"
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
        before = await observed_ack(js, name, durable, 1)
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
        info = await observed_ack(js, name, durable, 2)
        assert info.created == before.created
        assert info.config.max_ack_pending == 1024
        assert info.ack_floor.stream_seq == 2
        assert engine.received_batches_total == engine.dlq_invalid_batches_total == 1
        assert (await js.stream_info(dlq)).state.messages == 1
        engine._adapter.write_encoded_batch.assert_not_awaited()


async def test_unknown_result_allows_only_source_redelivery(engine):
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
    assert engine._adapter.write_encoded_batch.await_count == 2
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
        farm=source.wind_farm_id,
        collector=source.collector_id,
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
            item.at
            for builder, _, _ in env["producer"].submissions
            for _, record in builder.records
            for item in unpack(record)[1]
        ]
        assert ids == [micros(source.sample_time) - (1024 - i) * 1000 for i in range(1024)]
        assert engine.delivered_total == engine.acknowledged_batches_total == 1024
        assert (await observed_ack(js, name, "window", 1024)).ack_floor.stream_seq == 1024


async def test_expired_pull_cannot_ack_late_response_or_reuse_inbox():
    """首窗超时后，迟到消息仍归 Broker，后续独立拉取按实际投递逐条确认。"""

    late = SimpleNamespace(
        data=b"old",
        subject="x",
        headers={},
        reply="old",
        ack=AsyncMock(),
        metadata=SimpleNamespace(num_pending=0, num_delivered=2, timestamp=None),
    )
    fresh = SimpleNamespace(
        data=b"new",
        subject="x",
        headers={},
        reply="new",
        ack=AsyncMock(),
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
    late.ack.assert_not_awaited()
    await messages[1].ack(1)
    late.ack.assert_awaited_once()


async def test_pull_owns_buffered_delivery_at_deadline():
    msg = SimpleNamespace(
        data=b"sample",
        subject="x",
        headers={},
        reply="ack",
        metadata=SimpleNamespace(num_pending=0, num_delivered=1, timestamp=None),
        ack=AsyncMock(),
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
    msg.ack.assert_not_awaited()
    await delivery.ack(1)
    msg.ack.assert_awaited_once()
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
        ack=AsyncMock(),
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
    raw.ack.assert_not_awaited()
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


@pytest.mark.real_service
async def test_two_ack_interruptions_against_same_durable(engine, nats_service, monkeypatch):
    """真实 JetStream 第一次未发 ACK，第二次丢回执，允许源端重投。"""
    name = "ACK_" + uuid4().hex
    durable = engine._durable_id(engine._definition.delivery_id)
    sample = _source(1)
    async with AsyncExitStack() as stack:
        client = await nats.connect(nats_service, max_reconnect_attempts=0)
        stack.push_async_callback(client.close)
        js = client.jetstream()
        await js.add_stream(name=name, subjects=[sample.subject], max_bytes=16777216, max_age=300)
        stack.push_async_callback(js.delete_stream, name)
        await js.add_consumer(
            name, config=ConsumerConfig(durable_name=durable, max_ack_pending=8, ack_wait=0.25)
        )
        engine._client = client
        engine._nats["reliable_stream"] = name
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
                assert await send_one(engine)

            if index == 1:
                (again,) = await pull.fetch()
                assert again.metadata.num_delivered == 2
                assert await engine._process_window([again], 0.1)
                assert not engine.buffer and engine.buffer.duplicate_hits == 1
            assert engine._adapter.write_encoded_batch.await_count == index
            check = await observed_ack(js, name, durable, index)
            assert check.ack_floor.stream_seq == index and check.num_ack_pending == 0
        assert engine.acknowledged_batches_total == 1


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


async def test_producer_close_respects_settlement_ownership():
    from sink_service.infrastructure.adapters.outbound.realtime_adapters import KafkaOutput

    output = KafkaOutput(servers=["127.0.0.1:9092"], topic="test", timeout_ms=1000)
    producer = Mock(stop=AsyncMock())
    output._producer = producer
    released = asyncio.Event()
    settlement = asyncio.create_task(released.wait())
    output._settlements.add(settlement)
    closing = asyncio.create_task(output.close())
    try:
        await asyncio.sleep(0)
        assert producer.stop.await_count == 0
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
        engine._batch = 1
        record = Record(
            key,
            int(key == b"b"),
            Member(i, 1, bytes([i])).encode(),
            time.time(),
            key.decode(),
            str(i),
            1,
        )
        assert engine.buffer.admit(record, time.monotonic())
    assert not await send_one(engine)
    assert {key: tuple(unpack(v)[1][0].body for v in values) for key, values in calls.items()} == {
        b"a": (bytes([0]), bytes([2])),
        b"b": (bytes([1]),),
    }
    assert [r.sample for r in engine.buffer.history.values()] == ["1"]
    assert engine.delivered_total == 2


async def test_confirmed_delivery_never_needs_disk_receipts(engine, tmp_path):
    engine.target_binding = (tmp_path, "service")
    engine._adapter.write_encoded_batch = AsyncMock(return_value=BatchOutcome((0,), (0,)))
    for seq in range(3):
        message = _source(seq)
        message.ack.side_effect = TimeoutError
        assert await engine._process_window([message], 0.1)
        assert await send_one(engine)
        assert not engine.buffer and not engine.buffer.sources
        assert engine.buffer.used == 0
    assert engine.source_ack_failures == 3
    assert len(list(tmp_path.glob("*.target.json"))) == 1
    assert not list(tmp_path.glob("*.receipt*"))
    engine._target_epoch = None
    engine._adapter.topic_identity.return_value = ("cluster", "replacement")
    with pytest.raises(RuntimeError, match="generation mismatch"):
        await engine._verify_target()


async def test_post_write_generation_change_never_acknowledges_source(engine):
    source = _source(1)
    engine._adapter.write_encoded_batch = AsyncMock(return_value=BatchOutcome((0,), (0,)))
    engine._adapter.topic_identity.side_effect = [("cluster", "old"), ("cluster", "new")]
    assert await engine._process_window([source], 0.1)
    assert not await send_one(engine)
    source.ack.assert_not_awaited()
    assert engine.buffer.returned["unknown"] == 1
    assert not engine.delivered_total


async def test_shutdown_drains_group_already_in_validation(engine):
    entered, release = asyncio.Event(), asyncio.Event()
    admit = engine._admit
    message = _source(5400)

    async def pause(item):
        entered.set()
        await release.wait()
        return await admit(item)

    engine._admit = pause
    engine._adapter.write_encoded_batch = AsyncMock(return_value=BatchOutcome((0,), (0,)))
    group = asyncio.create_task(engine._process_window([message], 0.1))
    await asyncio.wait_for(entered.wait(), 1)
    engine._drain_until = time.monotonic() + 2
    engine._stop.set()
    writer = asyncio.create_task(engine._write_loop())
    await asyncio.sleep(0)
    message.ack.assert_not_awaited()
    release.set()
    await asyncio.wait_for(asyncio.gather(group, writer), 3)
    message.ack.assert_awaited_once()
    assert not engine.buffer


@pytest.mark.parametrize("batch,linger", [(1, 0), (16, 1), (32, 5), (64, 10), (128, 5)])
async def test_ready_batch_thresholds_and_logical_ack(engine, batch, linger):
    """仍在接纳时限时合并，窗口完结立即提交，逻辑确认逐源展开。"""
    from dataclasses import replace

    engine.buffer.budget = replace(engine.buffer.budget, count=128, memory=1048576)
    engine._batch = batch
    engine._linger_ms = linger
    engine._batch_bytes = 131072
    messages = [_source(i) for i in range(65)]
    assert await engine._process_window(messages[:1], 0.1)
    engine._admitting = True
    first = next(iter(engine.buffer.current.values()))
    assert engine._coalesce_delay(first.queued_at) == pytest.approx(linger / 1000)
    assert engine._coalesce_delay(first.queued_at + 0.011) == 0
    engine._admitting = False
    assert engine._coalesce_delay(first.queued_at) == 0
    assert await engine._process_window(messages[1:], 0.1)
    sizes = []

    async def send(payloads, *, key, stripe):
        sizes.extend(len(unpack(data)[1]) for data in payloads)
        indexes = tuple(range(len(payloads)))
        return BatchOutcome(indexes, indexes)

    engine._adapter.write_encoded_batch = send
    assert await send_one(engine)
    assert sizes == [min(batch, 65 - i) for i in range(0, 65, batch)]
    assert all(m.ack.await_count == 1 for m in messages)


@pytest.mark.real_service
@pytest.mark.parametrize("level", ["raw", "protocol", "business"])
async def test_cross_window_duplicate(engine, nats_service, level):
    """同一消息标识先在窗口内去重，窗口外入流两次，核对两次源确认和唯一目标成员。"""
    from dataclasses import replace

    from core.domain.business_projection import BusinessValue

    engine._data_level = level
    if level == "business":
        projection = SimpleNamespace(project=lambda name, value: BusinessValue(name, "W", value))
        engine._columns = {k: replace(v, projection=projection) for k, v in engine._columns.items()}
    source = _batch()
    samples = tuple(s.model_copy(update={"raw_payload_hex": "0102"}) for s in source.samples)
    payload = wire(source.model_copy(update={"samples": samples}))
    subject = route(source)
    name = "DUP_" + uuid4().hex
    engine._adapter.write_encoded_batch = AsyncMock(return_value=BatchOutcome((0,), (0,)))
    async with AsyncExitStack() as stack:
        client = await nats.connect(nats_service, max_reconnect_attempts=0)
        stack.push_async_callback(client.close)
        js = client.jetstream()
        await js.add_stream(name=name, subjects=[subject], duplicate_window=0.5, max_age=60)
        stack.push_async_callback(js.delete_stream, name)
        await js.add_consumer(name, config=ConsumerConfig(durable_name="check"))
        pull = BoundedPull(client, name, "check", messages=1, size=100000, wait_ms=1000)
        headers = {"Nats-Msg-Id": name}
        assert (await js.publish(subject, payload, headers=headers)).seq == 1
        assert (await js.publish(subject, payload, headers=headers)).duplicate
        for index in (1, 2):
            if index == 2:
                await asyncio.sleep(1.1)
                assert (await js.publish(subject, payload, headers=headers)).seq == 2
            (msg,) = await pull.fetch()
            assert msg.metadata.stream_sequence == index
            assert await engine._process_window([msg], 0.1)
            if engine.buffer:
                assert await send_one(engine)
            await observed_ack(js, name, "check", index)
        assert (await js.stream_info(name)).state.messages == 2
        assert engine.acknowledged_batches_total == 2
        assert engine._adapter.write_encoded_batch.await_count == 1
        assert len(unpack(engine._adapter.write_encoded_batch.await_args.args[0][0])[1]) == 1


async def test_inflight_duplicate_and_changed_topic(engine):
    first, copy = _source(0), _source(1)
    copy.data = first.data
    engine._adapter.write_encoded_batch = AsyncMock(return_value=BatchOutcome((0,), (0,)))
    assert await engine._process_window([first, copy], 0.15)
    assert len(engine.buffer) == 1
    copy.ack.assert_not_awaited()
    copy.retry.assert_awaited_once_with(delay=0.15)
    assert await send_one(engine)
    engine._adapter.topic_identity.return_value = ("cluster", "recreated")
    assert not await engine._process_window([copy], 0.15)
    copy.ack.assert_not_awaited()
    assert copy.retry.await_count == 2 and not engine.buffer
    assert engine._adapter.write_encoded_batch.await_count == 1


@pytest.mark.parametrize("confirmed", [True, False])
async def test_conflicting_history_requires_durable_isolation(engine, confirmed):
    original, conflict = _source(0), _source(1)
    source = _batch()
    original.data = wire(source)
    changed = source.samples[0].model_copy(update={"value": 1939})
    conflict.data = wire(source.model_copy(update={"samples": (changed, *source.samples[1:])}))
    engine._adapter.write_encoded_batch = AsyncMock(return_value=BatchOutcome((0,), (0,)))
    assert await engine._process_window([original], 0.1)
    if confirmed:
        assert await send_one(engine)
    engine._dead_letter = AsyncMock(side_effect=[TimeoutError(), None])
    assert not await engine._process_window([conflict], 0.1)
    conflict.ack.assert_not_awaited()
    assert await engine._process_window([conflict], 0.1)
    conflict.ack.assert_awaited_once()
    assert "conflicting projection" in engine._dead_letter.await_args.args[1]
    if not confirmed:
        assert await send_one(engine)
    assert engine.buffer.identity_conflicts == 2
    assert engine._adapter.write_encoded_batch.await_count == 1


async def test_evicted_confirmations_allow_safe_replay(engine):
    from dataclasses import replace

    engine._adapter.write_encoded_batch = AsyncMock(return_value=BatchOutcome((0,), (0,)))
    msg = _source(0)
    assert await engine._process_window([msg], 0.1)
    assert await send_one(engine)
    old = engine.buffer.budget
    engine.buffer.budget = replace(old, memory=1024)
    assert engine.buffer.evictions == 1 and engine.buffer.index_bytes == 0
    engine.buffer.budget = old
    assert await engine._process_window([msg], 0.1)
    assert await send_one(engine)
    assert engine._adapter.write_encoded_batch.await_count == 2
