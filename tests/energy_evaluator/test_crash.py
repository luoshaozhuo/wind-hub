"""TC-07 独立 Kafka 分区与 SQLite 进程硬退出，核对两侧位置和事件原件。"""

import asyncio
import os
import signal
import sys
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from aiokafka import AIOKafkaConsumer, AIOKafkaProducer, TopicPartition
from aiokafka.admin import AIOKafkaAdminClient, RecordsToDelete

from contracts import energy_evaluator_pb2 as pb
from energy_evaluator.infrastructure.adapters.inbound.kafka import Consumer
from energy_evaluator.infrastructure.adapters.inbound.tasks import Tasks
from energy_evaluator.infrastructure.adapters.outbound.ledger import ConflictError, Ledger
from energy_evaluator.infrastructure.ingestion import Ingestion, position
from tests.energy_evaluator.test_capacity import create_topic, equipment, payload
from tests.fixtures.services.r5_stack import docker_available, down_stack, up_stack

pytestmark = [
    pytest.mark.module,
    pytest.mark.reliability,
    pytest.mark.real_service,
    pytest.mark.docker,
]
BASE = datetime(2026, 1, 1, tzinfo=UTC)
CUTS = {"transaction": (26, 26), "durable": (27, 26), "confirmed": (27, 27), "external": (27, 26)}


async def consume(path: Path, broker: str, topic: str, cut: str) -> None:
    config, feed = equipment(2, topic)
    fast, slow = TopicPartition(topic, 0), TopicPartition(topic, 1)
    with closing(Ledger(path)) as ledger:
        ingestion = Ingestion(Tasks(ledger, config, lambda *_: None), "stable")
        consumer = Consumer(feed, (broker,), 8, ingestion, asyncio.Lock())
        if cut in CUTS:
            if cut == "transaction":

                def stop_before_commit() -> int:
                    os._exit(76)

                ledger.db.create_function("stop_before_commit", 0, stop_before_commit)
                ledger.db.execute("""CREATE TEMP TRIGGER stop_tx AFTER INSERT ON ee_pending
                    WHEN NEW.partition_id=0 AND NEW.offset_id=26
                    BEGIN SELECT stop_before_commit(); END""")
            commit = consumer.client.commit

            async def observed(offsets: dict[TopicPartition, int]) -> None:
                if offsets.get(fast) == 27 and cut == "durable":
                    os._exit(76)
                if offsets.get(fast) == 27 and cut == "external":
                    path.with_suffix(".ready").touch(exist_ok=False)
                    await asyncio.Event().wait()
                await commit(offsets)
                if offsets.get(fast) == 27 and cut == "confirmed":
                    os._exit(76)

            consumer.client.commit = observed
        worker = asyncio.create_task(consumer.run())
        try:
            if cut == "gap":
                with pytest.raises(ConflictError, match="保留范围"):
                    await worker
                return
            while True:
                if worker.done():
                    await worker
                    raise AssertionError("unexpected consumer exit")
                if (
                    fast in consumer.active
                    and slow in consumer.active
                    and await consumer.client.committed(fast) == 49
                    and await consumer.client.committed(slow) == 49
                ):
                    break
                await asyncio.sleep(0.05)
        finally:
            consumer.stopping = True
            if not worker.done():
                await worker


def recovered(path: Path, topic: str) -> list[bytes]:
    _, feed = equipment(2, topic)
    with closing(Ledger(path)) as ledger:
        for index in range(2):
            checkpoint = position(ledger, feed.source, index)
            assert checkpoint and checkpoint[0] == 49
        results = []
        for row in ledger.db.execute("SELECT id FROM ee_event ORDER BY object_id,start_us"):
            detail = ledger.detail("farm", row[0])
            assert detail.summary.original_verdict == "PASS"
            assert detail.summary.metrics and detail.evidence_refs
            detail.summary.ClearField("key")
            detail.summary.ClearField("batch_id")
            results.append(detail.SerializeToString(deterministic=True))
        assert len(results) == 4
        return results


