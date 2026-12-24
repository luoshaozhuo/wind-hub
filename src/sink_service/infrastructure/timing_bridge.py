"""独立诊断通道。Kafka 确认后才释放 JetStream 责任，不对转发本身埋点。"""

from __future__ import annotations

import asyncio
import logging
import os
from typing import Any

from google.protobuf.message import DecodeError
from nats.aio.client import Client
from nats.js import api
from nats.js.client import JetStreamContext
from nats.js.errors import NotFoundError

from core.infrastructure.timing_stream import TOPIC, decode, quiet_error, stream_name, subject

_LOG = logging.getLogger(__name__)


async def bind(js: JetStreamContext, farm: str) -> JetStreamContext.PullSubscription:
    """创建独立限容队列，拒绝复用语义不同的流或消费者。"""
    name = stream_name(farm)
    pattern = f"wh.trace.{farm}.*.*"
    durable = "timing_kafka"
    try:
        stream = await js.stream_info(name)
    except NotFoundError:
        stream = await js.add_stream(
            config=api.StreamConfig(
                name=name,
                subjects=[pattern],
                storage=api.StorageType.FILE,
                retention=api.RetentionPolicy.WORK_QUEUE,
                discard=api.DiscardPolicy.NEW,
                max_bytes=128 * 1024**2,
                max_msg_size=8192,
            )
        )
    c = stream.config
    if (
        c.subjects != [pattern]
        or c.storage != api.StorageType.FILE
        or c.retention != api.RetentionPolicy.WORK_QUEUE
        or c.discard != api.DiscardPolicy.NEW
        or c.max_bytes is None
        or not 0 < c.max_bytes <= 128 * 1024**2
        or c.max_age
        or c.max_msg_size != 8192
    ):
        raise ValueError("incompatible timing stream")
    try:
        current = await js.consumer_info(name, durable)
    except NotFoundError:
        current = await js.add_consumer(
            name,
            config=api.ConsumerConfig(
                durable_name=durable,
                filter_subject=pattern,
                ack_policy=api.AckPolicy.EXPLICIT,
                ack_wait=30,
                max_ack_pending=64,
                max_deliver=-1,
            ),
        )
    cfg = current.config
    if (
        cfg.ack_policy != api.AckPolicy.EXPLICIT
        or cfg.filter_subject != pattern
        or cfg.deliver_subject
        or cfg.max_deliver != -1
        or cfg.max_ack_pending != 64
    ):
        raise ValueError("incompatible timing consumer")
    return await js.pull_subscribe_bind(
        stream=name, durable=durable, pending_msgs_limit=128, pending_bytes_limit=2**20
    )


async def forward(messages: list[Any], producer: Any, farm: str) -> None:
    """保留原始签名字节，未知确认仅允许下游按原证据身份去重。"""
    pending = []
    rejected = 0
    for message in messages:
        try:
            row = decode(message.data, farm)
            if message.subject != subject(row):
                raise ValueError("trace routing mismatch")
        except (ValueError, DecodeError):
            rejected += 1
            await message.term()
            continue
        key = f"{farm}/{row.instance_id}/{row.device_id}".encode()
        pending.append((message, key))
    if rejected:
        _LOG.warning("Timing bridge rejected=%d", rejected)
    if pending:
        async with asyncio.timeout(10):
            results = await asyncio.gather(
                *(producer.send_and_wait(TOPIC, m.data, key=k) for m, k in pending),
                return_exceptions=True,
            )
            for result in results:
                if isinstance(result, BaseException):
                    raise result
        for message, _ in pending:
            await message.ack()


async def _serve(url: str, brokers: str, farm: str) -> None:
    from aiokafka import AIOKafkaProducer

    client = Client()
    producer = AIOKafkaProducer(
        bootstrap_servers=brokers,
        enable_idempotence=True,
        acks="all",
        request_timeout_ms=5000,
        linger_ms=5,
    )
    try:
        await client.connect(url, allow_reconnect=False, error_cb=quiet_error)
        sub = await bind(client.jetstream(), farm)
        await producer.start()
        while client.is_connected:
            try:
                messages = await sub.fetch(32, timeout=0.25)
            except TimeoutError:
                continue
            await forward(messages, producer, farm)
    finally:
        try:
            async with asyncio.timeout(0.25):
                await client.close()
        finally:
            async with asyncio.timeout(0.5):
                await producer.stop()


async def run_bridge(farm: str) -> None:
    """仅隔离通道重连，不重启或阻塞 Sink 的业务角色。"""
    url = os.getenv("WIND_HUB_TRACE_NATS")
    brokers = os.getenv("WIND_HUB_TRACE_KAFKA")
    if not url or not brokers:
        return
    errors = 0
    while True:
        try:
            await _serve(url, brokers, farm)
        except Exception as exc:
            errors += 1
            if not errors & (errors - 1):
                _LOG.warning(
                    "Timing bridge unavailable count=%d error=%s", errors, type(exc).__name__
                )
        await asyncio.sleep(2)
