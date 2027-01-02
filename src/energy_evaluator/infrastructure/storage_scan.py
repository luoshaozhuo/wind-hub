"""按事件时间轮询 Storage，覆盖进度与正式评价在同一结果库中提交。"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from dataclasses import dataclass, field
from itertools import pairwise

import grpc

from energy_evaluator.application.use_cases.replay import (
    Reading,
    bounds,
    calculate,
    predecessor,
    required_watermark,
)
from energy_evaluator.application.use_cases.tasks import State
from energy_evaluator.domain.services.continuous import Continuous
from energy_evaluator.domain.services.tracking import Tracking, Window
from energy_evaluator.infrastructure.adapters.inbound.business import DeviceSource
from energy_evaluator.infrastructure.adapters.inbound.tasks import Tasks
from energy_evaluator.infrastructure.adapters.outbound.history import History, business_filter
from energy_evaluator.infrastructure.adapters.outbound.ledger import (
    Fact,
    Ledger,
    algorithm_hash,
    digest,
    micros,
)
from energy_evaluator.infrastructure.bindings import Binding

MINUTE = 60_000_000


def read(
    history: History, binding: Binding, device: DeviceSource, first: int, last: int
) -> list[Reading]:
    plan = binding.plan
    signals = {
        point: (business, unit, plan.signals[business])
        for point, (business, unit) in device.points.items()
        if business in plan.signals
    }
    selector = business_filter(
        binding.snapshot.basis.farm_id,
        plan.source_device,
        device.device_type,
        device.table_id,
        sorted(signals),
        first,
        last,
    )
    return list(history.measurements(selector, signals))


@dataclass
class Segment:
    status: str
    reason: str = ""
    samples: int = 0
    events: int | None = None
    pending: int = 0
    facts: list[Fact] = field(default_factory=list)
    state: bytes | None = None
    energy: float = 0
    violation: float = 0
    fingerprint: str = ""
    waiting_observation: bool = False


def inspect_rows(
    rows: list[Reading],
    left: int,
    right: int,
    gap: int,
    previous: int | None = None,
    *,
    required: set[str] | None = None,
) -> Segment:
    selected = [row for row in rows if left <= row[0] < right]
    count = sum(
        (required is None or values.keys() == required) and None not in values.values()
        for _, values, _ in selected
    )
    if not selected:
        return Segment("NO_DATA", "EMPTY_RANGE")
    if count != len(selected):
        return Segment("BAD_QUALITY", "INVALID_SIGNAL", count)
    if selected[0][0] - left > gap:
        return Segment("PARTIAL", "LEADING_GAP", count)
    intervals = [b[0] - a[0] for a, b in pairwise(selected)]
    if previous is not None:
        intervals.insert(0, selected[0][0] - previous)
    if any(delta <= 0 or delta > gap for delta in intervals):
        return Segment("PARTIAL", "SAMPLE_GAP", count)
    if right - selected[-1][0] > gap:
        if any(row[0] >= right for row in rows):
            return Segment("PARTIAL", "TRAILING_GAP", count)
        return Segment("PENDING", "WATERMARK", count)
    if len(intervals) < 2:
        return Segment("PARTIAL", "INSUFFICIENT_SAMPLES", count)
    return Segment("COMPLETE", samples=count)


def tracking(
    binding: Binding, plan: Tracking, rows: list[Reading], left: int, right: int
) -> Segment:
    gap = plan.limits.max_gap_ms * 1000
    required = set(plan.signals.values())
    prior = next((row for row in reversed(rows) if row[0] < left), None)
    previous = prior[0] if prior else None
    report = inspect_rows(
        rows,
        left,
        right,
        gap,
        previous if previous is not None and left - previous <= gap else None,
        required=required,
    )
    # 分钟头尾的未知不能吞掉段内证据完整的阶跃，也不能外推该段完整。
    if report.status == "COMPLETE" and (previous is None or left - previous > gap):
        report.status, report.reason = "PARTIAL", "MISSING_PREDECESSOR"
    if (
        report.status == "COMPLETE"
        and prior
        and (prior[1].keys() != required or None in prior[1].values())
    ):
        report.status, report.reason = "BAD_QUALITY", "INVALID_PREDECESSOR"
    candidates = []
    for (before, old, _), (at, new, _) in zip(rows, rows[1:], strict=False):
        if left <= at < right:
            a, b = old.get("target"), new.get("target")
            if a is None or b is None or not 0 < at - before <= gap:
                if report.status == "COMPLETE":
                    report.status, report.reason = "PARTIAL", "TRIGGER_GAP"
                continue
            if abs(a - b) > plan.limits.step_min:
                candidates.append(at)
    for at in candidates:
        start, end = bounds(plan, at, at + 1)
        data = [r for r in rows if start <= r[0] <= end]
        if not data or data[-1][0] - plan.timing.late_ms * 1000 < required_watermark(plan, at + 1):
            report.pending += 1
            report.waiting_observation = True
            if report.status == "COMPLETE":
                report.status, report.reason = "PENDING", "OBSERVATION"
            continue
        try:
            events = calculate(plan, at, at + 1, data)
        except ValueError:
            events = []
        if not events:
            report.pending += 1
            report.status = "PARTIAL"
            report.reason = "WINDOW_GAP"
        report.facts.extend(Fact.from_event(binding.snapshot, e) for e in events)
    if report.status == "COMPLETE":
        report.events = len(candidates)
    return report


def continuous(
    binding: Binding,
    plan: Continuous,
    rows: list[Reading],
    left: int,
    right: int,
    prior: bytes | None,
) -> Segment:
    gap = plan.gap * 1000
    w = Window.restore(prior) if prior else Window()
    report = inspect_rows(
        rows,
        left,
        right,
        gap,
        max(map(int, w.points), default=None),
        required=set(plan.signals.values()),
    )
    if report.status != "COMPLETE":
        return report

    def totals() -> tuple[float, float]:
        periods = w.meter.periods if w.meter else []
        return sum(p.actual for p in periods), sum(p.violation / 1e6 for p in periods)

    energy, violation = totals()
    for at, values, ref in rows:
        w.points[str(at)] = values
        w.refs[str(at)] = [ref]
    # 已扣除允许的迟到量，只推进到最后实测样本，保留前值与跨期确认时钟。
    events = w.advance(plan, rows[-1][0] + max(1, plan.timing.late_ms * 1000))
    report.state = w.dump()
    report.energy, report.violation = totals()
    report.energy -= energy
    report.violation -= violation
    for event in events:
        for m in event.detail.metrics:
            if m.name == "actual_energy_kwh":
                report.energy += m.value or 0
            if m.name == "duration_s":
                report.violation += m.value or 0
        report.facts.append(Fact.from_event(binding.snapshot, event))
    return report


@dataclass(frozen=True)
class Scan:
    binding: Binding
    device: DeviceSource
    target: str
    binding_hash: str
    left: int
    right: int
    prior: bytes | None
    revision: str
    task_state: State
    blocked: bool = False
    deferred: bool = False

    def query(self, history: History, now: int) -> Segment:
        if self.blocked:
            return Segment("PENDING", "PREDECESSOR")
        plan = self.binding.plan
        if isinstance(plan, Tracking):
            start, end = bounds(plan, self.left, self.right)
            rows = read(history, self.binding, self.device, start, min(end, now))
            report = tracking(self.binding, plan, rows, self.left, self.right)
        else:
            start = self.left
            rows = read(history, self.binding, self.device, start, self.right - 1)
            report = continuous(self.binding, plan, rows, self.left, self.right, self.prior)
            if report.reason == "WATERMARK" and now >= self.right:
                # 仅用后续观测区分延迟和缺口，不把下一段样本积分到本段。
                following = read(
                    history,
                    self.binding,
                    self.device,
                    self.right,
                    min(now, self.right + plan.gap * 1000),
                )
                if any(at >= self.right for at, _, _ in following):
                    report.status = "PARTIAL"
                    report.reason = "TRAILING_GAP"
        for fact in report.facts:
            history.attach_control(
                fact,
                self.revision,
                start,
                predecessor(rows, fact.start_us),
            )
        evidence = hashlib.sha256(json.dumps(rows, sort_keys=True).encode())
        for fact in report.facts:
            evidence.update(fact.detail.SerializeToString(deterministic=True))
        report.fingerprint = evidence.hexdigest()
        return report


class Scanner:
    def __init__(self, tasks: Tasks, history: History, revision: str) -> None:
        self.tasks = tasks
        self.history = history
        self.revision = revision
        self.processed = 0
        self.peak = 0
        self.started = time.time_ns() // 1000

    def schedule(self, binding: Binding, device: DeviceSource, target: str, now: int) -> list[Scan]:
        plan = binding.plan
        snapshot = binding.snapshot
        task = snapshot.task.id
        farm = snapshot.basis.farm_id
        binding_hash = digest(
            snapshot.fingerprint(farm),
            device.table_id,
            device.device_config_id,
            algorithm_hash(snapshot.engine),
        )
        ledger = self.tasks.ledger
        with ledger.lock:
            state = self.tasks.states[task]
            if not state.requested:
                return []
            until = now - plan.timing.late_ms * 1000
            if plan.timing.effective_to_ms is not None:
                until = min(until, plan.timing.effective_to_ms * 1000)
            key = farm, task, target, binding_hash
            base = (
                "SELECT * FROM ee_coverage WHERE farm=? AND task=? AND target=? AND binding_hash=?"
            )
            latest = ledger.db.execute(base + " ORDER BY first DESC LIMIT 1", key).fetchone()
            initial = self.started
            if isinstance(plan, Tracking):
                initial -= initial % MINUTE
            start = max(plan.timing.effective_from_ms * 1000, initial)
            prior = None
            if latest:
                start = latest["last"] if latest["last"] % MINUTE == 0 else latest["first"]
            jobs = []
            if isinstance(plan, Continuous):
                oldest = ledger.db.execute(
                    base + " AND state IS NULL ORDER BY first LIMIT 1", key
                ).fetchone()
                repair = oldest
                if not oldest:
                    repair = ledger.db.execute(
                        base + " AND retry<=? ORDER BY retry,first LIMIT 1", (*key, now)
                    ).fetchone()
                if repair and repair["retry"] <= now:
                    row = ledger.db.execute(
                        base + " AND last=? AND state IS NOT NULL", (*key, repair["first"])
                    ).fetchone()
                    jobs.append(
                        Scan(
                            binding,
                            device,
                            target,
                            binding_hash,
                            repair["first"],
                            repair["last"],
                            row["state"] if row else None,
                            self.revision,
                            state,
                        )
                    )
                if until >= (start // MINUTE + 1) * MINUTE and not (
                    latest and latest["first"] == start
                ):
                    jobs.append(
                        Scan(
                            binding,
                            device,
                            target,
                            binding_hash,
                            start,
                            (start // MINUTE + 1) * MINUTE,
                            latest["state"] if latest else None,
                            self.revision,
                            state,
                            oldest is not None,
                        )
                    )
                return jobs
            # 规则在分钟中途截止后，末段也按库内重试时间复查，不能每秒重复读取。
            if latest and latest["last"] == until:
                start = until
            # 分钟未闭合时右界每秒变化，仍须遵守同一窗口的失败退避。
            # 窗口闭合时立即补读末段，以便后续分钟继续推进。
            deferred = (
                latest is not None
                and latest["first"] == start
                and latest["status"] == "UNAVAILABLE"
                and latest["retry"] > now
                and until < (start // MINUTE + 1) * MINUTE
            )
            # 未闭合分钟的尾部会跟着系统时钟移动。先对刚提交的待定边界补读一次，
            # 仍无证据时保留原判定，下轮继续扩展；跨分钟优先完整扫完上一分钟。
            if (
                latest is not None
                and start == latest["first"]
                and latest["status"] == "PENDING"
                and latest["reason"] in ("WATERMARK", "OBSERVATION")
                and latest["checked"] <= latest["last"] + plan.timing.late_ms * 1000
                and latest["last"] < until < (start // MINUTE + 1) * MINUTE
            ):
                until = latest["last"]
            if start < until:
                jobs.append(
                    Scan(
                        binding,
                        device,
                        target,
                        binding_hash,
                        start,
                        min(until, (start // MINUTE + 1) * MINUTE),
                        prior,
                        self.revision,
                        state,
                        deferred=deferred,
                    )
                )
            if isinstance(plan, Tracking):
                old = ledger.db.execute(
                    base + " AND first<? AND retry<=? ORDER BY retry,first LIMIT 1",
                    (*key, start, now),
                ).fetchone()
                if old:
                    jobs.append(
                        Scan(
                            binding,
                            device,
                            target,
                            binding_hash,
                            old["first"],
                            old["last"],
                            None,
                            self.revision,
                            state,
                        )
                    )
            return jobs

    def run(self, job: Scan, now: int) -> bool:
        # 退避不是成功读取，不能写新覆盖或触发 INPUT_RESTORED。
        if job.deferred:
            return False
        try:
            report = job.query(self.history, now)
        except (grpc.RpcError, OSError, TimeoutError, RuntimeError, ValueError) as exc:
            code = exc.code() if isinstance(exc, grpc.Call) else None
            reason = code.name if isinstance(code, grpc.StatusCode) else type(exc).__name__
            report = Segment("UNAVAILABLE", reason)
        with self.tasks.ledger.publishing():
            self.save(job, report, now)
        return report.status != "UNAVAILABLE"

    def save(self, job: Scan, report: Segment, now: int) -> None:
        """覆盖提交后才回写原任务；换代、停止或前态失效时丢弃过期进度。"""
        if not self._commit(job, report, now):
            return
        task = job.binding.snapshot.task.id
        with self.tasks.ledger.lock:
            state = self.tasks.states.get(task)
            if state is not job.task_state or not state.requested or self.revision != job.revision:
                return
            if report.status == "COMPLETE":
                self.tasks.progress(task, job.right // 1000)
            elif (
                state.state == "WAITING"
                and not self.tasks.ledger.db.execute(
                    "SELECT 1 FROM ee_coverage WHERE farm=? AND task=? AND target=? "
                    "AND binding_hash=? AND first>? LIMIT 1",
                    (
                        job.binding.snapshot.basis.farm_id,
                        task,
                        job.target,
                        job.binding_hash,
                        job.left,
                    ),
                ).fetchone()
            ):
                state.reason = (
                    f"{report.status}:{report.reason}" if report.reason else report.status
                )

    def _commit(self, job: Scan, report: Segment, now: int) -> bool:
        snap = job.binding.snapshot
        task = snap.task.id
        farm = snap.basis.farm_id
        key = farm, task, job.target, job.binding_hash, job.left
        ledger = self.tasks.ledger
        with ledger.write() as db:
            # 进度更新会改写时间戳。启停和配置替换才会换掉任务状态对象。
            state = self.tasks.states.get(task)
            if state is not job.task_state or not state.requested or self.revision != job.revision:
                return False
            if isinstance(job.binding.plan, Continuous) and not job.blocked:
                prior = db.execute(
                    "SELECT state FROM ee_coverage WHERE farm=? AND task=? "
                    "AND target=? AND binding_hash=? AND last=?",
                    key,
                ).fetchone()
                if prior and (not prior["state"] or prior["state"] != job.prior):
                    return False
            prev = db.execute(
                "SELECT * FROM ee_coverage WHERE farm=? AND task=? "
                "AND target=? AND binding_hash=? AND first=?",
                key,
            ).fetchone()
            plan = job.binding.plan
            retry = now + (300_000_000 if report.status == "COMPLETE" else 30_000_000)
            if report.waiting_observation and isinstance(plan, Tracking):
                horizon = (
                    job.right
                    + (plan.limits.observe_ms + plan.timing.late_ms + plan.limits.max_gap_ms) * 1000
                )
                if now < horizon:
                    retry = now + 2_000_000
            elif report.status == "PENDING":
                retry = now + 2_000_000
            rev = 1
            if prev:
                if prev["last"] > job.right:
                    return False
                rev = prev["revision"]
                if (
                    prev["status"] == "COMPLETE"
                    and report.status != "COMPLETE"
                    and prev["last"] == job.right
                    # 读失败不推翻已有核查。已读到的新缺口则必须登记，保留旧事件。
                    and (isinstance(plan, Continuous) or report.status == "UNAVAILABLE")
                ):
                    db.execute(
                        "UPDATE ee_coverage SET retry=? WHERE farm=? AND task=? "
                        "AND target=? AND binding_hash=? AND first=?",
                        (retry, *key),
                    )
                    return False
                if (
                    prev["fingerprint"] == report.fingerprint
                    and prev["status"] == report.status
                    and prev["last"] == job.right
                ):
                    db.execute(
                        "UPDATE ee_coverage SET checked=?,retry=? WHERE farm=? AND task=? "
                        "AND target=? AND binding_hash=? AND first=?",
                        (now, retry, *key),
                    )
                    return True
                previous = dict(prev)
                if report.status == "COMPLETE" and prev["state"] and report.state != prev["state"]:
                    self._invalidate(db, job, farm, task, now)
                if report.status == "COMPLETE":
                    batch = digest(job.binding_hash, str(job.left))
                    previous["results"] = [
                        r[0]
                        for r in db.execute(
                            "SELECT result FROM ee_event WHERE batch_id=? AND source='ONLINE'",
                            (batch,),
                        )
                    ]
                db.execute(
                    "INSERT INTO ee_revision VALUES(?,?,?,?,?,?,?)",
                    (*key, rev, json.dumps(previous, default=lambda x: x.hex())),
                )
                rev += 1
            db.execute(
                "INSERT OR REPLACE INTO ee_coverage VALUES(" + ",".join(["?"] * 20) + ")",
                (
                    farm,
                    snap.task.options.target_scope.upper(),
                    task,
                    job.target,
                    job.binding_hash,
                    job.left,
                    job.right,
                    report.status,
                    report.events,
                    report.samples,
                    report.pending,
                    report.reason,
                    now,
                    retry,
                    rev,
                    report.fingerprint,
                    report.state,
                    snap.engine,
                    report.violation,
                    report.energy,
                ),
            )
            self._events(db, job, report)
        self.processed += report.samples
        self.peak = max(self.peak, report.samples)
        return True

    @staticmethod
    def _invalidate(db: sqlite3.Connection, job: Scan, farm: str, task: str, now: int) -> None:
        """前态修订后撤回依赖它的在线结果，保留旧证据，再按时间顺序重建。"""
        key = farm, task, job.target, job.binding_hash
        rows = db.execute(
            "SELECT * FROM ee_coverage WHERE farm=? AND task=? AND target=? "
            "AND binding_hash=? AND first>? AND state IS NOT NULL ORDER BY first",
            (*key, job.left),
        ).fetchall()
        for row in rows:
            first = row["first"]
            batch = digest(job.binding_hash, str(first))
            old = dict(row)
            old["results"] = [
                r[0]
                for r in db.execute(
                    "SELECT result FROM ee_event WHERE batch_id=? AND source='ONLINE'", (batch,)
                )
            ]
            db.execute(
                "INSERT INTO ee_revision VALUES(?,?,?,?,?,?,?)",
                (*key, first, row["revision"], json.dumps(old, default=lambda x: x.hex())),
            )
            db.execute("DELETE FROM ee_event WHERE batch_id=? AND source='ONLINE'", (batch,))
            db.execute(
                "UPDATE ee_coverage SET status='PENDING',reason='PREDECESSOR',"
                "state=NULL,energy=0,violation=0,revision=revision+1,retry=?,fingerprint='' "
                "WHERE farm=? AND task=? AND target=? AND binding_hash=? AND first=?",
                (now, *key, first),
            )

    @staticmethod
    def _events(db: sqlite3.Connection, job: Scan, report: Segment) -> None:
        batch = digest(job.binding_hash, str(job.left))
        owned = {
            r["event_key"]: r
            for r in db.execute(
                "SELECT id,event_key,result FROM ee_event WHERE batch_id=? AND source='ONLINE'",
                (batch,),
            )
        }
        replace = report.status == "COMPLETE"

        def content(raw: str) -> object:
            result = json.loads(raw)
            summary = result["detail"]["summary"]
            summary.pop("computed_at", None)
            summary["key"].pop("result_id", None)
            return result

        for fact in report.facts:
            s = fact.detail.summary
            farm = fact.snapshot.basis.farm_id
            left = micros(s.window.start)
            right = micros(s.window.end)
            row = Ledger.prepare_result(
                digest(job.binding_hash, str(job.left)), farm, fact, left, right, True
            )[1]
            old = owned.pop(str(row[13]), None)
            if old and replace and content(old["result"]) != content(str(row[-1])):
                db.execute("DELETE FROM ee_event WHERE id=?", (old["id"],))
            current = db.execute(
                "SELECT source FROM ee_event WHERE event_key=?", (row[13],)
            ).fetchone()
            if not current:
                Ledger.insert_result(db, row)
        if replace:
            for old in owned.values():
                db.execute("DELETE FROM ee_event WHERE id=?", (old["id"],))