async def scenario(broker: str, root: Path, cut: str) -> list[bytes]:
    started = datetime.now(UTC)
    topic = "ee-" + uuid4().hex
    _, feed = equipment(2, topic)
    path = root / f"{cut}.db"
    durable: dict[str, bytes] = {}
    await create_topic(broker, topic, 2)
    async with AIOKafkaProducer(bootstrap_servers=broker, acks="all") as producer:

        async def send(partition: int, start: int, end: int) -> None:
            device = f"wtg_{partition + 1:03}"
            for i in range(start, end):
                reply = await producer.send_and_wait(
                    topic,
                    payload(device, i, BASE),
                    key=f"farm:{device}".encode(),
                    partition=partition,
                )
                assert reply.offset == i

        await send(0, 0, 27)
        if cut in CUTS:
            child = await asyncio.create_subprocess_exec(
                sys.executable,
                "-m",
                "tests.energy_evaluator.test_crash",
                str(path),
                broker,
                topic,
                cut,
            )
            try:
                async with asyncio.timeout(90):
                    if cut == "external":
                        while not path.with_suffix(".ready").exists():
                            assert child.returncode is None
                            await asyncio.sleep(0.05)
                        child.kill()
                        assert await child.wait() == -signal.SIGKILL
                    else:
                        assert await child.wait() == 76
            finally:
                if child.returncode is None:
                    child.kill()
                    await child.wait()
            local, remote = CUTS[cut]
            with closing(Ledger(path)) as ledger:
                saved = position(ledger, feed.source, 0)
                assert saved and saved[0] == local
                assert (
                    ledger.db.execute("SELECT count(*) FROM ee_event").fetchone()[0] == local - 26
                )
                for row in ledger.db.execute("SELECT id FROM ee_event"):
                    durable[row[0]] = ledger.detail("farm", row[0]).SerializeToString(
                        deterministic=True
                    )
            async with AIOKafkaConsumer(
                bootstrap_servers=broker, group_id="ee-" + feed.source, enable_auto_commit=False
            ) as observer:
                assert await observer.committed(TopicPartition(topic, 0)) == remote
        await send(0, 27, 49)
        await send(1, 0, 49)
    await asyncio.wait_for(consume(path, broker, topic, "resume"), 60)
    results = recovered(path, topic)
    with closing(Ledger(path)) as restored:
        for key, original in durable.items():
            assert restored.detail("farm", key).SerializeToString(deterministic=True) == original
    if cut == "confirmed":
        async with AIOKafkaProducer(bootstrap_servers=broker, acks="all") as tail:
            await tail.send_and_wait(
                topic, payload("wtg_001", 49, BASE), key=b"farm:wtg_001", partition=0
            )
        admin = AIOKafkaAdminClient(bootstrap_servers=broker)
        try:
            await admin.start()
            await admin.delete_records({TopicPartition(topic, 0): RecordsToDelete(50)})
        finally:
            await admin.close()
        await asyncio.wait_for(consume(path, broker, topic, "gap"), 60)
        assert recovered(path, topic) == results
    # 同库恢复已按原件比较。独立运行的计算时刻须落在各自窗口内。
    finished = datetime.now(UTC)
    comparable = []
    for raw in results:
        event = pb.EventDetail.FromString(raw)
        assert started <= event.summary.computed_at.ToDatetime(UTC) <= finished
        event.summary.ClearField("computed_at")
        comparable.append(event.SerializeToString(deterministic=True))
    return comparable


@pytest.mark.asyncio
async def test_process_loss_and_retention(tmp_path: Path) -> None:
    assert docker_available(), "BLOCKED: TC-07 needs isolated Kafka"
    stack = await asyncio.to_thread(up_stack)
    try:
        baseline = await scenario(stack.kafka, tmp_path, "baseline")
        for cut in CUTS:
            assert await scenario(stack.kafka, tmp_path, cut) == baseline
    finally:
        await asyncio.to_thread(down_stack, stack)


if __name__ == "__main__":
    path, server, topic, cut = sys.argv[1:]
    if cut not in CUTS:
        raise ValueError("invalid crash point")
    asyncio.run(asyncio.wait_for(consume(Path(path), server, topic, cut), 80))
