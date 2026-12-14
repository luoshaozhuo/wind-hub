"""真实单分区 Kafka 与 TDengine 的确认顺序、物理行和跨场隔离。"""

from __future__ import annotations

import asyncio
import threading
import time
from pathlib import Path
from uuid import uuid4
from zlib import crc32

import pytest
from aiokafka import TopicPartition
from aiokafka.admin import AIOKafkaAdminClient, NewTopic

from sink_service.infrastructure.adapters.outbound.realtime_adapters import KafkaOutput
from storage_service.infrastructure.adapters.outbound.kafka_consumer import KafkaStorageConsumer
from tests.fixtures.services.r5_stack import R5Stack
from tests.storage_service.ingestion.test_backend_multitable_real import (
    SAMPLE_TIME_US,
    _assert_full_row,
    _DriverProbe,
    _environment,
    _record,
    _schema,
    _StatementProbe,
)
from tests.storage_service.ingestion.test_backend_multitable_real import (
    driver as driver,
)
from tests.storage_service.ingestion.test_backend_multitable_real import (
    stack as stack,
)
from tests.storage_service.ingestion.test_kafka_real import _wait_offset

pytestmark = [
    pytest.mark.cross_module,
    pytest.mark.reliability,
    pytest.mark.real_service,
    pytest.mark.kafka,
    pytest.mark.docker,
]


@pytest.mark.asyncio
async def test_sink_ack_precedes_storage_commit_and_physical_readback(
    stack: R5Stack,  # noqa: F811  # pytest 夹具经模块级导入注册，参数注入同名
    driver: _DriverProbe,  # noqa: F811  # 同上：夹具注册导入与参数注入同名
    tmp_path: Path,
    record_property,
) -> None:
    suffix = uuid4().hex
    topic = f"history-{suffix}"
    group = f"reader-{suffix}"
    partition = TopicPartition(topic, 0)
    schema = _schema(suffix, "broker")
    farms = [f"farm-a-{suffix}", f"farm-b-{suffix}"]
    entered = threading.Event()
    release = threading.Event()

    def hold_statement(statement: _StatementProbe) -> int:
        entered.set()
        if not release.wait(25):
            raise TimeoutError("等待 Kafka 提交边界检查超时")
        return statement.real.execute()

    driver.execute_hook = hold_statement
    async with _environment(stack, driver, tmp_path, [schema], farms) as env:
        admin = AIOKafkaAdminClient(bootstrap_servers=stack.kafka)
        producer = KafkaOutput(servers=[stack.kafka], topic=topic, timeout_ms=15000)
        cfg = env.config
        kafka = cfg.kafka.model_copy(
            update={"bootstrap_servers": stack.kafka, "topic": topic, "group_id": group}
        )
        consumer = KafkaStorageConsumer(
            configuration=cfg.model_copy(update={"kafka": kafka}),
            bootstrap_servers=stack.kafka,
            ingestion=env.service,
            metadata=env.metadata,
            metrics=env.metrics,
        )
        runner = None
        try:
            await admin.start()
            await admin.create_topics(
                [NewTopic(name=topic, num_partitions=1, replication_factor=1)]
            )
            await producer.open()
            for offset, farm in enumerate(farms):
                record = _record(
                    schema,
                    farm=farm,
                    device="wtg001",
                    offset=offset,
                    timestamp_us=SAMPLE_TIME_US,
                    base=10000 + 1000 * offset,
                )
                assert record.key and record.value
                ack = await producer.write_encoded_batch(
                    (record.value,), key=record.key, stripe=crc32(record.key) % 128
                )
                assert ack.delivered == (0,) and not ack.error
            assert not entered.is_set()
            await consumer.start()
            runner = asyncio.create_task(consumer.run())
            assert await asyncio.to_thread(entered.wait, 45)
            offsets = await admin.list_consumer_group_offsets(group, partitions=[partition])
            current = offsets.get(partition)
            assert current is None or current.offset <= 0
            resumed = time.monotonic()
            release.set()
            await _wait_offset(admin, group, partition, 2)
            record_property("resume_to_commit_s", time.monotonic() - resumed)
            for offset, farm in enumerate(farms):
                table = f"{schema.database_name(farm)}.{schema.subtable_name('wtg001')}"
                rows = stack.tdengine_sql(f"SELECT COUNT(*) FROM {table}")["data"]
                assert rows == [[1]]
                await _assert_full_row(
                    env,
                    schema,
                    farm=farm,
                    device="wtg001",
                    timestamp_us=SAMPLE_TIME_US,
                    base=10000 + 1000 * offset,
                )
            assert not env.evidence.blocks
        finally:
            release.set()
            driver.execute_hook = None
            consumer.request_stop()
            try:
                if runner is not None:
                    await asyncio.wait_for(runner, 20)
            finally:
                await asyncio.gather(consumer.stop(), producer.close(), admin.close())
