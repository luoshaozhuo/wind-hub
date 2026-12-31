"""运行记录专用订阅。Kafka 确认才释放上游消息，不经过原始样本队列。"""

from __future__ import annotations

import asyncio
import logging
import os
from importlib import import_module
from pathlib import Path

from nats.js import api
from nats.js.errors import NotFoundError

from core.configuration.record_catalog import Catalog
from core.configuration.run_records import frames
from core.infrastructure.record_runtime import connect, key, topic, verified


async def bridge(root: Path, catalog: Catalog) -> None:
    farm = catalog.farm
    name = "RUN_RECORDS_" + farm
    pattern = topic(farm, "*")
    client = await connect()
    try:
        js = client.jetstream()
        try:
            info = await js.stream_info(name)
        except NotFoundError:
            info = await js.add_stream(
                config=api.StreamConfig(
                    name=name,
                    subjects=[pattern],
                    retention=api.RetentionPolicy.WORK_QUEUE,
                    storage=api.StorageType.FILE,
                    max_bytes=128 * 1024**2,
                    max_age=600,
                    discard=api.DiscardPolicy.OLD,
                )
            )
        if (
            info.config.subjects != [pattern]
            or info.config.retention != api.RetentionPolicy.WORK_QUEUE
            or not 0 < (info.config.max_bytes or 0) <= 128 * 1024**2
        ):
            raise ValueError("记录流冲突")
        sub = await js.pull_subscribe(pattern, durable="records_kafka", stream=name)
        keys = {topic(farm, t.role): key(t.role) for t in catalog.tasks}
        producer = import_module("aiokafka").AIOKafkaProducer(
            bootstrap_servers=os.environ["WIND_HUB_RECORD_KAFKA"], enable_idempotence=True
        )
        try:
            await producer.start()
            while True:
                try:
                    messages = await sub.fetch(16, timeout=1)
                except TimeoutError:
                    continue
                # 先按拉取顺序交给同一个幂等生产者，再并行等待回执。
                # 同轮最多 16 个在途批次，一个失败不提前取消其他确认。
                pending = []
                for msg in messages:
                    try:
                        frames(verified(msg.data, msg.subject, keys[msg.subject]))
                    except (ValueError, KeyError):
                        logging.getLogger(__name__).warning("拒绝非法记录批次")
                        await msg.term()
                        continue
                    pending.append(
                        (msg, await producer.send(msg.subject, msg.data, key=msg.subject.encode()))
                    )
                replies = await asyncio.gather(*(f for _, f in pending), return_exceptions=True)
                confirmed = [
                    msg.ack_sync()
                    for (msg, _), reply in zip(pending, replies, strict=True)
                    if not isinstance(reply, BaseException)
                ]
                acknowledgements = await asyncio.gather(*confirmed, return_exceptions=True)
                for result in (*replies, *acknowledgements):
                    if isinstance(result, BaseException):
                        raise result
        finally:
            # 幂等发送可能持续重试。未获 Kafka 确认的消息仍由 JetStream 持有。
            timer = asyncio.timeout(0.5)
            try:
                async with timer:
                    await producer.stop()
            except TimeoutError:
                if not timer.expired():
                    raise
                logging.getLogger(__name__).warning("运行记录 Kafka 停机排空超时，关闭连接")
                await producer.client.close()
    finally:
        await client.close()
