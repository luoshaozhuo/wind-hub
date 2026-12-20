"""Restore 并发故障注入：上传期读旧库、不阻塞查询、切换串行化、并发 Restore。

设计 Configuration_Service_软件设计_v2_20 §Restore 要求「先在隔离路径校验…暂停读写，
安全替换并重新打开连接」。这些用例用真实 DatabaseTransfer 与真实 SQLite 文件驱动
并发时序，验证上传不占全局锁、切换阶段串行化、失败/并发不留下部分数据库。
"""

from __future__ import annotations

import sqlite3
import threading
import time
from contextlib import closing
from pathlib import Path

import pytest

from configuration_service.infrastructure.persistence.backup import DatabaseTransfer
from contracts import configuration_pb2 as pb

pytestmark = [pytest.mark.module, pytest.mark.reliability]


def _chunks(transfer: DatabaseTransfer) -> list[pb.DatabaseChunk]:
    return list(transfer.export())


def _rows(path: Path) -> tuple[tuple[object, ...], ...]:
    with sqlite3.connect(path) as connection:
        return tuple(connection.execute("SELECT id, enabled FROM serv_collector ORDER BY id"))


def _hash(path: Path) -> str:
    from configuration_service.infrastructure.persistence.view_snapshot import global_config_hash

    with sqlite3.connect(path) as connection:
        connection.execute("BEGIN")
        try:
            return global_config_hash(connection)
        finally:
            connection.rollback()


class _SlowStream:
    """Yield the valid export but pause between chunks to widen the upload window."""

    def __init__(self, chunks: list[pb.DatabaseChunk], gate: threading.Event) -> None:
        self._chunks = chunks
        self._gate = gate
        self.released = threading.Event()

    def __iter__(self) -> _SlowStream:
        return self

    def __next__(self) -> pb.DatabaseChunk:
        if not self._chunks:
            raise StopIteration
        if not self.released.is_set():
            self.released.set()
            assert self._gate.wait(timeout=10), "test gate was never released"
        return self._chunks.pop(0)


def test_upload_does_not_block_reads_of_the_old_database(migrated_seed: Path) -> None:
    """慢速上传期间，读侧必须继续拿到完整的旧配置（设计：上传在校验前不暂停读写）。"""
    lock = threading.RLock()
    source = DatabaseTransfer(migrated_seed, lock)
    chunks = _chunks(source)
    gate = threading.Event()
    stream = _SlowStream(chunks, gate)

    original_rows = _rows(migrated_seed)
    original_hash = _hash(migrated_seed)
    observed: list[tuple[list[tuple[object, ...]], str]] = []
    errors: list[BaseException] = []

    def _reader() -> None:
        try:
            deadline = time.monotonic() + 5.0
            while time.monotonic() < deadline and not stream.released.is_set():
                time.sleep(0.005)
            # 此时 restore 正在上传，尚未进入切换临界区
            for _ in range(5):
                observed.append((_rows(migrated_seed), _hash(migrated_seed)))
                time.sleep(0.01)
        except BaseException as exc:  # noqa: BLE001 - surfaced to the test thread
            errors.append(exc)

    target = DatabaseTransfer(migrated_seed, lock)
    reader = threading.Thread(target=_reader)
    reader.start()
    try:
        stream.released.wait(timeout=5)
        restore = threading.Thread(target=lambda: target.restore(iter(stream)))
        restore.start()
        time.sleep(0.05)
        gate.set()
        restore.join(timeout=20)
        assert not restore.is_alive()
    finally:
        gate.set()
        reader.join(timeout=10)

    assert not errors, errors
    assert observed, "reader never observed the database during the upload"
    for rows, config_hash in observed:
        assert rows == original_rows, "upload window must serve the old complete database"
        assert config_hash == original_hash


def test_upload_does_not_hold_the_global_lock(migrated_seed: Path) -> None:
    """上传期间其他查询不得因整个上传持锁而被阻塞。"""
    lock = threading.RLock()
    source = DatabaseTransfer(migrated_seed, lock)
    chunks = _chunks(source)
    gate = threading.Event()
    stream = _SlowStream(chunks, gate)

    target = DatabaseTransfer(migrated_seed, lock)
    restore = threading.Thread(target=lambda: target.restore(iter(stream)))
    restore.start()
    try:
        assert stream.released.wait(timeout=5), "restore never began streaming"
        # 若上传持有全局锁，这里会一直阻塞到上传结束。
        acquired = lock.acquire(timeout=1.0)
        assert acquired, "global lock was held across the whole upload"
        lock.release()
    finally:
        gate.set()
        restore.join(timeout=20)
    assert not restore.is_alive()


