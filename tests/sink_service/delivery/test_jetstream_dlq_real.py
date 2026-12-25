"""隔离 JetStream 验证分片死信持久写入、源重投去重与独立读回。"""

import asyncio
import base64
import hashlib
import json
import time
from contextlib import AsyncExitStack
from uuid import uuid4

import nats
import pytest
from nats.js.api import DiscardPolicy, StorageType, StreamConfig

from sink_service.application.output_quota import OutputQuota
from sink_service.application.reliable_engine import ReliableDeliveryEngine
from sink_service.domain.value_objects.delivery_definition import DeliveryDefinition
from sink_service.infrastructure.adapters.inbound.reliable_message import (
    BoundedPull,
    JetStreamMessage,
)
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
async def test_engine_restarts_after_blocked_dlq_without_early_ack(nats_service: str) -> None:
    """真实 Durable 在 DLQ 不可用时重投，换代后由 Engine 完成持久化和 ACK。"""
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
    first, replay = receipts
    assert first[:2] == replay[:2] and first[2] is False and replay[2] is True


async def _restart_delivery(nats_service: str, *, lose_confirmation: bool) -> None:
    class StopDuringRedelivery(CurrentReliableDeliveryRuntime):
        async def _fetch_messages(self):
            messages = await super()._fetch_messages()
            if messages and self.retry_total:
                # 真正收到第二次投递时触发停机，确定性覆盖 fetch 与 STOP 的竞态。
                self._stop.set()
            return messages

    suffix = uuid4().hex
    source, dlq = f"SRC_{suffix}", f"DLQ_{suffix}"
    client = await nats.connect(nats_service, max_reconnect_attempts=0)
    js = client.jetstream()
    async with AsyncExitStack() as cleanup:
        cleanup.push_async_callback(client.close)
        await js.add_stream(name=source, subjects=[source], storage=StorageType.FILE)
        cleanup.push_async_callback(js.delete_stream, source)
        await js.publish(source, b"broken-sample")
        for attempt in (1, 2):
            if attempt == (1 if lose_confirmation else 2):
                await js.add_stream(
                    name=dlq, subjects=[dlq], storage=StorageType.FILE, discard=DiscardPolicy.NEW
                )
                cleanup.push_async_callback(js.delete_stream, dlq)
            sub = await js.pull_subscribe(source, durable="delivery", stream=source)
            runtime_type = StopDuringRedelivery if attempt == 1 else CurrentReliableDeliveryRuntime
            engine = object.__new__(runtime_type)
            ReliableDeliveryEngine.__init__(engine, engine)
            # 本夹具跳过运行时构造，首次投递与重启均无人工结算记录。
            engine.recovery_matches = {}
            engine._selector = {"layouts": {}}
            engine.output_quota = OutputQuota(
                global_capacity=1, sink_capacities={"sink": 1}, endpoints={"sink": "isolated"}
            )
            engine._client = client
            engine._subscription = BoundedPull(
                client, source, "delivery", messages=16, size=200000, wait_ms=100
            )
            engine._definition = DeliveryDefinition("delivery", "sink", "reliable", "START")
            engine._config_hash = "b" * 64
            engine._nats = {
                "dead_letter_stream": dlq,
                "dead_letter_subject": dlq,
                "max_samples_per_batch": 100,
                "max_batch_bytes": 100000,
            }
            engine._reliable = {
                "retry_base_ms": 500,
                "retry_max_ms": 500,
                "ack_wait_seconds": 10,
                "replay_max_rate_per_second": 900,
                "replay_starvation_alarm_seconds": 60,
            }
            engine._stop = asyncio.Event()
            engine._backlog = None
            engine._last_capacity_check = engine._last_backlog_progress = time.monotonic()
            engine._starvation_alarm = engine.last_error = ""
            engine.reliable_source_fetch_seconds_total = 0.0
            engine.reliable_source_fetch_operations_total = 0
            engine.received_batches_total = engine.rejected_batches_total = 0
            engine.dlq_invalid_batches_total = engine.acknowledged_batches_total = 0
            engine.reliable_source_ack_seconds_total = 0.0
            engine.reliable_source_ack_operations_total = 0
            engine.retry_total = 0
            worker = asyncio.create_task(engine._run())
            try:
                async with asyncio.timeout(9):
                    while not (engine.retry_total or engine.acknowledged_batches_total):
                        if worker.done():
                            await worker
                            pytest.fail("Engine terminated before settlement")
                        await asyncio.sleep(0.01)
                if attempt == 1:
                    await asyncio.wait_for(asyncio.shield(worker), 3)
                    assert engine.reliable_source_fetch_operations_total == 2
                    assert engine.received_batches_total == 1
                info = await js.consumer_info(source, "delivery")
                assert info.ack_floor.stream_seq == attempt - 1
                assert engine.rejected_batches_total == 1
                if attempt == 1:
                    assert engine.last_error.startswith("DLQ_BLOCKED:")
                    assert engine.retry_total == 1 and engine.acknowledged_batches_total == 0
                    if lose_confirmation:
                        assert "lost after persistence" in engine.last_error
                        assert (await js.stream_info(dlq)).state.messages == 1
                else:
                    assert engine.acknowledged_batches_total == 1
                    assert engine.dlq_invalid_batches_total == (0 if lose_confirmation else 1)
                    assert info.num_ack_pending == info.num_pending == 0
                    assert (await js.stream_info(dlq)).state.messages == 1
            except TimeoutError as exc:
                state = await js.consumer_info(source, "delivery")
                raise AssertionError(
                    f"attempt={attempt}, received={engine.received_batches_total}, "
                    f"pending={state.num_ack_pending}, error={engine.last_error}"
                ) from exc
            finally:
                engine._stop.set()
                try:
                    await asyncio.wait_for(worker, 3)
                finally:
                    await sub.unsubscribe()
