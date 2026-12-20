"""对已封存跟踪事件重新取证。独立批次不接触在线位点或当前选择。"""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from hashlib import sha256
from threading import BoundedSemaphore
from uuid import uuid4

import grpc

from contracts import energy_evaluator_config_pb2 as cfg
from contracts import energy_evaluator_pb2 as pb
from contracts import storage_service_pb2 as storage
from energy_evaluator.application.use_cases.tasks import now_ms
from energy_evaluator.domain.services.continuous import Continuous, Meter
from energy_evaluator.domain.services.events import Event
from energy_evaluator.domain.services.response import Sample
from energy_evaluator.domain.services.tracking import Tracking
from energy_evaluator.infrastructure.adapters.inbound.plans import (
    prepare_continuous,
    prepare_tracking,
    source_device,
)
from energy_evaluator.infrastructure.adapters.inbound.rpc import Access
from energy_evaluator.infrastructure.adapters.outbound.history import History
from energy_evaluator.infrastructure.adapters.outbound.ledger import (
    ConflictError,
    Fact,
    Snapshot,
    encode,
)
from energy_evaluator.infrastructure.service import Service


@dataclass(frozen=True)
class Evidence:
    snapshot: Snapshot
    plan: Tracking
    start: int
    samples: list[Sample]
    refs: list[str]


@dataclass(frozen=True)
class PeriodEvidence:
    snapshot: Snapshot
    plan: Continuous
    start: int
    end: int
    samples: list[tuple[int, dict[str, float | None], str]]

    def evaluate(self) -> Event | None:
        """仅复算有完整起止证据和可判定初态的账期。"""
        meter = Meter()
        if self.samples[0][0] != self.start or self.samples[-1][0] != self.end:
            return None
        for first, last in zip(self.samples[:-1], self.samples[1:], strict=True):
            facts = meter.advance(
                self.plan, first[0], last[0], first[1], last[1], first[2], last[2]
            )
            if facts:
                return facts[0]
        return None


