"""EE 独占结果库。单写者串行提交封存事实、未决窗口和源位点。"""

import fcntl
import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from decimal import Decimal
from hashlib import sha256
from math import isfinite
from pathlib import Path
from threading import RLock
from uuid import uuid4

from google.protobuf.message import Message
from google.protobuf.timestamp_pb2 import Timestamp

from contracts import energy_evaluator_config_pb2 as config
from contracts import energy_evaluator_pb2 as rpc
from energy_evaluator.application.use_cases.review import VERDICTS, check_selection, require_review
from energy_evaluator.application.use_cases.review import ConflictError as ConflictError
from energy_evaluator.domain.services.events import Event
from energy_evaluator.domain.services.identity import CURRENCY_DIGITS as CURRENCY_DIGITS
from energy_evaluator.domain.services.identity import digest as digest


def encode(message: Message) -> bytes:
    return message.SerializeToString(deterministic=True)


def ms(stamp: Timestamp) -> int:
    if stamp.nanos % 1_000_000:
        raise ValueError("结果库仅接受毫秒精度")
    return stamp.ToMilliseconds()


@dataclass(frozen=True)
class Snapshot:
    """不含连接凭据的完整算法输入快照。"""

    basis: config.Basis
    rule: config.Rule
    task: config.EvaluationTask
    engine: str

    def save(self, db: sqlite3.Connection, farm: str) -> str:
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
        key = digest(self.engine, *(v.hex() for v in parts))
        db.execute(
            "INSERT INTO ee_rule VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING",
            (key, key, *parts, self.engine),
        )
        return key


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
        summary.event_type = outcome.event_type
        summary.original_verdict = outcome.original_verdict
        if outcome.reason:
            summary.reason = outcome.reason
        summary.window.start.FromMilliseconds(outcome.start_ms)
        summary.window.end.FromMilliseconds(outcome.end_ms)
        for start, end in outcome.gaps:
            gap = detail.gaps.add()
            gap.start.FromMilliseconds(start)
            gap.end.FromMilliseconds(end)
        for metric in outcome.metrics + outcome.conditions:
            row = (detail.conditions if metric.verdict else summary.metrics).add(
                name=metric.name, unit=metric.unit
            )
            row.observed_at.FromMilliseconds(outcome.end_ms)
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
        elif version != 1:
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
        with self.lock:
            self.db.close()
            self._owner.close()

    @contextmanager
    def write(self) -> Iterator[sqlite3.Connection]:
        """持久化成功返回后，消费方才可向 Kafka 确认。"""
        with self.lock, self.db:
            self.db.execute("BEGIN IMMEDIATE")
            yield self.db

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
        if checkpoint is not None:
            self._advance(db, checkpoint, farm, pending)
            db.execute(
                """INSERT INTO ee_batch(id,farm_id,mode,
                from_ms,to_ms,state,watermark,config_hash)
                VALUES(?,?,'ONLINE',?,?,'RUNNING',?,?) ON CONFLICT(id) DO UPDATE SET
                from_ms=min(from_ms,excluded.from_ms),to_ms=max(to_ms,excluded.to_ms),
                watermark=max(watermark,excluded.watermark) WHERE farm_id=excluded.farm_id
                AND mode='ONLINE' AND config_hash=excluded.config_hash AND state='RUNNING'""",
                (batch, farm, start, end, checkpoint.watermark, config_hash),
            )
        elif pending:
            raise ValueError("重算不得改变在线未决窗口")
        mode = "ONLINE" if checkpoint else "REPLAY"
        if not db.execute(
            """SELECT 1 FROM ee_batch WHERE id=? AND farm_id=? AND mode=?
            AND config_hash=? AND state='RUNNING' AND from_ms<=? AND to_ms>=?""",
            (batch, farm, mode, config_hash, start, end),
        ).fetchone():
            raise ConflictError("批次身份或范围冲突")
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
            db.execute(
                "INSERT INTO ee_pending VALUES(?,?,?,?,?,?,?,?)",
                (
                    item.snapshot.task.id,
                    item.target,
                    *key,
                    item.offset,
                    item.until,
                    item.snapshot.save(db, farm),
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
        d = fact.detail
        s = d.summary
        task = fact.snapshot.task
        left, right = ms(s.window.start), ms(s.window.end)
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
            or d.reviews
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
            raise ValueError("封存不得携带其他风场、既有结果、复核或账期结算")
        rid = uuid4().hex
        key = digest(farm, task.id, s.target_id, fact.source_key, str(left))
        rule = fact.snapshot.save(db, farm)
        db.execute(
            "INSERT INTO ee_event VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                rid,
                batch,
                task.id,
                farm,
                s.target_id,
                rule,
                left,
                right,
                s.reason,
                s.original_verdict,
                s.trial_id if s.HasField("trial_id") else None,
                s.round_index if s.HasField("round_index") else None,
                key,
                s.event_type,
                s.target_scope,
                s.reason,
                fact.source_key,
            ),
        )
        if online:
            db.execute(
                "INSERT INTO ee_selection VALUES(?,?,?,?,?) "
                "ON CONFLICT(farm_id,task_id,object_id,event_key) DO NOTHING",
                (farm, task.id, s.target_id, key, rid),
            )
        db.executemany(
            "INSERT INTO ee_object VALUES(?,?,?,?)", ((rid, *member) for member in fact.members)
        )
        for kind, items in (
            ("metric", s.metrics),
            ("condition", d.conditions),
            ("timing", d.timing_evidence),
        ):
            for seq, m in enumerate(items):
                if (
                    not m.name
                    or not m.HasField("observed_at")
                    or not isfinite(m.value)
                    or not isfinite(m.threshold)
                ):
                    raise ValueError("无效指标")
                db.execute(
                    "INSERT INTO ee_metric VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        rid,
                        kind,
                        seq,
                        m.name,
                        m.value if m.HasField("value") else None,
                        m.unit,
                        m.quality,
                        m.reason if m.HasField("reason") else None,
                        ms(m.observed_at),
                        m.threshold if m.HasField("threshold") else None,
                        m.verdict,
                    ),
                )
        previous = left
        for begin, stop, origin, first, last, meter in fact.intervals:
            if not previous <= begin < stop <= right or origin > begin:
                raise ValueError("违规区间越界或重叠")
            db.execute(
                "INSERT INTO ee_interval(event_id,kind,start_ms,end_ms,period,reason,energy_wh) "
                "VALUES(?, 'violation', ?, ?, ?, ?, ?)",
                (
                    rid,
                    begin,
                    stop,
                    str(left),
                    json.dumps(
                        {
                            "origin": origin,
                            "first": first,
                            "last": last,
                            "meter": meter,
                        },
                        allow_nan=False,
                    ),
                    round((last - first) * 1000),
                ),
            )
            previous = stop
        if d.HasField("estimated_amount_decimal"):
            amount = Decimal(d.estimated_amount_decimal).scaleb(CURRENCY_DIGITS[d.currency])
            if not amount.is_finite() or amount != amount.to_integral_value() or amount < 0:
                raise ValueError("结算金额无效")
            db.execute(
                "INSERT INTO ee_interval(event_id,kind,start_ms,end_ms,period,fee_minor,currency) "
                "VALUES(?, 'fee', ?, ?, ?, ?, ?)",
                (rid, left, right, str(left), int(amount), d.currency),
            )
        for gap in d.gaps:
            a, b = ms(gap.start), ms(gap.end)
            if not left <= a < b <= right:
                raise ValueError("缺口超出事件")
            db.execute(
                "INSERT INTO ee_interval(event_id,kind,start_ms,end_ms,period) "
                "VALUES(?,'gap',?,?,'')",
                (rid, a, b),
            )
        for seq, (source, values) in enumerate(
            (
                ("locator", d.evidence_refs),
                ("cycle_id", d.cycle_ids),
                ("request_id", d.request_ids),
                ("command_id", d.command_ids),
            )
        ):
            for index, value in enumerate(values):
                if not value.strip():
                    raise ValueError("缺少证据标识")
                db.execute(
                    f"INSERT INTO ee_evidence(event_id,seq,source,from_ms,"
                    f"to_ms,quality,{source}) VALUES(?,?,?,?,?,?,?)",
                    (rid, index * 4 + seq, source, left, right, "REFERENCE", value),
                )
        return rid

    def review(
        self, req: rpc.ReviewRequest, *, actor: str, adopt: bool, at: int
    ) -> rpc.ReviewRecord:
        """调用层完成对象授权后，校验幂等键、复核链尾和采用权限。"""
        farm, rid = req.key.farm_id, req.key.result_id
        require_review(
            actor,
            farm,
            rid,
            req.request_id,
            req.opinion,
            tuple(req.evidence_refs),
            req.verdict,
            req.HasField("expected_selected_result_id"),
            adopt,
        )
        raw = encode(req)
        fingerprint = sha256(raw).hexdigest()
        key = (actor, farm, "ReviewEvent", req.request_id)
        with self.write() as db:
            saved = db.execute(
                "SELECT digest,reply FROM ee_request WHERE actor=? "
                "AND farm_id=? AND method=? AND request_id=?",
                key,
            ).fetchone()
            if saved:
                if saved[0] != fingerprint:
                    raise ConflictError("请求键重复")
                return rpc.ReviewRecord.FromString(saved[1])
            event = db.execute(
                "SELECT * FROM ee_event WHERE farm_id=? AND id=?", (farm, rid)
            ).fetchone()
            if not event:
                raise KeyError(rid)
            tail = db.execute(
                "SELECT id FROM ee_review WHERE event_id=? ORDER BY rowid DESC LIMIT 1", (rid,)
            ).fetchone()
            previous = req.previous_review_id if req.HasField("previous_review_id") else None
            if check_selection(
                previous,
                tail[0] if tail else None,
                req.expected_selected_result_id
                if req.HasField("expected_selected_result_id")
                else None,
            ):
                expected = req.expected_selected_result_id
                if (
                    db.execute(
                        "UPDATE ee_selection SET result_id=? WHERE farm_id=? "
                        "AND task_id=? AND object_id=? AND event_key=? AND result_id=?",
                        (
                            rid,
                            farm,
                            event["task_id"],
                            event["object_id"],
                            event["event_key"],
                            expected,
                        ),
                    ).rowcount
                    != 1
                ):
                    raise ConflictError("选中结果已改变")
                db.execute(
                    "DELETE FROM ee_stat WHERE batch_id=(SELECT batch_id FROM ee_event WHERE id=?)",
                    (expected,),
                )
            reply = rpc.ReviewRecord(
                review_id=uuid4().hex, decision=req, actor_id=actor, effective_verdict=req.verdict
            )
            reply.recorded_at.FromMilliseconds(at)
            db.execute(
                "INSERT INTO ee_review VALUES(?,?,?,?,?,?,?,?)",
                (reply.review_id, rid, previous, actor, at, req.verdict, req.opinion, raw),
            )
            db.execute("DELETE FROM ee_stat WHERE batch_id=?", (event["batch_id"],))
            db.execute(
                "INSERT INTO ee_request VALUES(?,?,?,?,?,?,?)",
                (*key, fingerprint, encode(reply), at),
            )
            return reply

    def detail(self, farm: str, rid: str) -> rpc.EventDetail:
        """仅用本地事实回读结果，历史可用性须由上层单独探测。"""
        with self.lock:
            db = self.db
            row = db.execute(
                """SELECT e.*,b.config_hash,r.basis,r.rule FROM ee_event e
              JOIN ee_batch b ON e.batch_id=b.id JOIN ee_rule r ON e.rule_id=r.id
              WHERE e.farm_id=? AND e.id=?""",
                (farm, rid),
            ).fetchone()
            if not row:
                raise KeyError(rid)
            rule = config.Rule.FromString(row["rule"])
            basis = config.Basis.FromString(row["basis"])
            d = rpc.EventDetail(
                config_hash=row["config_hash"],
                algorithm_version=rule.options.algorithm_version,
                clause_id=rule.clause_id,
            )
            s = d.summary
            s.key.farm_id = farm
            s.key.result_id = rid
            s.event_id = row["event_key"]
            s.target_id = row["object_id"]
            s.rule_id = rule.id
            s.basis_version = basis.version
            s.batch_id = row["batch_id"]
            s.original_verdict = s.effective_verdict = row["original"]
            s.event_type = row["event_type"]
            s.target_scope = row["target_scope"]
            s.reason = row["reason"]
            s.window.start.FromMilliseconds(row["start_ms"])
            s.window.end.FromMilliseconds(row["end_ms"])
            for name in ("trial_id", "round_index"):
                if row[name] is not None:
                    setattr(s, name, row[name])
            fee = db.execute(
                "SELECT fee_minor,currency FROM ee_interval WHERE event_id=? AND kind='fee'",
                (rid,),
            ).fetchone()
            if fee:
                d.estimated_amount_decimal = format(
                    Decimal(fee[0]).scaleb(-CURRENCY_DIGITS[fee[1]]), "f"
                )
                d.currency = fee[1]
            groups = {"metric": s.metrics, "condition": d.conditions, "timing": d.timing_evidence}
            for item in db.execute("SELECT * FROM ee_metric WHERE event_id=? ORDER BY seq", (rid,)):
                m = groups[item["kind"]].add()
                m.observed_at.FromMilliseconds(item["observed_ms"])
                for name in ("name", "unit", "quality", "value", "reason", "threshold", "verdict"):
                    if item[name] is not None:
                        setattr(m, name, item[name])
            for item in db.execute(
                """SELECT * FROM ee_interval WHERE event_id=? AND kind='gap'
                ORDER BY start_ms""",
                (rid,),
            ):
                gap = d.gaps.add()
                gap.start.FromMilliseconds(item["start_ms"])
                gap.end.FromMilliseconds(item["end_ms"])
            refs = {
                "locator": d.evidence_refs,
                "cycle_id": d.cycle_ids,
                "request_id": d.request_ids,
                "command_id": d.command_ids,
            }
            for item in db.execute(
                "SELECT * FROM ee_evidence WHERE event_id=? ORDER BY seq", (rid,)
            ):
                for field, values in refs.items():
                    if item[field] is not None:
                        values.append(item[field])
            for item in db.execute(
                "SELECT * FROM ee_review WHERE event_id=? ORDER BY rowid", (rid,)
            ):
                record = d.reviews.add(
                    review_id=item["id"], actor_id=item["actor"], effective_verdict=item["decision"]
                )
                record.decision.ParseFromString(item["request"])
                record.recorded_at.FromMilliseconds(item["at_ms"])
                s.effective_verdict = record.effective_verdict
            return d
