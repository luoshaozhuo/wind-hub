"""只读镜像、工作副本、暂存候选及按摘要提交的配置事务。"""

import json
import secrets
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, Request, Response
from pydantic import Field

from web_server.application.use_cases.project import authorize_import
from web_server.domain.exceptions import Reason, require
from web_server.infrastructure.adapters.inbound.access import admin, authorize
from web_server.infrastructure.adapters.inbound.backup import download
from web_server.infrastructure.adapters.inbound.forms import Change
from web_server.infrastructure.adapters.inbound.identity import Form
from web_server.infrastructure.adapters.inbound.pagination import page
from web_server.infrastructure.adapters.inbound.routes import Protected
from web_server.infrastructure.persistence.store import digest, encode, now, stamp
from web_server.infrastructure.persistence.workspace import apply_change, insert, quote, read

router = APIRouter(route_class=Protected)


def _version(path: Path) -> str:
    with closing(read(path)) as db:
        return str(db.execute("SELECT version FROM meta_db_version").fetchone()[0])


@router.get("/project")
def summary(r: Request) -> dict[str, Any]:
    project = r.app.state.project
    fault = project.fault()
    if fault:
        require(admin(r), Reason.CONFLICT, "工作库异常，请联系管理员")
        return {"recovery": fault, "farms": [], "can_backup": False}
    return {
        "base_digest": digest(project.path.read_bytes()),
        "schema_version": _version(project.path),
        "can_backup": admin(r),
        "farms": [
            {"id": k, "name": v}
            for k, v in project.farms().items()
            if admin(r) or k in r.state.user["farm_ids"]
        ],
    }


@router.post("/project/recovery")
def recover(r: Request, body: dict[str, Any]) -> dict[str, Any]:
    from web_server.infrastructure.adapters.inbound.confirmation import consume

    require(admin(r), Reason.FORBIDDEN)
    project = r.app.state.project
    checked = consume(r, "project.recovery", body)
    source = project.recovery_file(checked)
    base = checked["base_digest"]
    with project.candidate() as candidate:
        shutil.copyfile(source, candidate)
        require(digest(candidate.read_bytes()) == base, Reason.CONFLICT)
        project.validate(candidate)
        require(project.fault() == checked, Reason.CONFLICT)
        project.activate(candidate, base, base, r.state.actor, "recovery")
    return summary(r)


@router.get("/project/backup")
def backup(r: Request) -> Response:
    require(admin(r), Reason.FORBIDDEN)
    project = r.app.state.project
    if "if-match" in r.headers:
        project.check(r.headers["if-match"].strip('"'))
    return download(project)


class Batch(Form):
    farm_id: str = ""
    base_digest: str
    changes: list[Change] = Field(min_length=1, max_length=10000)


def guard_tasks(r: Request, candidate: sqlite3.Connection, base: str) -> None:
    """在旧版绑定上核实变更或级联删除的任务已停止。"""
    from web_server.infrastructure.adapters.inbound.runtime import TASKS, states

    with closing(read(r.app.state.project.path)) as original:
        for table, (parent, service, owner, _) in TASKS.items():
            prior = original.execute(
                f"SELECT t.*,s.farm_id AS scope FROM {table} t JOIN {parent} s ON s.id=t.{owner}"
            )
            for row in prior:
                farm = row["scope"]
                bindings = r.app.state.config.get("bindings", {}).get(farm, [])
                if not any(b["service"] == service and b["id"] == row[owner] for b in bindings):
                    continue
                current = candidate.execute(
                    f"SELECT t.*,s.farm_id AS scope FROM {table} t JOIN "
                    f"{parent} s ON s.id=t.{owner} WHERE t.id=?",
                    (row["id"],),
                ).fetchone()
                if current and tuple(current) == tuple(row):
                    continue
                observed = states(r, farm, table, base, row["id"], editing=True)
                require(
                    len(observed) == 1
                    and observed[0]["running"] is False
                    and observed[0]["desired"] in {"STOPPED", "DISABLED"},
                    Reason.CONFLICT,
                    "请先确认任务已停止：" + row["id"],
                )


