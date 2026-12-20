"""告警、故障及录波存储。"""

import csv
import json
import secrets
import sqlite3
from pathlib import Path
from typing import Any

from web_server.infrastructure.persistence.store import digest, encode, require, stamp


def evaluate(
    db: sqlite3.Connection,
    farm: str,
    device: str,
    policy: dict[str, Any],
    at: int,
    values: dict[str, Any],
    max_gap: int,
    *,
    replay: bool = False,
) -> None:
    rule = policy["id"]
    spec = policy["spec"]
    key = (farm, device, rule)
    previous = db.execute(
        "SELECT watermark_ms,state FROM monitor_cursor WHERE farm_id=? "
        "AND source='alarm' AND device_id=? AND rule_id=?",
        key,
    ).fetchone()
    if previous and previous[0] >= at:
        return
    state = json.loads(previous[1]) if previous else {}
    if previous and at - previous[0] > max_gap:
        db.execute(
            "INSERT INTO quality_event VALUES(?,?,?,?,?,?,?,?)",
            (secrets.token_hex(16), farm, device, rule, previous[0], at, "gap", encode({})),
        )
        state.clear()
    opened = db.execute(
        "SELECT * FROM alarm WHERE farm_id=? AND device_id=? AND rule_id=? " "AND end_ms IS NULL",
        key,
    ).fetchone()
    need = [*policy["inputs"], *spec.get("children", [])]
    readings = [values.get(k) for k in need]
    if spec.get("maintenance_role") and (
        values.get(spec["maintenance_role"]) is not False
        and values.get(spec["maintenance_role"]) != 0
    ):
        readings = []
    if not readings or any(v is None for v in readings):
        state.clear()
    else:
        delta = spec.get("hysteresis", 0) if opened else 0

        def abnormal(value: Any) -> bool:
            if type(value) is bool:
                return value
            if int(spec.get("mask", 0)):
                return bool(int(value) & int(spec["mask"]))
            if "low" in spec or "high" in spec:
                return ("low" in spec and value < spec["low"] + delta) or (
                    "high" in spec and value > spec["high"] - delta
                )
            return bool(value)

        logic = spec.get("logic", "").lower()
        require(logic in {"", "and", "or", "all", "any", "not"}, 412, "未知告警逻辑")
        combine = all if logic in {"and", "all"} else any
        active = combine(abnormal(value) for value in readings)
        if logic == "not":
            require(len(readings) == 1, 412)
            active = not active
        if active == bool(opened):
            state.clear()
        else:
            since = state.setdefault("since", at)
            delay = int(spec["assert_ms" if active else "clear_ms"])
            if at - since >= delay:
                state.clear()
                if active:
                    ident = secrets.token_hex(16)
                    db.execute(
                        "INSERT INTO alarm VALUES(?,?,?,?,?,?,NULL,NULL,?,1)",
                        (ident, *key, encode(policy), at, spec["severity"]),
                    )
                    if spec.get("code"):
                        fault = secrets.token_hex(16)
                        db.execute(
                            "INSERT INTO fault VALUES(?,?,?,?,?,?,NULL,?)",
                            (fault, ident, farm, device, spec["code"], at, encode(spec)),
                        )
                        db.execute(
                            "UPDATE downtime SET fault_id=?,reason=? "
                            "WHERE farm_id=? AND device_id=? "
                            "AND end_ms IS NULL AND fault_id IS NULL AND start_ms=?",
                            (fault, spec["code"], farm, device, at),
                        )
                    if spec.get("recording_id"):
                        trigger(db, farm, device, ident, policy["recording"], at)
                else:
                    ident = opened["id"]
                    db.execute(
                        "UPDATE alarm SET "
                        "version=version+1,end_ms=?,close_reason='recovered' WHERE id=?",
                        (at, ident),
                    )
                    db.execute("UPDATE fault SET end_ms=? WHERE alarm_id=?", (at, ident))
                db.execute(
                    "INSERT INTO transition VALUES(?,?,?,?,?,?)",
                    (
                        ident,
                        1 if active else 2,
                        at,
                        "assert" if active else "clear",
                        str(at),
                        encode({"values": readings, "historical": replay}),
                    ),
                )
    db.execute(
        "INSERT OR REPLACE INTO monitor_cursor VALUES(?,'alarm',?,?,?,?)", (*key, at, encode(state))
    )


