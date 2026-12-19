"""以独立 Kafka v3 编码器覆盖多任务原子落库与重启恢复。"""

import json
from contextlib import closing
from pathlib import Path

import pytest

from contracts import energy_evaluator_config_pb2 as cfg
from energy_evaluator.infrastructure.adapters.inbound.business import DeviceSource
from energy_evaluator.infrastructure.adapters.inbound.tasks import Tasks
from energy_evaluator.infrastructure.adapters.outbound.ledger import ConflictError, Ledger
from energy_evaluator.infrastructure.ingestion import Ingestion, position, prepare
from tests.support.kafka_wire_v3 import build_record, point_entry

pytestmark = pytest.mark.module
POINTS = {"target": ("target", "kW"), "actual": ("actual", "kW"), "wind": ("wind", "m/s")}


def setup_config() -> cfg.EnergyEvaluatorServiceConfig:
    c = cfg.EnergyEvaluatorServiceConfig(service_id="ee", farm_id="farm", enabled=True)
    c.options.queue_limit = 32
    c.sources.add(delivery_id="k", cluster_ref="c", topic="topic")
    c.bases.add(id="b", farm_id="farm", version="v1").options.category = "internal"
    rule = c.rules.add(id="r", basis_id="b", algorithm_id="tracking")
    rule.options.algorithm_version = "1"
    params = {
        "pre_ms": 200,
        "observe_ms": 500,
        "hold_ms": 200,
        "stable_ms": 200,
        "settling_ms": 100,
        "tail_ms": 100,
        "step_min": 5,
        "hold_band": 1,
        "noise_band": 1,
        "settling_band": 2,
        "wind_min": 5,
        "wind_max": 15,
        "ti_max": 0.1,
        "trend_max": 0.1,
    }
    for k, v in params.items():
        unit = {"wind_min": "m/s", "wind_max": "m/s", "ti_max": "1", "trend_max": "m/s²"}.get(
            k, "ms" if k.endswith("_ms") else "kW"
        )
        rule.options.parameters.add(name=k, unit=unit, number=v)
    pred = rule.options.thresholds.predicate
    pred.variable = "settling_time_s"
    pred.comparison = "LE"
    pred.threshold.number = 0.2
    pred.threshold.unit = "s"
    for name in ("a", "b"):
        task = c.tasks.add(
            id=name,
            service_id="ee",
            rule_id="r",
            enabled=True,
            start_on_boot=True,
            kafka_delivery_id="k",
        )
        task.options.target_scope = "device"
        task.options.target_ids.append("wtg_001")
        task.options.late_ms = 100
        for role, (_, unit) in POINTS.items():
            task.options.signal_bindings.add(
                role=role,
                device_id="wtg_001",
                business_point_id=role,
                unit=unit,
                period_ms=100,
                max_gap_ms=100,
            )
    return c


def record(i: int) -> bytes:
    values = {"target": 10 if i < 2 else 20, "actual": 10 if i < 4 else 20, "wind": 10}
    points = [
        point_entry(k, values[k], unit=unit, business_point_id=k, sample_id=f"{k}-{i}")
        for k, (_, unit) in POINTS.items()
    ]
    return json.dumps(
        build_record(
            points,
            data_level="business",
            batch_id=str(i),
            sample_time=f"2026-11-25T12:00:00.{i}00Z",
        )
    ).encode()


def test_recovery(tmp_path: Path) -> None:
    config = setup_config()
    device = DeviceSource(
        "collector",
        frozenset({"task"}),
        "dev_" + "b" * 64,
        "pt_" + "a" * 64,
        "wind_turbine",
        POINTS,
    )
    feed = prepare(config, {"k": {"wtg_001": device}}, "test")[("c", "topic")]
    key = b"farm:wtg_001"
    path = tmp_path / "result.db"
    for start, end in ((0, 5), (5, 9)):
        with closing(Ledger(path)) as ledger:
            tasks = Tasks(ledger, config, lambda *_: pytest.fail("unexpected reset"))
            handler = Ingestion(tasks, "h")
            for i in range(start, end):
                assert handler.consume(feed, 0, i, key, record(i)) == i + 1
            assert handler.consume(feed, 0, end - 1, key, record(end - 1)) == end
            with pytest.raises(ConflictError):
                handler.consume(feed, 0, end + 1, key, record(9))
            assert position(ledger, feed.source, 0)[0] == end
            assert ledger.db.execute("SELECT count(*) FROM ee_pending").fetchone()[0] == 2
            events = list(ledger.db.execute("SELECT id FROM ee_event"))
            assert len(events) == (2 if end == 9 else 0)
            for event in events:
                detail = ledger.detail("farm", event[0])
                assert detail.summary.original_verdict == "PASS"
                assert detail.conditions[0].value == 0.2
                assert len(detail.evidence_refs) == 8


