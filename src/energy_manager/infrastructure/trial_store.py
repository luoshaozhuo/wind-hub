"""Durable trial state and history. One process owns the ledger, one thread writes."""

from __future__ import annotations

import asyncio
import fcntl
import hashlib
import json
import secrets
import sqlite3
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, TypeVar, cast
from uuid import uuid4

from google.protobuf.message import Message

from contracts import energy_manager_config_pb2 as cfg
from contracts import energy_manager_pb2 as em
from energy_manager.infrastructure.cycle_history import Outcome, Summary, persist, prune
from energy_manager.infrastructure.runtime_schema import initialize

_T = TypeVar("_T")
_TERMINAL = {"COMPLETED", "ABORTED", "UNRESOLVED"}
_NEXT = {
    "WAITING": {"APPLYING", "STOPPING"},
    "APPLYING": {"RECOVERING", "STOPPING"},
    "RECOVERING": {"COMPLETED", "WAITING", "STOPPING"},
    "STOPPING": {"ABORTED", "UNRESOLVED"},
    "UNRESOLVED": {"ABORTED"},
}


def _now() -> int:
    return time.time_ns() // 1000000


def _wire(message: Message) -> bytes:
    return message.SerializeToString(deterministic=True)


def _digest(request: Message) -> str:
    return hashlib.sha256(_wire(request)).hexdigest()


