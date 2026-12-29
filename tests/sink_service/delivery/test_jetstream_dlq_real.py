"""隔离 JetStream 验证分片死信持久写入、源重投去重与独立读回。"""

import asyncio
import base64
import hashlib
import json
from contextlib import AsyncExitStack
from pathlib import Path
from uuid import uuid4

import nats
import pytest
from nats.js.api import DiscardPolicy, StorageType, StreamConfig

from sink_service.application.reliable_engine import ReliableDeliveryEngine
from sink_service.domain.value_objects.delivery_definition import DeliveryDefinition
from sink_service.infrastructure.adapters.inbound.reliable_message import (
    JetStreamMessage,
)
from sink_service.infrastructure.reliable_runtime import CurrentReliableDeliveryRuntime
from tests.fixtures.services import r5_stack
from tests.sink_service.delivery.ack_observation import observed_ack

pytestmark = [pytest.mark.module, pytest.mark.functional, pytest.mark.real_service]


@pytest.fixture(autouse=True)
def _isolate_semantics(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """同一用例重启复用语义档案，不依赖容器挂载目录。"""
    monkeypatch.setenv("WIND_HUB_SINK_SEMANTICS_DIR", str(tmp_path / "semantics"))


@pytest.mark.asyncio
async def test_durable_redelivery_retains_one_complete_dlq_batch(nats_service: str) -> None:
    """只驱动生产死信适配器，源确认由测试控制，不据此断言 Kafka 消费或落库。"""
    await _exercise_dead_letter(nats_service)


@pytest.mark.asyncio
@pytest.mark.docker
async def test_dead_letter_survives_dedicated_broker_restart() -> None:
    # 只允许重启本用例创建的 Compose 项目，绝不重启外部 nats_service。
    assert r5_stack.docker_available(), "BLOCKED: isolated Docker required"
    stack = await asyncio.to_thread(r5_stack.up_stack)
    try:
        await _exercise_dead_letter(stack.nats, restart=stack)
    finally:
        await asyncio.to_thread(r5_stack.down_stack, stack)


async def _exercise_dead_letter(
    nats_service: str, *, restart: r5_stack.R5Stack | None = None
) -> None:
    suffix = uuid4().hex
    source, dlq = f"SRC_{suffix}", f"DLQ_{suffix}"
    payload = b"invalid:" + bytes(range(256)) * 1030
    async with AsyncExitStack() as cleanup:
        client = await nats.connect(nats_service, max_reconnect_attempts=0)
        cleanup.push_async_callback(client.close)
        js = client.jetstream()
        for stream in (source, dlq):
            await js.add_stream(
                config=StreamConfig(
                    name=stream,
                    subjects=[stream],
                    storage=StorageType.FILE,
                    discard=DiscardPolicy.NEW if stream == dlq else DiscardPolicy.OLD,
                    max_bytes=4 * 1024 * 1024,
                    max_age=300,
                )
            )
            if restart is None:
                cleanup.push_async_callback(js.delete_stream, stream)
        consumer = await js.pull_subscribe(source, durable="reader", stream=source)
        if restart is None:
            cleanup.push_async_callback(consumer.unsubscribe)
        published = await js.publish(source, payload)
        runtime = object.__new__(CurrentReliableDeliveryRuntime)
        ReliableDeliveryEngine.__init__(runtime, runtime)
        runtime._client = client
        runtime._definition = DeliveryDefinition("test-delivery", "sink", "reliable", "START")
        runtime._nats = {"dead_letter_stream": dlq, "dead_letter_subject": dlq}
        runtime._config_hash = "b" * 64
        runtime.dlq_invalid_batches_total = 0
        for attempt in (1, 2):
            (raw,) = await consumer.fetch(1, timeout=5)
            message = JetStreamMessage(raw)
            assert (
                raw.metadata.sequence.stream == published.seq
                and raw.metadata.num_delivered == attempt
            )
            await runtime._dead_letter(message, "invalid batch")
            assert runtime.dlq_invalid_batches_total == 1
            assert (await js.consumer_info(source, "reader")).num_ack_pending == 1
            if attempt == 1:
                await message.retry(delay=0.05)
            else:
                await message.ack(timeout=5)
        assert (await observed_ack(js, source, "reader", published.seq)).num_ack_pending == 0
        if restart is not None:
            # 先完成持久订阅清理，保留两条流供新连接独立核对。
            await consumer.unsubscribe()
            await client.close()
            await asyncio.to_thread(restart.stop_container, "nats")
            await asyncio.to_thread(restart.start_container, "nats")
        observer = await nats.connect(
            nats_service, max_reconnect_attempts=10, reconnect_time_wait=0.5
        )
        cleanup.push_async_callback(observer.close)
        reader = observer.jetstream()
        async with asyncio.timeout(15):
            while True:
                try:
                    info = await reader.stream_info(dlq)
                    break
                except (nats.js.errors.NotFoundError, nats.errors.TimeoutError):
                    await asyncio.sleep(0.2)
        assert info.state.messages == 2
        assert (await reader.consumer_info(source, "reader")).ack_floor.stream_seq == published.seq
        parts = []
        for seq in (1, 2):
            data = (await reader.get_msg(dlq, seq=seq)).data
            assert data is not None
            parts.append(json.loads(data))
        assert len({part["dead_letter_id"] for part in parts}) == 1
        assert len({part["part_id"] for part in parts}) == 2
        assert [part["part_index"] for part in parts] == [0, 1]
        for part in parts:
            assert part["part_count"] == 2 and part["source_sequence"] == published.seq
            assert part["source_stream"] == source and part["consumer"] == "reader"
            assert part["payload_sha256"] == hashlib.sha256(payload).hexdigest()
        assert (
            b"".join(base64.b64decode(part["payload_base64"], validate=True) for part in parts)
            == payload
        )


@pytest.mark.asyncio
async def test_unavailable_dlq_retains_invalid_source(nats_service: str) -> None:
    """死信出口不可用时保留原始消息，恢复后完成持久交接。"""
    await _restart_delivery(nats_service, lose_confirmation=False)


@pytest.mark.asyncio
async def test_restart_after_lost_dlq_confirmation_is_idempotent(nats_service, monkeypatch) -> None:
    """Broker 已经接受死信但发布方丢失确认，重启后同一消息只落一份。"""
    from nats.js.client import JetStreamContext

    publish = JetStreamContext.publish
    receipts = []

    async def lose_first_receipt(self, subject, *args, **kwargs):
        ack = await publish(self, subject, *args, **kwargs)
        if subject.startswith("DLQ_"):
            receipts.append((kwargs["headers"]["Nats-Msg-Id"], ack.seq, bool(ack.duplicate)))
            if len(receipts) == 1:
                raise TimeoutError("DLQ acknowledgment lost after persistence")
        return ack

    monkeypatch.setattr(JetStreamContext, "publish", lose_first_receipt)
    await _restart_delivery(nats_service, lose_confirmation=True)
    assert (
        len(receipts) == 2
        and not receipts[0][2]
        and receipts[1][2]
        and receipts[0][:2] == receipts[1][:2]
    )


async def _restart_delivery(nats_service: str, *, lose_confirmation: bool) -> None:
    from tests.sink_service.test_p1_idempotence_and_redis_db import _worker

    suffix = uuid4().hex
    source, dlq = "SRC_" + suffix, "DLQ_" + suffix
    async with AsyncExitStack() as stack:
        client = await nats.connect(nats_service, max_reconnect_attempts=0)
        stack.push_async_callback(client.close)
        js = client.jetstream()
        await js.add_stream(name=source, subjects=[source], storage=StorageType.FILE)
        stack.push_async_callback(js.delete_stream, source)
        if lose_confirmation:
            await js.add_stream(
                name=dlq, subjects=[dlq], storage=StorageType.FILE, discard=DiscardPolicy.NEW
            )
            stack.push_async_callback(js.delete_stream, dlq)
        sub = await js.pull_subscribe(source, durable="delivery", stream=source)
        published = await js.publish(source, b"invalid")
        runtime = _worker()._reliable["delivery-rel"]
        runtime._client = client
        runtime._nats.update(dead_letter_stream=dlq, dead_letter_subject=dlq)
        msg = JetStreamMessage((await sub.fetch(1, timeout=3))[0])
        assert not await asyncio.wait_for(runtime._process_window([msg], 0.1), 2)
        assert runtime.rejected_batches_total == 1 and runtime.acknowledged_batches_total == 0
        assert not runtime.delivered_total and not runtime.buffer
        assert not runtime.dlq_invalid_batches_total
        await sub.unsubscribe()
        sub = await js.pull_subscribe(source, durable="delivery", stream=source)
        stack.push_async_callback(sub.unsubscribe)
        assert (await js.consumer_info(source, "delivery")).num_ack_pending == 1
        if not lose_confirmation:
            await js.add_stream(
                name=dlq, subjects=[dlq], storage=StorageType.FILE, discard=DiscardPolicy.NEW
            )
            stack.push_async_callback(js.delete_stream, dlq)
        fresh = _worker()._reliable["delivery-rel"]
        fresh._client = client
        fresh._nats.update(dead_letter_stream=dlq, dead_letter_subject=dlq)
        again = JetStreamMessage((await sub.fetch(1, timeout=3))[0])
        assert await fresh._process_window([again], 0.1)
        info = await observed_ack(js, source, "delivery", published.seq)
        assert info.ack_floor.stream_seq == published.seq and not info.num_ack_pending
        if lose_confirmation:
            assert (await js.stream_info(dlq)).state.messages == 1
        with pytest.raises(TimeoutError):
            await sub.fetch(1, timeout=0.25)
