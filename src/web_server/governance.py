"""短时核对单、操作回读及受限审计导出。"""

import csv
import io
import json
import secrets
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Request, Response
from pydantic import Field

from .identity import Form, admin, authorize, user
from .routes import Protected
from .store import digest, encode, now, page, require, stamp

router = APIRouter(route_class=Protected)


class Check(Form):
    action: str
    payload: dict[str, Any]
    id: str = ""
    farm_id: str = ""
    base_digest: str = ""


def consume(r: Request, action: str, body: dict[str, Any], target: str = "") -> dict[str, Any]:
    payload = dict(body)
    key = payload.pop("confirmation_id", "")
    db = r.app.state.db
    fingerprint = digest(encode([action, target, payload]))
    item = db.execute(
        "UPDATE confirmation SET consumed_by=? WHERE id=? AND actor=? AND session_hash=? "
        "AND fingerprint=? AND expires_ms>? AND consumed_by IS NULL RETURNING scope",
        (r.state.op, key, r.state.actor, r.state.sid, fingerprint, now()),
    ).fetchone()
    require(item, 409, "核对单不匹配、已使用或已过期")
    db.commit()
    return dict(json.loads(item[0]))


@router.post("/confirmations")
def confirm(r: Request, form: Check) -> dict[str, Any]:
    data = form.payload
    action = form.action
    farm = data.get("farm_id", form.farm_id)
    require(not form.farm_id or farm == form.farm_id)
    check = dict(data)
    if action in {"users.roles", "users.disable"}:
        require(admin(r) and form.id != r.state.actor, 403)
        require(user(r.app.state.db, form.id)["version"] == data.get("version"), 409)
        check["targets"] = [form.id]
    elif action == "project.recovery":
        require(admin(r), 403)
        r.app.state.project.recovery_file(data)
    elif action in {
        "project.import",
        "project.approve",
        "publications.create",
        "publications.reload",
    }:
        require(admin(r), 403)
        project = r.app.state.project
        project.check(data.get("base_digest"))
        if action == "project.approve":
            from .policies import proof

            check["digests"] = proof(r, data)
        if action.startswith("publications."):
            check["farm_ids"] = sorted(project.farms())
    else:
        from .runtime import preview

        authorize(r, farm, action)
        check.update(preview(r, form))
    key = secrets.token_hex(24)
    expiry = now() + r.app.state.config.get("confirmation_ttl_s", 120) * 1000
    fingerprint = digest(encode([action, form.id, data]))
    r.app.state.db.execute(
        "INSERT INTO confirmation VALUES(?,?,?,?,?,?,NULL)",
        (key, r.state.actor, r.state.sid, fingerprint, encode(check), expiry),
    )
    return {**check, "confirmation_id": key, "expires_at": stamp(expiry)}


