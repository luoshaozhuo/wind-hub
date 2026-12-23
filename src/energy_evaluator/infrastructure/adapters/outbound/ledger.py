"""EE 独占结果库。单写者串行提交封存事实、未决窗口和源位点。"""

import fcntl
import json
import logging
import sqlite3
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from math import isfinite
from pathlib import Path
from threading import Event as Signal
from threading import RLock, current_thread
from uuid import uuid4

from google.protobuf.json_format import MessageToDict, ParseDict
from google.protobuf.message import Message
from google.protobuf.timestamp_pb2 import Timestamp

from contracts import energy_evaluator_config_pb2 as config
from contracts import energy_evaluator_pb2 as rpc
from energy_evaluator.application.use_cases.results import VERDICTS
from energy_evaluator.application.use_cases.results import ConflictError as ConflictError
from energy_evaluator.domain.services.events import Event
from energy_evaluator.domain.services.identity import CURRENCY_DIGITS as CURRENCY_DIGITS
from energy_evaluator.domain.services.identity import digest as digest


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
            if engine == "continuous-v1"
            else ("tracking", "response")
        )
    ]
    files += [
        root / "domain/value_objects/condition.py",
        root / "infrastructure/adapters/inbound/plans.py",
        root / "application/use_cases/ingest.py",
        root / "application/use_cases/replay.py",
        root / "infrastructure/adapters/outbound/execution.py",
        root / "infrastructure/adapters/outbound/history.py",
    ]
    return digest(engine, *(sha256(f.read_bytes()).hexdigest() for f in files))


@dataclass(frozen=True)
class Checkpoint:
    """expected 为事务前的下一位点，首次绑定为空。"""

    source: str
    partition: int
    expected: int | None
    next_offset: int
    watermark: int


@dataclass(frozen=True)
class Pending:
    """源分区的完整未决窗口集合中的一项。"""

    snapshot: Snapshot
    target: str
    offset: int
    until: int
    state: bytes


@dataclass(frozen=True)
class Fact:
    """已封存的事件，批次和结果身份由库分配。"""

    snapshot: Snapshot
    source_key: str
    detail: rpc.EventDetail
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
        return cls(snapshot, event.source_key, detail, event.members, event.intervals)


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
        self.online = Signal()
        self._backlog_lock = RLock()
        self._backlogs = 0
        self.writer = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ee-online")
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
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if not version and not _layout(db):
            db.executescript("BEGIN IMMEDIATE;\n" + ddl + "\nCOMMIT;")
        elif version != 3:
            raise ValueError("结果库版本不匹配")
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
        self.writer.shutdown(wait=True)
        with self.lock:
            self.db.close()
            self._owner.close()

    @contextmanager
    def online_batch(self, queued: bool) -> Iterator[None]:
        """跨分区轮次与 Broker 确认间保留积压信号，多个主题独立释放。"""
        if not queued:
            yield
            return
        with self._backlog_lock:
            self._backlogs += 1
        try:
            yield
        finally:
            with self._backlog_lock:
                self._backlogs -= 1

    def online_busy(self) -> bool:
        with self._backlog_lock:
            return self._backlogs > 0 or self.online.is_set()

    @contextmanager
    def write(self) -> Iterator[sqlite3.Connection]:
        """持久化成功返回后，消费方才可向 Kafka 确认。"""
        start = time.monotonic()
        with self.lock, self.db:
            entered = time.monotonic()
            self.db.execute("BEGIN IMMEDIATE")
            yield self.db
        end = time.monotonic()
        if end - start >= 0.05:
            logging.getLogger(__name__).warning(
                "EE slow write thread=%s wait_ms=%.3f transaction_ms=%.3f",
                current_thread().name,
                (entered - start) * 1000,
                (end - entered) * 1000,
            )

    def commit(
        self,
        *,
        batch: str,
        farm: str,
        config_hash: str,
        start: int,
        end: int,
        facts: tuple[Fact, ...],
        checkpoint: Checkpoint | None,
        pending: tuple[Pending, ...] = (),
    ) -> list[str]:
        """在线批次必须同时写位点，重算批次须已受理并进入运行态。"""
        with self.write() as db:
            return self.append_batch(
                db,
                batch=batch,
                farm=farm,
                config_hash=config_hash,
                start=start,
                end=end,
                facts=facts,
                checkpoint=checkpoint,
                pending=pending,
            )

    def append_batch(
        self,
        db: sqlite3.Connection,
        *,
        batch: str,
        farm: str,
        config_hash: str,
        start: int,
        end: int,
        facts: tuple[Fact, ...],
        checkpoint: Checkpoint | None,
        pending: tuple[Pending, ...] = (),
    ) -> list[str]:
        """仅追加到调用方持有的写事务，外层提交前不得更新进度或确认 Kafka。"""
        if db is not self.db or not db.in_transaction:
            raise RuntimeError("追加批次需要本库活动写事务")
        if not batch or not farm or not config_hash or end <= start:
            raise ValueError("批次参数无效")
        if checkpoint is None:
            raise ConflictError("在线批次必须提交消费位点")
        self._advance(db, checkpoint, farm, pending)
        return [
            self._insert(db, batch, farm, fact, start, end, checkpoint is not None)
            for fact in facts
        ]

    @staticmethod
    def _advance(
        db: sqlite3.Connection, cp: Checkpoint, farm: str, pending: tuple[Pending, ...]
    ) -> None:
        """每次完整替换单分区的未决集合，失败回滚到上一位点。"""
        key = (cp.source, cp.partition)
        old = db.execute(
            "SELECT next_offset,watermark FROM ee_checkpoint WHERE source=? AND partition_id=?", key
        ).fetchone()
        if (
            not cp.source
            or cp.partition < 0
            or cp.next_offset < 0
            or (old[0] if old else None) != cp.expected
            or (old and (cp.next_offset <= old[0] or cp.watermark < old[1]))
        ):
            raise ConflictError("位点或水位冲突")
        db.execute(
            "INSERT OR REPLACE INTO ee_checkpoint VALUES(?,?,?,?)",
            (*key, cp.next_offset, cp.watermark),
        )
        db.execute("DELETE FROM ee_pending WHERE source=? AND partition_id=?", key)
        for item in pending:
            if (
                not 0 <= item.offset < cp.next_offset
                or item.target not in item.snapshot.task.options.target_ids
                or not item.state
            ):
                raise ValueError("未决窗口无效")
            item.snapshot.fingerprint(farm)
            db.execute(
                "INSERT INTO ee_pending VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (
                    item.snapshot.task.id,
                    item.target,
                    *key,
                    item.offset,
                    item.until,
                    encode(item.snapshot.basis),
                    encode(item.snapshot.rule),
                    encode(item.snapshot.task),
                    item.snapshot.engine,
                    item.state,
                ),
            )

    @staticmethod
    def _insert(
        db: sqlite3.Connection,
        batch: str,
        farm: str,
        fact: Fact,
        start: int,
        end: int,
        online: bool,
    ) -> str:
        summary, row = Ledger.prepare_result(batch, farm, fact, start, end, online)
        Ledger.insert_result(db, row)
        return summary.key.result_id

    @staticmethod
    def insert_result(db: sqlite3.Connection, row: tuple[object, ...]) -> None:
        db.execute(
            "INSERT INTO ee_event VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", row
        )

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
                    fact.snapshot.engine != "continuous-v1"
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
