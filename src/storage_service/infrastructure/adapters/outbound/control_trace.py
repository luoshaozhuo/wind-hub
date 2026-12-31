"""按生产实例隔离的 TDengine 纳秒控制证据，分页冻结首次读水位。"""

from __future__ import annotations

import hashlib
import hmac
import math
import re
import threading
import time
from functools import lru_cache
from typing import Any, NamedTuple

from contracts import storage_service_pb2 as pb

_COLUMNS = (
    "source_ns",
    "received_ns",
    "seq",
    "clock_source",
    "sync_quality",
    "resolution_ns",
    "config_hash",
    "cycle_id",
    "request_id",
    "command_id",
    "trial_id",
    "round_no",
    "signal_id",
    "unit",
    "quality",
    "encoded_value",
    "evidence_id",
)
_TAGS = ("farm_id", "device_id", "instance_id", "stage")
_SCHEMA = """(
 archived_at TIMESTAMP, source_ns BIGINT, received_ns BIGINT, seq BIGINT,
 clock_source VARCHAR(64), sync_quality VARCHAR(32), resolution_ns BIGINT,
 config_hash VARCHAR(64), cycle_id VARCHAR(128), request_id VARCHAR(128),
 command_id VARCHAR(128), trial_id VARCHAR(128), round_no INT,
 signal_id VARCHAR(128), unit VARCHAR(32), quality VARCHAR(32),
 encoded_value VARBINARY(4096), evidence_id VARCHAR(128), digest VARCHAR(64)
) TAGS (farm_id VARCHAR(128), device_id VARCHAR(128), instance_id VARCHAR(128),
 stage VARCHAR(32))"""
_LIMITS = {
    "clock_source": 64,
    "sync_quality": 32,
    "config_hash": 64,
    "unit": 32,
    "quality": 32,
    "stage": 32,
}


_UNSAFE = re.compile(r"['\\\x00\n\r]")


@lru_cache(maxsize=4096)
def _literal(value: str, maximum: int = 128) -> str:
    if len(value.encode()) > maximum or _UNSAFE.search(value):
        raise ValueError("invalid trace text")
    return "'" + value + "'"


def _fields(item: pb.ControlRecord) -> str:
    if (
        not all(
            v.strip()
            for v in (
                item.farm_id,
                item.device_id,
                item.instance_id,
                item.signal_id,
                item.clock_source,
                item.sync_quality,
                item.config_hash,
                item.quality,
                item.evidence_id,
            )
        )
        or item.evidence_id
        != hashlib.sha256(f"{item.instance_id}:{item.seq}:{item.signal_id}".encode()).hexdigest()
        or not 0 < item.seq < 2**63
        or not 0 < item.resolution_ns < 2**63
        or item.received_ns <= 0
        or item.round_no >= 2**31
        or bool(item.trial_id) != bool(item.round_no)
        or not item.value.WhichOneof("value")
        or not math.isfinite(item.value.value_f64)
    ):
        raise ValueError("invalid control evidence")
    data = item.value.SerializeToString(deterministic=True)
    if len(data) > 4096:
        raise ValueError("oversize control evidence")
    source = str(item.source_ns) if item.HasField("source_ns") else "NULL"
    # 与 _COLUMNS 同序。证据键已逐条核验为十六进制摘要，不进入文本缓存。
    return (
        f"{source},{item.received_ns},{item.seq},{_literal(item.clock_source,64)},"
        f"{_literal(item.sync_quality,32)},{item.resolution_ns},{_literal(item.config_hash,64)},"
        f"{_literal(item.cycle_id)},{_literal(item.request_id)},{_literal(item.command_id)},"
        f"{_literal(item.trial_id)},{item.round_no},{_literal(item.signal_id)},"
        f"{_literal(item.unit,32)},{_literal(item.quality,32)},'\\x{data.hex()}','{item.evidence_id}'"
    )


@lru_cache(maxsize=4096)
def _tags(farm: str, device: str, instance: str, stage: str) -> str:
    return ",".join((_literal(farm), _literal(device), _literal(instance), _literal(stage, 32)))