class Replays:
    """有界独立工作线程，崩溃时未完成的批次显式失败，禁止改写原批。"""

    def __init__(self, service: Service, history: History) -> None:
        self.service = service
        self.ledger = service.tasks.ledger
        self.history = history
        self.worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ee-history")
        self.slot = BoundedSemaphore(1)
        with self.ledger.write() as db:
            db.execute("""UPDATE ee_batch SET state='FAILED' WHERE mode='REPLAY'
                    AND state IN ('RUNNING','QUEUED')""")

    def close(self) -> None:
        self.worker.shutdown(wait=True)

    def get(self, key: pb.ReplayKey, access: Access) -> pb.ReplayStatus:
        name = key.WhichOneof("key")
        if not name or not getattr(key, name).strip() or key.farm_id != access.grant.farm:
            raise ValueError("重算标识无效")
        column = "id" if name == "batch_id" else "request_id"
        with self.ledger.lock:
            db = self.ledger.db
            row = db.execute(
                f"""SELECT id,state FROM ee_batch WHERE actor=? AND farm_id=?
                AND mode='REPLAY' AND {column}=?""",
                (access.grant.actor, key.farm_id, getattr(key, name)),
            ).fetchone()
            if not row:
                raise KeyError("重算不存在")
            reply = pb.ReplayStatus(
                key=pb.ReplayKey(farm_id=key.farm_id, batch_id=row[0]), state=row[1]
            )
            for gap in db.execute(
                """SELECT e.target_scope,e.object_id,i.start_ms,i.end_ms
                FROM ee_event e LEFT JOIN ee_interval i ON i.event_id=e.id AND i.kind='gap'
                WHERE e.batch_id=? ORDER BY e.start_ms,e.id,i.start_ms""",
                (row[0],),
            ):
                access.grant.require(key.farm_id, gap[0], [gap[1]])
                if gap[2] is not None:
                    interval = reply.gaps.add()
                    interval.start.FromMilliseconds(gap[2])
                    interval.end.FromMilliseconds(gap[3])
            return reply

    def _evidence(
        self, req: pb.ReplayRequest, access: Access
    ) -> tuple[str, list[Evidence | PeriodEvidence]]:
        left, right = access.grant.window(req.scope)
        active = self.service.manager.current.resource
        jobs: list[Evidence | PeriodEvidence] = []
        remaining = active.config.options.queue_limit
        for target in req.scope.target_ids:
            options = [
                (feed, binding)
                for feed in active.feeds.values()
                for binding in feed.plans.values()
                if binding.plan.device == target
                and binding.snapshot.task.options.target_scope.upper() == req.scope.target_scope
                and binding.snapshot.rule.id == req.rule_id
                and binding.snapshot.basis.version == req.basis_version
            ]
            if len(options) != 1:
                raise ValueError("重算规则不唯一或版本不可用")
            feed, binding = options[0]
            plan = binding.plan
            if binding.snapshot.basis.options.source_ref not in req.evidence_refs:
                raise ValueError("缺少评价依据")
            device = feed.devices[plan.source_device]
            with self.ledger.lock:
                rows = self.ledger.db.execute(
                    """SELECT e.start_ms,e.end_ms,r.* FROM ee_event e
                    JOIN ee_selection s ON s.result_id=e.id JOIN ee_rule r ON r.id=e.rule_id
                    WHERE e.farm_id=? AND e.object_id=? AND e.task_id=?
                    AND e.start_ms>=? AND e.start_ms<? AND e.target_scope=?
                    AND e.event_type=? ORDER BY e.start_ms,e.id LIMIT ?""",
                    (
                        req.scope.farm_id,
                        target,
                        binding.snapshot.task.id,
                        left,
                        right,
                        req.scope.target_scope,
                        binding.snapshot.rule.algorithm_id,
                        remaining + 1,
                    ),
                ).fetchall()
            if not rows or len(rows) > remaining:
                raise RuntimeError("缺少可重算事件或超过队列上限")
            for row in rows:
                original = Snapshot(
                    cfg.Basis.FromString(row["basis"]),
                    cfg.Rule.FromString(row["rule"]),
                    cfg.EvaluationTask.FromString(row["task"]),
                    row["engine"],
                )
                if (
                    original.engine != binding.snapshot.engine
                    or original.task.options.signal_bindings
                    != binding.snapshot.task.options.signal_bindings
                ):
                    raise RuntimeError("历史算法或测点绑定不可复现")
                if req.replay_mode == "ORIGINAL":
                    if (
                        original.rule.id != req.rule_id
                        or original.basis.version != req.basis_version
                        or original.basis.options.source_ref not in req.evidence_refs
                    ):
                        raise ValueError("原版本与重算请求不一致")
                    evidence_snapshot = original
                    selected = (
                        prepare_continuous(original, target, source_device(original, target))
                        if isinstance(plan, Continuous)
                        else prepare_tracking(original, target)
                    )
                else:
                    evidence_snapshot = binding.snapshot
                    selected = plan
                start = row["start_ms"]
                signals = {
                    point: (business, unit, selected.signals[business])
                    for point, (business, unit) in device.points.items()
                    if business in selected.signals
                }
                selector = storage.StorageFilter(
                    wind_farm_id=req.scope.farm_id,
                    device_ids=[selected.source_device],
                    device_type=device.device_type,
                    point_table_id=device.table_id,
                    point_ids=sorted(signals),
                    data_level=storage.STORAGE_DATA_LEVEL_BUSINESS,
                )
                if isinstance(selected, Continuous):
                    end = row["end_ms"]
                    if selected.period(start) != (start, end) or end > right:
                        raise ValueError("连续评价须按完整账期复算")
                    if start != evidence_snapshot.basis.effective_from_ms:
                        with self.ledger.lock:
                            prior = self.ledger.db.execute(
                                "SELECT 1 FROM ee_event e JOIN ee_selection s ON s.result_id=e.id "
                                "JOIN ee_interval i ON i.event_id=e.id WHERE e.task_id=? "
                                "AND e.farm_id=? AND e.object_id=? AND e.start_ms=? "
                                "AND i.kind='violation' AND json_extract(i.reason, '$.origin') < ?",
                                (
                                    evidence_snapshot.task.id,
                                    req.scope.farm_id,
                                    target,
                                    start,
                                    start,
                                ),
                            ).fetchone()
                        if prior or req.replay_mode != "ORIGINAL":
                            raise ValueError("缺少跨期的初始确认状态")
                    selector.start_time.FromMilliseconds(start)
                    selector.end_time.FromMilliseconds(end + 1)
                    readings = []
                    try:
                        for entry in self.history.measurements(selector, signals):
                            remaining -= 1
                            if remaining < 0:
                                raise RuntimeError("历史查询超出队列上限")
                            readings.append(entry)
                    except grpc.RpcError as exc:
                        raise RuntimeError("无法取得历史证据") from exc
                    if not readings:
                        raise RuntimeError("无历史证据")
                    jobs.append(PeriodEvidence(evidence_snapshot, selected, start, end, readings))
                    continue
                selector.start_time.FromMilliseconds(start - selected.limits.pre_ms)
                selector.end_time.FromMilliseconds(start + selected.limits.observe_ms + 1)
                samples = []
                refs = list(req.evidence_refs)
                try:
                    for sample, ref in self.history.samples(selector, signals):
                        remaining -= 1
                        if remaining < 0:
                            raise RuntimeError("历史查询超出队列上限")
                        samples.append(sample)
                        refs.append(ref)
                except grpc.RpcError as exc:
                    raise RuntimeError("无法取得历史证据") from exc
                if not samples:
                    raise RuntimeError("无历史证据")
                jobs.append(Evidence(evidence_snapshot, selected, start, samples, refs))
        return active.config_hash, jobs

    def start(self, req: pb.ReplayRequest, access: Access) -> pb.ReplayStatus:
        left, right = access.grant.window(req.scope)
        if (
            not all(v.strip() for v in (req.request_id, req.rule_id, req.basis_version))
            or req.replay_mode not in {"ORIGINAL", "SPECIFIED"}
            or not req.evidence_refs
            or not set(req.evidence_refs) <= access.evidence
        ):
            raise ValueError("重算请求不完整")
        actor, farm = access.grant.actor, req.scope.farm_id
        key = (actor, farm, "StartReplay", req.request_id)
        fingerprint = sha256(encode(req)).hexdigest()
        with self.ledger.lock:
            saved = self.ledger.db.execute(
                """SELECT digest,reply FROM ee_request WHERE actor=?
                  AND farm_id=? AND method=? AND request_id=?""",
                key,
            ).fetchone()
            if saved:
                if saved[0] != fingerprint:
                    raise ConflictError("重算请求键冲突")
                return pb.ReplayStatus.FromString(saved[1])
            if not self.slot.acquire(blocking=False):
                raise RuntimeError("重算线程忙")
        try:
            revision, jobs = self._evidence(req, access)
            batch = uuid4().hex
            reply = pb.ReplayStatus(key=pb.ReplayKey(farm_id=farm, batch_id=batch), state="QUEUED")
            with self.ledger.write() as db:
                if self.service.manager.current.resource.config_hash != revision:
                    raise ConflictError("预检期间配置已变更")
                db.execute(
                    """INSERT INTO ee_batch VALUES(?,?,'REPLAY',?,?,
                   'QUEUED',NULL,?,?,?)""",
                    (batch, farm, left, right, revision, actor, req.request_id),
                )
                db.execute(
                    "INSERT INTO ee_request VALUES(?,?,?,?,?,?,?)",
                    (*key, fingerprint, encode(reply), now_ms()),
                )
            self.worker.submit(self._execute, batch, farm, jobs)
            return reply
        except BaseException:
            self.slot.release()
            raise

    def _execute(self, batch: str, farm: str, jobs: list[Evidence | PeriodEvidence]) -> None:
        try:
            with self.ledger.write() as db:
                db.execute("UPDATE ee_batch SET state='RUNNING' WHERE id=?", (batch,))
            facts: list[tuple[Fact, int, int]] = []
            partial = False
            for job in jobs:
                fact = (
                    job.evaluate()
                    if isinstance(job, PeriodEvidence)
                    else job.plan.fact(job.samples, job.start, job.refs)
                )
                if fact is None:
                    partial = True
                    continue
                if fact.detail.original_verdict == "INCOMPLETE":
                    partial = True
                facts.append(
                    (
                        Fact.from_event(job.snapshot, fact),
                        fact.detail.start_ms,
                        fact.detail.end_ms,
                    )
                )
            with self.ledger.write() as db:
                for item, left, right in facts:
                    self.ledger._insert(
                        db,
                        batch,
                        farm,
                        item,
                        left,
                        right,
                        False,
                    )
                db.execute(
                    "UPDATE ee_batch SET state=? WHERE id=?",
                    ("PARTIAL" if partial else "COMPLETED", batch),
                )
        except (sqlite3.Error, ValueError, RuntimeError, ArithmeticError, KeyError):
            with self.ledger.write() as db:
                db.execute("UPDATE ee_batch SET state='FAILED' WHERE id=?", (batch,))
        finally:
            self.slot.release()
