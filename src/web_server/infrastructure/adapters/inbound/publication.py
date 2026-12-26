"""正式配置发布与重载分离。保留发布前备份、候选版本和每项通知回执。"""

import json
import re
import secrets
from contextlib import closing
from functools import partial
from typing import Any

from fastapi import APIRouter, Request

from web_server.application.use_cases.publication import (
    publish_version,
    reload_state,
    validate_publication,
    validate_reload,
)
from web_server.domain.exceptions import Reason, RejectedError, require
from web_server.infrastructure.adapters.inbound.access import admin
from web_server.infrastructure.adapters.inbound.confirmation import consume
from web_server.infrastructure.adapters.inbound.routes import Protected, external
from web_server.infrastructure.adapters.inbound.runtime import export_database
from web_server.infrastructure.adapters.outbound.publication import check_database, restore
from web_server.infrastructure.adapters.outbound.rpc import binding, call, instance_info
from web_server.infrastructure.persistence.store import digest, encode, now
from web_server.infrastructure.persistence.workspace import business_hash, read

router = APIRouter(route_class=Protected)


def targets(r: Request, farm: str) -> list[Any]:
    require(admin(r), Reason.FORBIDDEN)
    return [b for b in r.app.state.config["bindings"][farm] if b["service"] != "configuration"]


def _observe_versions(
    config: dict[str, Any], selected: list[dict[str, Any]]
) -> tuple[str, list[dict[str, Any]]]:
    """同一轮观察只读取下游，不持有管理库连接。"""
    version = check_database(config)
    items = []
    for target in selected:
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
        except RejectedError as exc:
            item["status"] = exc.detail
        items.append(item)
    require(check_database(config) == version, Reason.CONFLICT, "发布版本已变化")
    return version, items


def rollback_bytes(r: Request, farm: str, key: str, base: str, *, observe: bool) -> bytes:
    """回退只读最近一次成功发布的前像。文件名完全由已登记的发布标识派生。"""
    from configuration_service.offline import check_history

    require(admin(r), Reason.FORBIDDEN)
    require(isinstance(key, str) and re.fullmatch("[0-9a-f]{32}", key))
    project = r.app.state.project
    project.check(base)
    target = binding(r, farm, "configuration")
    online = external(r, lambda: check_database(target)) if observe else None
    row = r.app.state.db.execute(
        "SELECT p.id,p.state,p.expected_hash,p.actual_hash,s.digest,b.digest "
        "FROM publication p JOIN snapshot s ON s.id=p.snapshot_id "
        "LEFT JOIN snapshot b ON b.id=p.id||'.before' "
        "WHERE p.domain='web' AND p.targets=? ORDER BY p.rowid DESC LIMIT 1",
        (encode([target["id"]]),),
    ).fetchone()
    require(
        row
        and row[0] == key
        and row[1] == "published"
        and row[4] == base
        and row[5]
        and row[2] != row[3]
        and row[3] == business_hash(project.path)
        and (not observe or online == row[3]),
        Reason.CONFLICT,
        "正式库或工作库已变化，请重新核对",
    )
    old = project.backups / (key + ".before.sqlite3")
    require(old.is_file() and not old.is_symlink(), Reason.MISSING, "发布前备份不可用")
    data: bytes = old.read_bytes()
    require(
        digest(data) == row[5] and business_hash(old) == row[2],
        Reason.CONFLICT,
        "发布前备份校验失败",
    )
    with closing(read(project.path)) as current, closing(read(old)) as candidate:
        try:
            check_history(current, candidate)
        except ValueError as exc:
            raise RejectedError(
                Reason.PRECONDITION, "回退涉及冻结任务，需创建新的任务身份"
            ) from exc
    return data


