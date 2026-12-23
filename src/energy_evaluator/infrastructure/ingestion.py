"""按来源分区提交，已证实的本地位置优先于 Broker 回执。"""

import sqlite3
from dataclasses import dataclass

from contracts import energy_evaluator_config_pb2 as cfg
from contracts.evaluation_policy import evaluation_fields
from energy_evaluator.application.use_cases.ingest import Batch, seal_meter, seal_tracking
from energy_evaluator.domain.services.continuous import Continuous
from energy_evaluator.domain.services.tracking import Tracking, Window
from energy_evaluator.infrastructure.adapters.inbound.business import DeviceSource, decode_business
from energy_evaluator.infrastructure.adapters.inbound.plans import (
    prepare_continuous,
    prepare_tracking,
    source_device,
)
from energy_evaluator.infrastructure.adapters.inbound.tasks import Tasks
from energy_evaluator.infrastructure.adapters.outbound.execution import ExecutionFeed
from energy_evaluator.infrastructure.adapters.outbound.ledger import (
    Checkpoint,
    ConflictError,
    Fact,
    Ledger,
    Pending,
    Snapshot,
    digest,
)
from evaluation_rules import check_evaluation, register_interval


@dataclass(frozen=True)
class Binding:
    snapshot: Snapshot
    plan: Tracking | Continuous


@dataclass(frozen=True)
class Feed:
    source: str
    topic: str
    devices: dict[str, DeviceSource]
    plans: dict[tuple[str, str], Binding]


def prepare(
    config: cfg.EnergyEvaluatorServiceConfig,
    sources: dict[str, dict[str, DeviceSource]],
    domain: str,
) -> dict[tuple[str, str], Feed]:
    """同一集群和主题只消费一次，共享来源的任务必须一起提交。"""
    if not domain.strip() or not config.options.queue_limit:
        raise ValueError("缺少部署域或队列上限")
    rules = {r.id: r for r in config.rules}
    bases = {b.id: b for b in config.bases}
    descriptors = {s.delivery_id: s for s in config.sources}
    if (
        len(rules) != len(config.rules)
        or len(bases) != len(config.bases)
        or len(descriptors) != len(config.sources)
        or len({t.id for t in config.tasks}) != len(config.tasks)
    ):
        raise ValueError("评价配置标识重复")
    intervals: dict[tuple[str, str, str, str, str], list[tuple[int, int]]] = {}
    feeds: dict[tuple[str, str], Feed] = {}
    for task in config.tasks:
        if not task.enabled:
            continue
        delivery = descriptors[task.kafka_delivery_id]
        devices = sources[delivery.delivery_id]
        key = (delivery.cluster_ref, delivery.topic)
        feed = feeds.setdefault(
            key, Feed(digest(domain, config.service_id, *key), delivery.topic, {}, {})
        )
        rule = rules[task.rule_id]
        snapshot = Snapshot(bases[rule.basis_id], rule, task, f"{rule.algorithm_id}-v1")
        fields = evaluation_fields(snapshot.basis, rule, task)
        check_evaluation(fields)
        if snapshot.basis.farm_id != config.farm_id or task.service_id != config.service_id:
            raise ValueError("评价任务或依据归属不一致")
        for name, device in devices.items():
            if feed.devices.setdefault(name, device) != device:
                raise ValueError("同一主题存在冲突设备身份")
        for target in task.options.target_ids:
            scope = (
                snapshot.basis.document_key,
                rule.clause_id,
                rule.algorithm_id,
                task.options.target_scope,
                target,
            )
            register_interval(intervals.setdefault(scope, []), fields.start, fields.end)
            source = source_device(snapshot, target)
            if source not in devices:
                raise ValueError("目标未绑定分发")
            plan = (
                prepare_continuous(snapshot, target, source)
                if rule.algorithm_id == "continuous"
                else prepare_tracking(snapshot, target)
            )
            actual = set(devices[source].points.values())
            if any(
                (b.business_point_id, b.unit) not in actual
                for b in task.options.signal_bindings
                if b.device_id == source
            ):
                raise ValueError("信号不属于可读点表")
            feed.plans[(task.id, target)] = Binding(snapshot, plan)
    return feeds


def _snapshot(row: sqlite3.Row) -> Snapshot:
    return Snapshot(
        cfg.Basis.FromString(row["basis"]),
        cfg.Rule.FromString(row["rule"]),
        cfg.EvaluationTask.FromString(row["task"]),
        row["engine"],
    )


def position(ledger: Ledger, source: str, partition: int) -> tuple[int, int] | None:
    with ledger.lock:
        row = ledger.db.execute(
            """SELECT next_offset,watermark FROM ee_checkpoint
           WHERE source=? AND partition_id=?""",
            (source, partition),
        ).fetchone()
        return (row[0], row[1]) if row else None