class ArchiveItem(NamedTuple):
    """从已解码记录一次生成，跨线程传递时不保留可变消息。"""

    identity: tuple[str, str]
    seq: int
    evidence: str
    digest: str
    tags: str
    body: str
    timing: bool

    @classmethod
    def prepare(cls, item: pb.ControlRecord) -> ArchiveItem:
        tags = _tags(item.farm_id, item.device_id, item.instance_id, item.stage)
        body = _fields(item)
        digest = hashlib.sha256(item.SerializeToString(deterministic=True)).hexdigest()
        return cls(
            (item.farm_id, item.instance_id),
            item.seq,
            item.evidence_id,
            digest,
            tags,
            body,
            item.stage.endswith("_timing"),
        )


def _record(row: tuple[Any, ...]) -> pb.ControlRecord:
    fields = dict(zip((*_TAGS, *_COLUMNS), row[:-1], strict=True))
    value = pb.StorageValue.FromString(bytes(fields.pop("encoded_value")))
    if fields["source_ns"] is None:
        del fields["source_ns"]
    record = pb.ControlRecord(value=value, **fields)
    if hashlib.sha256(record.SerializeToString(deterministic=True)).hexdigest() != row[-1]:
        raise RuntimeError("control evidence digest mismatch")
    return record


class _SequenceWindow:
    """仅跳过独占写入期间可证明未落库的序号，窗口之外保守回查。"""

    __slots__ = ("floor", "seen")
    _WIDTH = 65_536

    def __init__(self, floor: int) -> None:
        self.floor = floor
        self.seen = 0

    def requires_lookup(self, number: int) -> bool:
        index = number - self.floor - 1
        return index < 0 or (index < self._WIDTH and bool((self.seen >> index) & 1))

    def observe(self, numbers: list[int]) -> None:
        # 大跳号也只移动固定宽度，避免按外部序号分配内存。
        shift = max(numbers) - self.floor - self._WIDTH
        if shift > 0:
            self.seen >>= min(shift, self._WIDTH)
            self.floor += shift
        for number in numbers:
            if number > self.floor:
                self.seen |= 1 << (number - self.floor - 1)


