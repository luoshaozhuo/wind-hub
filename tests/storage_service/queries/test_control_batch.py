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
