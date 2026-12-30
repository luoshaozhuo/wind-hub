"""EE 独占结果库。单写者串行提交封存事实、覆盖区间和修订证据。"""

import fcntl
import json
import logging
import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from functools import lru_cache, partial
from hashlib import sha256
from math import isfinite
from pathlib import Path
from threading import RLock, current_thread
from uuid import uuid4

from google.protobuf.json_format import MessageToDict, ParseDict
from google.protobuf.message import Message
from google.protobuf.timestamp_pb2 import Timestamp

from contracts import energy_evaluator_config_pb2 as config
from contracts import energy_evaluator_pb2 as rpc
from core.application import records
from core.configuration.run_records import identity
from energy_evaluator.application.use_cases.results import VERDICTS
from energy_evaluator.application.use_cases.results import ConflictError as ConflictError
from energy_evaluator.domain.services.events import Event
from energy_evaluator.domain.services.identity import CURRENCY_DIGITS as CURRENCY_DIGITS
from energy_evaluator.domain.services.identity import digest as digest

_PENDING: ContextVar[list[tuple[object, ...]] | None] = ContextVar("ee_record_rows", default=None)


def _record(target: records.Receiver, row: tuple[object, ...]) -> None:
    summary = json.loads(str(row[-1]))["detail"]["summary"]
    metrics = summary.get("metrics", [])
    device = str(row[4])
    target.submit(
        int(str(row[20])),
        (
            identity(row[13]),
            row[11],
            row[12],
            target.devices.index(device) if device in target.devices else None,
            metrics[0].get("value", 0.0) if metrics else None,
            row[17],
            {"PASS": 1, "FAIL": 2, "INCOMPLETE": 3}.get(str(row[15]), 0),
        ),
        identity(row[0]),
    )


def encode(message: Message) -> bytes:
    return message.SerializeToString(deterministic=True)


def micros(stamp: Timestamp) -> int:
    if stamp.nanos % 1000:
        raise ValueError("结果库仅接受微秒精度")
    return stamp.ToMicroseconds()


@dataclass(frozen=True)
class Snapshot:
    """不含连接凭据的完整算法输入快照。"""

    basis: config.Basis
    rule: config.Rule
    task: config.EvaluationTask
    engine: str

    def fingerprint(self, farm: str) -> str:
        if (
            not self.engine
            or not self.task.id
            or not self.rule.id
            or not self.basis.id
            or self.rule.basis_id != self.basis.id
            or self.basis.farm_id != farm
            or self.task.rule_id != self.rule.id
        ):
            raise ValueError("快照引用不一致")
        parts = tuple(map(encode, (self.basis, self.rule, self.task)))
        return digest(*(v.hex() for v in parts))


@lru_cache
def algorithm_hash(engine: str) -> str:
    """以计算源及参数装配内容标识实际算法，排除日志、部署及 Web 变动。"""
    root = Path(__file__).resolve().parents[3]
    files = [
        root / "domain" / "services" / (name + ".py")
        for name in (
            ("continuous", "energy", "intervals", "tracking")
            if engine == "continuous"
            else ("tracking", "response")
        )
    ]
    files += [
        root / "domain/services/events.py",
        root / "domain/value_objects/condition.py",
        root / "infrastructure/adapters/inbound/plans.py",
        root / "infrastructure/storage_scan.py",
        root / "application/use_cases/replay.py",
        root / "infrastructure/adapters/outbound/execution.py",
        root / "infrastructure/adapters/outbound/history.py",
    ]
    return digest(engine, *(sha256(f.read_bytes()).hexdigest() for f in files))