class Ingestion:
    """只在同一写锁内恢复未决状态、读取运行意图并提交，失败不污染下一轮内存。"""

    def __init__(self, tasks: Tasks, config_hash: str) -> None:
        self.tasks = tasks
        self.ledger = tasks.ledger
        self.config_hash = config_hash
        self.execution: ExecutionFeed | None = None

    def consume(self, feed: Feed, partition: int, offset: int, key: bytes, raw: bytes) -> int:
        return self.consume_round(feed, [(partition, offset, key, raw)])[0]

    def consume_round(self, feed: Feed, records: list[tuple[int, int, bytes, bytes]]) -> list[int]:
        """每分区最多一条，共用一次 FULL 提交。任一异常回滚整轮。"""
        if not records or len({record[0] for record in records}) != len(records):
            raise ValueError("分区轮次为空或重复")
        progress: list[tuple[str, int]] = []
        with self.ledger.lock:
            with self.ledger.write() as db:
                offsets = [self._append(db, progress, feed, *record) for record in records]
            for task, at in progress:
                self.tasks.progress(task, at // 1000)
            return offsets

    def _append(
        self,
        db: sqlite3.Connection,
        progress: list[tuple[str, int]],
        feed: Feed,
        partition: int,
        offset: int,
        key: bytes,
        raw: bytes,
    ) -> int:
        cp = position(self.ledger, feed.source, partition)
        if cp and offset < cp[0]:
            return cp[0]
        if cp and offset > cp[0]:
            raise ConflictError("来源位点不连续")
        farm = self.tasks.config.farm_id
        row = decode_business(farm, feed.devices, key, raw)
        now = row.sample_time_us
        state: dict[tuple[str, str], Pending] = {}
        for item in self.ledger.db.execute(
            """SELECT * FROM ee_pending WHERE source=? AND partition_id=?""",
            (feed.source, partition),
        ):
            identity = (item["task_id"], item["object_id"])
            snapshot = _snapshot(item)
            if (
                identity not in feed.plans
                or feed.plans[identity].snapshot != snapshot
                or identity in state
            ):
                raise ConflictError("未决窗口与当前规则或来源不符")
            state[identity] = Pending(
                snapshot, identity[1], item["offset_id"], item["until_us"], item["state"]
            )
        facts: list[Fact] = []
        batch = Batch(digest(farm, feed.source, str(partition), self.config_hash), now, now + 1)
        for identity, binding in feed.plans.items():
            task, target = identity
            if (
                binding.plan.source_device != row.identity.device_id
                or not self.tasks.states[task].requested
            ):
                continue
            previous = state.get(identity)
            events, until, payload = batch.advance(
                task, binding.plan, row, previous.state if previous else None
            )
            for point, fingerprint in batch.late.items():
                sample = row.points[point]["sample_id"]
                scope = (farm, task, target, feed.source, point)
                known = db.execute(
                    """SELECT fingerprint FROM ee_late_sample WHERE farm_id=? AND task_id=?
                    AND object_id=? AND source=? AND point_id=? AND (sample_id=? OR record_id=?)""",
                    (*scope, sample, row.record_id),
                ).fetchall()
                if any(item[0] != fingerprint for item in known):
                    raise ConflictError("迟到样本内容冲突")
                if not known:
                    db.execute(
                        """INSERT INTO ee_late_sample VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (
                            farm,
                            task,
                            target,
                            feed.source,
                            partition,
                            offset,
                            point,
                            sample,
                            row.record_id,
                            now,
                            batch.sealed_us,
                            fingerprint,
                            self.config_hash,
                        ),
                    )
            facts.extend(Fact.from_event(binding.snapshot, event) for event in events)
            state[identity] = Pending(binding.snapshot, target, offset, until, payload)
        watermark = batch.watermark(cp[1] if cp else -1)
        if self.execution:
            for fact in facts:
                self.execution.attach(fact, self.config_hash)
        self.ledger.append_batch(
            db,
            batch=batch.key,
            farm=farm,
            config_hash=self.config_hash,
            start=batch.start,
            end=batch.end,
            facts=tuple(facts),
            checkpoint=Checkpoint(
                feed.source, partition, cp[0] if cp else None, offset + 1, watermark
            ),
            pending=tuple(state.values()),
        )
        progress.extend(batch.progress.items())
        return offset + 1


def seal_task(db: sqlite3.Connection, task_id: str) -> None:
    """任务停用时封存尚未判定的阶跃，不把单纯的基线缓存算作事件。"""
    rows = db.execute(
        """SELECT * FROM ee_pending p WHERE p.task_id=?""",
        (task_id,),
    ).fetchall()
    for row in rows:
        window = Window.restore(row["state"])
        snapshot = _snapshot(row)
        if snapshot.engine == "continuous-v1":
            meter = window.meter
            if meter:
                target = row["object_id"]
                continuous = prepare_continuous(snapshot, target, source_device(snapshot, target))
                for start, until, event in seal_meter(window, continuous):
                    partial = Fact.from_event(snapshot, event)
                    farm = snapshot.basis.farm_id
                    Ledger._insert(db, window.batch, farm, partial, start, until, True)
            continue
        plan = prepare_tracking(snapshot, row["object_id"])
        for start, end, event in seal_tracking(window, plan):
            farm = snapshot.basis.farm_id
            fact = Fact.from_event(snapshot, event)
            Ledger._insert(db, window.batch, farm, fact, start, end, True)
    db.execute("DELETE FROM ee_pending WHERE task_id=?", (task_id,))
