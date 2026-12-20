"""正式配置发布与重载分离。保留发布前备份、候选版本和每项通知回执。"""

import json
import secrets
from collections.abc import Iterator
from typing import Any

from fastapi import APIRouter, HTTPException, Request

from web_server.infrastructure.adapters.inbound.access import admin
from web_server.infrastructure.adapters.inbound.confirmation import consume
from web_server.infrastructure.adapters.inbound.routes import Protected
from web_server.infrastructure.adapters.inbound.runtime import business_hash, export_database
from web_server.infrastructure.adapters.outbound.rpc import binding, call, connection, instance_info
from web_server.infrastructure.persistence.store import digest, encode, now, require

router = APIRouter(route_class=Protected)


def targets(r: Request, farm: str) -> list[Any]:
    require(admin(r), 403)
    return [b for b in r.app.state.config["bindings"][farm] if b["service"] != "configuration"]


def check_database(target: dict[str, Any]) -> str:
    instance_info(target)
    info = call(target, "GetDatabaseInfo")
    check = call(target, "CheckDatabase")
    require(
        info.ready
        and info.schema_version == "2.3.0"
        and check.integrity_ok
        and check.foreign_keys_ok
        and check.schema_complete
        and not check.errors,
        412,
    )
    return str(info.config_hash)


@router.get("/publications/{key}")
def status(r: Request, key: str, farm_id: str, base_digest: str) -> dict[str, Any]:
    require(admin(r), 403)
    project = r.app.state.project
    project.check(base_digest)
    config = binding(r, farm_id, "configuration")
    version = check_database(config)
    db = r.app.state.db
    if key == "current":
        row = db.execute(
            "SELECT * FROM publication WHERE domain=? AND targets=? ORDER BY rowid DESC LIMIT 1",
            ("web", encode([config["id"]])),
        ).fetchone()
    else:
        row = db.execute(
            "SELECT * FROM publication WHERE id=? AND targets=?", (key, encode([config["id"]]))
        ).fetchone()
        require(row, 404)
    matches = version == business_hash(project.path)
    items = []
    for target in targets(r, farm_id):
        item = {
            "id": target["id"],
            "module": target["service"],
            "host": target["endpoint"],
            "ready": False,
            "matches": False,
            "loaded": "",
            "status": "未取得运行状态",
        }
        try:
            identity = instance_info(target)
            actual = call(target, "GetServiceStatus", common=True)
            item.update(
                runtime=identity.runtime_instance_id,
                loaded=actual.config_hash,
                status=actual.health,
                ready=actual.runtime_state == 2,
                matches=actual.config_hash == version,
            )
        except HTTPException as exc:
            item["status"] = exc.detail
        items.append(item)
    result = {
        "farm_id": farm_id,
        "base_digest": base_digest,
        "service": {"ready": True, "reason": ""},
        "configs": [
            {
                "id": config["id"],
                "module": "configuration",
                "host": config["endpoint"],
                "loaded": version,
                "status": "就绪",
            }
        ],
        "targets": items,
        "pushedId": base_digest if matches else version,
    }
    if row:
        result.update(publication_id=row["id"], state=row["state"])
    if matches and items and all(t["matches"] and t["ready"] for t in items):
        result["notifiedId"] = base_digest
    return result


@router.post("/publications", status_code=201)
def publish(r: Request, body: dict[str, Any]) -> dict[str, Any]:
    require(admin(r), 403)
    farm = body["farm_id"]
    target = binding(r, farm, "configuration")
    project = r.app.state.project
    base = body["base_digest"]
    project.check(base)
    require(body["target_ids"] == [target["id"]], 409)
    expected = check_database(target)
    candidate = business_hash(project.path)
    require(body["expected_digest"] == (base if expected == candidate else expected), 409)
    consume(r, "publications.create", body)
    key = secrets.token_hex(16)
    old = project.backups / (key + ".before.sqlite3")
    old.write_bytes(export_database(r, farm))
    require(business_hash(old) == expected, 409)
    frozen = project.backups / (key + ".sqlite3")
    data = project.path.read_bytes()
    require(digest(data) == base, 409)
    frozen.write_bytes(data)
    db = r.app.state.db
    with db:
        project.check(base)
        db.execute(
            "INSERT INTO snapshot VALUES(?,'work',?,?,'publish',?,?,NULL)",
            (key, base, str(frozen), r.state.actor, now()),
        )
        db.execute(
            "INSERT INTO publication VALUES(?,?,'web',?,?,NULL,'pending',?)",
            (key, key, r.state.op, expected, encode([target["id"]])),
        )
    try:
        with connection(target, "RestoreDatabase") as (rpc, factory, metadata):

            def blocks() -> Iterator[Any]:
                file = {
                    "total_size_bytes": len(data),
                    "sha256_hex": base,
                    "schema_version": "2.3.0",
                }
                yield factory(conditional_header={"file": file, "expected_config_hash": expected})
                for pos in range(0, len(data), 1048576):
                    yield factory(data=data[pos : pos + 1048576])

            receipt = rpc(blocks(), timeout=60, metadata=metadata)
            require(receipt.restored and receipt.schema_version == "2.3.0", 502)
        actual = check_database(target)
    except Exception as exc:
        outcome = "unknown"
        if isinstance(exc, HTTPException) and exc.status_code < 500:
            outcome = "conflict" if exc.status_code == 409 else "rejected"
        with db:
            db.execute("UPDATE publication SET state=? WHERE id=?", (outcome, key))
        raise
    with db:
        db.execute(
            "UPDATE publication SET actual_hash=?,state=? WHERE id=?",
            (actual, "published" if actual == candidate else "conflict", key),
        )
    require(actual == candidate, 502, "正式版本与发布候选不一致")
    return {"publication_id": key, "base_digest": base}


@router.post("/publications/{key}/reload")
def reload_services(r: Request, key: str, body: dict[str, Any]) -> dict[str, Any]:
    require(admin(r), 403)
    farm = body["farm_id"]
    project = r.app.state.project
    project.check(body["base_digest"])
    db = r.app.state.db
    row = db.execute(
        "SELECT p.actual_hash,s.digest,p.targets FROM publication p JOIN snapshot s "
        "ON p.snapshot_id=s.id WHERE p.id=? AND p.state='published'",
        (key,),
    ).fetchone()
    config = binding(r, farm, "configuration")
    require(
        row
        and json.loads(row[2]) == [config["id"]]
        and row[1] == body["base_digest"] == body["expected_digest"]
        and check_database(config) == row[0],
        409,
    )
    selected = {entry["id"]: entry for entry in targets(r, farm)}
    require(body["target_ids"] and set(body["target_ids"]) <= selected.keys())
    consume(r, "publications.reload", body)
    items = []
    for ident in sorted(set(body["target_ids"])):
        target = selected[ident]
        request_id = digest(encode([r.state.op, ident]))
        state = "unknown"
        try:
            instance_info(target)
            receipt = call(target, "ReloadConfig", {"request_id": request_id}, common=True)
            applied = call(target, "GetServiceStatus", common=True)
            state = (
                "completed"
                if (
                    receipt.result in (1, 2)
                    and applied.config_hash == receipt.config_hash == row[0]
                )
                else "failed"
            )
        except HTTPException as exc:
            if exc.status_code < 500:
                state = "failed"
        item = {"id": ident, "state": state}
        items.append(item)
        with db:
            db.execute(
                "INSERT INTO operation_item VALUES('web',?,'reload',?,?,NULL,?,?)",
                (r.state.op, ident, request_id, state, encode(item)),
            )
    return {"publication_id": key, "base_digest": row[1], "items": items}
