"""历史遥测缓存边界、限流、重启和退出失败保护。"""

import os
import time
from pathlib import Path

import pytest

from sink_service.application.history_buffer import Budget, HistoryBuffer, Record
from sink_service.infrastructure.history_snapshot import HistorySnapshot

pytestmark = [pytest.mark.unit, pytest.mark.reliability]


def record(i: int) -> Record:
    return Record(b"k", 0, str(i).encode(), float(i), "d", str(i), 2)


def test_priority_and_retry() -> None:
    buf = HistoryBuffer(Budget(2, 4096, 8192, 60, 500, 2))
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
    buf = HistoryBuffer(Budget(1, 1024, 4096, 60, 100, 1))
    assert not buf.admit(record(1), 61)
    assert not buf.admit(Record(b"x", 0, b"a" * 1024, 1, "d", "s", 2), 1)
    assert buf.admit(record(1), 1)
    buf.take(1, 1)
    assert not buf.admit(record(2), 2)
    assert buf.used == record(1).size
    buf.finish(set(), replay=False, discard="unknown")
    assert buf.loss == {"inflight": 1, "unknown": 1, "oversize": 1, "expired": 1}
    assert buf.used == 0


def test_two_shutdowns_preserve_unread_suffix(tmp_path: Path) -> None:
    snap = HistorySnapshot(tmp_path, "task", "owner", 4096)
    snap.save([record(1), record(2)], time.monotonic() + 5)
    assert snap.peek() == record(1)
    snap.advance()
    snap.save([record(3)], time.monotonic() + 5)
    restored = HistorySnapshot(tmp_path, "task", "owner", 4096)
    for i in (2, 3):
        assert restored.peek() == record(i)
        restored.advance()
    assert restored.peek() is None
    assert not restored.path.exists()


@pytest.mark.parametrize(
    "failure", ["partial", "boundary", "corrupt", "binding", "deadline", "disk"]
)
def test_snapshot_failure_preserves_file(tmp_path: Path, failure: str) -> None:
    snap = HistorySnapshot(tmp_path, "task", "owner", 4096)
    snap.save([record(1), record(2)], time.monotonic() + 5)
    raw = snap.path.read_bytes()
    if failure == "partial":
        raw = raw[:3]
    elif failure == "boundary":
        assert snap.peek() == record(1)
        raw = raw[: snap.pending]
    elif failure == "corrupt":
        raw = raw[:-1] + bytes([raw[-1] ^ 1])
    elif failure == "binding":
        snap.binding = "other"
    snap.path.write_bytes(raw)
    with pytest.raises((ValueError, OSError)):
        if failure == "disk":
            snap.limit = len(raw) + 1
            snap.save([record(3)], time.monotonic() + 5)
        elif failure == "deadline":
            snap.save([record(3)], 0)
        else:
            snap.peek()
    assert snap.path.read_bytes() == raw
    assert list(tmp_path.iterdir()) == [snap.path]


def test_snapshot_identity_conflict_preserves_file(tmp_path: Path) -> None:
    snap = HistorySnapshot(tmp_path, "task", "owner", 4096)
    snap.save([record(1)], time.monotonic() + 5)
    raw = snap.path.read_bytes()
    conflict = Record(b"k", 0, b"other", 1.0, "d", "1", 2)
    with pytest.raises(ValueError, match="conflicting history"):
        snap.save([conflict], time.monotonic() + 5)
    assert snap.path.read_bytes() == raw


def test_snapshot_deadline_during_sync(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """文件刷盘耗尽时间预算后保留原有效快照。"""
    snap = HistorySnapshot(tmp_path, "task", "owner", 4096)
    snap.save([record(1)], time.monotonic() + 5)
    before = snap.path.read_bytes()
    deadline = time.monotonic() + 5
    sync = os.fsync

    def slow_sync(fd: int) -> None:
        sync(fd)
        patch.setattr(time, "monotonic", lambda: deadline)

    with monkeypatch.context() as patch:
        patch.setattr(os, "fsync", slow_sync)
        with pytest.raises(TimeoutError):
            snap.save([record(2)], deadline)
    assert snap.path.read_bytes() == before
    assert list(tmp_path.iterdir()) == [snap.path]


def test_failed_save_preserves_prefetch_cursor(tmp_path: Path) -> None:
    """保存失败不得将已预读一条的游标推进到文件末尾。"""
    snap = HistorySnapshot(tmp_path, "task", "owner", 4096)
    snap.save([record(1), record(2)], time.monotonic() + 5)
    assert snap.peek() == record(1)
    snap.limit = snap.path.stat().st_size * 2
    with pytest.raises(OSError, match="limit reached"):
        snap.save([record(3)], time.monotonic() + 5)
    snap.advance()
    assert snap.peek() == record(2)


def test_snapshot_shared_disk_footprint(tmp_path: Path) -> None:
    """缩容与保存必须计算未加载文件，不能混入其他任务。"""
    path = HistorySnapshot.location(tmp_path, "task")
    other = HistorySnapshot.location(tmp_path, "other")
    other.write_bytes(b"other")
    assert HistorySnapshot.occupied(path) == 0
    path.write_bytes(b"old")
    path.with_suffix(".bin.temp").write_bytes(b"new")
    path.with_suffix(".bin.quarantine").write_bytes(b"bad")
    assert HistorySnapshot.occupied(path) == 9


def test_loss_diagnostic_keeps_exact_totals(caplog: pytest.LogCaptureFixture) -> None:
    buf = HistoryBuffer(Budget(1, 4096, 8192, 60, 500, 2))
    for i in range(6):
        assert buf.admit(record(i), i)
    assert buf.loss["overflow"] == 5 and buf.dropped_points == 10
    assert len(caplog.records) == 3
    assert "reason=overflow count=4 device=d sample=3" in caplog.messages[-1]


@pytest.mark.parametrize("status", [[], ["INVALID"], ["UNSENT", "UNCONFIRMED"]])
def test_snapshot_rejects_ambiguous_state(tmp_path: Path, status: list[str]) -> None:
    import hashlib
    import io
    import json
    from struct import Struct

    snapshot = HistorySnapshot(tmp_path, "delivery", "scope", 65536)
    head = json.dumps(["scope", "01", 0, 1.0, "device", "sample", 1, *status]).encode()
    payload = b"x"
    frame = Struct("!II32s").pack(len(head), 1, hashlib.sha256(head + payload).digest())
    with pytest.raises(ValueError):
        snapshot._read(io.BytesIO(frame + head + payload))
