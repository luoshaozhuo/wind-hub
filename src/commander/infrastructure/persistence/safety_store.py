"""单行安全占位、任务意图与未收束设备保护。"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import sqlite3
import threading
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import TypeVar

from commander.application.ports.journal import JournalMetrics
from commander.domain.command import (
    TERMINAL_STATES,
    CommandResult,
    CommandState,
    utc_now,
)
from commander.infrastructure.persistence.schema import (
    encode,
    initialize,
    millis,
    save_intent,
)


class RepositoryError(RuntimeError):
    """Persistence unavailable; new control admissions fail closed."""


class StorageFullError(RepositoryError):
    """Admission must stop to preserve terminal-event capacity."""


_T = TypeVar("_T")


class SafetyStore:
    """只维护防重令牌、未决设备联锁和任务意图。"""

    def __init__(
        self,
        path: str | Path,
        *,
        max_storage_bytes: int = 64 * 1024**3,
    ) -> None:
        if max_storage_bytes <= 0:
            raise ValueError("invalid storage limits")
        self._path = Path(path)
        self._max_bytes = max_storage_bytes

        self._closed = False
        self._unavailable = False
        self._lock = threading.RLock()
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._lock_file = self._path.with_suffix(self._path.suffix + ".lock").open("a+b")
        try:
            fcntl.flock(self._lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            self._lock_file.close()
            raise RepositoryError("Commander database is owned by another process") from exc
        try:
            self._db = sqlite3.connect(self._path, isolation_level=None, timeout=5)
        except BaseException:
            self._lock_file.close()
            raise
        try:
            initialize(self._db)
            self._db.execute("PRAGMA journal_mode=WAL")
            self._db.execute("PRAGMA synchronous=FULL")
            self._db.execute("PRAGMA foreign_keys=ON")
        except BaseException:
            self._db.close()
            self._lock_file.close()
            raise

    @property
    def operational(self) -> bool:
        return not self._closed and not self._unavailable

    def close(self) -> None:
        with self._lock:
            if self._closed:
                return
            self._closed = True
            self._db.close()
            fcntl.flock(self._lock_file.fileno(), fcntl.LOCK_UN)
            self._lock_file.close()

    def metrics(self) -> JournalMetrics:
        with self._lock:
            if not self.operational:
                raise RepositoryError("safety store unavailable")
            return JournalMetrics(self._occupied())

    def _occupied(self) -> int:
        return sum(
            p.stat().st_size
            for p in (
                self._path,
                Path(f"{self._path}-wal"),
                Path(f"{self._path}-shm"),
            )
            if p.exists()
        )

    def _allow_write_behind_flush(self) -> None:
        """已受理操作必须留出解除占位的空间。"""
        if self._occupied() >= self._max_bytes:
            raise StorageFullError("SQLite hard capacity exceeded")
        filesystem = os.statvfs(self._path.parent)
        if filesystem.f_bavail * filesystem.f_frsize < 4096:
            raise StorageFullError("filesystem has no space for outstanding command events")

    def _transaction(self, operation: Callable[[], _T]) -> _T:
        with self._lock:
            if self._closed or self._unavailable:
                raise RepositoryError("command journal is unavailable")
            try:
                self._db.execute("BEGIN IMMEDIATE")
                result = operation()
                self._db.execute("COMMIT")
                return result
            except BaseException as exc:
                if self._db.in_transaction:
                    try:
                        self._db.execute("ROLLBACK")
                    except sqlite3.Error as rollback_error:
                        self._unavailable = True
                        raise RepositoryError(
                            "rollback failed; repository unusable"
                        ) from rollback_error
                if isinstance(exc, sqlite3.Error):
                    # A successful rollback preserves the SQLite connection for
                    # bounded write-behind retry after transient disk failure.
                    raise RepositoryError("SQLite transaction failed; retryable") from exc
                raise

    def task_intents(self, service: str) -> dict[str, tuple[str, str, bool]]:
        """每项任务最后一次已提交意图，不恢复任何排队命令。"""
        with self._lock:
            result = {}
            for (
                task,
                running,
                route,
            ) in self._db.execute("""SELECT task_id,desired,value FROM command_task
                JOIN repository_meta ON name='route:'||task_id"""):
                owner, device, binding = json.loads(route)
                if owner == service:
                    result[task] = (device, binding, bool(running))
            return result

    def set_task_intent(
        self,
        service: str,
        task: str,
        device: str,
        binding: str,
        running: bool,
        caller: str,
        request_id: str,
        revision: str,
    ) -> bool:
        """重复请求只读回当前状态，不能用旧请求覆盖后续停止。"""

        def commit() -> bool:
            return save_intent(
                self._db,
                service,
                task,
                device,
                binding,
                running,
                caller,
                request_id,
                revision,
                millis(utc_now().isoformat()),
            )

        return self._transaction(commit)

    @staticmethod
    def _token(caller: str, request: str) -> bytes:
        return hashlib.sha256(encode([caller, request])).digest()

    def reserved(self, request_id: str, caller_id: str) -> bool:
        with self._lock:
            return (
                self._db.execute(
                    "SELECT 1 FROM request_guard WHERE token=?",
                    (self._token(caller_id, request_id),),
                ).fetchone()
                is not None
            )

    def recovery_blocked_devices(self) -> frozenset[str]:
        with self._lock:
            return frozenset(
                row[0]
                for row in self._db.execute(
                    "SELECT DISTINCT device FROM pending_io WHERE uncertain=1"
                )
            )

    def unknown_commands_for_device(self, device_id: str) -> tuple[str, ...]:
        with self._lock:
            return tuple(
                row[0]
                for row in self._db.execute(
                    "SELECT id FROM pending_io WHERE device=? AND uncertain=1 ORDER BY id",
                    (device_id,),
                )
            )

    def latest_receive_seq(self) -> int:
        with self._lock:
            row = self._db.execute(
                "SELECT value FROM repository_meta WHERE name='sequence'"
            ).fetchone()
            return int(row[0]) if row else 0

    def save(self, results: Sequence[CommandResult]) -> None:
        """非幂等请求先持久占位。确定终态删除占位，不写入指令、结果或时序。"""

        def write() -> None:
            self._allow_write_behind_flush()
            now = millis(utc_now().isoformat())
            self._db.execute(
                """DELETE FROM request_guard WHERE token IN (
                SELECT g.token FROM request_guard g WHERE g.until_ms<=?
                AND NOT EXISTS (SELECT 1 FROM pending_io p WHERE p.token=g.token)
                LIMIT 256)""",
                (now,),
            )
            seq = self.latest_receive_seq()
            new: set[bytes] = set()
            for result in results:
                c = result.command
                token = self._token(c.caller_id, c.request_id)
                expiry = c.spec.expires_at
                until = max(now + 60_000, millis(expiry.isoformat()) + 1 if expiry else 0)
                seq = max(seq, c.receive_seq)
                identity = (c.command_id, token, c.spec.device_id)
                if result.state is CommandState.ACCEPTED:
                    if token not in new:
                        if self.reserved(c.request_id, c.caller_id):
                            raise FileExistsError("request already reserved")
                        new.add(token)
                        self._db.execute("INSERT INTO request_guard VALUES(?,?)", (token, until))
                    self._db.execute("INSERT INTO pending_io VALUES(?,?,?,0)", identity)
                elif result.state is CommandState.UNKNOWN:
                    # 内存受理的连续设定只在结果不确定时建立恢复联锁。
                    self._db.execute(
                        "INSERT OR IGNORE INTO request_guard VALUES(?,?)", (token, until)
                    )
                    changed = self._db.execute(
                        """INSERT INTO pending_io VALUES(?,?,?,1)
                        ON CONFLICT(id) DO UPDATE SET uncertain=1
                        WHERE token=excluded.token AND device=excluded.device""",
                        identity,
                    )
                    if changed.rowcount != 1:
                        raise RepositoryError("unknown command identity conflict")
                elif result.state in TERMINAL_STATES:
                    removed = self._db.execute(
                        "DELETE FROM pending_io WHERE id=? AND token=? "
                        "AND device=? AND uncertain=0",
                        identity,
                    )
                    if removed.rowcount != 1:
                        raise RepositoryError("missing or uncertain safety reservation")
                else:
                    raise ValueError("invalid safety transition")
                self._db.execute(
                    "UPDATE request_guard SET until_ms=max(until_ms,?) WHERE token=?",
                    (until, token),
                )
            if self._db.execute(
                "SELECT (SELECT count(*) FROM request_guard)>32768 "
                "OR (SELECT count(*) FROM pending_io)>32768"
            ).fetchone()[0]:
                raise StorageFullError("safety capacity exhausted")
            self._db.execute(
                "INSERT OR REPLACE INTO repository_meta VALUES('sequence',?)", (str(seq),)
            )

        self._transaction(write)

    def commit_settlement(self, device_id: str, command_ids: tuple[str, ...]) -> None:
        def commit() -> None:
            if not command_ids or tuple(sorted(command_ids)) != self.unknown_commands_for_device(
                device_id
            ):
                raise RepositoryError("unsettled command identities changed")
            self._db.execute("DELETE FROM pending_io WHERE device=? AND uncertain=1", (device_id,))

        self._transaction(commit)

    def recover(self) -> tuple[str, ...]:
        """重启后将全部未完成操作标为不确定，绝不重放。"""

        def recover_pending() -> tuple[str, ...]:
            ids = tuple(
                row[0]
                for row in self._db.execute(
                    "SELECT id FROM pending_io WHERE uncertain=0 ORDER BY id"
                )
            )
            self._db.execute("UPDATE pending_io SET uncertain=1 WHERE uncertain=0")
            return ids

        return self._transaction(recover_pending)