@router.get("/operations/{key}")
def operation(r: Request, key: str) -> dict[str, Any]:
    row = r.app.state.db.execute(
        "SELECT * FROM operation WHERE id=? AND domain='web' AND actor=?", (key, r.state.actor)
    ).fetchone()
    require(row, 404)
    access = r.app.state.db.execute(
        "SELECT * FROM operation_item WHERE domain='web' AND op_id=? AND action='access'", (key,)
    ).fetchone()
    require(
        access and access["receipt"] == encode([r.state.user["role"], r.state.user["farm_ids"]]),
        403,
    )
    result = json.loads(row["reply"])["data"] if row["reply"] else {}
    if not isinstance(result, dict):
        result = {"data": result}
    items = result.get("items", [])
    state = {
        "failed": "FAILED",
        "pending": "PENDING",
        "unknown": "UNKNOWN",
        "done": "SUCCEEDED",
        "accepted": "ACCEPTED",
    }[row["state"]]
    if row["action"] in {"POST /api/v1/trials", "POST /api/v1/replays", "POST /api/v1/commands"}:
        farm = row["scope"]
        authorize(r, farm)
        if state in {"UNKNOWN", "PENDING"}:
            from .rpc import binding, call, message

            service, method = {
                "POST /api/v1/trials": ("energy_manager", "GetTrial"),
                "POST /api/v1/replays": ("energy_evaluator", "GetReplay"),
                "POST /api/v1/commands": ("commander", "GetRequestResult"),
            }[row["action"]]
            query = (
                {"request_id": key}
                if service == "commander"
                else {"farm_id": farm, "start_request_id": key}
            )
            target = binding(r, farm, service)
            result = message(call(target, method, query))
            if service == "commander":
                from .runtime import bind_receipt

                require(result["request_id"] == key and len(result["commands"]) == 1, 502)
                receipt = result["commands"][0]
                bind_receipt(r, key, target["id"], receipt["device_id"], receipt["command_id"])
            state = "ACCEPTED"
        if "trial_id" in result:
            items = [result]
        elif "command_id" in result:
            items = [dict(result, target_id=result["device_id"])]
        elif "commands" in result:
            items = [dict(item, target_id=item["device_id"]) for item in result["commands"]]
        elif "key" in result:
            items = [result["key"]]
    elif row["action"] == "POST /api/v1/admin/runtime/tasks" and items:
        from urllib.parse import parse_qs

        from .runtime import same_task, states

        scope = parse_qs(row["scope"])
        authorize(r, scope["farm"][0])
        state = result["state"]
        if state == "PENDING":
            item = items[0]
            rows = states(r, scope["farm"][0], scope["table"][0], scope["hash"][0], item["id"])
            if (
                len(rows) == 1
                and same_task(item, rows[0], item["requested_running"])
                and (rows[0]["running"] is item["requested_running"])
            ):
                state = "SUCCEEDED"
                items = [dict(rows[0], target_id=item["id"], state=state)]
    if row["action"] in {"POST /api/v1/deployment/actions", "POST /api/v1/admin/runtime/admin"}:
        require(admin(r), 403)
        records = r.app.state.db.execute(
            """SELECT receipt FROM operation_item
            WHERE domain='web' AND op_id=? AND action='deployment' ORDER BY rowid""",
            (key,),
        )
        items = [json.loads(record[0]) for record in records] or items
    return {"operation_id": key, "state": state, "items": items, "result": result}


def events(r: Request, ids: set[str] | None = None) -> list[Any]:
    require(admin(r), 403)
    rows = []
    for row in r.app.state.db.execute("SELECT * FROM audit ORDER BY seq DESC"):
        if ids is not None and row["id"] not in ids:
            continue
        group = row["object_key"].split("/")[3]
        category = {
            "sessions": "账号",
            "users": "账号",
            "project": "配置",
            "admin": "配置",
            "publications": "配置",
            "deployment": "部署",
        }
        rows.append(
            {
                "id": row["id"],
                "at": stamp(row["at_ms"]),
                "actor": row["actor"],
                "category": category.get(group, "数据治理"),
                "action": row["action"],
                "target": row["object_key"],
                "result": row["result"],
                "source": json.loads(row["detail"])["source"],
            }
        )
    return rows


@router.get("/audit")
def history(r: Request) -> dict[str, Any]:
    return page(r, events(r))


class Export(Form):
    ids: list[str] = Field(min_length=1, max_length=50000)
    format: str


@router.post("/audit/exports", status_code=201)
def export(r: Request, form: Export) -> dict[str, Any]:
    require(form.format == "csv")
    rows = events(r, set(form.ids))
    require(len(rows) == len(form.ids), 409)
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow(rows[0])
    for row in rows:
        writer.writerow(
            ["'" + v if v.lstrip().startswith(("=", "+", "-", "@")) else v for v in row.values()]
        )
    data = buffer.getvalue().encode("utf-8-sig")
    key = secrets.token_hex(16)
    path = Path(r.app.state.config["artifact_dir"]) / (key + ".csv")
    path.write_bytes(data)
    expiry = now() + r.app.state.config.get("export_ttl_min", 10) * 60000
    with r.app.state.business as db:
        db.execute(
            "INSERT INTO artifact VALUES(?,?,?,?,?,?,?,'audit')",
            (key, "", r.state.actor, path.name, digest(data), len(data), expiry),
        )
    return {"id": key, "count": len(rows), "expires_at": stamp(expiry), "sha256": digest(data)}


@router.get("/audit/exports/{key}")
def download(r: Request, key: str) -> Response:
    require(admin(r), 403)
    row = r.app.state.business.execute(
        "SELECT * FROM artifact WHERE id=? AND owner=? AND state='audit' AND expires_ms>?",
        (key, r.state.actor, now()),
    ).fetchone()
    require(row, 410)
    data = (Path(r.app.state.config["artifact_dir"]) / row["path"]).read_bytes()
    require(digest(data) == row["digest"], 409)
    return Response(data, media_type="text/csv", headers={"Content-Disposition": "attachment"})