@router.get("/publications/{key}")
def status(r: Request, key: str, farm_id: str, base_digest: str) -> dict[str, Any]:
    require(admin(r), Reason.FORBIDDEN)
    project = r.app.state.project
    project.check(base_digest)
    config = binding(r, farm_id, "configuration")
    selected = targets(r, farm_id)
    version, items = external(r, lambda: _observe_versions(config, selected))
    project.check(base_digest)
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
        require(row, Reason.MISSING)
    matches = version == business_hash(project.path)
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
        if (
            matches
            and row["state"] == "published"
            and row["actual_hash"] == version
            and row["expected_hash"] != version
        ):
            previous = db.execute(
                "SELECT digest FROM snapshot WHERE id=?", (row["id"] + ".before",)
            ).fetchone()
            if previous:
                result["rollback_digest"] = previous[0]
    if matches and items and all(t["matches"] and t["ready"] for t in items):
        result["notifiedId"] = base_digest
    return result


@router.post("/publications", status_code=201)
def publish(r: Request, body: dict[str, Any]) -> dict[str, Any]:
    require(admin(r), Reason.FORBIDDEN)
    farm = body["farm_id"]
    target = binding(r, farm, "configuration")
    project = r.app.state.project
    base = body["base_digest"]
    project.check(base)
    expected = external(r, lambda: check_database(target))
    candidate = business_hash(project.path)
    validate_publication(body, target["id"], expected, candidate)
    consume(r, "publications.create", body)
    key = secrets.token_hex(16)
    old = project.backups / (key + ".before.sqlite3")
    prior = external(r, lambda: export_database(r, farm))
    old.write_bytes(prior)
    old.chmod(0o600)
    require(business_hash(old) == expected, Reason.CONFLICT)
    frozen = project.backups / (key + ".sqlite3")
    data = project.path.read_bytes()
    require(digest(data) == base, Reason.CONFLICT)
    frozen.write_bytes(data)
    frozen.chmod(0o600)
    db = r.app.state.db
    with db:
        project.check(base)
        db.execute(
            "INSERT INTO snapshot VALUES(?,'work',?,?,'publish',?,?,NULL)",
            (key, base, str(frozen), r.state.actor, now()),
        )
        db.execute(
            "INSERT INTO snapshot VALUES(?,'work',?,?,'before_publish',?,?,NULL)",
            (key + ".before", digest(prior), str(old), r.state.actor, now()),
        )
        db.execute(
            "INSERT INTO publication VALUES(?,?,'web',?,?,NULL,'pending',?)",
            (key, key, r.state.op, expected, encode([target["id"]])),
        )

    def record(outcome: str, actual: str | None) -> None:
        with db:
            db.execute(
                "UPDATE publication SET actual_hash=?,state=? WHERE id=? AND state='pending'",
                (actual, "unknown" if r.state.uncertain else outcome, key),
            )

    publish_version(
        candidate, lambda: external(r, lambda: restore(target, data, base, expected)), record
    )
    return {"publication_id": key, "base_digest": base}


@router.post("/publications/{key}/reload")
def reload_services(r: Request, key: str, body: dict[str, Any]) -> dict[str, Any]:
    require(admin(r), Reason.FORBIDDEN)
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
    selected = {entry["id"]: entry for entry in targets(r, farm)}
    require(row, Reason.CONFLICT)
    validate_reload(
        body,
        config["id"],
        json.loads(row[2]),
        row[1],
        row[0],
        lambda: external(r, lambda: check_database(config)),
        set(selected),
    )
    consume(r, "publications.reload", body)
    items = []
    for ident in sorted(set(body["target_ids"])):
        target = selected[ident]
        request_id = digest(encode([r.state.op, ident]))

        def request(
            target: dict[str, Any] = target, request_id: str = request_id
        ) -> tuple[int, str, str]:
            instance_info(target)
            receipt = call(target, "ReloadConfig", {"request_id": request_id}, common=True)
            applied = call(target, "GetServiceStatus", common=True)
            return receipt.result, receipt.config_hash, applied.config_hash

        state = external(r, partial(reload_state, row[0], request))
        item = {"id": ident, "state": state}
        items.append(item)
        with db:
            db.execute(
                "INSERT INTO operation_item VALUES('web',?,'reload',?,?,NULL,?,?)",
                (r.state.op, ident, request_id, state, encode(item)),
            )
    return {"publication_id": key, "base_digest": row[1], "items": items}
