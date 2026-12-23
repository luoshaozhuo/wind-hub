"""Durable bounded Collector Reliable outbox; only PubAck retires a source batch."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from threading import RLock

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
        self._lock = RLock()
        self._db = sqlite3.connect(path, isolation_level=None, timeout=5, check_same_thread=False)
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA synchronous=FULL")
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS pending ("
            "seq INTEGER PRIMARY KEY AUTOINCREMENT,"
            "batch_id TEXT NOT NULL UNIQUE,"
            "body BLOB NOT NULL)"
        )

    def recover(self) -> tuple[SampleBatch, ...]:
        """Decode all pending batches before delivery; fail closed on corrupt rows."""
        with self._lock:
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
        with self._lock:
            count = int(self._db.execute("SELECT COUNT(*) FROM pending").fetchone()[0])
            if count > capacity:
                raise RestartRequiredError("durable pending batches exceed new capacity")

    def set_capacity(self, capacity: int) -> None:
        self.validate_capacity(capacity)
        self._capacity = capacity

    def append(self, batches: tuple[SampleBatch, ...]) -> None:
        """Atomically admit a whole acquisition event, or none."""
        if not batches:
            return
        values = tuple(
            (batch.batch_id, batch.model_dump_json().encode("utf-8")) for batch in batches
        )
        with self._lock:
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
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                cursor = self._db.execute("DELETE FROM pending WHERE batch_id=?", (batch_id,))
                if cursor.rowcount != 1:
                    raise RuntimeError("Reliable outbox confirmation identity missing")
                self._db.execute("COMMIT")
            except BaseException:
                self._db.execute("ROLLBACK")
                raise

    def close(self) -> None:
        with self._lock:
            self._db.close()
