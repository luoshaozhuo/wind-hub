"""按配置库实际绑定与用途审核测点。"""

import sqlite3
from contextlib import closing
from typing import Any

from fastapi import APIRouter, Request

from .config_codec import EXTRA, evaluation_items, policy_row
from .identity import admin
from .project import Change, read
from .routes import Protected
from .store import digest, now, require

router = APIRouter(route_class=Protected)


def catalog(db: sqlite3.Connection, farm: str, base: str) -> dict[str, Any]:
    from google.protobuf.json_format import MessageToDict

    from configuration_service.domain_policy import validate_policies

    evidence: dict[str, dict[str, object]] = {}
    items = []
    for key, policy in validate_policies(db, evidence=evidence).items():
        if policy.farm_id != farm:
            evidence.pop(key, None)
            continue
        row = MessageToDict(
            policy, preserving_proto_field_name=True, always_print_fields_with_no_presence=True
        )
        spec = policy.WhichOneof("spec")
        if spec is None:
            raise ValueError("策略缺少配置")
        row["spec"] = row.pop(spec)
        for name in ("from_ms", "to_ms", "revision"):
            if name in row:
                row[name] = int(row[name])
        items.append(row)

    items.extend(evaluation_items(db, farm))

    def keys(sql: str) -> list[Any]:
        return [row[0] for row in db.execute(sql)]

    return {
        "base_digest": base,
        "farm_id": farm,
        "items": items,
        "evidence": evidence,
        "models": keys("SELECT id FROM dev_model ORDER BY id"),
        "devices": [
            dict(row)
            for row in db.execute(
                "SELECT id,model_id FROM inst_device WHERE farm_id=? ORDER BY id", (farm,)
            )
        ],
        "points": keys("SELECT name FROM pt_business_point ORDER BY name"),
        "units": keys("SELECT unit FROM meta_unit ORDER BY unit"),
        "infrastructure": keys("SELECT id FROM inst_infrastructure ORDER BY id"),
    }


def proof(r: Request, payload: dict[str, Any]) -> list[Any]:
    project = r.app.state.project
    project.check(payload["base_digest"])
    ids = payload["policy_ids"]
    require(ids and isinstance(ids, list) and len(ids) == len(set(ids)))
    with closing(read(project.path)) as db:
        evidence = catalog(db, payload["farm_id"], payload["base_digest"])["evidence"]
    require(all(key in evidence for key in ids), 412, "缺少绑定元数据")
    return [evidence[key]["digest"] for key in ids]


@router.post("/project/approvals")
def approve(r: Request, payload: dict[str, Any]) -> dict[str, Any]:
    from configuration_service.domain_policy import validate_policies

    from .governance import consume

    require(admin(r), 403)
    project = r.app.state.project
    hashes = proof(r, payload)
    consume(r, "project.approve", payload)
    with project.edit(payload["base_digest"], r.state.actor, approval=True) as db:
        policies = validate_policies(db)
        for key, value in zip(payload["policy_ids"], hashes, strict=True):
            policy = policies[key]
            require(not policy.enabled, 409)
            policy.signal_spec.approved_digest = value
            policy.signal_spec.reviewer_id = r.state.actor
            policy.signal_spec.reviewed_ms = now()
            db.execute(
                "UPDATE serv_domain_policy SET payload=? WHERE id=?",
                (policy.SerializeToString(deterministic=True), key),
            )
    return {"base_digest": digest(project.path.read_bytes()), "policy_ids": payload["policy_ids"]}


def apply_policies(db: sqlite3.Connection, farm: str, changes: list[Change]) -> None:
    from .project import insert, quote

    old = {p["id"]: p for p in catalog(db, farm, "")["items"]}
    seen: set[str] = set()
    for change in changes:
        ident = change.key["id"]
        if not isinstance(ident, str):
            raise ValueError("策略标识须为字符串")
        require(ident and ident not in seen and set(change.key) == {"id"})
        seen.add(ident)
        before = old.get(ident, {})
        require(bool(before) == (change.action != "create"), 409)
        values = change.values
        require(
            set(values)
            <= {
                "id",
                "farm_id",
                "kind",
                "name",
                "scope",
                "object_id",
                "inputs",
                "revision",
                "enabled",
                "spec",
                "from_ms",
                "to_ms",
            }
        )
        data = {"id": ident} | before | values
        require(
            data["id"] == ident
            and data["farm_id"] == farm
            and (not before or before["kind"] == data["kind"])
        )
        table = EXTRA[data["kind"]][0] if data["kind"] in EXTRA else "serv_domain_policy"
        require(table == change.kind)
        protected = {"reviewed_ms", "reviewer_id", "approved_digest"}
        require(not protected.intersection(values.get("spec", {})), 403)
        spec = before.get("spec", {})
        locked = [v for v in spec.get("parameters", []) if v.get("locked")]
        if change.action == "delete":
            require(not values and not locked)
            db.execute(f"DELETE FROM {table} WHERE id=?", (ident,))
            continue
        require(values)
        if before:
            require(locked == [v for v in data["spec"].get("parameters", []) if v.get("locked")])
            data["spec"] = data["spec"] | {k: spec[k] for k in protected if k in spec}
        row = policy_row(data)
        if before:
            row.pop("id")
            assignments = ",".join(quote(k) + "=?" for k in row)
            db.execute(f"UPDATE {table} SET {assignments} WHERE id=?", [*row.values(), ident])
        else:
            insert(db, table, row)
