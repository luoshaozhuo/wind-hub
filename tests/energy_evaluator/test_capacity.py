"""EE TC-06 独占资源后用 python -m tests.energy_evaluator.test_capacity 目录 执行。"""

import asyncio
import json
import os
import resource
import sqlite3
import sys
import time
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from statistics import quantiles
from typing import Any
from uuid import uuid4

import pytest
from aiokafka import AIOKafkaProducer, TopicPartition
from aiokafka.admin import AIOKafkaAdminClient, NewTopic

from contracts import energy_evaluator_config_pb2 as cfg
from energy_evaluator.infrastructure.adapters.inbound.business import DeviceSource
from energy_evaluator.infrastructure.adapters.inbound.kafka import Consumer
from energy_evaluator.infrastructure.adapters.inbound.tasks import Tasks
from energy_evaluator.infrastructure.adapters.outbound.ledger import Ledger
from energy_evaluator.infrastructure.ingestion import Feed, Ingestion, position, prepare
from tests.energy_evaluator.test_ingest import POINTS, setup_config
from tests.fixtures.services.r5_stack import docker_available, down_stack, up_stack
from tests.support.kafka_wire import build_record, encode_record, point_entry

pytestmark = [
    pytest.mark.module,
    pytest.mark.performance,
    pytest.mark.real_service,
    pytest.mark.docker,
]
POINT_TABLE = POINTS | {f"extra{i}": (f"extra{i}", "kW") for i in range(7)}


def equipment(count: int, topic: str) -> tuple[cfg.EnergyEvaluatorServiceConfig, Feed]:
    config = setup_config()
    config.sources[0].topic = topic
    template = config.tasks[0].SerializeToString()
    del config.tasks[:]
    sources = {}
    for index in range(count):
        name = f"wtg_{index + 1:03}"
        task = config.tasks.add()
        task.ParseFromString(template)
        task.id = f"task-{index}"
        task.options.target_ids[0] = name
        for binding in task.options.signal_bindings:
            binding.device_id = name
            assert binding.period_ms == 100
        sources[name] = DeviceSource(
            "collector",
            frozenset({"task"}),
            "dev_" + "b" * 64,
            "pt_" + "a" * 64,
            "wind_turbine",
            POINT_TABLE,
            "k",
        )
    return config, prepare(config, {"k": sources}, "trial")[("c", topic)]