@router.post("/project/changes")
def changes(r: Request, batch: Batch) -> dict[str, Any]:
    require(admin(r), Reason.FORBIDDEN)
    project = r.app.state.project
    with project.edit(batch.base_digest, r.state.actor) as db:
        if batch.farm_id:
            from web_server.infrastructure.adapters.inbound.policies import apply_policies

            apply_policies(db, batch.farm_id, batch.changes)
        else:
            for item in batch.changes:
                require(
                    item.kind
                    not in {
                        "serv_domain_policy",
                        "serv_evaluation_rule",
                        "serv_evaluation_basis",
                        "serv_energy_evaluator",
                        "task_evaluation",
                    },
                    Reason.FORBIDDEN,
                )
                apply_change(db, project.tables, item.kind, item.action, item.key, item.values)
        guard_tasks(r, db, batch.base_digest)
    return {
        "base_digest": digest(project.path.read_bytes()),
        "affected": [{"kind": item.kind, "key": item.key} for item in batch.changes],
    }


class Farm(Form):
    id: str = Field(min_length=1, max_length=128)
    name: str = Field(min_length=1, max_length=256)
    basis: Literal["blank", "current"]
    source: str


@router.post("/admin/farms", status_code=201)
def add_farm(r: Request, farm: Farm) -> Response:
    require(admin(r), Reason.FORBIDDEN)
    project = r.app.state.project
    require(
        farm.id.strip() and farm.name.strip() and (farm.basis == "current") == bool(farm.source)
    )
    with project.edit(r.headers.get("if-match", "").strip('"'), r.state.actor) as db:
        insert(db, "dev_farm", {"id": farm.id, "name": farm.name, "enabled": 0})
        if farm.source:
            from web_server.infrastructure.persistence.replicate import copy_farm

            require(farm.source in project.farms())
            copy_farm(db, farm.source, farm.id)
    return download(project, 201)


@router.get("/project/dictionary/{kind}")
@router.get("/project/resources/{kind}")
def resources(
    r: Request,
    kind: str,
    base_digest: str = "",
    farm_id: str = "",
    search: str = "",
    sort: str = "",
    order: str = "",
    filters: str = "{}",
) -> dict[str, Any]:
    project = r.app.state.project
    if kind == "serv_evaluation_rule" and not base_digest:
        from web_server.infrastructure.adapters.inbound.energy import rules

        return rules(r, farm_id)
    if kind == "serv_energy_trial" and not base_digest:
        from web_server.infrastructure.adapters.inbound.energy import plans

        return plans(r, farm_id)
    project.check(base_digest)
    require(kind in project.tables, Reason.MISSING)
    if farm_id:
        authorize(r, farm_id)
    table = quote(kind)
    with closing(read(project.path)) as db:
        if kind == "serv_domain_policy":
            from web_server.infrastructure.adapters.inbound.policies import catalog

            require(admin(r) and farm_id, Reason.FORBIDDEN)
            return catalog(db, farm_id, base_digest)
        columns = [
            {"name": c[1], "type": c[2], "required": bool(c[3]), "defaultSql": c[4], "key": c[5]}
            for c in db.execute(f"PRAGMA table_info({table})")
        ]
        names = {c["name"] for c in columns}
        scope = "id" if kind == "dev_farm" else "farm_id" if "farm_id" in names else ""
        require(
            admin(r)
            or kind.startswith("meta_")
            or kind == "pt_business_point"
            or (scope and farm_id and kind in {"dev_farm", "dev_group", "inst_device"}),
            Reason.FORBIDDEN,
        )
        query = f"SELECT * FROM {table}"
        args = []
        if scope and farm_id:
            query += f" WHERE {scope}=?"
            args.append(farm_id)
        if sort:
            require(sort in names and order in {"ascending", "descending", "asc", "desc"})
            query += " ORDER BY " + quote(sort) + (" DESC" if order.startswith("desc") else " ASC")
        criteria = json.loads(filters)
        require(isinstance(criteria, dict) and set(criteria) <= names)
        rows = []
        for record in db.execute(query, args):
            row = {k: v.hex() if isinstance(v, bytes) else v for k, v in dict(record).items()}
            if search and not any(search.casefold() in str(v).casefold() for v in row.values()):
                continue
            if all(str(row[k]) in values for k, values in criteria.items() if values):
                rows.append(row)
        return dict(
            **page(r, rows, base_digest),
            base_digest=base_digest,
            scoped=bool(scope),
            columns=columns,
        )


