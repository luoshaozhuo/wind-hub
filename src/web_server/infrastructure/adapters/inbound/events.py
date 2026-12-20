"""按源时标推进告警、故障、确认及录波。"""

import json
from typing import Any

from fastapi import APIRouter, Request

from web_server.domain.exceptions import Reason, require
from web_server.infrastructure.adapters.inbound.access import authorize
from web_server.infrastructure.adapters.inbound.pagination import page
from web_server.infrastructure.adapters.inbound.routes import Protected
from web_server.infrastructure.persistence.alarms import rows
from web_server.infrastructure.persistence.store import now, stamp

router = APIRouter(route_class=Protected)


@router.get("/alarms")
@router.get("/faults")
def events(
    r: Request,
    farm_id: str,
    device_ids: str = "",
    acknowledged: bool | None = None,
    recovered: bool | None = None,
    severity: str = "",
) -> dict[str, Any]:
    authorize(r, farm_id)
    data = rows(r.app.state.business, farm_id, device_ids, faults=r.url.path.endswith("/faults"))
    return page(
        r,
        [
            item
            for item in data
            if (not severity or item["severity"] == severity)
            and (acknowledged is None or bool(item["acknowledged_at"]) == acknowledged)
            and (recovered is None or bool(item["recovered_at"]) == recovered)
        ],
    )


@router.get("/alarms/{key}")
def detail(r: Request, farm_id: str, key: str) -> dict[str, Any]:
    authorize(r, farm_id)
    db = r.app.state.business
    row = db.execute("SELECT * FROM alarm WHERE id=? AND farm_id=?", (key, farm_id)).fetchone()
    require(row, Reason.MISSING)
    transitions = [
        dict(t, detail=json.loads(t["detail"]))
        for t in db.execute("SELECT * FROM transition WHERE alarm_id=? ORDER BY seq", (key,))
    ]
    return dict(row, rule_snapshot=json.loads(row["rule_snapshot"]), transitions=transitions)


@router.post("/alarms/{key}/ack")
def acknowledge(r: Request, key: str, body: dict[str, Any]) -> dict[str, Any]:
    authorize(r, body["farm_id"], "alarms.ack")
    at = now()
    with r.app.state.business as db:
        item = db.execute(
            "UPDATE alarm SET version=version+1 WHERE id=? AND farm_id=? AND version=? "
            "RETURNING version",
            (key, body["farm_id"], body["version"]),
        ).fetchone()
        require(item, Reason.CONFLICT, "告警版本已变化")
        db.execute(
            "INSERT INTO acknowledgement VALUES(?,?,?,?,?)",
            (key, r.state.actor, at, body["comment"], r.state.op),
        )
    return {"id": key, "version": item[0], "acknowledged_at": stamp(at)}


@router.get("/recordings/{key}")
def recording(r: Request, farm_id: str, key: str) -> dict[str, Any]:
    authorize(r, farm_id)
    row = r.app.state.business.execute(
        "SELECT c.*,a.digest,a.expires_ms FROM recording c "
        "JOIN artifact a ON a.id=c.file_id WHERE c.id=? AND a.farm_id=?",
        (key, farm_id),
    ).fetchone()
    require(row and row["expires_ms"] > now(), Reason.EXPIRED)
    return {
        "id": key,
        "device_id": json.loads(row["plan"])["device"],
        "file_id": row["file_id"],
        "from": stamp(row["start_ms"]),
        "to": stamp(row["end_ms"]),
        "gaps": json.loads(row["gaps"]),
        "expires_at": stamp(row["expires_ms"]),
        "sha256": row["digest"],
    }
