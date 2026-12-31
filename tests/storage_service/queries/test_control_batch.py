"""控制证据批写的顺序、去重和异常确认边界。"""

from hashlib import sha256
from unittest.mock import Mock

import pytest

from contracts import storage_service_pb2 as pb
from storage_service.infrastructure.adapters.outbound.control_trace import ControlTrace

pytestmark = [pytest.mark.unit, pytest.mark.functional]


def record(seq: int, value: int) -> pb.ControlRecord:
    item = pb.ControlRecord(
        farm_id="f",
        device_id="d",
        instance_id="inst",
        stage="output",
        seq=seq,
        signal_id="p",
        resolution_ns=1000,
        received_ns=2000,
        clock_source="UTC",
        sync_quality="UNKNOWN",
        config_hash="a" * 64,
        quality="GOOD",
        unit="W",
        evidence_id=sha256(f"inst:{seq}:p".encode()).hexdigest(),
    )
    item.value.value_i64 = value
    return item


def test_grouped_control_acknowledgements() -> None:
    trace = ControlTrace("simulation", "30d", b"test")
    db = Mock()
    stored = record(1, 1)
    known = [
        (
            stored.instance_id,
            stored.evidence_id,
            sha256(stored.SerializeToString(deterministic=True)).hexdigest(),
        )
    ]
    db.query.side_effect = [[], known, []]
    batch = pb.ControlBatch(
        records=[stored, record(2, 2), record(1, 2), record(2, 2), pb.ControlRecord(), record(3, 3)]
    )
    db.execute.return_value = 2
    ack = trace.append(db, Mock(), batch)
    assert list(ack.item_status) == [
        "duplicate",
        "stored",
        "conflict",
        "duplicate",
        "invalid",
        "stored",
    ]
    assert db.query.call_count == 2
    statements = [
        call.args[0] for call in db.execute.call_args_list if call.args[0].startswith("INSERT")
    ]
    assert len(statements) == 1 and statements[0].count("inst") == 1
    assert all(record(n, n).evidence_id in statements[0] for n in (2, 3))
    db.execute.side_effect = TimeoutError
    with pytest.raises(TimeoutError):
        trace.append(db, Mock(), batch)


def test_trace_pages_use_frozen_keyset_and_verify_scope() -> None:
    import sqlite3

    from storage_service.infrastructure.adapters.outbound.control_trace import _COLUMNS, _TAGS

    trace = ControlTrace("simulation", "30d", b"test")
    trace._last = 5
    db = sqlite3.connect(":memory:")
    db.execute(f"ATTACH ':memory:' AS {trace._database}")
    db.execute(f"CREATE TABLE {trace._stable} ({','.join((*_TAGS,*_COLUMNS))},digest,archived_at)")
    for seq, at in enumerate([None, 50, 40, 40, None, 25], 1):
        item = record(seq, seq)
        if at is not None:
            item.source_ns = at
        values = [
            getattr(item, k) if k != "encoded_value" else item.value.SerializeToString()
            for k in (*_TAGS, *_COLUMNS)
        ]
        values[len(_TAGS)] = at
        values.extend([sha256(item.SerializeToString(deterministic=True)).hexdigest(), seq])
        db.execute(f"INSERT INTO {trace._stable} VALUES ({','.join('?' for _ in values)})", values)
    query = pb.TraceQuery(farm_id="f", device_id="d", from_ns=0, to_ns=3000, limit=1)
    seen: list[int] = []
    for _ in range(6):
        page = trace.read(Mock(query=db.execute), Mock(), query, "me", False)
        assert isinstance(page, pb.TracePage)
        seen.extend(r.seq for r in page.records)
        if not page.next_cursor:
            break
        query.cursor = page.next_cursor
        trace._last = 6
        with pytest.raises(ValueError):
            trace.read(Mock(query=db.execute), Mock(), query, "other", False)
    assert seen == [1, 5, 3, 4, 2]
    query.ClearField("cursor")
    query.timing_only = True
    empty = trace.read(Mock(query=db.execute), Mock(), query, "me", False)
    assert isinstance(empty, pb.TracePage) and not empty.records
    query.timing_only = False
    query.stage = "output"
    page = trace.read(Mock(query=db.execute), Mock(), query, "me", False)
    assert isinstance(page, pb.TracePage)
    assert page.records and page.next_cursor
    query.cursor = page.next_cursor
    query.command_id = "unrelated"
    with pytest.raises(ValueError):
        trace.read(Mock(query=db.execute), Mock(), query, "me", False)
    query.ClearField("cursor")
    empty = trace.read(Mock(query=db.execute), Mock(), query, "me", False)
    assert isinstance(empty, pb.TracePage) and not empty.records
    query.command_id = "x' OR 1=1"
    with pytest.raises(ValueError):
        trace.read(Mock(query=db.execute), Mock(), query, "me", False)
    db.close()


