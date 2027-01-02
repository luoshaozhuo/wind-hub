"""历史遥测缓存边界、限流、重启和退出失败保护。"""

import pytest

from sink_service.application.history_buffer import Budget, HistoryBuffer, Record

pytestmark = [pytest.mark.unit, pytest.mark.reliability]


def record(i: int) -> Record:
    return Record(b"k", 0, str(i).encode(), float(i), "d", str(i), 2)


def test_priority_and_retry() -> None:
    buf = HistoryBuffer(Budget(2, 4096, 60, 500, 2))
    assert buf.admit(record(1), 1)
    assert not buf.take(1, 1)
    buf.finish(set(), replay=False)
    assert buf.admit(record(2), 2)
    assert buf.admit(record(3), 3)
    assert buf.loss["overflow"] == 1
    assert buf.take(3, 3)
    assert list(buf.flight.values()) == [record(2)]
    buf.finish({0}, replay=True)
    assert buf.admit(record(4), 4)
    assert not buf.take(3.1, 4)
    assert list(buf.flight.values()) == [record(4)]
    buf.finish({0}, replay=False)
    assert not buf.replay_ready(3.49)
    assert buf.take(3.5, 4)
    buf.finish({0}, replay=True)
    assert buf.used == 0 and buf.replayed == 2


def test_inflight_keeps_budget() -> None:
    buf = HistoryBuffer(Budget(1, 1024, 60, 100, 1))
    assert not buf.admit(record(1), 61)
    assert not buf.admit(Record(b"x", 0, b"a" * 1024, 1, "d", "s", 2), 1)
    assert buf.admit(record(1), 1)
    buf.take(1, 1)
    assert not buf.admit(record(2), 2)
    assert buf.used == record(1).size
    buf.finish(set(), replay=False, discard="unknown")
    assert buf.loss == {"inflight": 1, "unknown": 1, "oversize": 1, "expired": 1}
    assert buf.used == 0


def test_loss_diagnostic_keeps_exact_totals(caplog: pytest.LogCaptureFixture) -> None:
    buf = HistoryBuffer(Budget(1, 4096, 60, 500, 2))
    for i in range(6):
        assert buf.admit(record(i), i)
    assert buf.loss["overflow"] == 5 and buf.dropped_points == 10
    assert len(caplog.records) == 3
    assert "reason=overflow count=4 device=d sample=3" in caplog.messages[-1]


def test_replay_groups_keep_unconfirmed_order_and_rate() -> None:
    buf = HistoryBuffer(Budget(10, 8192, 60, 500, 100))
    rows = [Record(key, 0, b"x", 1, "d", str(i), 2) for i, key in enumerate((b"a", b"b", b"a"))]
    for row in rows:
        assert buf.admit(row, 1, late=True)
    assert buf.take(2, 2)
    assert list(buf.flight.values()) == rows
    buf.finish({1}, replay=True)
    assert not buf.replay_ready(2.02)
    assert buf.take(2.04, 2.04)
    assert list(buf.flight.values()) == rows[::2]
    buf.finish({0, 1}, replay=True)
    assert buf.used == 0 and buf.replayed == 3