class ControlTrace:
    """所有写操作在后端工作线程内串行，超时调用仍持有写锁直到退出。"""

    def __init__(
        self,
        service: str,
        keep: str,
        secret: bytes,
        periods: dict[tuple[str, str, str, str], int] | None = None,
        max_range_days: int = 31,
    ) -> None:
        self._periods = periods if periods is not None else {}
        self._range = max_range_days * 86_400_000_000_000
        self._database = "wh_ctl_" + hashlib.sha256(service.encode()).hexdigest()[:24]
        self._stable = self._database + ".control_trace"
        self._keep = int(keep.removesuffix("d"))
        self._secret = secret
        self._lock = threading.Lock()
        self._last = -1
        self._tables: set[str] = set()
        self._sequences: dict[tuple[str, str], _SequenceWindow] = {}

    def _open(self, db: Any) -> None:
        if self._last >= 0:
            return
        db.execute(
            f"CREATE DATABASE IF NOT EXISTS {self._database} PRECISION 'ns' "
            f"KEEP {self._keep}d WAL_LEVEL 2 WAL_FSYNC_PERIOD 0"
        )
        db.execute(f"CREATE STABLE IF NOT EXISTS {self._stable} {_SCHEMA}")
        rows = list(db.query(f"SELECT MAX(CAST(archived_at AS BIGINT)) FROM {self._stable}"))
        self._last = int(rows[0][0] or 0) if rows else 0

    def append(
        self, db: Any, lease: Any, batch: pb.ControlBatch | list[ArchiveItem]
    ) -> pb.ArchiveAck:
        """按原顺序确认每项，连接失败时剩余项保留原键重试。"""
        ack = pb.ArchiveAck()
        with self._lock:
            lease.remaining()
            self._open(db)
            records = batch.records if isinstance(batch, pb.ControlBatch) else batch
            for offset in range(0, len(records), 128):
                sequences: dict[tuple[str, str], list[int]] = {}
                groups: dict[tuple[str, str], list[tuple[int, str, str, str, str]]] = {}
                timing = True
                for item in records[offset : offset + 128]:
                    index = len(ack.item_status)
                    ack.item_status.append("invalid")
                    try:
                        prepared = (
                            item if isinstance(item, ArchiveItem) else ArchiveItem.prepare(item)
                        )
                    except ValueError:
                        timing = False
                        continue
                    timing = timing and prepared.timing
                    sequences.setdefault(prepared.identity, []).append(prepared.seq)
                    groups.setdefault(prepared.identity, []).append(
                        (index, prepared.evidence, prepared.digest, prepared.tags, prepared.body)
                    )
                blocks: dict[str, list[str]] = {}
                confirmed: dict[tuple[str, str], _SequenceWindow] = {}
                pending_keys: dict[str, dict[str, list[str]]] = {}
                for identity, entries in groups.items():
                    farm, instance = identity
                    lease.remaining()
                    scope = f"farm_id={_literal(farm)} AND instance_id={_literal(instance)}"
                    # 同一服务独占写入。先撤销水位，部分写入或未知结果后必须从库重建。
                    window = self._sequences.pop(identity, None)
                    lookup = entries
                    if timing:
                        if window is None:
                            maxima = list(
                                db.query(f"SELECT MAX(seq) FROM {self._stable} WHERE {scope}")
                            )
                            window = _SequenceWindow(int(maxima[0][0] or 0) if maxima else 0)
                        numbers = sequences[identity]
                        lookup = [
                            entry
                            for number, entry in zip(numbers, entries, strict=True)
                            if window.requires_lookup(number)
                        ]
                        window.observe(numbers)
                        confirmed[identity] = window
                    if lookup:
                        pending_keys.setdefault(farm, {})[instance] = [entry[1] for entry in lookup]
                # 同一风场每页一次回查。以返回行的实例和证据键共同定位，禁止跨实例确认。
                history: dict[tuple[str, str], dict[str, str]] = {}
                for farm, requests in pending_keys.items():
                    lease.remaining()
                    keys = ",".join(_literal(key) for ids in requests.values() for key in ids)
                    instances = ",".join(_literal(name) for name in requests)
                    for owner, evidence, digest in db.query(
                        f"SELECT instance_id,evidence_id,digest FROM {self._stable} "
                        f"WHERE farm_id={_literal(farm)} AND instance_id IN ({instances}) "
                        f"AND evidence_id IN ({keys})"
                    ):
                        history.setdefault((farm, owner), {})[evidence] = digest
                for identity, entries in groups.items():
                    known = history.get(identity, {})
                    for index, key, digest, tags, body in entries:
                        if key in known:
                            ack.item_status[index] = (
                                "duplicate" if known[key] == digest else "conflict"
                            )
                            continue
                        known[key] = digest
                        self._last = max(time.time_ns(), self._last + 1)
                        blocks.setdefault(tags, []).append(f"({self._last},{body},'{digest}')")
                        ack.item_status[index] = "stored"
                # 每组独立查重，整页写完才返回回执。部分写入后按原键重读。
                sql = "INSERT INTO"
                size = len(sql)
                pending = 0
                created: set[str] = set()
                for tags, rows in blocks.items():
                    table = self._database + ".c_" + hashlib.sha256(tags.encode()).hexdigest()
                    if table in self._tables:
                        prefix = f" {table} VALUES"
                    else:
                        prefix = f" {table} USING {self._stable} TAGS({tags}) VALUES"
                        created.add(table)
                    for number, row in enumerate(rows):
                        piece = (prefix if number == 0 else "") + " " + row
                        if size + len(piece.encode()) > 256 * 1024:
                            lease.remaining()
                            self._insert(db, sql, pending)
                            pending = 0
                            sql = "INSERT INTO"
                            size = len(sql)
                            piece = prefix + " " + row
                        pending += 1
                        sql += piece
                        size += len(piece.encode())
                if blocks:
                    lease.remaining()
                    self._insert(db, sql, pending)
                    if len(self._tables) + len(created) > 4096:
                        self._tables.clear()
                    self._tables.update(created)
                if len(self._sequences) + len(confirmed) > 4096:
                    self._sequences.clear()
                self._sequences.update(confirmed)
        return ack

    def _insert(self, db: Any, sql: str, expected: int) -> None:
        # 影响行数异常时无法确定已落库的子表，保留原键供重试查重。
        try:
            affected = db.execute(sql)
        except Exception:
            self._tables.clear()
            raise
        if type(affected) is not int or affected != expected:
            self._tables.clear()
            raise RuntimeError(
                f"control archive affected rows: expected {expected}, got {affected!r}"
            )

    def _cursor(self, key: bytes, watermark: int, offset: int) -> str:
        body = f"{watermark}.{offset}"
        return body + "." + hmac.digest(self._secret, key + body.encode(), "sha256").hex()

    def read(
        self, db: Any, lease: Any, query: pb.TraceQuery, owner: str, coverage: bool
    ) -> pb.TracePage | pb.CoveragePage:
        """游标仅对原始身份、范围及方法有效，空结果不假定有可用数据。"""
        if (
            not query.device_id.strip()
            or not query.farm_id.strip()
            or query.to_ns - query.from_ns > self._range
            or not 0 <= query.from_ns < query.to_ns
            or not 1 <= query.limit <= 500
            or (query.HasField("trial_id") and not query.trial_id.strip())
            or (query.HasField("signal_id") and not query.signal_id.strip())
        ):
            raise ValueError("invalid trace scope")
        scope = pb.TraceQuery()
        scope.CopyFrom(query)
        scope.ClearField("cursor")
        key = owner.encode() + bytes([coverage]) + scope.SerializeToString(deterministic=True)
        with self._lock:
            lease.remaining()
            self._open(db)
            watermark, offset = self._last, 0
            if query.cursor:
                if len(query.cursor) > 128 or not query.cursor.isascii():
                    raise ValueError("invalid trace cursor")
                ts, start, _ = query.cursor.split(".")
                watermark, offset = int(ts), int(start)
                if not hmac.compare_digest(query.cursor, self._cursor(key, watermark, offset)):
                    raise ValueError("invalid trace cursor")
        where = (
            f"farm_id={_literal(query.farm_id)} AND device_id={_literal(query.device_id)} "
            f"AND archived_at<={watermark} "
            f"AND ((source_ns>={query.from_ns} AND source_ns<{query.to_ns}) OR "
            f"(source_ns IS NULL AND received_ns>={query.from_ns} AND received_ns<{query.to_ns}))"
        )
        if query.timing_only and query.include_timing:
            raise ValueError("conflicting timing filters")
        if coverage and (query.timing_only or query.include_timing):
            raise ValueError("timing is not sample coverage")
        if not query.include_timing:
            timing = (
                "('collector_timing','sink_timing','em_timing',"
                "'commander_timing','gateway_timing','generator_timing')"
            )
            where += (" AND stage IN " if query.timing_only else " AND stage NOT IN ") + timing
        for field in ("stage", "cycle_id", "request_id", "command_id"):
            if query.HasField(field):
                text = getattr(query, field)
                if not text.strip():
                    raise ValueError("empty trace filter")
                where += " AND " + field + "=" + _literal(text, _LIMITS.get(field, 128))
        if query.trial_id:
            trial = _literal(query.trial_id)
            requests = list(
                db.query(
                    f"SELECT DISTINCT request_id FROM {self._stable} "
                    f"WHERE farm_id={_literal(query.farm_id)} AND "
                    f"device_id={_literal(query.device_id)} "
                    f"AND archived_at<={watermark} "
                    f"AND trial_id={trial} AND stage='output' LIMIT 2049"
                )
            )
            if len(requests) > 2048:
                raise ValueError("narrow trial range")
            ids = ",".join(_literal(r[0]) for r in requests if r[0])
            associated = f" OR request_id IN ({ids})" if ids else ""
            where += f" AND (trial_id={trial}{associated})"
        if query.signal_id:
            where += " AND signal_id=" + _literal(query.signal_id)
        lease.remaining()
        if coverage:
            return self._coverage(db, lease, query, where, key, watermark, offset)
        # 写入锁保证 archived_at 在本库严格递增。签名游标只携带锚点，不暴露实例名。
        if offset:
            anchor = list(
                db.query(
                    f"SELECT source_ns,instance_id,seq FROM {self._stable} WHERE {where} "
                    f"AND archived_at={offset} LIMIT 2"
                )
            )
            if len(anchor) != 1:
                raise ValueError("expired trace cursor")
            source, instance, seq = anchor[0]
            name = _literal(instance)
            later = "source_ns IS NOT NULL" if source is None else f"source_ns>{int(source)}"
            same = "source_ns IS NULL" if source is None else f"source_ns={int(source)}"
            where += (
                f" AND ({later} OR ({same} AND (instance_id>{name} OR "
                f"(instance_id={name} AND (seq>{int(seq)} OR "
                f"(seq={int(seq)} AND archived_at>{offset}))))))"
            )
            lease.remaining()
        rows = list(
            db.query(
                f"SELECT {','.join((*_TAGS, *_COLUMNS))},digest,CAST(archived_at AS BIGINT) "
                f"FROM {self._stable} WHERE {where} "
                f"ORDER BY source_ns ASC NULLS FIRST,instance_id,seq,archived_at "
                f"LIMIT {query.limit + 1}"
            )
        )
        result = pb.TracePage(records=[_record(r[:-1]) for r in rows[: query.limit]])
        if len(rows) > query.limit:
            result.next_cursor = self._cursor(key, watermark, int(rows[query.limit - 1][-1]))
        if not rows and not offset:
            result.gaps.add(from_ns=query.from_ns, to_ns=query.to_ns, reason="NO_EVIDENCE")
        return result

    def _coverage(
        self,
        db: Any,
        lease: Any,
        query: pb.TraceQuery,
        where: str,
        key: bytes,
        watermark: int,
        offset: int,
    ) -> pb.CoveragePage:
        rows = list(
            db.query(
                "SELECT signal_id,config_hash,MIN(source_ns),MAX(source_ns),"
                "COUNT(*),SUM(CASE WHEN quality='GOOD' THEN 1 ELSE 0 END),COUNT(source_ns) "
                f"FROM {self._stable} WHERE {where} GROUP BY signal_id,config_hash "
                f"ORDER BY signal_id,config_hash LIMIT {query.limit + 1} OFFSET {offset}"
            )
        )
        result = pb.CoveragePage()
        budget = 100_000
        for signal, revision, first, last, count, good, timed in rows[: query.limit]:
            item = result.items.add(
                signal_id=signal,
                config_hash=revision,
                good=good,
                bad=count - good,
                retention_cutoff_ns=time.time_ns() - self._keep * 86400_000_000_000,
            )
            if first is not None:
                item.first_ns, item.last_ns = first, last
            period = self._periods.get((query.farm_id, query.device_id, signal, revision))
            if period and timed:
                lease.remaining()
                if timed > budget:
                    raise ValueError("narrow sampling coverage scope")
                budget -= timed
                samples = db.query(
                    f"SELECT source_ns FROM {self._stable} WHERE {where} AND stage='sample' "
                    f"AND signal_id={_literal(signal)} AND config_hash={_literal(revision, 64)} "
                    "AND source_ns IS NOT NULL ORDER BY source_ns"
                )
                previous = None
                observed = 0
                for (instant,) in samples:
                    observed += 1
                    if previous is not None:
                        if instant == previous:
                            item.duplicates += 1
                        elif instant - previous >= 2 * period:
                            if len(item.gaps) >= 256:
                                raise ValueError("too many sampling gaps, narrow scope")
                            item.gaps.add(
                                from_ns=previous + period, to_ns=instant, reason="MISSING_SAMPLE"
                            )
                    previous = instant
                if observed == timed:
                    item.period_ns = period
                else:
                    item.ClearField("gaps")
                    item.ClearField("duplicates")
            if timed < count:
                item.gaps.add(
                    from_ns=query.from_ns, to_ns=query.to_ns, reason="SOURCE_TIME_UNKNOWN"
                )
        if len(rows) > query.limit:
            result.next_cursor = self._cursor(key, watermark, offset + query.limit)
        return result