def test_diagnostic_insert_combines_device_tables() -> None:
    trace = ControlTrace("simulation", "30d", b"test")
    db = Mock()
    db.query.return_value = []
    batch = pb.ControlBatch()
    for i in range(1, 4):
        item = record(i, i)
        item.stage = "em_timing"
        item.device_id = f"d{i}"
        batch.records.append(item)
    db.execute.return_value = 3
    ack = trace.append(db, Mock(), batch)
    assert list(ack.item_status) == ["stored"] * 3
    sql = [c.args[0] for c in db.execute.call_args_list if c.args[0].startswith("INSERT")]
    assert len(sql) == 1 and sql[0].count(" USING ") == 3


def test_control_multi_table_unknown_write_rechecks_each_key() -> None:
    trace = ControlTrace("simulation", "30d", b"test")
    batch = pb.ControlBatch()
    for seq in range(1, 65):
        item = record(seq, seq)
        item.device_id = f"d{seq % 4}"
        batch.records.append(item)
    db = Mock()
    db.query.return_value = []
    db.execute.side_effect = [None, None, TimeoutError()]
    with pytest.raises(TimeoutError):
        trace.append(db, Mock(), batch)
    assert db.execute.call_args.args[0].count(" USING ") == 4

    # 模拟只有两张子表实际写入，重读后只补写另外两张。
    db.execute.reset_mock(side_effect=True)
    db.query.return_value = [
        (r.instance_id, r.evidence_id, sha256(r.SerializeToString(deterministic=True)).hexdigest())
        for r in batch.records
        if r.seq % 2
    ]
    db.execute.return_value = 32
    ack = trace.append(db, Mock(), batch)
    assert list(ack.item_status) == ["duplicate", "stored"] * 32
    db.execute.assert_called_once()
    sql = db.execute.call_args.args[0]
    assert sql.count(" USING ") == 2
    assert all((r.evidence_id in sql) == (r.seq % 2 == 0) for r in batch.records)


def test_trace_splits_large_table_at_sql_byte_limit() -> None:
    trace = ControlTrace("simulation", "30d", b"test")
    batch = pb.ControlBatch()
    for seq in range(1, 129):
        item = record(seq, seq)
        item.value.value_text = "风" * 1300
        batch.records.append(item)
    db = Mock()
    db.query.return_value = []
    db.execute.side_effect = lambda sql: sum(r.evidence_id in sql for r in batch.records)
    assert list(trace.append(db, Mock(), batch).item_status) == ["stored"] * 128
    sql = [c.args[0] for c in db.execute.call_args_list if c.args[0].startswith("INSERT")]
    assert len(sql) > 1
    assert all(len(s.encode()) <= 256 * 1024 and s.count(" USING ") == 1 for s in sql)
    assert all(sum(s.count(r.evidence_id) for s in sql) == 1 for r in batch.records)


def test_timing_page_groups_lookups_by_farm_and_isolates_instances() -> None:
    trace = ControlTrace("simulation", "30d", b"test")
    db = Mock()
    db.query.side_effect = lambda sql: [(64,)] if "MAX(seq)" in sql else []
    batch = pb.ControlBatch()
    for seq in range(1, 65):
        for instance in ("a", "b"):
            item = record(seq, seq)
            item.stage = "em_timing"
            item.instance_id = instance
            item.evidence_id = sha256(f"{instance}:{seq}:p".encode()).hexdigest()
            batch.records.append(item)
    db.execute.return_value = 128
    ack = trace.append(db, Mock(), batch)
    assert list(ack.item_status) == ["stored"] * 128
    queries = [c.args[0] for c in db.query.call_args_list if "evidence_id IN" in c.args[0]]
    assert len(queries) == 1
    assert "farm_id='f' AND instance_id IN ('a','b')" in queries[0]
    assert all(r.evidence_id in queries[0] for r in batch.records)
    inserts = [c.args[0] for c in db.execute.call_args_list if c.args[0].startswith("INSERT")]
    assert len(inserts) == 1 and inserts[0].count(" USING ") == 2


@pytest.mark.parametrize("affected", [0, 1, 3, True, None])
def test_control_rejects_unconfirmed_affected_rows(affected: object) -> None:
    trace = ControlTrace("simulation", "30d", b"test")
    batch = pb.ControlBatch(records=[record(1, 1), record(2, 2)])
    batch.records[1].device_id = "other"
    db = Mock()
    db.query.return_value = []
    db.execute.return_value = affected
    with pytest.raises(RuntimeError, match="affected rows"):
        trace.append(db, Mock(), batch)
    db.query.return_value = [
        (
            batch.records[0].instance_id,
            batch.records[0].evidence_id,
            sha256(batch.records[0].SerializeToString(deterministic=True)).hexdigest(),
        )
    ]
    db.execute.return_value = 1
    assert list(trace.append(db, Mock(), batch).item_status) == ["duplicate", "stored"]


