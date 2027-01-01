"""从相同采集事件独立验证真实 Redis 与 JetStream，覆盖额度耗尽和恢复。"""

import asyncio
from datetime import UTC, datetime
from uuid import uuid4

import nats
import pytest

from collector.application.telemetry import CollectorTelemetry
from collector.infrastructure.adapters.outbound.dispatch import Limits
from collector.infrastructure.adapters.outbound.publisher import CollectorPublisher
from collector.infrastructure.adapters.outbound.redis_sender import RedisSender
from contracts.redis_frame import install, project, reference
from core.application import ProtocolSample
from tests.sink_service.test_realtime_real_link import _batch, _config
from tests.support.redis_client import RedisTestClient

pytestmark = [
    pytest.mark.module,
    pytest.mark.real_service,
    pytest.mark.functional,
    pytest.mark.asyncio,
]


@pytest.fixture(autouse=True)
def _isolate_layouts():
    install(())
    try:
        yield
    finally:
        install(())


@pytest.mark.parametrize(
    ("level", "expected"), [("protocol", 42.0), ("business", 0.1), ("raw", "4045000000000000")]
)
async def test_device_direct_and_history(
    redis_service: str, nats_service: str, level: str, expected: str | float
) -> None:
    original = _config(redis_service, nats_service)
    from tests.support.direct_delivery import direct_config

    prefix = "test-" + uuid4().hex
    stream = "WH_" + uuid4().hex
    response = direct_config(original, prefix, level)
    target = response.collector.redis_targets[0]
    limits = Limits(max_inflight_messages=2)
    sender = RedisSender(response, target, limits, CollectorTelemetry())
    publisher = CollectorPublisher(
        servers=[nats_service],
        site_id="farm-a",
        collector_id="collector-rt",
        delivery="reliable",
        limits=limits,
        stream=stream,
        redis_senders=(sender,),
        live_tasks=frozenset(),
    )
    client = await nats.connect(servers=[nats_service])
    js = client.jetstream()
    subject = "wh.hist.batch.task-1.device-1"
    await js.add_stream(name=stream, subjects=[subject])
    sample = _batch(original)

    async def submit() -> None:
        now = datetime.now(UTC)
        await publisher.publish(
            "device-1",
            (
                ProtocolSample(
                    point_id="p1",
                    value=42.0,
                    timestamp=now,
                    raw_payload=bytes.fromhex("4045000000000000"),
                ),
            ),
            device_type="turbine",
            task_id="task-1",
            point_table_id=sample.point_table_id,
            device_config_id=sample.device_config_id,
            sample_time=now,
            expected_point_ids=("p1",),
        )

    try:
        async with RedisTestClient(redis_service) as redis:
            await publisher.start()
            async with asyncio.timeout(3):
                while not sender.connected:
                    await asyncio.sleep(0.005)
            for _ in range(7):
                await submit()
            frames = publisher._queue.pending()
            assert len(frames) == 7
            await asyncio.wait_for(sender.drain(), 0.45)
            assert publisher.pubacked == 0
            if level == "protocol":
                assert sender.counts["submitted"] == 7
                assert sender.counts.get("confirmed", 0) == 0
                assert not any(link.pending for link in sender.links)
            key = sender.slots[0].key
            raw = await redis.get_bytes(key)
            assert raw and 0 < await redis.pttl(key) <= 500
            ref = reference(f"{prefix}:farm-a:collector-rt:device-1:p1", "task-1")
            payload = project((ref,), [raw])[0]
            assert payload and payload["value"] == expected and payload["data_level"] == level
            assert payload["point_id"] == "p1"
            assert payload["business_point_id"] == ("bp1" if level == "business" else None)
            assert payload["unit"] == ("kilowatt" if level == "business" else None)
            await asyncio.wait_for(publisher._queue.join(), 1.6)
            status = publisher.transport_status()
            assert status["pubacked"] == 7 and not publisher._reliable.pending
            assert status["reliable_queued"] == status["reliable_inflight"] == 0
            assert status["reliable_inflight_bytes"] == status["redis_inflight"] == 0
            assert (await js.stream_info(stream)).state.messages == 7
            for i, b in enumerate(frames, 1):
                msg = await js.get_msg(stream, seq=i)
                assert (
                    msg.data == b.payload
                    and msg.headers
                    and msg.headers["Nats-Msg-Id"] == b.batch_id
                )
            assert await redis.get_bytes(key) is None
            if level == "protocol":
                sender.sha = b"0" * 40
                await submit()
                async with asyncio.timeout(2):
                    while (
                        not sender.counts.get("noscript")
                        or not sender.connected
                        or sender.sha == b"0" * 40
                    ):
                        await asyncio.sleep(0.005)
                await submit()
                await asyncio.wait_for(sender.drain(), 0.45)
                assert await redis.get_bytes(key)
                assert await redis.delete(sender.session) == 1
                await submit()
                async with asyncio.timeout(2):
                    while not sender.revoked:
                        await asyncio.sleep(0.005)
                await submit()
                await asyncio.wait_for(publisher._queue.join(), 2)
                assert sender.counts["blocked"] == 1
                assert publisher.pubacked == 11
                assert (await js.stream_info(stream)).state.messages == 11
    finally:
        try:
            await publisher.stop()
        finally:
            await js.delete_stream(stream)
            await client.close()


