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
    known = [(stored.evidence_id, sha256(stored.SerializeToString(deterministic=True)).hexdigest())]
    db.query.side_effect = [[], known, []]
    batch = pb.ControlBatch(
        records=[stored, record(2, 2), record(1, 2), record(2, 2), pb.ControlRecord(), record(3, 3)]
    )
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
    ack = trace.append(db, Mock(), batch)
    assert list(ack.item_status) == ["stored"] * 3
    sql = [c.args[0] for c in db.execute.call_args_list if c.args[0].startswith("INSERT")]
    assert len(sql) == 1 and sql[0].count(" USING ") == 3