class Import(Form):
    import_id: str = Field(pattern="^[a-f0-9]{32}$")
    base_digest: str
    candidate_digest: str
    confirmation_id: str


@router.post("/project/imports", status_code=201)
async def stage(r: Request, base_digest: str = "") -> dict[str, Any]:
    require(admin(r), Reason.FORBIDDEN)
    project = r.app.state.project
    rollback: dict[str, str] = {}
    data = await r.body()
    if r.headers.get("content-type") == "application/json":
        from web_server.infrastructure.adapters.inbound.runtime import export_database

        body = json.loads(data)
        base_digest = body["base_digest"]
        if body.get("source") == "rollback":
            from web_server.infrastructure.adapters.inbound.publication import rollback_bytes

            require(set(body) == {"source", "base_digest", "farm_id", "publication_id"})
            data = rollback_bytes(
                r, body["farm_id"], body["publication_id"], base_digest, observe=False
            )
            rollback = {"rollback_from": body["publication_id"], "farm_id": body["farm_id"]}
        else:
            require(body.get("source") == "configuration")
            data = export_database(r, body["farm_id"])
    project.check(base_digest)
    require(data.startswith(b"SQLite format 3\x00"))
    key = secrets.token_hex(16)
    path = project.staging / key
    try:
        path.write_bytes(data)
        path.chmod(0o600)
        project.validate(path)
        old = set(project.farms())
        new = set(project.farms(path))
        expiry = now() + r.app.state.config.get("import_ttl_min", 30) * 60000
        result = {
            **rollback,
            "import_id": key,
            "base_digest": base_digest,
            "candidate_digest": digest(data),
            "size_bytes": len(data),
            "schema_version": _version(path),
            "expires_at": stamp(expiry),
            "added": sorted(new - old),
            "removed": sorted(old - new),
            "retained": sorted(old & new),
        }
        path.with_suffix(".json").write_bytes(encode([r.state.actor, expiry, result]))
        return result
    except Exception:
        path.unlink(missing_ok=True)
        raise


@router.post("/project/import")
def replace(r: Request, form: Import) -> dict[str, Any]:
    from configuration_service.offline import check_policy_transition, validate_policies
    from web_server.infrastructure.adapters.inbound.confirmation import consume

    require(admin(r), Reason.FORBIDDEN)
    project = r.app.state.project
    path = project.staging / form.import_id
    meta = path.with_suffix(".json")
    require(meta.is_file() and path.is_file(), Reason.EXPIRED)
    owner, expiry, record = json.loads(meta.read_bytes())
    authorize_import(
        r.state.actor,
        owner,
        expiry,
        now(),
        record,
        form.base_digest,
        form.candidate_digest,
        project.check,
        lambda: digest(path.read_bytes()),
    )
    source = "import"
    if "rollback_from" in record:
        from web_server.infrastructure.adapters.inbound.publication import rollback_bytes

        prior = rollback_bytes(
            r, record["farm_id"], record["rollback_from"], form.base_digest, observe=True
        )
        require(digest(prior) == form.candidate_digest, Reason.CONFLICT)
        source = "rollback:" + record["rollback_from"]
    consume(r, "project.import", form.model_dump())
    with project.candidate() as candidate:
        shutil.copyfile(path, candidate)
        project.validate(candidate)
        with closing(read(project.path)) as before, closing(read(candidate)) as after:
            check_policy_transition(
                validate_policies(before), validate_policies(after), restore=True
            )
            guard_tasks(r, after, form.base_digest)
        project.switch(candidate, form.base_digest, r.state.actor, source)
    meta.unlink()
    path.unlink()
    return summary(r)
