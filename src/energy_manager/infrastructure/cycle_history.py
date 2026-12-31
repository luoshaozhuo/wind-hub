"""普通控制周期的异步归档与试验关联保留。"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass

_DAY = 86_400_000


@dataclass(frozen=True, slots=True)
class Summary:
    instance: str
    cycle: str
    device: str
    sampled_ms: int
    revision: str
    request: str
    axis: str
    target: float | None
    reason: str


@dataclass(frozen=True, slots=True)
class Outcome:
    cycle: str
    device: str
    request: str
    command: str
    state: str
    outcome: str
    settled: bool


def persist(
    db: sqlite3.Connection, rows: tuple[Summary, ...], results: tuple[Outcome, ...]
) -> None:
    """按原周期、设备及请求关联，迟到的非终态不能覆盖已核实结果。"""
    with db:
        db.executemany(
            """INSERT INTO em_cycle(instance,cycle_id,device_id,at_ms,
              config_hash,request_id,decision)
            VALUES(?,?,?,?,?,?,?)""",
            (
                (
                    r.instance,
                    r.cycle,
                    r.device,
                    r.sampled_ms,
                    r.revision,
                    r.request or None,
                    json.dumps(
                        {"axis": r.axis, "target": r.target, "reason": r.reason}, allow_nan=False
                    ),
                )
                for r in rows
            ),
        )
        for result in results:
            detail = json.dumps(
                {
                    "state": result.state,
                    "outcome": result.outcome,
                    "pending": not result.settled
                    or result.outcome not in {"CONFIRMED_SUCCESS", "CONFIRMED_FAILURE", "NOT_SENT"},
                }
            )
            db.execute(
                """UPDATE em_cycle SET command_id=?, feedback=?
              WHERE request_id=? AND cycle_id=? AND device_id=? AND trial_id IS NULL
              AND (feedback IS NULL OR json_extract(feedback,'$.pending')=1)""",
                (result.command, detail, result.request, result.cycle, result.device),
            )


def prune(db: sqlite3.Connection, now_ms: int) -> None:
    """同实例、同周期内任一关联未到期或责任未决，整组保留。调用方持有事务。"""
    cutoff = now_ms - 365 * _DAY
    db.execute(
        """DELETE FROM em_cycle WHERE rowid IN (
        SELECT c.rowid FROM em_cycle c WHERE c.at_ms<=?
        AND NOT EXISTS (
          SELECT 1 FROM em_cycle x LEFT JOIN em_trial t ON t.id=x.trial_id
          WHERE x.instance=c.instance AND x.cycle_id=c.cycle_id AND (
            (x.trial_id IS NULL AND x.at_ms>?) OR
            (x.trial_id IS NOT NULL AND (t.end_ms IS NULL OR t.end_ms>?
               OR t.phase NOT IN ('COMPLETED','ABORTED'))) OR
            (x.request_id IS NOT NULL AND (x.feedback IS NULL OR
              CASE WHEN json_valid(x.feedback) THEN
                coalesce(json_extract(x.feedback,'$.pending'),0) OR
                coalesce(json_extract(x.feedback,'$.verified'),1)=0
              ELSE 1 END))
          ))
        ORDER BY c.at_ms LIMIT 4096)""",
        (now_ms - 30 * _DAY, now_ms - 30 * _DAY, cutoff),
    )
    for row in db.execute(
        """SELECT id FROM em_trial t WHERE end_ms<=?
            AND phase IN ('COMPLETED','ABORTED')
            AND NOT EXISTS(SELECT 1 FROM em_cycle WHERE trial_id=t.id)
            ORDER BY end_ms LIMIT 32""",
        (cutoff,),
    ).fetchall():
        db.execute("DELETE FROM em_receipt WHERE trial_id=?", (row[0],))
        db.execute("DELETE FROM em_round WHERE trial_id=?", (row[0],))
        db.execute("DELETE FROM em_trial WHERE id=?", (row[0],))