def trigger(
    db: sqlite3.Connection, farm: str, device: str, alarm: str, spec: dict[str, Any], at: int
) -> None:
    plan = encode({"farm": farm, "device": device, "spec": spec})
    current = db.execute(
        "SELECT * FROM recording WHERE state='open' AND plan=? " "ORDER BY start_ms DESC LIMIT 1",
        (plan,),
    ).fetchone()
    end = at + int(spec["post_ms"])
    if (
        current
        and current["end_ms"] + int(spec["merge_ms"]) >= at
        and end <= current["start_ms"] + int(spec["max_ms"])
    ):
        key = current["id"]
        db.execute("UPDATE recording SET end_ms=max(end_ms,?) WHERE id=?", (end, key))
    else:
        key = secrets.token_hex(16)
        db.execute(
            "INSERT INTO recording VALUES(?,?,?,?,NULL,?,'open')",
            (key, plan, at - int(spec["pre_ms"]), end, encode([])),
        )
    db.execute("INSERT INTO recording_event VALUES(?,?)", (key, alarm))


def freeze(db: sqlite3.Connection, root: Path, farm: str, at: int) -> None:
    for row in db.execute(
        "SELECT * FROM recording WHERE state='open' AND end_ms<=?", (at,)
    ).fetchall():
        plan = json.loads(row["plan"])
        if plan["farm"] != farm:
            continue
        spec = plan["spec"]
        if at < row["end_ms"] + int(spec["merge_ms"]):
            continue
        period = int(spec["sample_ms"])
        previous = row["start_ms"] - period
        gaps = []
        path = root / (row["id"] + ".csv")
        with path.open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.writer(stream)
            writer.writerow(["UTC", *["'" + k for k in spec["roles"]]])
            for sample in db.execute(
                "SELECT at,signals FROM monitor_sample WHERE farm=? AND device=? "
                "AND at>=? AND at<? ORDER BY at",
                (farm, plan["device"], row["start_ms"], row["end_ms"]),
            ):
                if sample[0] < previous + period:
                    continue
                values = json.loads(sample[1])
                cells = [values.get(role) for role in spec["roles"]]
                if sample[0] > previous + period or None in cells:
                    gaps.append(stamp(sample[0]))
                previous = sample[0]
                writer.writerow([stamp(previous), *cells])
        if previous + period < row["end_ms"]:
            gaps.append(stamp(row["end_ms"]))
        size = path.stat().st_size
        used = db.execute(
            "SELECT coalesce(sum(size_bytes),0) FROM artifact a JOIN recording c "
            "ON a.id=c.file_id WHERE c.plan=? AND a.expires_ms>?",
            (row["plan"], at),
        ).fetchone()[0]
        if used + size > int(spec["quota_bytes"]):
            path.unlink()
            db.execute(
                "UPDATE recording SET state='quota',gaps=? WHERE id=?",
                (encode(["quota"]), row["id"]),
            )
            continue
        expiry = at + int(spec["retain_days"]) * 86400000
        db.execute(
            "INSERT INTO artifact VALUES(?,?,?,?,?,?,?,'recording')",
            (row["id"], farm, "monitor", path.name, digest(path.read_bytes()), size, expiry),
        )
        db.execute(
            "UPDATE recording SET state='closed',file_id=id,gaps=? WHERE id=?",
            (encode(gaps), row["id"]),
        )


def rows(db: sqlite3.Connection, farm: str, device: str = "", *, faults: bool = False) -> list[Any]:
    sql = """SELECT a.*,k.at_ms AS acknowledged,f.id AS fault_id,f.vendor_code,
             e.recording_id FROM alarm a LEFT JOIN acknowledgement k ON a.id=k.alarm_id
             LEFT JOIN fault f ON a.id=f.alarm_id LEFT JOIN recording_event e ON a.id=e.alarm_id
             WHERE a.farm_id=? AND (?='' OR a.device_id=?) ORDER BY a.start_ms DESC,a.id"""
    result = []
    for row in db.execute(sql, (farm, device, device)):
        if faults and not row["fault_id"]:
            continue
        result.append(
            {
                "id": row["fault_id"] if faults else row["id"],
                "alarm_id": row["id"],
                "farm_id": farm,
                "device_id": row["device_id"],
                "occurred_at": stamp(row["start_ms"]),
                "message": json.loads(row["rule_snapshot"])["name"],
                "severity": row["severity"],
                "acknowledged_at": stamp(row["acknowledged"]) if row["acknowledged"] else None,
                "recovered_at": stamp(row["end_ms"])
                if row["close_reason"] == "recovered"
                else None,
                "close_reason": row["close_reason"],
                "recording_id": row["recording_id"],
                "version": row["version"],
                "vendor_code": row["vendor_code"],
            }
        )
    return result
