"""隔离 JetStream 验证分片死信持久写入、源重投去重与独立读回。"""

import asyncio
import base64
import hashlib
import json
from contextlib import AsyncExitStack
from uuid import uuid4

import nats
import pytest
from nats.js.api import DiscardPolicy, StorageType, StreamConfig

from sink_service.application.delivery_definition import DeliveryDefinition
from sink_service.infrastructure.adapters.inbound.reliable_message import JetStreamMessage
from sink_service.infrastructure.reliable_runtime import CurrentReliableDeliveryRuntime
from tests.fixtures.services import r5_stack

pytestmark = [pytest.mark.module, pytest.mark.functional, pytest.mark.real_service]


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
                    discard=DiscardPolicy.NEW,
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
        assert (await js.consumer_info(source, "reader")).num_ack_pending == 0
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
        parts = [json.loads((await reader.get_msg(dlq, seq=seq)).data) for seq in (1, 2)]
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