def test_stop_seals_only_affected_task(tmp_path: Path) -> None:
    from contracts import energy_evaluator_pb2 as pb
    from energy_evaluator.infrastructure.adapters.outbound.queries import Grant
    from energy_evaluator.infrastructure.ingestion import seal_task

    config = setup_config()
    device = DeviceSource(
        "collector",
        frozenset({"task"}),
        "dev_" + "b" * 64,
        "pt_" + "a" * 64,
        "wind_turbine",
        POINTS,
    )
    feed = prepare(config, {"k": {"wtg_001": device}}, "test")[("c", "topic")]
    with closing(Ledger(tmp_path / "result.db")) as ledger:
        tasks = Tasks(ledger, config, seal_task)
        tasks.ready = True
        handler = Ingestion(tasks, "h")
        for i in range(5):
            handler.consume(feed, 0, i, b"farm:wtg_001", record(i))
        grant = Grant("operator", "farm", frozenset({("DEVICE", "wtg_001")}))
        req = pb.TaskAction(
            request_id="1", key=pb.TaskKey(farm_id="farm", task_id="a"), start=False
        )
        tasks.apply(req, grant)
        assert ledger.db.execute("SELECT task_id FROM ee_pending").fetchone()[0] == "b"
        for i in range(5, 9):
            handler.consume(feed, 0, i, b"farm:wtg_001", record(i))
        assert dict(ledger.db.execute("SELECT task_id,original FROM ee_event")) == {
            "a": "INCOMPLETE",
            "b": "PASS",
        }


@pytest.mark.real_service
@pytest.mark.reliability
@pytest.mark.asyncio
async def test_kafka_group_recovers_pending_window(tmp_path: Path) -> None:
    """真实消费组在窗口中途重建，校验 Broker 和 Ledger 的提交位置。"""
    import asyncio

    from aiokafka import AIOKafkaProducer, TopicPartition
    from aiokafka.admin import AIOKafkaAdminClient, NewTopic

    from energy_evaluator.infrastructure.adapters.inbound.kafka import Consumer
    from tests.fixtures.services.r5_stack import docker_available, down_stack, up_stack

    assert docker_available(), "BLOCKED: EE 消费组需要独立 Kafka"
    config = setup_config()
    device = DeviceSource(
        "collector",
        frozenset({"task"}),
        "dev_" + "b" * 64,
        "pt_" + "a" * 64,
        "wind_turbine",
        POINTS,
    )
    feed = prepare(config, {"k": {"wtg_001": device}}, "test")[("c", "topic")]
    stack = up_stack()
    try:
        admin = AIOKafkaAdminClient(bootstrap_servers=stack.kafka)
        try:
            await admin.start()
            await admin.create_topics([NewTopic(feed.topic, 1, 1)])
        finally:
            await admin.close()
        tp = TopicPartition(feed.topic, 0)
        async with AIOKafkaProducer(bootstrap_servers=stack.kafka, acks="all") as producer:
            for start, end in ((0, 5), (5, 9)):
                with closing(Ledger(tmp_path / "network.db")) as ledger:
                    tasks = Tasks(ledger, config, lambda *_: pytest.fail("unexpected reset"))
                    consumer = Consumer(
                        feed, (stack.kafka,), 3, Ingestion(tasks, "h"), asyncio.Lock()
                    )
                    for i in range(start, end):
                        sent = await producer.send_and_wait(
                            feed.topic, record(i), key=b"farm:wtg_001"
                        )
                        assert sent.offset == i
                    runner = asyncio.create_task(consumer.run())
                    try:
                        async with asyncio.timeout(30):
                            while True:
                                if runner.done():
                                    await runner
                                    pytest.fail("consumer stopped before commit")
                                if (
                                    tp in consumer.active
                                    and await consumer.client.committed(tp) == end
                                ):
                                    break
                                await asyncio.sleep(0.05)
                    finally:
                        consumer.stopping = True
                        await asyncio.wait_for(runner, 10)
                    assert consumer.processed == end - start
                    assert 0 < consumer.peak <= 3
                    assert position(ledger, feed.source, 0)[0] == end
                    events = list(ledger.db.execute("SELECT original FROM ee_event"))
                    assert [e[0] for e in events] == (["PASS", "PASS"] if end == 9 else [])
    finally:
        down_stack(stack)
