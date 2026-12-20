"""监控样本、告警、故障与停机区间在同一业务事务提交。"""

import json
import sqlite3
from pathlib import Path
from typing import Any

from web_server.domain.exceptions import Reason, RejectedError
from web_server.domain.services.monitoring import InvalidConditionError, apply_states
from web_server.infrastructure.persistence import alarms as alarm_store
from web_server.infrastructure.persistence.store import encode, now


def persist(
    connection: sqlite3.Connection,
    artifact_dir: Path,
    farm: str,
    plan: dict[str, Any],
    observations: dict[str, Any],
    config: dict[str, Any],
    *,
    replay: bool = False,
) -> int:
    at = now()
    with connection as db:
        live = {item["id"]: item for item in plan["alarms"]}
        for alarm in db.execute(
            "SELECT * FROM alarm WHERE farm_id=? AND end_ms IS NULL", (farm,)
        ).fetchall():
            old = json.loads(alarm["rule_snapshot"])
            rule = live.get(alarm["rule_id"])
            if not rule or old["revision"] != rule["revision"]:
                boundary = int(old.get("to_ms") or at)
                retired = max(alarm["start_ms"], min(at, boundary))
                db.execute(
                    "UPDATE alarm SET end_ms=?,close_reason='retired',version=version+1 WHERE id=?",
                    (retired, alarm["id"]),
                )
                db.execute("UPDATE fault SET end_ms=? WHERE alarm_id=?", (retired, alarm["id"]))
                db.execute(
                    "INSERT INTO transition VALUES(?,2,?,'retire',?,?)",
                    (alarm["id"], retired, str(retired), encode({"version": plan["version"]})),
                )
                db.execute(
                    "DELETE FROM monitor_cursor WHERE source='alarm' AND farm_id=? "
                    "AND device_id=? AND rule_id=?",
                    (farm, alarm["device_id"], alarm["rule_id"]),
                )
        for device, data in observations.items():
            source = max(t for _, _, t in data.values())
            signals = {k: v for k, (_, v, _) in data.items()}
            values = {role: v for role, v, _ in data.values()}
            db.execute(
                "INSERT OR IGNORE INTO monitor_sample VALUES(?,?,?,?,?,?)",
                (farm, device, source, plan["version"], encode(signals), encode(values)),
            )
            stamps = {k: t for k, (_, _, t) in data.items()}
            model = plan["devices"][device]["model_id"]
            for rule in plan["alarms"]:
                if rule["scope"] == "device" and rule["object_id"] != device:
                    continue
                if rule["scope"] == "model" and rule["object_id"] != model:
                    continue
                inputs = [*rule["inputs"], *rule["spec"]["children"]]
                if not inputs or not all(k in stamps for k in inputs):
                    continue
                instant = min(stamps[k] for k in inputs)
                if instant < int(rule["from_ms"]) or (
                    rule.get("to_ms") and instant >= int(rule["to_ms"])
                ):
                    continue
                alarm_store.evaluate(
                    db,
                    farm,
                    device,
                    rule,
                    instant,
                    signals,
                    config.get("max_gap_ms", 3000),
                    replay=replay,
                )
                if (
                    rule["spec"]["maintenance_role"]
                    and signals.get(rule["spec"]["maintenance_role"]) != 0
                ):
                    continue
                signals[rule["id"]] = bool(
                    db.execute(
                        "SELECT 1 FROM alarm WHERE farm_id=? AND "
                        "device_id=? AND rule_id=? AND end_ms IS NULL",
                        (farm, device, rule["id"]),
                    ).fetchone()
                )
                stamps[rule["id"]] = instant
            axes = {
                k: values[k]
                for k in ("running", "gridConnected", "localControl", "ready")
                if k in values
            }
            try:
                apply_states(plan["states"], device, model, data, stamps, signals, axes)
            except InvalidConditionError as exc:
                raise RejectedError(Reason.PRECONDITION, "参数无效") from exc
            for axis in axes:
                previous = db.execute(
                    "SELECT * FROM device_interval WHERE farm_id=? AND device_id=? "
                    "AND axis=? AND end_ms IS NULL",
                    (farm, device, axis),
                ).fetchone()
                current = str(axes[axis])
                if previous and (previous["state"] == current or source <= previous["start_ms"]):
                    continue
                db.execute(
                    "UPDATE device_interval SET end_ms=? WHERE farm_id=? AND device_id=? "
                    "AND axis=? AND end_ms IS NULL",
                    (source, farm, device, axis),
                )
                db.execute(
                    "INSERT INTO device_interval VALUES(?,?,?,?,?,NULL,?)",
                    (farm, device, axis, source, current, plan["version"]),
                )
                if axis == "running" and axis in values:
                    db.execute(
                        "UPDATE downtime SET end_ms=? WHERE farm_id=? "
                        "AND device_id=? AND end_ms IS NULL",
                        (source, farm, device),
                    )
                    if not values[axis]:
                        fault = db.execute(
                            "SELECT id,vendor_code FROM fault WHERE farm_id=? AND device_id=? "
                            "AND end_ms IS NULL AND start_ms<=? ORDER BY start_ms DESC,id LIMIT 1",
                            (farm, device, source),
                        ).fetchone()
                        db.execute(
                            "INSERT INTO downtime VALUES(hex(randomblob(16)),?,?,?,NULL,?,?)",
                            (farm, device, source, *(fault or (None, "running=false"))),
                        )
        if not replay:
            alarm_store.freeze(db, artifact_dir, farm, at)
            db.execute("DELETE FROM monitor_sample WHERE farm=? AND at<?", (farm, at - 86400000))
    return at
