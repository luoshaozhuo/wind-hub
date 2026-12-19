"""按来源分区提交，已证实的本地位置优先于 Broker 回执。"""

import sqlite3
from dataclasses import dataclass

from contracts import energy_evaluator_config_pb2 as cfg
from contracts import energy_evaluator_pb2 as rpc
from contracts.evaluation_policy import check_evaluation
from energy_evaluator.infrastructure.adapters.inbound.business import DeviceSource, decode_business
from energy_evaluator.infrastructure.adapters.outbound.execution import ExecutionFeed
from energy_evaluator.infrastructure.adapters.outbound.ledger import (
    Checkpoint,
    ConflictError,
    Fact,
    Ledger,
    Pending,
    Snapshot,
    digest,
    ms,
)
from energy_evaluator.infrastructure.continuous import Continuous
from energy_evaluator.infrastructure.tasks import Tasks
from energy_evaluator.infrastructure.tracking import Tracking, Window, source_device


@dataclass(frozen=True)
class Feed:
    source: str
    topic: str
    devices: dict[str, DeviceSource]
    plans: dict[tuple[str, str], Tracking | Continuous]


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
        check_evaluation(snapshot.basis, rule, task)
        for name, device in devices.items():
            if feed.devices.setdefault(name, device) != device:
                raise ValueError("同一主题存在冲突设备身份")
        for target in task.options.target_ids:
            source = source_device(snapshot, target)
            if source not in devices:
                raise ValueError("目标未绑定分发")
            plan = (
                Continuous.prepare(snapshot, target, source)
                if rule.algorithm_id == "continuous"
                else Tracking.prepare(snapshot, target)
            )
            actual = set(devices[source].points.values())
            if any(
                (b.business_point_id, b.unit) not in actual
                for b in task.options.signal_bindings
                if b.device_id == source
            ):
                raise ValueError("信号不属于可读点表")
            feed.plans[(task.id, target)] = plan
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
        with self.ledger.lock:
            cp = position(self.ledger, feed.source, partition)
            if cp and offset < cp[0]:
                return cp[0]
            if cp and offset > cp[0]:
                raise ConflictError("来源位点不连续")
            farm = self.tasks.config.farm_id
            row = decode_business(farm, feed.devices, key, raw)
            now = row.sample_time_us // 1000
            state: dict[tuple[str, str], Pending] = {}
            for item in self.ledger.db.execute(
                """SELECT p.*,r.basis,r.rule,r.task,r.engine
                 FROM ee_pending p JOIN ee_rule r ON r.id=p.rule_id
                 WHERE source=? AND partition_id=?""",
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
                    snapshot, identity[1], item["offset_id"], item["until_ms"], item["state"]
                )
            facts: list[Fact] = []
            progress = {}
            for identity, plan in feed.plans.items():
                task, target = identity
                if (
                    plan.source_device != row.identity.device_id
                    or not self.tasks.states[task].requested
                ):
                    continue
                previous = state.get(identity)
                window = Window.restore(previous.state) if previous else Window()
                window.batch = digest(farm, feed.source, str(partition), self.config_hash)
                facts.extend(window.ingest(plan, row))
                state[identity] = Pending(
                    plan.snapshot,
                    target,
                    offset,
                    now + (plan.gap if isinstance(plan, Continuous) else plan.limits.max_gap_ms),
                    window.dump(),
                )
                if window.watermark >= 0:
                    progress[task] = window.watermark
            start = min([now] + [ms(f.detail.summary.window.start) for f in facts])
            end = max([now + 1] + [ms(f.detail.summary.window.end) for f in facts])
            watermark = max(cp[1] if cp else -1, min(progress.values(), default=-1))
            if self.execution:
                for fact in facts:
                    self.execution.attach(fact, self.config_hash)
            self.ledger.commit(
                batch=digest(farm, feed.source, str(partition), self.config_hash),
                farm=farm,
                config_hash=self.config_hash,
                start=start,
                end=end,
                facts=tuple(facts),
                checkpoint=Checkpoint(
                    feed.source, partition, cp[0] if cp else None, offset + 1, watermark
                ),
                pending=tuple(state.values()),
            )
            for task, at in progress.items():
                self.tasks.progress(task, at)
            return offset + 1


def seal_task(db: sqlite3.Connection, task_id: str) -> None:
    """任务停用时封存尚未判定的阶跃，不把单纯的基线缓存算作事件。"""
    rows = db.execute(
        """SELECT p.*,r.basis,r.rule,r.task,r.engine FROM ee_pending p
        JOIN ee_rule r ON p.rule_id=r.id WHERE p.task_id=?""",
        (task_id,),
    ).fetchall()
    for row in rows:
        window = Window.restore(row["state"])
        snapshot = _snapshot(row)
        if snapshot.engine == "continuous-v1":
            meter = window.meter
            if meter:
                target = row["object_id"]
                continuous = Continuous.prepare(snapshot, target, source_device(snapshot, target))
                for period in meter.periods:
                    until = min(window.examined, period.end)
                    if until <= period.first:
                        continue
                    partial = period.finish(continuous, until, partial=True)
                    farm = snapshot.basis.farm_id
                    db.execute(
                        "UPDATE ee_batch SET from_ms=min(from_ms,?),to_ms=max(to_ms,?) "
                        "WHERE id=? AND farm_id=?",
                        (period.start, until, window.batch, farm),
                    )
                    Ledger._insert(db, window.batch, farm, partial, period.start, until, True)
            continue
        plan = Tracking.prepare(snapshot, row["object_id"])
        times = sorted(map(int, window.points))
        for i, start in enumerate(times):
            if i == 0 or start <= window.examined:
                continue
            previous = window.points[str(times[i - 1])].get("target")
            current = window.points[str(start)].get("target")
            if (
                current is None
                or previous is None
                or abs(current - previous) <= plan.limits.step_min
            ):
                continue
            end = start + plan.limits.observe_ms
            detail = rpc.EventDetail()
            s = detail.summary
            s.key.farm_id = plan.snapshot.basis.farm_id
            s.target_id = plan.device
            s.target_scope = plan.snapshot.task.options.target_scope.upper()
            s.event_type = "tracking"
            s.original_verdict = "INCOMPLETE"
            s.reason = "TASK_STOPPED"
            s.window.start.FromMilliseconds(start)
            s.window.end.FromMilliseconds(end)
            for t in times[i:]:
                if t <= end:
                    detail.evidence_refs.extend(window.refs[str(t)])
            if times[-1] < end:
                gap = detail.gaps.add()
                gap.start.FromMilliseconds(times[-1])
                gap.end.FromMilliseconds(end)
            fact = Fact(plan.snapshot, digest(plan.device, "tracking", str(start)), detail)
            if (
                db.execute(
                    """UPDATE ee_batch SET from_ms=min(from_ms,?),to_ms=max(to_ms,?)
                    WHERE id=? AND mode='ONLINE' AND farm_id=?""",
                    (start, end, window.batch, s.key.farm_id),
                ).rowcount
                != 1
            ):
                raise ConflictError("未决窗口找不到所属批次")
            Ledger._insert(db, window.batch, s.key.farm_id, fact, start, end, True)
    db.execute("DELETE FROM ee_pending WHERE task_id=?", (task_id,))