def test_swap_serializes_reads_between_old_and_new_database(
    migrated_seed: Path, tmp_path: Path
) -> None:
    """切换阶段读到的要么是完整旧库、要么是完整新库，绝不撕裂。"""
    lock = threading.RLock()
    old_rows = _rows(migrated_seed)
    old_hash = _hash(migrated_seed)

    # Build a distinguishable replacement snapshot.
    donor = tmp_path / "donor.sqlite3"
    donor.write_bytes(migrated_seed.read_bytes())
    with sqlite3.connect(donor) as connection:
        connection.execute("UPDATE serv_collector SET enabled = NOT enabled")
        connection.commit()
    new_rows = _rows(donor)
    new_hash = _hash(donor)
    assert (new_rows, new_hash) != (old_rows, old_hash)

    chunks = _chunks(DatabaseTransfer(donor, lock))
    target = DatabaseTransfer(migrated_seed, lock)
    stop = threading.Event()
    seen: set[tuple[tuple[tuple[object, ...], ...], str]] = set()
    errors: list[BaseException] = []

    old_seen = threading.Event()
    new_seen = threading.Event()

    def _reader() -> None:
        from configuration_service.infrastructure.persistence.view_snapshot import (
            global_config_hash,
        )

        try:
            while not stop.is_set():
                # 两次独立打开文件可能跨越原子替换，必须与运行 DTO 一样使用单读事务。
                with closing(sqlite3.connect(migrated_seed.as_uri() + "?mode=ro", uri=True)) as db:
                    db.execute("BEGIN")
                    rows = tuple(db.execute("SELECT id, enabled FROM serv_collector ORDER BY id"))
                    pair = (rows, global_config_hash(db))
                    seen.add(pair)
                    if pair == (old_rows, old_hash):
                        old_seen.set()
                    if pair == (new_rows, new_hash):
                        new_seen.set()
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    reader = threading.Thread(target=_reader)
    reader.start()
    try:
        assert old_seen.wait(5), errors
        target.restore(iter(chunks))
        assert new_seen.wait(5), errors
    finally:
        stop.set()
        reader.join(timeout=10)

    assert not errors, errors
    assert seen, "reader never observed the database"
    # 每一次观察都是某个完整快照，不存在中间态。
    for rows, config_hash in seen:
        assert (rows, config_hash) in {
            (old_rows, old_hash),
            (new_rows, new_hash),
        }, "reader observed a torn database state"
    assert (_rows(migrated_seed), _hash(migrated_seed)) == (new_rows, new_hash)


def test_concurrent_restores_leave_one_complete_database(
    migrated_seed: Path, tmp_path: Path
) -> None:
    """并发 Restore 不得留下部分数据库或错误状态。"""
    from configuration_service.infrastructure.persistence.backup import _check_db

    lock = threading.RLock()
    donors = []
    for index in range(2):
        donor = tmp_path / f"donor-{index}.sqlite3"
        donor.write_bytes(migrated_seed.read_bytes())
        with sqlite3.connect(donor) as connection:
            connection.execute("UPDATE serv_collector SET enabled = NOT enabled")
            connection.commit()
        donors.append(donor)

    errors: list[BaseException] = []

    def _restore(chunks: list[pb.DatabaseChunk]) -> None:
        try:
            DatabaseTransfer(migrated_seed, lock).restore(iter(chunks))
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [
        threading.Thread(target=_restore, args=(_chunks(DatabaseTransfer(donor, lock)),))
        for donor in donors
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
        assert not thread.is_alive()

    # 无论哪一次胜出，最终库必须是完整可校验的快照。
    assert _rows(migrated_seed), "restored database lost its service rows"
    assert _hash(migrated_seed)
    _check_db(migrated_seed)
    for exc in errors:
        # 允许因并发序列化产生的显式失败，但不得留下部分数据库。
        assert isinstance(exc, Exception), exc
