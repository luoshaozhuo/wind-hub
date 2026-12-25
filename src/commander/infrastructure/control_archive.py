"""Read committed dispatch and feedback events without taking the command writer lock."""

from __future__ import annotations

import asyncio
import json
import logging
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

from commander.infrastructure.runtime_config import CommanderPlan
from core.infrastructure.control_archive import ControlArchive

_LOG = logging.getLogger(__name__)


def _read(path: Path, after: int) -> list[tuple[int, bytes, bytes]]:
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=1)) as db:
        return db.execute(
            """SELECT e.rowid, a.payload, e.payload FROM command_events e
            JOIN command_events a ON a.command_id=e.command_id AND a.seq=0
            WHERE e.rowid>? AND e.event_kind IN ('ACCEPTED','EXECUTING','COMPLETED','FEEDBACK')
            ORDER BY e.rowid LIMIT 128""",
            (after,),
        ).fetchall()


def _watermark(path: Path) -> int:
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=1)) as db:
        return int(db.execute("SELECT COALESCE(MAX(rowid),0) FROM command_events").fetchone()[0])


async def start_archive(
    plan: CommanderPlan, instance: str, finish: asyncio.Event
) -> asyncio.Task[None]:
    """Start a distinct production epoch and report the prior journal boundary."""
    path = Path(dict(plan.settings)["sqlite_path"])
    units = {
        (route.device_id, point.point_name): point.business_unit
        for route in plan.routes
        for point in route.points
    }
    sink = ControlArchive("COMMANDER", plan.farm_id)
    sink.instance = instance
    cursor = await asyncio.to_thread(_watermark, path)
    if cursor:
        _LOG.warning("Control archive restart boundary journal_row=%d", cursor)
    sink.start()
    return asyncio.create_task(_follow(sink, path, units, cursor, finish))


async def _follow(
    sink: ControlArchive,
    path: Path,
    units: dict[tuple[str, str], str],
    cursor: int,
    finish: asyncio.Event,
) -> None:
    try:
        while True:
            # 结束信号可能在 SQL 查询期间到达，此时必须另读一次。
            final_read = finish.is_set()
            try:
                rows = await asyncio.to_thread(_read, path, cursor)
            except sqlite3.Error as exc:
                if final_read:
                    raise RuntimeError("Commander archive final read failed") from exc
                _LOG.exception("Control archive journal read failed")
                await asyncio.sleep(1)
                continue
            for sequence, raw, payload in rows:
                cursor = sequence
                initial, event = json.loads(raw), json.loads(payload)
                node = {"ACCEPTED": "T20", "EXECUTING": "T21", "COMPLETED": "T24"}.get(
                    event["event_type"]
                )
                if node:
                    stamp = datetime.fromisoformat(event["occurred_at"])
                    at = int(stamp.timestamp()) * 10**9 + stamp.microsecond * 1000
                    sink.timing(
                        device=initial["device_id"],
                        signal=node,
                        at=at,
                        revision=initial["config_reference"],
                        request=initial["request_id"],
                        command=initial["command_id"],
                        detail={node: str(at), "state": event["state"]},
                        abnormal=event["state"] == "UNKNOWN",
                    )
                    if node != "T24":
                        continue
                feedback = event["event_type"] == "FEEDBACK"
                if feedback:
                    # 过程观测保留在命令日志，归因只接收一次终态反馈。
                    if event["feedback_state"] == "PENDING":
                        continue
                    instant = event.get("feedback_at")
                    value = event.get("feedback_value")
                else:
                    instant = json.loads(event.get("detail_json") or "{}").get("dispatched_at")
                    value = json.loads(initial["requested_value"])
                decision = feedback and not instant and value is None
                if decision:
                    # 无量测时保留判定事件。不得用目标值冒充反馈或生成 T25。
                    instant = event["occurred_at"]
                    value = event.get("feedback_reason") or event["feedback_state"]
                if not instant or value is None:
                    continue
                device, point = initial["device_id"], initial["point_id"]
                stamp = datetime.fromisoformat(instant)
                if feedback and not decision:
                    observed = int(stamp.timestamp()) * 10**9 + stamp.microsecond * 1000
                    sink.timing(
                        device=device,
                        signal="feedback",
                        at=observed,
                        revision=initial["config_reference"],
                        request=initial["request_id"],
                        command=initial["command_id"],
                        detail={
                            "T25": str(observed),
                            "state": event["feedback_state"],
                            "value": value,
                        },
                    )
                sink.offer(
                    device=device,
                    stage="feedback" if feedback else "dispatch",
                    signal=point,
                    value=value,
                    unit="" if decision else units.get((device, point), ""),
                    revision=initial["config_reference"],
                    request=initial["request_id"],
                    command=initial["command_id"],
                    source_ns=int(stamp.timestamp()) * 10**9 + stamp.microsecond * 1000,
                    quality="GOOD"
                    if not feedback or event["feedback_state"] == "CONFIRMED"
                    else event["feedback_state"],
                )
            if final_read and len(rows) < 128:
                break
            await asyncio.sleep(0 if finish.is_set() or len(rows) == 128 else 0.1)
    finally:
        await sink.close()
