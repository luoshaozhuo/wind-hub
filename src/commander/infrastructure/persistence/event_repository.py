"""SQLite command event history: write-behind snapshots and audit outbox."""

from __future__ import annotations

import fcntl
import json
import os
import sqlite3
import threading
from collections.abc import Callable, Sequence
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, TypeVar
from uuid import uuid4

from commander.application.ports.journal import JournalMetrics
from commander.application.settings import feedback_timeout_ms
from commander.domain.command import (
    TERMINAL_STATES,
    AcceptedCommand,
    CommandOutcome,
    CommandResult,
    CommandSpec,
    CommandState,
    Feedback,
    utc_now,
    validate_transition,
)
from commander.infrastructure.persistence.schema import (
    initialize,
    insert_event,
    millis,
    save_intent,
)


class RepositoryError(RuntimeError):
    """Persistence unavailable; new control admissions fail closed."""


class StorageFullError(RepositoryError):
    """Admission must stop to preserve terminal-event capacity."""


_T = TypeVar("_T")


class EventRepository:
    """Single process writer; connection must not be shared with another process."""

    def __init__(
        self,
        path: str | Path,
        *,
        max_storage_bytes: int = 64 * 1024**3,
        retention_seconds: int = 365 * 86400,
        operation_timeouts_ms: dict[str, int] | None = None,
    ) -> None:
        if max_storage_bytes <= 0 or retention_seconds < 0:
            raise ValueError("invalid storage limits")
        limit = feedback_timeout_ms()
        self._feedback_timeout = timedelta(milliseconds=limit)
        self._operation_windows = {
            key: timedelta(milliseconds=min(ms, limit))
            for key, ms in (operation_timeouts_ms or {}).items()
        }
        self._path = Path(path)
        self._max_bytes = max_storage_bytes
        self._retention = retention_seconds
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
            self._db.execute("PRAGMA journal_mode=WAL")
            self._db.execute("PRAGMA synchronous=FULL")
            self._db.execute("PRAGMA foreign_keys=ON")
            initialize(self._db)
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
                raise RepositoryError("command journal is unavailable")
            used = self._occupied()
            accepted = self._db.execute(
                "SELECT COUNT(*) FROM command_events WHERE event_kind='ACCEPTED'"
            ).fetchone()[0]
            pending, oldest = self._db.execute(
                """SELECT COUNT(*),MIN(json_extract(CAST(payload AS TEXT),'$.occurred_at'))
                FROM command_events WHERE published_ms IS NULL"""
            ).fetchone()
            rows = self._db.execute(
                "SELECT state, COUNT(*) FROM command_events "
                "WHERE event_kind='COMPLETED' GROUP BY state"
            ).fetchall()
            recovery_pending, recovery_oldest = self._db.execute(
                "SELECT COUNT(*), MIN(occurred_at) FROM recovery_decisions WHERE "
                "publish_state='PENDING'"
            ).fetchone()
            pending += recovery_pending
            if recovery_oldest is not None and (oldest is None or recovery_oldest < oldest):
                oldest = recovery_oldest
            age_ms = 0.0
            if oldest is not None:
                age_ms = max(
                    0.0,
                    (utc_now() - datetime.fromisoformat(oldest)).total_seconds() * 1000,
                )
            return JournalMetrics(
                used_bytes=used,
                accepted_total=accepted,
                pending_events=pending,
                oldest_pending_age_ms=age_ms,
                terminal_counts=tuple((str(name), int(count)) for name, count in rows),
            )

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
        """Flush already accepted events using the completion-space reserve.

        The admission stop ratio applies to NEW controls, not to events already
        accepted into bounded memory. Otherwise the outbox can deadlock.
        """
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
                owner, device, gateway = json.loads(route)
                if owner == service:
                    result[task] = (device, gateway, bool(running))
            return result

    def set_task_intent(
        self,
        service: str,
        task: str,
        device: str,
        gateway: str,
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
                gateway,
                running,
                caller,
                request_id,
                revision,
                millis(utc_now().isoformat()),
            )

        return self._transaction(commit)

    def recovery_blocked_devices(self) -> frozenset[str]:
        """Unknown field control remains blocked even after event retention cleanup."""
        with self._lock:
            if not self.operational:
                raise RepositoryError("command journal is unavailable")
            rows = self._db.execute("SELECT device_id FROM recovery_blocks").fetchall()
            return frozenset(str(row[0]) for row in rows)

    def unknown_commands_for_device(self, device_id: str) -> tuple[str, ...]:
        """Return historical UNKNOWN command identities requiring isolation proof."""
        with self._lock:
            if not self.operational:
                raise RepositoryError("command journal is unavailable")
            rows = self._db.execute(
                "SELECT DISTINCT accepted.command_id FROM command_events AS accepted "
                "JOIN command_events AS terminal ON "
                "terminal.command_id = accepted.command_id "
                "WHERE accepted.event_kind='ACCEPTED' AND accepted.device_id=? "
                "AND terminal.event_kind='COMPLETED' AND terminal.state='UNKNOWN' "
                "AND NOT EXISTS (SELECT 1 FROM command_events s WHERE "
                "s.event_kind='SETTLEMENT' AND "
                "s.command_id=accepted.command_id) ORDER BY accepted.command_id",
                (device_id,),
            ).fetchall()
            return tuple(str(row[0]) for row in rows)

    def latest_receive_seq(self) -> int:
        with self._lock:
            row = self._db.execute(
                "SELECT value FROM repository_meta WHERE name='receive_seq'"
            ).fetchone()
            return int(row[0]) if row is not None else 0

    def append_events(self, events: Sequence[dict[str, Any]]) -> None:
        """Persist ordered volatile events, idempotently across worker retries."""
        if not events:
            return

        def write() -> None:
            self._allow_write_behind_flush()
            accepted: dict[tuple[str, str], list[dict[str, Any]]] = {}
            for event in events:
                if event.get("event_type") == "ACCEPTED":
                    key = (str(event["caller_id"]), str(event["request_id"]))
                    accepted.setdefault(key, []).append(event)
            for (caller_id, request_id), incoming in accepted.items():
                existing = self._db.execute(
                    "SELECT command_id,fingerprint FROM command_events "
                    "WHERE caller_id=? AND request_id=? AND event_kind='ACCEPTED' "
                    "ORDER BY receive_seq",
                    (caller_id, request_id),
                ).fetchall()
                if existing:
                    command_ids = [str(item["command_id"]) for item in incoming]
                    stored_ids = [str(row[0]) for row in existing]
                    incoming_hash = json.loads(incoming[0].get("detail_json") or "{}").get(
                        "request_fingerprint", ""
                    )
                    if stored_ids != command_ids or {row[1] for row in existing} != {incoming_hash}:
                        raise RepositoryError("request_id already accepted with other content")
            for event in events:
                insert_event(self._db, event)
            unknown_ids = [
                str(event["command_id"])
                for event in events
                if event.get("event_type") == "COMPLETED" and event.get("state") == "UNKNOWN"
            ]
            for command_id in unknown_ids:
                self._db.execute(
                    "INSERT OR IGNORE INTO recovery_blocks(device_id,first_unknown_at) "
                    "SELECT device_id,? FROM command_events "
                    "WHERE command_id=? AND event_kind='ACCEPTED' AND NOT EXISTS "
                    "(SELECT 1 FROM command_events s WHERE "
                    "s.event_kind='SETTLEMENT' AND s.command_id=command_events.command_id)",
                    (utc_now().isoformat(), command_id),
                )
            newest = max((int(item.get("receive_seq") or 0) for item in events), default=0)
            if newest:
                # UPSERT：全新库的 write-behind 首写也必须创建 meta 行，
                # 否则重启后 latest_receive_seq() 恒为 0、受理序号归零重复。
                self._db.execute(
                    "INSERT INTO repository_meta(name,value) VALUES('receive_seq',?) "
                    "ON CONFLICT(name) DO UPDATE SET "
                    "value=MAX(CAST(value AS INTEGER), CAST(excluded.value AS INTEGER))",
                    (str(newest),),
                )

        self._transaction(write)

    def _current_state(self, command_id: str) -> CommandState:
        row = self._db.execute(
            "SELECT state FROM command_events WHERE command_id=? " "ORDER BY seq DESC LIMIT 1",
            (command_id,),
        ).fetchone()
        if row is None:
            raise KeyError(command_id)
        return CommandState(row[0])

    def get(self, command_id: str) -> CommandResult | None:
        with self._lock:
            if self._closed or self._unavailable:
                raise RepositoryError("command journal is unavailable")
            rows = self._db.execute(
                """SELECT payload FROM command_events WHERE command_id=?
                AND event_kind NOT IN ('FEEDBACK','SETTLEMENT') ORDER BY seq""",
                (command_id,),
            ).fetchall()
        if not rows:
            return None
        first = json.loads(rows[0][0])
        if first["event_type"] != "ACCEPTED":
            raise RepositoryError("command has no accepted event")
        detail = json.loads(first.get("detail_json") or "{}")
        expires = detail.get("expires_at")
        spec = CommandSpec(
            first["device_id"],
            first["point_id"],
            json.loads(first["requested_value"]),
            first["config_reference"],
            datetime.fromisoformat(expires) if expires else None,
            detail.get("operation_id"),
        )
        command = AcceptedCommand(
            command_id,
            first["request_id"],
            first["caller_id"],
            spec,
            datetime.fromisoformat(first["occurred_at"]),
            first["receive_seq"],
        )
        last = json.loads(rows[-1][0])
        state = CommandState(last["state"])
        dispatched = json.loads(last.get("detail_json") or "{}").get("dispatched_at")
        at = datetime.fromisoformat(last["occurred_at"])
        return CommandResult(
            command,
            state,
            CommandOutcome(last["outcome"]) if last.get("outcome") else None,
            last.get("error_code"),
            last.get("error_message"),
            at if state in TERMINAL_STATES else None,
            at,
            datetime.fromisoformat(dispatched) if dispatched else None,
        )

    def get_request(self, request_id: str, caller_id: str) -> tuple[CommandResult, ...]:
        """Return every accepted child in durable receive order."""
        with self._lock:
            rows = self._db.execute(
                "SELECT command_id FROM command_events WHERE request_id=? "
                "AND caller_id=? AND event_kind='ACCEPTED' ORDER BY receive_seq",
                (request_id, caller_id),
            ).fetchall()
        results = (self.get(command_id) for (command_id,) in rows)
        return tuple(result for result in results if result is not None)

    def feedback_pending(self, after: str, limit: int) -> tuple[CommandResult, ...]:
        with self._lock:
            rows = self._db.execute(
                """SELECT value FROM repository_meta WHERE
                name GLOB 'feedback:*' AND name>? ORDER BY name LIMIT ?""",
                ("feedback:" + after, limit),
            ).fetchall()
            return tuple(result for (key,) in rows if (result := self.get(key)) is not None)

    def feedback(self, command_id: str) -> Feedback | None:
        with self._lock:
            row = self._db.execute(
                """SELECT payload FROM command_events WHERE command_id=?
                AND event_kind='FEEDBACK' ORDER BY seq DESC LIMIT 1""",
                (command_id,),
            ).fetchone()
            if not row:
                return None
            data = json.loads(row[0])
            at = data["feedback_at"]
            return Feedback(
                data["feedback_state"],
                datetime.fromisoformat(at) if at else None,
                data["feedback_value"],
                data["tolerance"],
                data.get("feedback_reason", ""),
                datetime.fromisoformat(data["feedback_deadline"])
                if data.get("feedback_deadline")
                else None,
            )

    def close_observation(self, device: str, point: str, successor: str) -> None:
        """在唯一 SQLite writer 上裁决，迟到读回不能覆盖已写入的终态。"""
        rows = self._db.execute(
            """SELECT m.value FROM repository_meta m JOIN command_events e
            ON e.command_id=m.value AND e.seq=0 WHERE m.name GLOB 'feedback:*'
            AND e.device_id=? AND e.point_id=? AND e.command_id<>?""",
            (device, point, successor),
        ).fetchall()
        for (key,) in rows:
            previous = self.get(key)
            if not previous or not previous.completed_at:
                raise RepositoryError("missing observation boundary")
            operation = previous.command.spec.operation_id
            end = previous.completed_at + self._operation_windows.get(
                operation or "", self._feedback_timeout
            )
            if previous.state != CommandState.SUCCEEDED:
                evidence = Feedback("UNAVAILABLE", reason="execution_unconfirmed")
            elif utc_now() >= end:
                evidence = Feedback("TIMEOUT", deadline=end, reason="outside_window")
            else:
                evidence = Feedback("SUPERSEDED", reason=successor)
            self._save_feedback(key, evidence)

    def append_feedback(self, command_id: str, evidence: Feedback) -> None:
        if evidence.state == "SUPERSEDED":
            raise RepositoryError("only the journal may establish supersession")
        self._save_feedback(command_id, evidence)

    def append_feedback_many(self, updates: tuple[tuple[str, Feedback], ...]) -> None:
        """每轮只提交一次，事务内重新检查同址覆盖和历史终态。"""

        def append() -> None:
            for key, decision in updates:
                if decision.state == "SUPERSEDED":
                    raise RepositoryError("only the journal may establish supersession")
                self._insert_feedback(key, decision)

        self._transaction(append)

    def _save_feedback(self, command_id: str, evidence: Feedback) -> None:
        self._transaction(lambda: self._insert_feedback(command_id, evidence))

    def _insert_feedback(self, command_id: str, evidence: Feedback) -> None:
        result = self.get(command_id)
        if (
            not result
            or not result.dispatched_at
            or not result.completed_at
            or (not result.command.spec.operation_id and not result.command.automatic_feedback)
        ):
            raise RepositoryError("feedback requires a dispatched operation")
        if (
            result.command.automatic_feedback
            and evidence.state == "CONFIRMED"
            and (
                result.state != CommandState.SUCCEEDED
                or not evidence.at
                or evidence.at < result.completed_at
            )
        ):
            raise RepositoryError("automatic feedback requires prior successful completion")

        previous = self.feedback(command_id)
        if previous and (previous.state != "PENDING" or previous == evidence):
            return
        successor = evidence.reason if evidence.state == "SUPERSEDED" else None
        if evidence.at and evidence.at <= result.dispatched_at:
            raise RepositoryError("feedback predates dispatch")
        if (
            previous
            and previous.at
            and evidence.at
            and evidence.at <= previous.at
            and evidence.state != "TIMEOUT"
        ):
            return
        if (
            not successor
            and previous
            and evidence.state == "TIMEOUT"
            and (not evidence.at or (previous.at and evidence.at <= previous.at))
        ):
            instant, value = previous.at, previous.value
        else:
            instant, value = evidence.at, evidence.value
        insert_event(
            self._db,
            {
                "command_id": command_id,
                "event_type": "FEEDBACK",
                "event_id": str(uuid4()),
                "occurred_at": utc_now().isoformat(),
                "state": result.state.value,
                "feedback_state": "SUPERSEDED" if successor else evidence.state,
                "feedback_reason": successor or evidence.reason,
                "feedback_deadline": evidence.deadline.isoformat()
                if evidence.deadline and not successor
                else None,
                "feedback_at": instant.isoformat() if instant else None,
                "feedback_value": value,
                "tolerance": evidence.tolerance,
                "device_id": result.command.spec.device_id,
                "operation_id": result.command.spec.operation_id,
            },
        )
        if evidence.state != "PENDING":
            self._db.execute(
                "DELETE FROM repository_meta WHERE name=?", ("feedback:" + command_id,)
            )

    def has_settlement(self, command_id: str) -> bool:
        with self._lock:
            return (
                self._db.execute(
                    "SELECT 1 FROM command_events WHERE event_kind='SETTLEMENT' AND command_id=?",
                    (command_id,),
                ).fetchone()
                is not None
            )

    def commit_settlement(self, device_id: str, command_ids: tuple[str, ...]) -> None:
        """原子记录逐条收敛证据和待发布审计，不覆盖历史结果。"""

        def commit() -> None:
            if not command_ids or tuple(sorted(command_ids)) != self.unknown_commands_for_device(
                device_id
            ):
                raise RepositoryError("unsettled command identities changed")
            now = utc_now().isoformat()
            for item in command_ids:
                insert_event(
                    self._db,
                    {
                        "command_id": item,
                        "device_id": device_id,
                        "event_id": str(uuid4()),
                        "occurred_at": now,
                        "event_type": "SETTLEMENT",
                        "state": "UNKNOWN",
                    },
                )
            if (
                self._db.execute(
                    "DELETE FROM recovery_blocks WHERE device_id=?", (device_id,)
                ).rowcount
                != 1
            ):
                raise RepositoryError("missing device block")

        self._transaction(commit)

    def pending_events(self, limit: int = 100) -> tuple[dict[str, Any], ...]:
        if limit <= 0:
            raise ValueError("limit must be positive")
        with self._lock:
            self._db.row_factory = sqlite3.Row
            try:
                rows = self._db.execute(
                    """SELECT e.rowid,e.payload,coalesce(m.value,0)
                       FROM command_events e LEFT JOIN repository_meta m
                       ON m.name='retry:'||json_extract(CAST(e.payload AS TEXT),'$.event_id')
                       WHERE e.published_ms IS NULL ORDER BY e.rowid LIMIT ?""",
                    (max(1, limit - 1),),
                ).fetchall()
                events = []
                for seq, payload, attempts in rows:
                    event = json.loads(payload)
                    if event["event_type"] == "SETTLEMENT":
                        event["event_type"] = "IO_SETTLED"
                    event.update(attempts=int(attempts), event_seq=seq, publish_state="PENDING")
                    events.append(event)
                remaining = max(0, limit - len(events))
                if remaining:
                    recovery = self._db.execute(
                        "SELECT decision_id AS event_id,device_id,caller_id,"
                        "request_id,revision,evidence_digest,token_id,"
                        "fencing_epoch,old_instance,new_instance,occurred_at,"
                        "publish_state,attempts FROM recovery_decisions "
                        "WHERE publish_state='PENDING' ORDER BY occurred_at LIMIT ?",
                        (remaining,),
                    ).fetchall()
                    for row in recovery:
                        event = dict(row)
                        event["event_type"] = "RECOVERY_FENCE_COMMITTED"
                        event["command_id"] = event["event_id"]
                        events.append(event)
                return tuple(events)
            finally:
                self._db.row_factory = None

    def mark_published(self, event_id: str) -> None:
        def update() -> None:
            self._db.execute(
                """UPDATE command_events SET published_ms=? WHERE
                json_extract(CAST(payload AS TEXT),'$.event_id')=? AND published_ms IS NULL""",
                (millis(utc_now().isoformat()), event_id),
            )
            self._db.execute(
                "UPDATE recovery_decisions SET publish_state='PUBLISHED',"
                "published_at=? WHERE decision_id=? AND publish_state='PENDING'",
                (utc_now().isoformat(), event_id),
            )

        self._transaction(update)

    def record_publish_failure(self, event_id: str) -> None:
        def update() -> None:
            self._db.execute(
                """INSERT INTO repository_meta(name,value)
                SELECT 'retry:'||?, '1' FROM command_events WHERE
                json_extract(CAST(payload AS TEXT),'$.event_id')=? AND published_ms IS NULL
                ON CONFLICT(name) DO UPDATE SET value=CAST(value AS INTEGER)+1""",
                (event_id, event_id),
            )
            self._db.execute(
                "UPDATE recovery_decisions SET attempts=attempts+1 WHERE decision_id=?",
                (event_id,),
            )

        self._transaction(update)

    def recover(self) -> tuple[str, ...]:
        """Finalize unfinished commands; no field I/O is ever performed."""

        def operation() -> tuple[str, ...]:
            rows = self._db.execute(
                "SELECT command_id FROM command_events WHERE event_kind='ACCEPTED' "
                "AND command_id NOT IN "
                "(SELECT command_id FROM command_events WHERE event_kind='COMPLETED') "
                "ORDER BY receive_seq"
            ).fetchall()
            recovered: list[str] = []
            for (command_id,) in rows:
                previous = self._current_state(command_id)
                # T2 may have started physical I/O before its buffered
                # EXECUTING event reached SQLite. A missing T2 is not proof
                # that the original command was never sent.
                state = CommandState.UNKNOWN
                outcome = CommandOutcome.UNKNOWN
                validate_transition(previous, state, outcome)
                insert_event(
                    self._db,
                    {
                        "event_id": str(uuid4()),
                        "command_id": command_id,
                        "event_type": "COMPLETED",
                        "occurred_at": utc_now().isoformat(),
                        "state": state.value,
                        "outcome": outcome.value,
                    },
                )
                self._db.execute(
                    "INSERT OR IGNORE INTO recovery_blocks(device_id,first_unknown_at) "
                    "SELECT device_id,? FROM command_events "
                    "WHERE command_id=? AND event_kind='ACCEPTED' AND NOT EXISTS "
                    "(SELECT 1 FROM command_events s WHERE "
                    "s.event_kind='SETTLEMENT' AND s.command_id=command_events.command_id)",
                    (utc_now().isoformat(), command_id),
                )
                recovered.append(command_id)
            return tuple(recovered)

        return self._transaction(operation)

    def cleanup(self, limit: int = 100) -> int:
        if limit <= 0:
            raise ValueError("limit must be positive")
        cutoff = millis((utc_now() - timedelta(seconds=self._retention)).isoformat())

        def purge() -> int:
            rows = self._db.execute(
                """SELECT a.caller_id,a.request_id
                   FROM command_events AS a
                   WHERE a.event_kind='ACCEPTED'
                   GROUP BY a.caller_id,a.request_id
                   HAVING COUNT(*) = SUM(
                       CASE WHEN EXISTS (
                           SELECT 1 FROM command_events AS t
                           WHERE t.command_id=a.command_id
                             AND t.event_kind='COMPLETED'
                             AND t.at_ms<=?
                             AND (t.state <> 'UNKNOWN' OR EXISTS (
                                 SELECT 1 FROM command_events s WHERE s.event_kind='SETTLEMENT'
                                 AND s.command_id=t.command_id AND s.published_ms IS NOT NULL
                             ))
                       ) AND NOT EXISTS (
                           SELECT 1 FROM command_events AS e
                           WHERE e.command_id=a.command_id
                             AND e.published_ms IS NULL
                       ) AND NOT EXISTS (
                           SELECT 1 FROM repository_meta WHERE name='feedback:'||a.command_id
                       ) THEN 1 ELSE 0 END
                   )
                   AND MAX(a.at_ms)<=?
                   ORDER BY MIN(a.rowid) LIMIT ?""",
                (cutoff, cutoff, limit),
            ).fetchall()
            deleted = 0
            for caller_id, request_id in rows:
                command_rows = self._db.execute(
                    "SELECT command_id FROM command_events "
                    "WHERE request_id=? AND caller_id=? AND event_kind='ACCEPTED'",
                    (request_id, caller_id),
                ).fetchall()
                for (command_id,) in command_rows:
                    self._db.execute(
                        """DELETE FROM repository_meta WHERE name IN (
                    SELECT 'retry:'||json_extract(CAST(payload AS TEXT),'$.event_id')
                    FROM command_events WHERE command_id=?)""",
                        (command_id,),
                    )
                    self._db.execute(
                        "DELETE FROM command_events WHERE command_id=?",
                        (command_id,),
                    )
                    deleted += 1
            return deleted

        return self._transaction(purge)
