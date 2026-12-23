"""Durable bounded Collector Reliable outbox; only PubAck retires a source batch."""

from __future__ import annotations

import asyncio
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import get_ident

from contracts.sample_batch import SampleBatch
from core.application.runtime_reload import RestartRequiredError


class ReliableOutbox:
    """Single-process SQLite WAL journal for immutable, replayable source batches."""

    def __init__(self, path: Path, *, capacity: int) -> None:
        if capacity <= 0:
            raise ValueError("outbox capacity must be positive")
        path = path.absolute()
        if path.is_symlink() or path.parent.is_symlink():
            raise ValueError("Reliable outbox path must not be a symlink")
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self._capacity = capacity
        self._owner = ThreadPoolExecutor(max_workers=1, thread_name_prefix="collector-wal")
        try:
            self._owner.submit(self._open, path).result()
        except BaseException:
            self._owner.shutdown()
            raise

    def _open(self, path: Path) -> None:
        self._thread = get_ident()
        self._db = sqlite3.connect(path, isolation_level=None, timeout=5)
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA synchronous=FULL")
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS pending ("
            "seq INTEGER PRIMARY KEY AUTOINCREMENT,"
            "batch_id TEXT NOT NULL UNIQUE,"
            "body BLOB NOT NULL)"
        )

    async def persist(self, batches: tuple[SampleBatch, ...]) -> None:
        """在唯一的连接所属线程执行 FULL 接纳。"""
        await asyncio.wrap_future(self._owner.submit(self.append, batches))

    async def retire(self, batch_ids: tuple[str, ...]) -> None:
        """仅在原生 PubAck 返回后调用。"""
        await asyncio.wrap_future(self._owner.submit(self._retire, batch_ids))

    def recover(self) -> tuple[SampleBatch, ...]:
        """Decode all pending batches before delivery; fail closed on corrupt rows."""
        if get_ident() != self._thread:
            return self._owner.submit(self.recover).result()
        rows = self._db.execute("SELECT batch_id,body FROM pending ORDER BY seq").fetchall()
        if len(rows) > self._capacity:
            raise RuntimeError("Reliable outbox exceeds configured capacity")
        batches = []
        for batch_id, body in rows:
            batch = SampleBatch.model_validate_json(body)
            if batch.batch_id != batch_id or batch.mode != "reliable":
                raise RuntimeError("Reliable outbox source identity mismatch")
            batches.append(batch)
        return tuple(batches)

    def validate_capacity(self, capacity: int) -> None:
        if capacity <= 0:
            raise ValueError("outbox capacity must be positive")
        if get_ident() != self._thread:
            return self._owner.submit(self.validate_capacity, capacity).result()
        count = int(self._db.execute("SELECT COUNT(*) FROM pending").fetchone()[0])
        if count > capacity:
            raise RestartRequiredError("durable pending batches exceed new capacity")

    def set_capacity(self, capacity: int) -> None:
        if get_ident() != self._thread:
            return self._owner.submit(self.set_capacity, capacity).result()
        self.validate_capacity(capacity)
        self._capacity = capacity

    def append(self, batches: tuple[SampleBatch, ...]) -> None:
        """Atomically admit a whole acquisition event, or none."""
        if not batches:
            return
        if get_ident() != self._thread:
            return self._owner.submit(self.append, batches).result()
        values = tuple(
            (batch.batch_id, batch.model_dump_json().encode("utf-8")) for batch in batches
        )
        self._db.execute("BEGIN IMMEDIATE")
        try:
            count = int(self._db.execute("SELECT COUNT(*) FROM pending").fetchone()[0])
            if count + len(values) > self._capacity:
                raise RuntimeError("Reliable outbox capacity exhausted")
            self._db.executemany("INSERT INTO pending(batch_id,body) VALUES(?,?)", values)
            self._db.execute("COMMIT")
        except BaseException:
            self._db.execute("ROLLBACK")
            raise

    def acknowledge(self, batch_id: str) -> None:
        """Retire only a broker-confirmed immutable batch."""
        self._owner.submit(self._retire, (batch_id,)).result()

    def _retire(self, batch_ids: tuple[str, ...]) -> None:
        self._db.execute("BEGIN IMMEDIATE")
        try:
            cursor = self._db.executemany(
                "DELETE FROM pending WHERE batch_id=?", [(key,) for key in batch_ids]
            )
            if cursor.rowcount != len(batch_ids):
                raise RuntimeError("Reliable outbox confirmation identity missing")
            self._db.execute("COMMIT")
        except BaseException:
            self._db.execute("ROLLBACK")
            raise

    def close(self) -> None:
        try:
            self._owner.submit(self._db.close).result()
        finally:
            self._owner.shutdown()