class TrialStore:
    def __init__(self, path: Path, farm: str) -> None:
        self.path = path
        self.farm = farm
        self._thread = ThreadPoolExecutor(max_workers=1, thread_name_prefix="em-trial")
        self._db: sqlite3.Connection
        self._gate = asyncio.Semaphore(32)
        self._queued = 0
        self._maintenance = 0.0
        self._closing = False

    def archive(
        self,
        rows: tuple[Summary, ...],
        results: tuple[Outcome, ...],
        report: Callable[[str, Exception], None],
    ) -> None:
        """只排队不可变快照。与试验事务同线程串行，录入失败不阻塞控制。"""
        if self._closing:
            return
        due = time.monotonic() >= self._maintenance
        if not (rows or results or due):
            return
        if self._queued >= 32:
            report("cycle_archive", RuntimeError("cycle archive full"))
            return

        def write() -> None:
            persist(self._db, rows, results)
            if due:
                with self._db:
                    prune(self._db, _now())

        def finished(task: asyncio.Future[None]) -> None:
            self._queued -= 1
            try:
                task.result()
            except Exception as exc:
                report("cycle_archive", exc)

        task = asyncio.get_running_loop().run_in_executor(self._thread, write)
        self._queued += 1
        if due:
            self._maintenance = time.monotonic() + 10
        task.add_done_callback(finished)

    async def call(self, method: Callable[..., _T], *args: Any) -> _T:
        if self._gate.locked():
            raise RuntimeError("trial journal busy")
        async with self._gate:
            return await asyncio.get_running_loop().run_in_executor(self._thread, method, *args)

    def open(self) -> None:
        self.path.parent.mkdir(exist_ok=True, parents=True)
        self._lock = self.path.with_suffix(".lock").open("a+b")
        try:
            fcntl.flock(self._lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self._db = sqlite3.connect(self.path, timeout=1)
            self._db.row_factory = sqlite3.Row
            self._db.execute("PRAGMA journal_mode=WAL")
            self._db.execute("PRAGMA synchronous=FULL")
            initialize(self._db)
            self._db.execute(
                "CREATE INDEX IF NOT EXISTS trial_start ON em_trial(farm_id,start_ms DESC,id)"
            )
            self._db.execute(
                "CREATE INDEX IF NOT EXISTS trial_cursor_expiry ON em_receipt(method,at_ms)"
            )
            self._db.execute(
                "CREATE INDEX IF NOT EXISTS trial_pending ON em_trial(farm_id) "
                "WHERE end_ms IS NULL OR phase='UNRESOLVED'"
            )
            with self._db:
                for row in self._db.execute(
                    "SELECT * FROM em_trial WHERE end_ms IS NULL"
                ).fetchall():
                    status = self._status(row)
                    if status.phase != "STOPPING":
                        self.transition(status.trial_id, "STOPPING", "PROCESS_RESTART")
                    self.transition(status.trial_id, "UNRESOLVED", "RECOVERY_CHECK_REQUIRED")
        except BaseException:
            if hasattr(self, "_db"):
                self._db.close()
            self._lock.close()
            raise

    async def close(self) -> None:
        self._closing = True
        try:
            await asyncio.get_running_loop().run_in_executor(self._thread, self._db.close)
        finally:
            self._thread.shutdown()
            self._lock.close()

    def _farm(self, farm: str) -> None:
        if not farm or farm != self.farm:
            raise PermissionError("trial farm mismatch")

    def _row(self, ident: str) -> sqlite3.Row:
        row = self._db.execute(
            "SELECT * FROM em_trial WHERE farm_id=? AND id=?", (self.farm, ident)
        ).fetchone()
        if not row:
            raise KeyError(ident)
        return cast(sqlite3.Row, row)

    @staticmethod
    def _status(row: sqlite3.Row) -> em.TrialStatus:
        details = json.loads(row["recovery"])
        result = em.TrialStatus(
            trial_id=row["id"],
            start_request_id=row["request_id"],
            phase=row["phase"],
            plan_id=cfg.TrialPlan.FromString(row["plan"]).plan_id,
            config_hash=row["config_hash"],
            reason=details["reason"],
            round_index=details["round"],
            cycle_ids=details["cycles"],
            recovery_state=details["state"],
        )
        result.changed_at.FromMilliseconds(details["changed"])
        return result

    @staticmethod
    def _details(status: em.TrialStatus) -> str:
        return json.dumps(
            {
                "reason": status.reason,
                "state": status.recovery_state,
                "round": status.round_index,
                "cycles": list(status.cycle_ids),
                "changed": status.changed_at.ToMilliseconds(),
            }
        )

    def get(self, request: em.TrialLookup) -> em.TrialStatus:
        self._farm(request.farm_id)
        if request.trial_id.strip():
            return self._status(self._row(request.trial_id))
        if not request.start_request_id.strip():
            raise ValueError("trial lookup key required")
        row = self._db.execute(
            "SELECT * FROM em_trial WHERE farm_id=? AND request_id=?",
            (self.farm, request.start_request_id),
        ).fetchone()
        if not row:
            raise KeyError(request.start_request_id)
        return self._status(row)

    def replay(self, actor: str, method: str, key: str, digest: str) -> em.TrialStatus | None:
        if not key.strip() or not actor.strip():
            raise ValueError("actor and request id required")
        row = self._db.execute(
            "SELECT digest,reply FROM em_receipt WHERE actor=? AND method=? AND request_id=?",
            (actor, method, key),
        ).fetchone()
        if not row:
            return None
        if row[0] != digest:
            raise FileExistsError("trial request conflict")
        return em.TrialStatus.FromString(row[1])

    def _receipt(
        self, actor: str, method: str, key: str, digest: str, status: em.TrialStatus
    ) -> None:
        self._db.execute(
            "INSERT INTO em_receipt VALUES(?,?,?,?,?,?,?)",
            (actor, method, key, digest, status.trial_id, _wire(status), _now()),
        )

    def pending(self) -> tuple[em.TrialStatus, cfg.TrialPlan] | None:
        row = self._db.execute(
            "SELECT * FROM em_trial WHERE end_ms IS NULL OR phase='UNRESOLVED'"
        ).fetchone()
        if not row:
            return None
        self._farm(row["farm_id"])
        return self._status(row), cfg.TrialPlan.FromString(row["plan"])

    def record_dispatch(
        self,
        status: em.TrialStatus,
        instance: str,
        cycle: str,
        request: str,
        values: dict[str, float],
    ) -> None:
        with self._db:
            if self._status(self._row(status.trial_id)).phase != status.phase:
                raise RuntimeError("stale trial dispatch")
            self._db.executemany(
                """INSERT INTO em_cycle VALUES(?,?,?,?,?,?,?,?,NULL,?,NULL)""",
                [
                    (
                        instance,
                        cycle,
                        d,
                        status.trial_id,
                        status.round_index,
                        _now(),
                        status.config_hash,
                        request,
                        json.dumps({"phase": status.phase, "setpoint": v}, allow_nan=False),
                    )
                    for d, v in values.items()
                ],
            )
            if cycle not in status.cycle_ids:
                updated = em.TrialStatus()
                updated.CopyFrom(status)
                updated.cycle_ids.append(cycle)
                self._db.execute(
                    "UPDATE em_trial SET recovery=? WHERE id=?",
                    (self._details(updated), status.trial_id),
                )
                self._db.execute(
                    "UPDATE em_round SET status=? WHERE trial_id=? AND round_no=?",
                    (_wire(updated), status.trial_id, status.round_index),
                )

    def last_dispatch(self, status: em.TrialStatus) -> tuple[str, str, dict[str, str]]:
        """按冻结轮次的最后一个周期恢复原请求，不创建新的控制意图。"""
        rows = self._db.execute(
            """SELECT device_id,request_id,decision,feedback,config_hash FROM em_cycle
               WHERE trial_id=? AND round_no=? AND cycle_id=?""",
            (status.trial_id, status.round_index, status.cycle_ids[-1]),
        ).fetchall()
        if not rows:
            return "", "", {}
        identities = {
            (r["request_id"], json.loads(r["decision"])["phase"], r["config_hash"]) for r in rows
        }
        if len(identities) != 1 or rows[0]["config_hash"] != status.config_hash:
            raise RuntimeError("inconsistent frozen trial command generation")
        request, phase, _ = identities.pop()
        evidence = {r["device_id"]: r["feedback"] for r in rows if r["feedback"]}
        return request, phase, evidence

    def record_result(self, request: str, results: dict[str, tuple[str, str]]) -> None:
        with self._db:
            for device, (command, evidence) in results.items():
                if (
                    self._db.execute(
                        """UPDATE em_cycle SET command_id=?,feedback=?
                   WHERE request_id=? AND device_id=?""",
                        (command, evidence, request, device),
                    ).rowcount
                    != 1
                ):
                    raise RuntimeError("trial execution identity mismatch")

    def start(
        self,
        actor: str,
        request: em.TrialStart,
        plan: cfg.TrialPlan | None,
        revision: str,
        ready: bool,
    ) -> em.TrialStatus:
        self._farm(request.farm_id)
        devices = sorted(set(request.confirmed_device_ids))
        normalized = em.TrialStart()
        normalized.CopyFrom(request)
        normalized.confirmed_device_ids[:] = devices
        digest = _digest(normalized)
        with self._db:
            old = self.replay(actor, "StartTrial", request.request_id, digest)
            if old:
                return old
            if (
                not request.plan_id.strip()
                or not request.HasField("expires_at")
                or not request.config_hash
            ):
                raise ValueError("incomplete trial start")
            if (
                plan is None
                or not plan.enabled
                or plan.plan_id != request.plan_id
                or sorted(plan.device_ids) != devices
            ):
                raise ValueError("trial plan or confirmed group mismatch")
            now = _now()
            if (
                not ready
                or revision != request.config_hash
                or request.expires_at.ToMilliseconds() <= now
            ):
                raise RuntimeError("trial preconditions unavailable")
            if self._db.execute(
                "SELECT 1 FROM em_trial WHERE end_ms IS NULL OR phase='UNRESOLVED'"
            ).fetchone():
                raise RuntimeError("trial already active or unresolved")
            status = em.TrialStatus(
                trial_id=uuid4().hex,
                start_request_id=request.request_id,
                plan_id=plan.plan_id,
                config_hash=revision,
                phase="WAITING",
                recovery_state="PENDING",
            )
            status.changed_at.FromMilliseconds(now)
            self._db.execute(
                "INSERT INTO em_trial VALUES(?,?,?,?,?,?,?,?,?,NULL,?)",
                (
                    status.trial_id,
                    self.farm,
                    actor,
                    request.request_id,
                    digest,
                    _wire(plan),
                    revision,
                    status.phase,
                    now,
                    self._details(status),
                ),
            )
            self._receipt(actor, "StartTrial", request.request_id, digest, status)
            return status

    def abort(self, actor: str, request: em.TrialAbort) -> em.TrialStatus:
        self._farm(request.farm_id)
        if not request.reason.strip() or not request.trial_id.strip():
            raise ValueError("trial and abort reason required")
        digest = _digest(request)
        with self._db:
            old = self.replay(actor, "AbortTrial", request.request_id, digest)
            if old:
                return old
            status = self._status(self._row(request.trial_id))
            if status.phase not in _TERMINAL | {"STOPPING"}:
                status = self._change(status, "STOPPING", request.reason)
            self._receipt(actor, "AbortTrial", request.request_id, digest, status)
            return status

    def transition(
        self, ident: str, phase: str, reason: str = "", entry: bytes = b"", cycle: str = ""
    ) -> em.TrialStatus:
        with self._db:
            return self._change(self._status(self._row(ident)), phase, reason, entry, cycle)

    def _change(
        self, status: em.TrialStatus, phase: str, reason: str, entry: bytes = b"", cycle: str = ""
    ) -> em.TrialStatus:
        if phase not in _NEXT.get(status.phase, set()):
            raise RuntimeError("invalid trial transition")
        now = _now()
        status.phase = phase
        status.reason = reason or status.reason
        status.changed_at.FromMilliseconds(now)
        status.recovery_state = (
            "UNKNOWN"
            if phase == "UNRESOLVED"
            else ("VERIFIED" if phase in {"ABORTED", "COMPLETED"} else "PENDING")
        )
        if phase == "APPLYING":
            plan = cfg.TrialPlan.FromString(self._row(status.trial_id)["plan"])
            index, repeat = divmod(status.round_index, plan.repeats)
            if index >= len(plan.cases) or not entry or not cycle:
                raise ValueError("missing round intent or evidence")
            status.round_index += 1
            status.cycle_ids[:] = [cycle]
            self._db.execute(
                "INSERT INTO em_round VALUES(?,?,?,?,?,?,?,NULL,NULL,?,?)",
                (
                    status.trial_id,
                    status.round_index,
                    index + 1,
                    repeat + 1,
                    _wire(plan.cases[index]),
                    entry,
                    now,
                    phase,
                    _wire(status),
                ),
            )
        elif status.round_index:
            closed = phase in _TERMINAL | {"WAITING"}
            snapshot = em.TrialStatus()
            snapshot.CopyFrom(status)
            if phase == "WAITING":
                snapshot.phase = "COMPLETED"
                snapshot.recovery_state = "VERIFIED"
            self._db.execute(
                """UPDATE em_round SET state=?,reason=?,end_ms=?,status=?
                WHERE trial_id=? AND round_no=? AND (end_ms IS NULL OR state='UNRESOLVED')""",
                (
                    snapshot.phase,
                    reason,
                    now if closed else None,
                    _wire(snapshot),
                    status.trial_id,
                    status.round_index,
                ),
            )
        if phase == "WAITING":
            status.ClearField("cycle_ids")
        if phase == "ABORTED" and not status.round_index:
            status.recovery_state = "NOT_REQUIRED"
        self._db.execute(
            "UPDATE em_trial SET phase=?,end_ms=?,recovery=? WHERE id=?",
            (phase, now if phase in _TERMINAL else None, self._details(status), status.trial_id),
        )
        return status

    def page(self, actor: str, request: em.TrialPageRequest) -> em.TrialPage:
        self._farm(request.farm_id)
        size = request.page_size
        if not 1 <= size <= 200 or (request.HasField("trial_id") and not request.trial_id.strip()):
            raise ValueError("invalid page selection")
        normalized = em.TrialPageRequest()
        normalized.CopyFrom(request)
        normalized.ClearField("cursor")
        digest = _digest(normalized)
        now = _now()
        with self._db:
            if request.cursor:
                saved = self._db.execute(
                    """SELECT reply FROM em_receipt WHERE actor=? AND method='ListTrialRounds'
                    AND request_id=? AND digest=? AND at_ms>=?""",
                    (actor, request.cursor, digest, now - 900_000),
                ).fetchone()
                if not saved:
                    raise ValueError("invalid or expired trial cursor")
                try:
                    snapshot = json.loads(saved[0])
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    raise ValueError("expired trial cursor") from exc
            else:
                # 已关闭的轮次不可变。冻结唯一活动项和插入水位，避免复制全部历史。
                self._db.execute(
                    """DELETE FROM em_receipt WHERE rowid IN (
                    SELECT rowid FROM em_receipt WHERE method='ListTrialRounds'
                    AND at_ms<? LIMIT 64)""",
                    (now - 900_000,),
                )
                snapshot = self._freeze(request.trial_id)
            page = em.TrialPage()
            if request.trial_id:
                plan = cfg.TrialPlan.FromString(self._row(request.trial_id)["plan"])
                rows = self._db.execute(
                    """SELECT * FROM em_round WHERE trial_id=? AND round_no>? AND round_no<=?
                    ORDER BY round_no LIMIT ?""",
                    (request.trial_id, snapshot["after"], snapshot["limit"], size + 1),
                ).fetchall()
                for row in rows[:size]:
                    frozen = row["round_no"] == snapshot["active"]
                    status = em.TrialStatus.FromString(
                        bytes.fromhex(snapshot["status"]) if frozen else row["status"]
                    )
                    detail = page.rounds.add(
                        status=status,
                        case_no=row["case_no"],
                        repeat_no=row["repeat_no"],
                        device_ids=plan.device_ids,
                        cycle_ids=status.cycle_ids,
                    )
                    if row["start_ms"] is not None:
                        detail.started_at.FromMilliseconds(row["start_ms"])
                    end = snapshot["end"] if frozen else row["end_ms"]
                    if end is not None:
                        detail.ended_at.FromMilliseconds(end)
                    snapshot["after"] = row["round_no"]
            else:
                rows = self._db.execute(
                    """SELECT * FROM em_trial WHERE farm_id=? AND rowid<=?
                    AND start_ms<=? AND (start_ms<? OR id>?)
                    ORDER BY start_ms DESC,id LIMIT ?""",
                    (
                        self.farm,
                        snapshot["limit"],
                        snapshot["time"],
                        snapshot["time"],
                        snapshot["after"],
                        size + 1,
                    ),
                ).fetchall()
                for row in rows[:size]:
                    if row["id"] == snapshot["active"]:
                        page.trials.append(
                            em.TrialStatus.FromString(bytes.fromhex(snapshot["status"]))
                        )
                    else:
                        page.trials.append(self._status(row))
                    snapshot["time"], snapshot["after"] = row["start_ms"], row["id"]
            if len(rows) > size:
                page.next_cursor = secrets.token_urlsafe(32)
                self._db.execute(
                    """INSERT INTO em_receipt VALUES
                    (?,'ListTrialRounds',?,?,NULL,?,?)""",
                    (actor, page.next_cursor, digest, json.dumps(snapshot).encode(), now),
                )
            return page

    def _freeze(self, trial: str) -> dict[str, Any]:
        """记录本次查询开始时仍可能发生变化的唯一试验或末轮。"""
        if trial:
            self._row(trial)
            last = self._db.execute(
                "SELECT round_no,status,end_ms FROM em_round WHERE trial_id=? "
                "ORDER BY round_no DESC LIMIT 1",
                (trial,),
            ).fetchone()
            return {
                "limit": last[0] if last else 0,
                "active": last[0] if last else None,
                "status": last[1].hex() if last else "",
                "end": last[2] if last else None,
                "after": 0,
            }
        latest = self._db.execute("SELECT coalesce(max(rowid),0) FROM em_trial").fetchone()[0]
        pending = self.pending()
        return {
            "limit": latest,
            "time": 2**63 - 1,
            "after": "",
            "active": pending[0].trial_id if pending else None,
            "status": _wire(pending[0]).hex() if pending else "",
        }