@dataclass(frozen=True)
class Fact:
    """已封存的事件，批次和结果身份由库分配。"""

    snapshot: Snapshot
    source_key: str
    detail: rpc.EventDetail
    start_us: int
    members: tuple[tuple[str, str, str], ...] = ()
    intervals: tuple[tuple[int, int, int, float, float, str], ...] = ()

    @classmethod
    def from_event(cls, snapshot: Snapshot, event: Event) -> "Fact":
        outcome = event.detail
        detail = rpc.EventDetail(evidence_refs=outcome.evidence_refs)
        summary = detail.summary
        summary.key.farm_id = snapshot.basis.farm_id
        summary.target_scope = snapshot.task.options.target_scope.upper()
        summary.target_id = outcome.target_id
        summary.sample_count = outcome.sample_count
        if outcome.expected_count is not None:
            summary.expected_count = outcome.expected_count
        summary.event_type = outcome.event_type
        summary.original_verdict = outcome.original_verdict
        if outcome.reason:
            summary.reason = outcome.reason
        summary.window.start.FromMicroseconds(outcome.start_us)
        summary.window.end.FromMicroseconds(outcome.end_us)
        if outcome.observed_end_us is not None:
            summary.observed_end.FromMicroseconds(outcome.observed_end_us)
        for start, end in outcome.gaps:
            gap = detail.gaps.add()
            gap.start.FromMicroseconds(start)
            gap.end.FromMicroseconds(end)
        for metric in outcome.metrics + outcome.conditions:
            row = (detail.conditions if metric.verdict else summary.metrics).add(
                name=metric.name, unit=metric.unit
            )
            row.observed_at.FromMicroseconds(outcome.end_us)
            row.quality = metric.quality
            if metric.reason:
                row.reason = metric.reason
            if metric.value is not None:
                row.value = metric.value
            if metric.verdict:
                row.verdict = metric.verdict
        if outcome.currency:
            detail.currency = outcome.currency
            detail.estimated_amount_decimal = outcome.estimated_amount_decimal
        return cls(
            snapshot, event.source_key, detail, outcome.start_us, event.members, event.intervals
        )


def _layout(db: sqlite3.Connection) -> list[tuple[str, str]]:
    return [
        (row[0], row[1])
        for row in db.execute(
            "SELECT name,sql FROM sqlite_schema WHERE sql IS NOT NULL ORDER BY name"
        )
    ]


