"""以独立 Kafka 编码器覆盖多任务原子落库与重启恢复。"""

import json
from contextlib import closing
from pathlib import Path

import pytest

from contracts import energy_evaluator_config_pb2 as cfg
from energy_evaluator.infrastructure.adapters.inbound.business import DeviceSource
from energy_evaluator.infrastructure.adapters.inbound.tasks import Tasks
from energy_evaluator.infrastructure.adapters.outbound.ledger import ConflictError, Ledger
from energy_evaluator.infrastructure.ingestion import Ingestion, position, prepare
from tests.support.kafka_wire import build_record, encode_record, point_entry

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
    # 两项独立考核使用不同条款，同一条款的重叠依据在发布时必须拒绝。
    rule.clause_id = "first"
    other = c.rules.add()
    other.CopyFrom(rule)
    other.id = "r2"
    other.clause_id = "second"
    for name in ("a", "b"):
        task = c.tasks.add(
            id=name,
            service_id="ee",
            rule_id="r" if name == "a" else "r2",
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


def record(i: int, fraction: int = 0, *, stamp: str | None = None) -> bytes:
    values = {"target": 10 if i < 2 else 20, "actual": 10 if i < 4 else 20, "wind": 10}
    points = [
        point_entry(k, values[k], unit=unit, business_point_id=k, sample_id=f"{k}-{i}")
        for k, (_, unit) in POINTS.items()
    ]
    return encode_record(
        build_record(
            points,
            data_level="business",
            batch_id=str(i),
            sample_time=stamp or f"2026-11-25T12:00:{i//10:02}.{i%10}00{fraction:03d}Z",
        )
    )


@pytest.mark.parametrize("fraction", [0, 479, 999])
def test_recovery(tmp_path: Path, fraction: int) -> None:
    def payload(i: int) -> bytes:
        return record(i, fraction)

    config = setup_config()
    device = DeviceSource(
        "collector",
        frozenset({"task"}),
        "dev_" + "b" * 64,
        "pt_" + "a" * 64,
        "wind_turbine",
        POINTS,
        "k",
    )
    feed = prepare(config, {"k": {"wtg_001": device}}, "test")[("c", "topic")]
    key = b"farm:wtg_001"
    path = tmp_path / "result.db"
    for start, end in ((0, 5), (5, 9)):
        with closing(Ledger(path)) as ledger:
            tasks = Tasks(ledger, config, lambda *_: pytest.fail("unexpected reset"))
            handler = Ingestion(tasks, "h")
            for i in range(start, end):
                assert handler.consume(feed, 0, i, key, payload(i)) == i + 1
            assert handler.consume(feed, 0, end - 1, key, payload(end - 1)) == end
            with pytest.raises(ConflictError):
                handler.consume(feed, 0, end + 1, key, record(9))
            assert (saved := position(ledger, feed.source, 0)) is not None and saved[0] == end
            assert ledger.db.execute("SELECT count(*) FROM ee_pending").fetchone()[0] == 2
            events = list(ledger.db.execute("SELECT id FROM ee_event"))
            assert len(events) == (2 if end == 9 else 0)
            for event in events:
                detail = ledger.detail("farm", event[0])
                assert detail.summary.original_verdict == "PASS"
                assert detail.summary.window.start.nanos % 1_000_000 == fraction * 1000
                assert detail.conditions[0].value == 0.2
                assert len(detail.evidence_refs) == 8


def test_stop_seals_only_affected_task(tmp_path: Path) -> None:
    from contracts import energy_evaluator_pb2 as pb
    from energy_evaluator.application.use_cases.access import Grant
    from energy_evaluator.infrastructure.ingestion import seal_task

    config = setup_config()
    device = DeviceSource(
        "collector",
        frozenset({"task"}),
        "dev_" + "b" * 64,
        "pt_" + "a" * 64,
        "wind_turbine",
        POINTS,
        "k",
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
        "k",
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
                    assert (saved := position(ledger, feed.source, 0)) is not None and saved[
                        0
                    ] == end
                    events = list(ledger.db.execute("SELECT original FROM ee_event"))
                    assert [e[0] for e in events] == (["PASS", "PASS"] if end == 9 else [])
    finally:
        down_stack(stack)


@pytest.mark.asyncio
@pytest.mark.reliability
async def test_late_assignment_does_not_restore_revoked_partition(tmp_path: Path) -> None:
    import asyncio
    from unittest.mock import AsyncMock, Mock

    from aiokafka import TopicPartition

    from energy_evaluator.infrastructure.adapters.inbound.kafka import Consumer

    config = setup_config()
    source = DeviceSource(
        "collector",
        frozenset({"task"}),
        "dev_" + "b" * 64,
        "pt_" + "a" * 64,
        "wind_turbine",
        POINTS,
        "k",
    )
    feed = prepare(config, {"k": {"wtg_001": source}}, "test")[("c", "topic")]
    tp = TopicPartition("topic", 0)
    entered, release = asyncio.Event(), asyncio.Event()

    async def late(_: TopicPartition) -> None:
        entered.set()
        await release.wait()

    with closing(Ledger(tmp_path / "assign.db")) as ledger:
        tasks = Tasks(ledger, config, lambda *_: None)
        handler = Ingestion(tasks, "h")
        consumer = Consumer(feed, ("localhost:9092",), 3, handler, asyncio.Lock())
        client = consumer.client
        try:
            fake = Mock()
            fake.beginning_offsets = AsyncMock(return_value={tp: 0})
            fake.end_offsets = AsyncMock(return_value={tp: 9})
            fake.committed = late
            consumer.client = fake
            async with asyncio.timeout(5):
                assignment = asyncio.create_task(consumer.on_partitions_assigned({tp}))
                await entered.wait()
                await consumer.on_partitions_revoked({tp})
                release.set()
                await assignment
            fake.seek.assert_not_called()
            assert not consumer.active and not consumer._assigned.is_set()
            handler.consume(feed, 0, 0, b"farm:wtg_001", record(0))
            fake.committed = AsyncMock(return_value=4)
            await consumer.on_partitions_assigned({tp})
            fake.seek.assert_called_once_with(tp, 1)
            await consumer.on_partitions_revoked({tp})
            fake.beginning_offsets = AsyncMock(return_value={tp: 2})
            await consumer.on_partitions_assigned({tp})
            assert isinstance(consumer.failed, ConflictError) and not consumer.active
            fake.seek.assert_called_once_with(tp, 1)
            assert (saved := position(ledger, feed.source, 0)) is not None and saved[0] == 1
        finally:
            await client.stop()


def test_window_state_wire_compatibility() -> None:
    from dataclasses import asdict

    from energy_evaluator.domain.services.continuous import Meter, Period
    from energy_evaluator.domain.services.tracking import Window

    window = Window(
        points={"风速": {"1": 1.5}}, ids={"a": (1, "b")}, meter=Meter(periods=[Period(0, 60, 0)])
    )
    expected = json.dumps(asdict(window), separators=(",", ":"), allow_nan=False).encode()
    assert window.dump() == expected
    assert Window.restore(expected).dump() == expected
    window.points["风速"]["1"] = float("nan")
    with pytest.raises(ValueError):
        window.dump()


@pytest.mark.asyncio
async def test_partition_commit_rounds(tmp_path: Path) -> None:
    import asyncio
    from datetime import UTC, datetime
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, call

    from aiokafka import TopicPartition

    from energy_evaluator.infrastructure.adapters.inbound.kafka import Consumer
    from tests.energy_evaluator.test_capacity import equipment, payload

    config, feed = equipment(2, "topic")
    left, right = (TopicPartition("topic", i) for i in range(2))

    def item(device: int, offset: int):
        name = f"wtg_{device:03}"
        return SimpleNamespace(
            offset=offset,
            key=f"farm:{name}".encode(),
            value=payload(name, offset, datetime(2026, 1, 1, tzinfo=UTC)),
        )

    with closing(Ledger(tmp_path / "rounds.db")) as ledger:
        handler = Ingestion(Tasks(ledger, config, lambda *_: None), "stable")
        consumer = Consumer(feed, ("localhost:9092",), 8, handler, asyncio.Lock())
        commit = AsyncMock()
        consumer.client.commit = commit
        consumer.active = {left: 0, right: 0}
        try:
            await consumer._deliver({left: [item(1, 0), item(1, 1)], right: [item(2, 0)]}, 0)
            assert commit.await_args_list == [call({left: 1, right: 1}), call({left: 2})]
            commit.reset_mock()
            # 第二分区跳号时，第一分区的合法写入也不得残留。
            with pytest.raises(ConflictError):
                await consumer._deliver({left: [item(1, 2)], right: [item(2, 3)]}, 0)
            assert (saved := position(ledger, feed.source, 0)) and saved[0] == 2
            assert (saved := position(ledger, feed.source, 1)) and saved[0] == 1
            assert consumer.processed == 3
            commit.assert_not_awaited()
            with pytest.raises(ConflictError):
                await consumer._deliver({left: [item(1, 3)]}, 0)
            await consumer.on_partitions_revoked({left, right})
            await consumer._deliver({left: [item(1, 2)]}, 0)
            commit.assert_not_awaited()
            assert (saved := position(ledger, feed.source, 0)) and saved[0] == 2
            assert (saved := position(ledger, feed.source, 1)) and saved[0] == 1
            consumer.active = {left: consumer.epoch}
            commit.side_effect = TimeoutError("broker response lost")
            with pytest.raises(TimeoutError, match="broker response lost"):
                await consumer._deliver({left: [item(1, 2), item(1, 3)]}, consumer.epoch)
            commit.assert_awaited_once_with({left: 3})
            assert (saved := position(ledger, feed.source, 0)) and saved[0] == 3
            commit.side_effect = None
            await consumer._deliver({left: [item(1, 2), item(1, 3)]}, consumer.epoch)
            assert commit.await_args_list[-2:] == [call({left: 3}), call({left: 4})]
            assert (saved := position(ledger, feed.source, 0)) and saved[0] == 4
        finally:
            await consumer.client.stop()


@pytest.mark.reliability
def test_round_rollback_and_restart_preserve_committed_bytes(tmp_path: Path) -> None:
    """两个分区均即将封存事件时注入第二分区失败，再重启、重投并逐字节核对。"""
    from datetime import UTC, datetime

    from tests.energy_evaluator.test_capacity import TimedLedger, equipment, payload

    config, feed = equipment(2, "atomic-round")
    base = datetime(2026, 1, 1, tzinfo=UTC)

    def inputs(offset: int) -> list[tuple[int, int, bytes, bytes]]:
        return [
            (i, offset, f"farm:{device}".encode(), payload(device, offset, base))
            for i, device in enumerate(("wtg_001", "wtg_002"))
        ]

    def snapshot(ledger: Ledger) -> list[str]:
        return list(ledger.db.iterdump())

    path = tmp_path / "atomic.db"
    with closing(TimedLedger(path)) as ledger:
        ledger.origin = 0
        ledger.start_ms = 0
        handler = Ingestion(Tasks(ledger, config, lambda *_: None), "stable")
        for offset in range(26):
            assert handler.consume_round(feed, inputs(offset)) == [offset + 1] * 2
        before = snapshot(ledger)
        marks = [state.watermark_ms for state in handler.tasks.states.values()]
        with pytest.raises(ConflictError):
            handler.consume_round(feed, [inputs(26)[0], inputs(27)[1]])
        assert snapshot(ledger) == before
        assert [state.watermark_ms for state in handler.tasks.states.values()] == marks
        assert not ledger.delays
        assert handler.consume_round(feed, inputs(26)) == [27, 27]
        assert len(ledger.delays) == 2
        sealed = snapshot(ledger)
    with closing(Ledger(path)) as reopened:
        handler = Ingestion(Tasks(reopened, config, lambda *_: None), "stable")
        assert snapshot(reopened) == sealed
        assert handler.consume_round(feed, inputs(26)) == [27, 27]
        assert snapshot(reopened) == sealed


def test_sealed_sample_audit_is_atomic_and_durable(tmp_path: Path) -> None:
    device = DeviceSource(
        "collector",
        frozenset({"task"}),
        "dev_" + "b" * 64,
        "pt_" + "a" * 64,
        "wind_turbine",
        POINTS,
        "k",
    )
    config = setup_config()
    feed = prepare(config, {"k": {"wtg_001": device}}, "test")[("c", "topic")]
    path = tmp_path / "db"
    key = b"farm:wtg_001"
    with closing(Ledger(path)) as ledger:
        ingestion = Ingestion(Tasks(ledger, config, lambda *_: None), "h")
        for i in range(9):
            ingestion.consume(feed, 0, i, key, record(i))
        original = list(ledger.db.execute("SELECT * FROM ee_event"))
        late = record(9, stamp="2026-11-25T12:00:00.250001Z")
        with pytest.raises(ValueError):
            ingestion.consume_round(feed, [(0, 9, key, late), (1, 0, key, b"invalid")])
        assert ledger.db.execute("SELECT count(*) FROM ee_late_sample").fetchone()[0] == 0
        assert ingestion.consume(feed, 0, 9, key, late) == 10
        assert ingestion.consume(feed, 0, 10, key, late) == 11
    with closing(Ledger(path)) as ledger:
        rows = list(ledger.db.execute("SELECT * FROM ee_late_sample"))
        assert len(rows) == 6
        assert all(r["sample_us"] <= r["watermark_us"] and r["offset_id"] == 9 for r in rows)
        assert list(ledger.db.execute("SELECT * FROM ee_event")) == original
        assert position(ledger, feed.source, 0)[0] == 11


@pytest.mark.asyncio
async def test_transient_input_rebuild_and_conflict_stop() -> None:
    import asyncio
    from unittest.mock import AsyncMock, Mock, patch

    from aiokafka.errors import KafkaConnectionError

    from energy_evaluator.infrastructure.adapters.inbound.kafka import Consumer

    with patch.object(Consumer, "_new_client") as build:
        consumer = Consumer(Mock(), ("localhost",), 2, Mock(), asyncio.Lock())
        with (
            patch.object(
                consumer,
                "_session",
                AsyncMock(side_effect=[KafkaConnectionError(), ConflictError("gap")]),
            ),
            pytest.raises(ConflictError),
        ):
            await consumer.run()
        assert build.call_count == 2
        assert isinstance(consumer.failed, ConflictError)
        with patch.object(consumer, "_session", AsyncMock(side_effect=KafkaConnectionError())):
            task = asyncio.create_task(consumer.run())
            await asyncio.sleep(0.01)
            consumer.stop()
            await asyncio.wait_for(task, 0.2)
        assert build.call_count == 2


@pytest.mark.parametrize("quality", ["bad", "not_collected"])
def test_input_gap_restarts_from_fresh_baseline(tmp_path: Path, quality: str) -> None:
    config = setup_config()
    device = DeviceSource(
        "collector",
        frozenset({"task"}),
        "dev_" + "b" * 64,
        "pt_" + "a" * 64,
        "wind_turbine",
        POINTS,
        "k",
    )
    feed = prepare(config, {"k": {"wtg_001": device}}, "test")[("c", "topic")]
    path = tmp_path / "result.db"
    for start, end in [(0, 35), (35, 70)]:
        with closing(Ledger(path)) as ledger:
            handler = Ingestion(
                Tasks(ledger, config, lambda *_: pytest.fail("unexpected reset")), "h"
            )
            for i in range(start, end):
                t = f"2026-11-25T12:00:{i//10:02d}.{i%10}00Z"
                points = []
                for k, (_, unit) in POINTS.items():
                    q = quality if k == "wind" and i < 50 else "good"
                    v = 20 if (k == "target" and i >= 55) or (k == "actual" and i >= 57) else 10
                    points.append(
                        point_entry(
                            k,
                            None if q == "not_collected" else v,
                            quality=q,
                            unit=unit,
                            business_point_id=k,
                            sample_id=None if q == "not_collected" else f"{k}-{i}",
                        )
                    )
                raw = encode_record(
                    build_record(
                        points,
                        data_level="business",
                        batch_id=str(i),
                        sample_time=t,
                        publish_time=t,
                    )
                )
                assert handler.consume(feed, 0, i, b"farm:wtg_001", raw) == i + 1
            events = list(ledger.db.execute("SELECT id FROM ee_event"))
            assert len(events) == (2 if end == 70 else 0)
            assert all(
                ledger.detail("farm", e[0]).summary.original_verdict == "PASS" for e in events
            )


@pytest.mark.asyncio
async def test_cleanup_failure_never_retries_primary_conflict() -> None:
    import asyncio
    from unittest.mock import AsyncMock, Mock, patch

    from aiokafka.errors import KafkaConnectionError

    from energy_evaluator.infrastructure.adapters.inbound.kafka import Consumer

    with patch.object(Consumer, "_new_client") as build:
        consumer = Consumer(Mock(), ("localhost",), 2, Mock(), asyncio.Lock())
        build.return_value.start = AsyncMock(side_effect=ConflictError("checkpoint"))
        build.return_value.stop = AsyncMock(side_effect=KafkaConnectionError())
        with pytest.raises(ExceptionGroup) as failure:
            await consumer.run()
        assert [type(e) for e in failure.value.exceptions] == [ConflictError, KafkaConnectionError]
        assert build.call_count == 1 and not consumer.active


def test_replay_priority_survives_overlapping_consumers_and_fault(tmp_path: Path) -> None:
    with closing(Ledger(tmp_path / "priority.db")) as ledger:
        assert not ledger.online_busy()
        with ledger.online_batch(True):
            with pytest.raises(RuntimeError), ledger.online_batch(True):
                raise RuntimeError("consumer lost")
            ledger.online.set()
            ledger.online.clear()
            assert ledger.online_busy()
        assert not ledger.online_busy()
