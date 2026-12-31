"""真实单分区 Kafka 与 TDengine 的确认顺序、物理行和跨场隔离。"""

from __future__ import annotations

import asyncio
import threading
import time
from pathlib import Path
from uuid import uuid4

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
    monkeypatch,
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
        producer = KafkaOutput(servers=[stack.kafka], topic=topic, timeout_ms=15000, partitions=1)
        cfg = env.config
        kafka = cfg.kafka.model_copy(
            update={
                "bootstrap_servers": stack.kafka,
                "topic": topic,
                "partitions": 1,
                "group_id": group,
            }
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
            original = []
            for offset, farm in enumerate(farms):
                record = _record(
                    schema,
                    farm=farm,
                    device="wtg001",
                    offset=offset,
                    partition=0,
                    timestamp_us=SAMPLE_TIME_US,
                    base=10000 + 1000 * offset,
                )
                assert record.key is None and record.value
                original.append(record.value)
                ack = await producer.write_encoded_batch((record.value,), key=bytes(2), stripe=0)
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
            # 对第三次发送，在 Broker 实际确认后丢弃确认，验证未知结果跨生产者恢复。
            send = producer._producer.send_batch

            async def lost_ack(*args, **kwargs):
                confirmation = await send(*args, **kwargs)
                await confirmation
                missing = asyncio.get_running_loop().create_future()
                missing.set_exception(TimeoutError("confirmation lost after append"))
                return missing

            payload = original[0]
            with monkeypatch.context() as patch:
                patch.setattr(producer._producer, "send_batch", lost_ack)
                uncertain = await producer.write_encoded_batch((payload,), key=bytes(2), stripe=0)
            assert uncertain.native_unknown and not uncertain.delivered and not uncertain.settled
            assert "confirmation lost after append" in uncertain.error
            await _wait_offset(admin, group, partition, 3)
            # 允许跨生产者产生重复记录，只按消费位点和 TDengine 最终行核实下游幂等性。
            await producer.close()
            producer = KafkaOutput(
                servers=[stack.kafka], topic=topic, timeout_ms=15000, partitions=1
            )
            await producer.open()
            for payload in original:
                replay = await producer.write_encoded_batch((payload,), key=bytes(2), stripe=0)
                assert replay.delivered == (0,) and not replay.error
            await _wait_offset(admin, group, partition, 5)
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


@pytest.mark.asyncio
async def test_kafka_all_requires_full_isr_and_recovers(tmp_path: Path) -> None:
    """三副本、min ISR=3，仅停止本次隔离项目内的非主副本。"""
    import json
    import re
    import subprocess

    from aiokafka import AIOKafkaConsumer

    from tests.fixtures.services.r5_stack import docker_available, free_port

    assert docker_available(), "BLOCKED: Kafka ISR 要求 Docker"
    project = f"wh-isr-{uuid4().hex}"
    topic = "isr-proof"
    ports: set[int] = set()
    while len(ports) < 3:
        ports.add(free_port())
    services = {}
    for node, port in enumerate(sorted(ports), 1):
        services[f"k{node}"] = {
            "image": "apache/kafka:3.9.1",
            "ports": [f"127.0.0.1:{port}:9094"],
            "environment": {
                "CLUSTER_ID": "MkU3OEVBNTcwNTJENDM2Qk",
                "KAFKA_NODE_ID": str(node),
                "KAFKA_PROCESS_ROLES": "broker,controller",
                "KAFKA_CONTROLLER_QUORUM_VOTERS": "1@k1:9093,2@k2:9093,3@k3:9093",
                "KAFKA_LISTENERS": "INT://:9092,CTL://:9093,EXT://:9094",
                "KAFKA_ADVERTISED_LISTENERS": f"INT://k{node}:9092,EXT://127.0.0.1:{port}",
                "KAFKA_INTER_BROKER_LISTENER_NAME": "INT",
                "KAFKA_CONTROLLER_LISTENER_NAMES": "CTL",
                "KAFKA_LISTENER_SECURITY_PROTOCOL_MAP": "INT:PLAINTEXT,EXT:PLAINTEXT,CTL:PLAINTEXT",
                "KAFKA_HEAP_OPTS": "-Xms256m -Xmx512m",
            },
        }
    spec = tmp_path / "compose.json"
    spec.write_text(json.dumps({"services": services}), encoding="utf-8")

    async def compose(*args: str, check: bool = True):
        return await asyncio.to_thread(
            subprocess.run,
            ["docker", "compose", "-p", project, "-f", str(spec), *args],
            check=check,
            capture_output=True,
            text=True,
            timeout=150,
        )

    command = (
        "exec",
        "-T",
        "k1",
        "/opt/kafka/bin/kafka-topics.sh",
        "--bootstrap-server",
        "k1:9092",
        "--topic",
        topic,
    )

    async def wait_isr(expected: set[int]) -> int:
        deadline = time.monotonic() + 90
        while True:
            result = await compose(*command, "--describe")
            match = re.search(r"Leader:\s*(\d+).*?Isr:\s*([\d,]+)", result.stdout)
            if match and set(map(int, match[2].split(","))) == expected:
                assert int(match[1]) in expected
                return int(match[1])
            assert time.monotonic() < deadline, result.stdout
            await asyncio.sleep(1)

    servers = [f"127.0.0.1:{port}" for port in sorted(ports)]
    output = KafkaOutput(servers=servers, topic=topic, timeout_ms=15000, partitions=1)
    try:
        await compose("up", "-d")
        deadline = time.monotonic() + 120
        while True:
            created = await compose(
                *command,
                "--create",
                "--if-not-exists",
                "--partitions",
                "1",
                "--replication-factor",
                "3",
                "--config",
                "min.insync.replicas=3",
                check=False,
            )
            if not created.returncode:
                break
            assert time.monotonic() < deadline, created.stderr
            await asyncio.sleep(2)
        nodes = {1, 2, 3}
        leader = await wait_isr(nodes)
        follower = min(nodes - {1, leader})
        await output.open()
        try:
            first = await output.write_encoded_batch((b"before",), key=bytes(2), stripe=0)
            assert first.delivered == (0,) and not first.error
            await compose("stop", f"k{follower}")
            assert await wait_isr(nodes - {follower}) == leader
            pending = asyncio.create_task(
                output.write_encoded_batch((b"during",), key=bytes(2), stripe=0)
            )
            try:
                done, _ = await asyncio.wait({pending}, timeout=3)
                if done:
                    rejected = pending.result()
                    assert not rejected.delivered and rejected.error
                assert await wait_isr(nodes - {follower}) == leader
                assert not pending.done() or not pending.result().delivered
            finally:
                await compose("start", f"k{follower}")
            await wait_isr(nodes)
            resumed = await asyncio.wait_for(pending, timeout=45)
            assert resumed.delivered == (0,) or (not resumed.delivered and resumed.error)
            last = await output.write_encoded_batch((b"after",), key=bytes(2), stripe=0)
            assert last.delivered == (0,) and not last.error
            reader = AIOKafkaConsumer(bootstrap_servers=servers, enable_auto_commit=False)
            await reader.start()
            try:
                partition = TopicPartition(topic, 0)
                reader.assign([partition])
                reader.seek(partition, 0)
                expected = [b"before", *([b"during"] if resumed.delivered else []), b"after"]
                assert (await reader.end_offsets([partition]))[partition] == len(expected)
                async with asyncio.timeout(20):
                    assert [(await reader.getone()).value for _ in expected] == expected
            finally:
                await reader.stop()
        finally:
            await asyncio.wait_for(output.close(), timeout=45)
    finally:
        await compose("down", "-v")