class Ledger:
    """跨线程串行化，进程之间用文件锁拒绝第二写者。"""

    def __init__(self, path: Path) -> None:
        self.lock = RLock()
        self._backlog_lock = RLock()
        self._backlogs = 0

        self._owner = path.with_name(path.name + ".lock").open("a+b")
        try:
            fcntl.flock(self._owner, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.db = sqlite3.connect(path, isolation_level=None, check_same_thread=False)
            try:
                self._open()
            except BaseException:
                self.db.close()
                raise
        except BaseException:
            self._owner.close()
            raise

    def _open(self) -> None:
        """先比较完整结构，避免将其他业务库误初始化为结果库。"""
        db = self.db
        db.row_factory = sqlite3.Row
        ddl = Path(__file__).with_name("schema.sql").read_text(encoding="utf8")
        if not _layout(db):
            db.executescript("BEGIN IMMEDIATE;\n" + ddl + "\nCOMMIT;")
        reference = sqlite3.connect(":memory:")
        try:
            reference.executescript(ddl)
            if _layout(db) != _layout(reference):
                raise ValueError("结果库结构不匹配")
        finally:
            reference.close()
        db.execute("PRAGMA foreign_keys=ON")
        if (
            db.execute("PRAGMA foreign_key_check").fetchone()
            or db.execute("PRAGMA quick_check").fetchone()[0] != "ok"
        ):
            raise ValueError("结果库完整性错误")
        if db.execute("PRAGMA journal_mode=WAL").fetchone()[0] != "wal":
            raise RuntimeError("无法启用 WAL")
        db.execute("PRAGMA synchronous=FULL")

    def close(self) -> None:
        with self.lock:
            self.db.close()
            self._owner.close()

    @contextmanager
    def publishing(self) -> Iterator[None]:
        """在线结果发布优先于历史批量替换，多个任务独立释放。"""
        with self._backlog_lock:
            self._backlogs += 1
        try:
            yield
        finally:
            with self._backlog_lock:
                self._backlogs -= 1

    def online_busy(self) -> bool:
        with self._backlog_lock:
            return self._backlogs > 0

    @contextmanager
    def write(self) -> Iterator[sqlite3.Connection]:
        """覆盖、事件及修订在同一事务内提交。"""
        start = time.monotonic()
        pending: list[tuple[object, ...]] = []
        token = _PENDING.set(pending if records.enabled() else None)
        try:
            with self.lock, self.db:
                entered = time.monotonic()
                self.db.execute("BEGIN IMMEDIATE")
                yield self.db
        finally:
            _PENDING.reset(token)
        end = time.monotonic()
        for row in pending:
            records.capture(partial(_record, row=row))
        if end - start >= 0.05:
            logging.getLogger(__name__).warning(
                "EE slow write thread=%s wait_ms=%.3f transaction_ms=%.3f",
                current_thread().name,
                (entered - start) * 1000,
                (end - entered) * 1000,
            )

    @staticmethod
    def insert_result(db: sqlite3.Connection, row: tuple[object, ...]) -> None:
        db.execute(
            "INSERT INTO ee_event VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", row
        )

        pending = _PENDING.get()
        if pending is not None:
            pending.append(row)

    @staticmethod
    def prepare_result(
        batch: str, farm: str, fact: Fact, start: int, end: int, online: bool
    ) -> tuple[rpc.EventSummary, tuple[object, ...]]:
        """在历史写锁外封装并验证完整结果。试算共享相同的摘要生成逻辑。"""
        d = fact.detail
        s = d.summary
        task = fact.snapshot.task
        left, right = micros(s.window.start), micros(s.window.end)
        if not (
            start <= left < right <= end
            and s.window.HasField("start")
            and s.window.HasField("end")
            and fact.source_key
            and s.event_type
            and s.target_id in task.options.target_ids
            and s.target_scope == task.options.target_scope.upper()
            and s.original_verdict in VERDICTS
            and not s.ongoing
        ):
            raise ValueError("事件范围或归属错误")
        if (
            s.key.farm_id != farm
            or s.key.result_id
            or d.HasField("estimated_amount_decimal") != d.HasField("currency")
            or (
                d.HasField("currency")
                and (
                    fact.snapshot.engine != "continuous"
                    or not d.currency
                    or d.currency != fact.snapshot.rule.options.settlement.currency
                )
            )
        ):
            raise ValueError("封存不得携带其他风场、既有结果或无效账期结算")
        rid = uuid4().hex
        key = digest(farm, task.id, s.target_id, fact.source_key, str(left))
        revision = fact.snapshot.fingerprint(farm)
        rule = fact.snapshot.rule
        for m in (*s.metrics, *d.conditions, *d.timing_evidence):
            if (
                not m.name
                or not m.HasField("observed_at")
                or not isfinite(m.value)
                or not isfinite(m.threshold)
            ):
                raise ValueError("无效指标")
        if len({m.name for m in s.metrics}) != len(s.metrics):
            raise ValueError("重复指标")
        for gap in d.gaps:
            if not left <= micros(gap.start) < micros(gap.end) <= right:
                raise ValueError("缺口超出事件")
        if any(
            not v.strip()
            for values in (d.evidence_refs, d.cycle_ids, d.command_ids, d.request_ids)
            for v in values
        ):
            raise ValueError("证据标识为空")
        previous = left
        for begin, stop, origin, _, _, _ in fact.intervals:
            if not previous <= begin < stop <= right or origin > begin:
                raise ValueError("违规区间越界或重叠")
            previous = stop
        detail = rpc.EventDetail()
        detail.CopyFrom(d)
        summary = detail.summary
        summary.key.result_id = rid
        summary.event_id = key
        summary.effective_verdict = s.original_verdict
        summary.batch_id = batch
        summary.task_id = task.id
        summary.rule_id = rule.id
        summary.basis_version = fact.snapshot.basis.version
        summary.algorithm_id = rule.algorithm_id
        summary.algorithm_hash = algorithm_hash(fact.snapshot.engine)
        summary.config_hash = detail.config_hash = revision
        summary.source = "ONLINE" if online else "REPLAY"
        summary.quality = "INCOMPLETE" if d.gaps or s.original_verdict == "INCOMPLETE" else "GOOD"
        now = time.time_ns() // 1000
        summary.computed_at.FromMicroseconds(now)
        detail.algorithm_version = rule.options.algorithm_version
        detail.clause_id = rule.clause_id
        result = json.dumps(
            {
                "detail": MessageToDict(detail, preserving_proto_field_name=True),
                "members": fact.members,
                "intervals": fact.intervals,
                "boundary": rule.options.settlement.boundary,
            },
            allow_nan=False,
            separators=(",", ":"),
        )
        return summary, (
            rid,
            batch,
            task.id,
            farm,
            s.target_id,
            s.target_scope,
            rule.id,
            summary.basis_version,
            rule.algorithm_id,
            summary.algorithm_hash,
            revision,
            left,
            right,
            key,
            s.event_type,
            s.original_verdict,
            s.trial_id if s.HasField("trial_id") else None,
            s.sample_count,
            s.expected_count if s.HasField("expected_count") else None,
            summary.source,
            now,
            summary.quality,
            result,
        )

    def detail(self, farm: str, rid: str) -> rpc.EventDetail:
        with self.lock:
            row = self.db.execute(
                "SELECT result FROM ee_event WHERE farm_id=? AND id=?", (farm, rid)
            ).fetchone()
            if row is None:
                raise KeyError(rid)
            return ParseDict(json.loads(row[0])["detail"], rpc.EventDetail())