def test_timing_watermark_skips_only_fresh_and_rechecks_unknown() -> None:
    """顺序页免历史查重，写入结果不明后重建水位，重放仍判冲突。"""
    trace = ControlTrace("timing", "30d", b"test")
    db = Mock()
    db.query.side_effect = [[], [(0,)]]
    db.execute.return_value = 1

    def page(seq: int, value: int) -> pb.ControlBatch:
        row = record(seq, value)
        row.stage = "em_timing"
        return pb.ControlBatch(records=[row])

    for seq in (1, 2):
        assert list(trace.append(db, Mock(), page(seq, seq)).item_status) == ["stored"]
    assert db.query.call_count == 2
    db.execute.side_effect = TimeoutError()
    with pytest.raises(TimeoutError):
        trace.append(db, Mock(), page(3, 3))
    row = page(3, 3).records[0]
    known = [
        (
            row.instance_id,
            row.evidence_id,
            sha256(row.SerializeToString(deterministic=True)).hexdigest(),
        )
    ]
    db.query.side_effect = [[(3,)], known, known]
    assert list(trace.append(db, Mock(), page(3, 3)).item_status) == ["duplicate"]
    assert list(trace.append(db, Mock(), page(3, 4)).item_status) == ["conflict"]
    assert db.query.call_count == 5


def test_interleaved_timing_pages_recheck_replays_and_evicted_numbers() -> None:
    """分区乱序不重复扫描，滑窗边界和大跳号仍须判重。"""
    trace = ControlTrace("timing", "30d", b"test")
    db = Mock()
    known: dict[str, str] = {}
    db.query.side_effect = lambda sql: [("inst", k, v) for k, v in known.items() if k in sql]
    db.execute.return_value = 1
    for seq in (3, 1, 2, 65537, 2, 1, 2**63 - 1, 3):
        item = record(seq, seq)
        item.stage = "em_timing"
        batch = pb.ControlBatch(records=[item])
        expected = "duplicate" if item.evidence_id in known else "stored"
        assert list(trace.append(db, Mock(), batch).item_status) == [expected]
        known[item.evidence_id] = sha256(item.SerializeToString(deterministic=True)).hexdigest()
    assert sum("evidence_id IN" in c.args[0] for c in db.query.call_args_list) == 3


def test_timing_lookup_isolates_farms_and_returned_instance() -> None:
    trace = ControlTrace("simulation", "30d", b"test")
    db = Mock()
    item = record(1, 1)
    item.stage = "em_timing"
    batch = pb.ControlBatch(records=[item, item])
    batch.records[1].farm_id = "other"
    digest = sha256(item.SerializeToString(deterministic=True)).hexdigest()
    db.query.side_effect = [
        [],
        [(1,)],
        [(1,)],
        [("inst", item.evidence_id, digest)],
        [("other", item.evidence_id, digest)],
    ]
    db.execute.return_value = 1
    assert list(trace.append(db, Mock(), batch).item_status) == ["duplicate", "stored"]
    assert "farm_id='f'" in db.query.call_args_list[-2].args[0]
    assert "farm_id='other'" in db.query.call_args_list[-1].args[0]


def test_table_reuse_requires_confirmed_insert() -> None:
    trace = ControlTrace("farm", "30d", b"test")
    db = Mock()
    db.query.return_value = []
    db.execute.return_value = 1

    def add(n: int) -> str:
        batch = pb.ControlBatch(records=[record(n, n)])
        trace.append(db, Mock(), batch)
        return str(db.execute.call_args.args[0])

    assert " USING " in add(1)
    assert " USING " not in add(2)
    db.execute.return_value = 0
    with pytest.raises(RuntimeError):
        add(3)
    db.execute.return_value = 1
    assert " USING " in add(3)


def test_prepared_trace_keeps_digest_and_fields_together() -> None:
    from storage_service.infrastructure.adapters.outbound.control_trace import ArchiveItem

    trace = ControlTrace("simulation", "30d", b"test")
    db = Mock()
    db.query.return_value = []
    db.execute.return_value = 1
    source = record(1, 1)
    source.stage = "em_timing"
    first = ArchiveItem.prepare(source)
    source.device_id = "other"
    second = ArchiveItem.prepare(source)
    ack = trace.append(db, Mock(), [first, first, second])
    assert list(ack.item_status) == ["stored", "duplicate", "conflict"]
    sql = db.execute.call_args.args[0]
    assert first.digest in sql and second.digest not in sql and "other" not in sql
    source.signal_id = "invalid"
    with pytest.raises(ValueError):
        ArchiveItem.prepare(source)