def payload(device: str, cycle: int, base: datetime) -> bytes:
    stamp = (
        (base + timedelta(milliseconds=cycle * 100))
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )
    values = {
        "target": 10 + 10 * (cycle // 20 % 2),
        "actual": 10 + 10 * (max(0, cycle - 2) // 20 % 2),
        "wind": 10,
    }
    points = [
        point_entry(
            name,
            values.get(name, 1),
            unit=unit,
            business_point_id=name,
            sample_id=f"{device}-{name}-{cycle}",
        )
        for name, (_, unit) in POINT_TABLE.items()
    ]
    return encode_record(
        build_record(
            points,
            device_id=device,
            data_level="business",
            batch_id=f"{device}-{cycle}",
            sample_time=stamp,
            publish_time=stamp,
        )
    )


async def create_topic(broker: str, topic: str, count: int) -> None:
    admin = AIOKafkaAdminClient(bootstrap_servers=broker)
    try:
        await admin.start()
        await admin.create_topics([NewTopic(topic, count, 1)])
    finally:
        await admin.close()


class TimedLedger(Ledger):
    """仅旁路测量真实事务返回时刻，保留原返回值和异常。"""

    origin: float
    start_ms: int

    def __init__(self, path: Path) -> None:
        super().__init__(path)
        self.delays: list[float] = []

        self._ends: list[int] = []

    @contextmanager
    def write(self) -> Iterator[sqlite3.Connection]:
        with self.lock:
            self._ends.clear()
            with super().write() as db:
                yield db
            # 只有整轮提交成功才计入延迟，回滚不得产生样本。
            if self._ends:
                at = self.start_ms + (time.monotonic() - self.origin) * 1000
                self.delays.extend(at - end for end in self._ends)

    def append_batch(self, db: sqlite3.Connection, **kwargs: Any) -> list[str]:
        result = super().append_batch(db, **kwargs)
        self._ends.extend(
            fact.detail.summary.window.end.ToMilliseconds() for fact in kwargs["facts"]
        )
        return result


async def measure(broker: str, root: Path, level: int) -> dict[str, Any]:
    # 半台等效负载采用一台设备只发前300秒，全部设备始终为100 ms采样。
    count = 30 + 15 * level // 2
    expected = [6000] * count + ([3000] if level % 2 else [])
    assert sum(expected) == 180000 + 45000 * level
    config, feed = equipment(len(expected), "ee-" + uuid4().hex)
    await create_topic(broker, feed.topic, len(expected))
    partitions = [TopicPartition(feed.topic, index) for index in range(len(expected))]
    async with AIOKafkaProducer(
        bootstrap_servers=broker, acks="all", enable_idempotence=True
    ) as producer:
        with closing(TimedLedger(root / "ee.db")) as ledger:
            handler = Ingestion(Tasks(ledger, config, lambda *_: None), "trial")
            consumer = Consumer(
                feed, (broker,), config.options.queue_limit, handler, asyncio.Lock()
            )
            worker = asyncio.create_task(consumer.run())
            timeline = []
            sent = 0
            backlog = []
            try:
                async with asyncio.timeout(60):
                    while set(consumer.active) != set(partitions):
                        if worker.done():
                            await worker
                            raise RuntimeError("consumer stopped")
                        await asyncio.sleep(0.05)
                base = datetime.now(UTC).replace(microsecond=0)
                ledger.start_ms = int(base.timestamp()) * 1000
                ledger.origin = time.monotonic()
                for i in range(6000):
                    if worker.done():
                        await worker
                        raise RuntimeError("consumer stopped")
                    deadline = ledger.origin + i / 10
                    await asyncio.sleep(max(0, deadline - time.monotonic()))
                    lag = time.monotonic() - deadline
                    futures = [
                        await producer.send(
                            feed.topic,
                            payload(device, i, base),
                            key=f"farm:{device}".encode(),
                            partition=j,
                        )
                        for j, device in enumerate(feed.devices)
                        if i < expected[j]
                    ]
                    replies = await asyncio.gather(*futures)
                    assert all(reply.offset == i for reply in replies)
                    sent += len(replies)
                    pending = sent - consumer.processed
                    timeline.append(
                        (
                            i,
                            lag,
                            sent,
                            consumer.processed,
                            pending,
                            consumer.peak,
                            resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                        )
                    )
                    if (i + 1) % 300 == 0:
                        backlog.append(pending)
                        if (
                            len(backlog) >= 4
                            and min(backlog[-4:]) > len(expected) * 10
                            and all(
                                a < b for a, b in zip(backlog[-4:-1], backlog[-3:], strict=True)
                            )
                        ):
                            raise RuntimeError("sustained backlog")
                await asyncio.sleep(max(0, ledger.origin + 600 - time.monotonic()))
                while (
                    consumer.processed != sent
                    or list(
                        await asyncio.gather(*(consumer.client.committed(tp) for tp in partitions))
                    )
                    != expected
                ):
                    if worker.done():
                        await worker
                        raise RuntimeError("consumer stopped before drain")
                    await asyncio.sleep(0.05)
                elapsed = time.monotonic() - ledger.origin
            finally:
                consumer.stopping = True
                try:
                    await asyncio.wait_for(worker, 15)
                finally:
                    (root / "samples.json").write_text(
                        json.dumps(
                            {
                                "cycles": timeline,
                                "window_commit_ms": ledger.delays,
                                "sent": sent,
                                "processed": consumer.processed,
                                "peak": consumer.peak,
                                "elapsed_s": time.monotonic() - ledger.origin,
                                "expected_offsets": expected,
                                "durable_positions": [
                                    position(ledger, feed.source, tp.partition) for tp in partitions
                                ],
                            }
                        )
                    )
            assert sent == consumer.processed == sum(expected)
            assert 0 < consumer.peak <= config.options.queue_limit
            offsets = [position(ledger, feed.source, tp.partition) for tp in partitions]
            assert [v[0] if v else None for v in offsets] == expected
            events = sum((n - 1) // 20 for n in expected)
            assert len(ledger.delays) == events and min(ledger.delays) >= 0
            assert (
                ledger.db.execute("SELECT count(*) FROM ee_event WHERE original='PASS'").fetchone()[
                    0
                ]
                == events
            )
            cuts = quantiles(ledger.delays, n=100, method="inclusive")
            return {
                "level": level,
                "rows": sent,
                "events": events,
                "duration_s": elapsed,
                "rows_per_s": sent / elapsed,
                "peak": consumer.peak,
                "p95_ms": cuts[94],
                "p99_ms": cuts[98],
                "drain_s": elapsed - 600,
                "max_backlog": max(r[4] for r in timeline),
                "max_lag_s": max(r[1] for r in timeline),
                "dropped": sent - consumer.processed,
            }


def run_trial(root: Path, level: int) -> dict[str, Any]:
    assert docker_available(), "BLOCKED: EE TC-06 requires isolated Kafka"
    root.mkdir(parents=True, exist_ok=False)
    stack = up_stack()
    try:
        result = asyncio.run(asyncio.wait_for(measure(stack.kafka, root, level), timeout=840))
        (root / "result.json").write_text(json.dumps(result))
        print(json.dumps(result), flush=True)
        return result
    finally:
        down_stack(stack)


def test_capacity_baseline(tmp_path: Path) -> None:
    nodes = os.environ.get("WIND_GATE_NODES")
    target = tmp_path / "baseline"
    if nodes:
        target = Path(nodes).resolve().parent / "ee-capacity" / uuid4().hex
    run_trial(target, 0)


if __name__ == "__main__":
    from scripts.ci_gate import REPO_ROOT, _clean_revision

    if (
        not __debug__
        or len(sys.argv) != 2
        or os.environ.get("WIND_GATE_SOURCE") != _clean_revision()
    ):
        raise SystemExit("provide fresh evidence directory and WIND_GATE_SOURCE")
    output = Path(sys.argv[1]).resolve()
    if output.is_relative_to(REPO_ROOT):
        raise SystemExit("use an external evidence directory")
    output.mkdir(parents=True, exist_ok=False)
    for level in range(5):
        trials = [run_trial(output / f"{level}-{repeat}", level) for repeat in range(1, 4)]
        if os.environ["WIND_GATE_SOURCE"] != _clean_revision():
            raise RuntimeError("source changed during capacity trial")
        (output / f"level-{level}.json").write_text(
            json.dumps(
                {
                    "source": os.environ["WIND_GATE_SOURCE"],
                    "trials": trials,
                    "worst_p99_ms": max(t["p99_ms"] for t in trials),
                    "lowest_rows_per_s": min(t["rows_per_s"] for t in trials),
                }
            )
        )
