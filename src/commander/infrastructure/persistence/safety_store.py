"""单行安全占位、任务意图与未收束设备保护。"""

from __future__ import annotations

import fcntl
import json
import os
import sqlite3
import threading
from collections.abc import Callable, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any, TypeVar

from commander.application.ports.journal import JournalMetrics
from commander.domain.command import (
    TERMINAL_STATES,
    AcceptedCommand,
    CommandOutcome,
    CommandResult,
    CommandSpec,
    CommandState,
    utc_now,
)
from commander.infrastructure.persistence.schema import (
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
    """单写线程维护请求当前状态，禁止重发未收束操作。"""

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
        """已受理操作必须保留终态空间。"""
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

    def recovery_blocked_devices(self) -> frozenset[str]:
        with self._lock:
            return frozenset(
                r[0]
                for r in self._db.execute(
                    "SELECT DISTINCT device FROM safety WHERE settled=0 AND state='UNKNOWN'"
                )
            )

    def unknown_commands_for_device(self, device_id: str) -> tuple[str, ...]:
        with self._lock:
            return tuple(
                r[0]
                for r in self._db.execute(
                    "SELECT id FROM safety WHERE device=? AND settled=0 AND state='UNKNOWN' "
                    "ORDER BY id",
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
        """仅保存安全占位及当前终态，同一请求的占位必须整批提交。"""

        def write() -> None:
            self._allow_write_behind_flush()
            now = millis(utc_now().isoformat())
            self._db.execute(
                """DELETE FROM safety WHERE (caller,request) IN (
                SELECT s.caller,s.request FROM safety s WHERE s.settled=1 AND s.until_ms<=?
                AND NOT EXISTS (SELECT 1 FROM safety t WHERE t.caller=s.caller
                AND t.request=s.request
                AND (t.settled=0 OR t.until_ms>?)) LIMIT 256)""",
                (now, now),
            )
            seq = self.latest_receive_seq()
            new: set[tuple[str, str]] = set()
            for result in results:
                c = result.command
                spec = c.spec
                state = result.state
                if state is not CommandState.ACCEPTED and state not in TERMINAL_STATES:
                    raise ValueError("invalid safety state")
                prior = self._db.execute(
                    "SELECT state FROM safety WHERE id=?", (c.command_id,)
                ).fetchone()
                if prior and prior[0] != "ACCEPTED":
                    if self.get(c.command_id) != result:
                        raise RepositoryError("terminal state conflict")
                    continue
                if not prior:
                    key = (c.caller_id, c.request_id)
                    if state is CommandState.ACCEPTED and key not in new:
                        if self.get_request(c.request_id, c.caller_id):
                            raise FileExistsError("request identity already reserved")
                        new.add(key)
                    elif state not in (CommandState.ACCEPTED, CommandState.UNKNOWN):
                        raise RepositoryError("missing safety reservation")
                seq = max(seq, c.receive_seq)
                expiry = spec.expires_at.isoformat() if spec.expires_at else None
                until = max(now + 60_000, millis(expiry) + 1 if expiry else 0)
                self._db.execute(
                    """INSERT INTO safety VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                    ON CONFLICT(id) DO UPDATE SET state=excluded.state,outcome=excluded.outcome,
                    code=excluded.code,message=excluded.message,updated=excluded.updated,
                    dispatched=excluded.dispatched,settled=excluded.settled,until_ms=excluded.until_ms""",
                    (
                        c.command_id,
                        c.caller_id,
                        c.request_id,
                        spec.device_id,
                        c.receive_seq,
                        json.dumps(
                            (
                                spec.point_id,
                                spec.value,
                                spec.config_reference,
                                expiry,
                                spec.operation_id,
                            ),
                            allow_nan=False,
                        ),
                        c.received_at.isoformat(),
                        state.value,
                        result.outcome,
                        result.error_code,
                        result.error_message,
                        (result.updated_at or c.received_at).isoformat(),
                        result.dispatched_at.isoformat() if result.dispatched_at else None,
                        int(state in TERMINAL_STATES and state is not CommandState.UNKNOWN),
                        until,
                    ),
                )
            if self._db.execute("SELECT count(*) FROM safety").fetchone()[0] > 32768:
                raise StorageFullError("safety identity capacity exhausted")
            self._db.execute(
                "INSERT OR REPLACE INTO repository_meta VALUES('sequence',?)", (str(seq),)
            )

        self._transaction(write)

    def get(self, command_id: str) -> CommandResult | None:
        with self._lock:
            row = self._db.execute("SELECT * FROM safety WHERE id=?", (command_id,)).fetchone()
            return self._decode(row) if row else None

    @staticmethod
    def _decode(row: tuple[Any, ...]) -> CommandResult:
        (
            ident,
            caller,
            request,
            device,
            seq,
            raw,
            received,
            state,
            outcome,
            code,
            message,
            updated,
            sent,
            _,
            _,
        ) = row
        point, value, ref, expires, operation = json.loads(raw)
        parse = datetime.fromisoformat
        spec = CommandSpec(
            device, point, value, ref, parse(expires) if expires else None, operation
        )
        command = AcceptedCommand(ident, request, caller, spec, parse(received), seq)
        current = CommandState(state)
        return CommandResult(
            command,
            current,
            CommandOutcome(outcome) if outcome else None,
            code,
            message,
            parse(updated) if current in TERMINAL_STATES else None,
            parse(updated),
            parse(sent) if sent else None,
        )

    def get_request(self, request_id: str, caller_id: str) -> tuple[CommandResult, ...]:
        with self._lock:
            return tuple(
                self._decode(row)
                for row in self._db.execute(
                    "SELECT * FROM safety WHERE caller=? AND request=? ORDER BY seq",
                    (caller_id, request_id),
                )
            )

    def has_settlement(self, command_id: str) -> bool:
        with self._lock:
            return (
                self._db.execute(
                    "SELECT 1 FROM safety WHERE id=? AND settled=1 AND state='UNKNOWN'",
                    (command_id,),
                ).fetchone()
                is not None
            )

    def commit_settlement(self, device_id: str, command_ids: tuple[str, ...]) -> None:
        def commit() -> None:
            if not command_ids or tuple(sorted(command_ids)) != self.unknown_commands_for_device(
                device_id
            ):
                raise RepositoryError("unsettled command identities changed")
            self._db.execute(
                "UPDATE safety SET settled=1 WHERE device=? AND state='UNKNOWN'", (device_id,)
            )

        self._transaction(commit)

    def recover(self) -> tuple[str, ...]:
        """进程死亡时无法从受理占位推断是否已写出，保守隔离，绝不执行历史指令。"""

        def recover_pending() -> tuple[str, ...]:
            ids = tuple(
                row[0]
                for row in self._db.execute(
                    "SELECT id FROM safety WHERE state='ACCEPTED' ORDER BY seq"
                )
            )
            self._db.execute(
                """UPDATE safety SET state='UNKNOWN',outcome='UNKNOWN',
                code='PROCESS_INTERRUPTED',updated=? WHERE state='ACCEPTED'""",
                (utc_now().isoformat(),),
            )
            return ids

        return self._transaction(recover_pending)