async def test_pool_and_write_scope() -> None:
    """同一设备始终复用连接。同步请求不足、无授权和跨场授权均拒绝启动。"""
    from tests.support.direct_delivery import direct_config

    response = direct_config(_config("127.0.0.1:6379", "nats://127.0.0.1:4222"), "pool", "business")
    target = response.collector.redis_targets[0]
    origin = response.collector.redis_sources[0]
    for index in range(2, 18):
        device = origin.devices.add()
        device.CopyFrom(origin.devices[0])
        device.device_id = f"device-{index}"
    for ratio, count in ((0, 1), (0.5, 9), (1, 17)):
        sender = RedisSender(
            response, target, Limits(redis_connection_ratio=ratio), CollectorTelemetry()
        )
        assert len(sender.links) == count
        assert len(set(map(id, sender.bound))) == count
        assert sum(link.capacity for link in sender.links) == 256
    with pytest.raises(ValueError, match="同步采集槽数"):
        RedisSender(response, target, Limits(redis_inflight_requests=16), CollectorTelemetry())
    response.policies[0].farm_id = "other"
    with pytest.raises(ValueError, match="授权"):
        RedisSender(response, target, Limits(), CollectorTelemetry())
    del response.policies[:]
    with pytest.raises(ValueError, match="授权"):
        RedisSender(response, target, Limits(), CollectorTelemetry())


async def test_slow_link_never_occupies_other_device_windows() -> None:
    """前十六台连续提交，阻塞一条连接时第十七台仍独立写出，不缓存旧帧。"""
    from unittest.mock import Mock

    from tests.support.direct_delivery import direct_config

    response = direct_config(_config("127.0.0.1:6379", "nats://127.0.0.1:4222"), "pool", "protocol")
    origin = response.collector.redis_sources[0]
    for i in range(2, 18):
        device = origin.devices.add()
        device.CopyFrom(origin.devices[0])
        device.device_id = f"device-{i}"
    sender = RedisSender(
        response,
        response.collector.redis_targets[0],
        Limits(redis_connection_ratio=0.5),
        CollectorTelemetry(),
    )
    sender.sha = b"0" * 40
    blocked = sender.bound[1]
    assert sender.bound[16] is not blocked
    for link in sender.links:
        writer = Mock()
        writer.is_closing.return_value = False
        writer.transport.get_write_buffer_limits.return_value = (16384, 65536)
        writer.transport.get_write_buffer_size.return_value = 65536 if link is blocked else 0
        link.writer = writer
    import time

    for _ in range(10):
        for slot, link in zip(sender.slots, sender.bound, strict=True):
            sender._submit(link, slot, b"payload", time.time_ns() // 1000)
    last = sender.slots[16].key.encode()
    assert sum(last in call.args[0] for call in sender.bound[16].writer.write.call_args_list) == 10
    assert sender.counts["backpressure"] == 10 * sender.bound.count(blocked)
    assert all(not link.pending for link in sender.links)
    assert blocked.writer.write.call_count == 0
