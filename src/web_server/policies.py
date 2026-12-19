"""按配置库实际绑定与用途审核测点。"""

import sqlite3
from contextlib import closing

from fastapi import APIRouter, Request

from .identity import admin
from .project import read
from .routes import Protected
from .store import digest, now, require


router = APIRouter(route_class=Protected)


def catalog(db: sqlite3.Connection, farm: str, base: str) -> dict:
    from google.protobuf.json_format import MessageToDict

    from configuration_service.domain_policy import validate_policies

    evidence: dict[str, dict[str, object]] = {}
    items = []
    for key, policy in validate_policies(db, evidence=evidence).items():
        if policy.farm_id != farm:
            evidence.pop(key, None)
            continue
        row = MessageToDict(policy, preserving_proto_field_name=True,
                            always_print_fields_with_no_presence=True)
        row["spec"] = row.pop(policy.WhichOneof("spec"))
        for name in ("from_ms", "to_ms", "revision"):
            if name in row:
                row[name] = int(row[name])
        items.append(row)

    def keys(sql: str) -> list:
        return [row[0] for row in db.execute(sql)]

    return dict(base_digest=base, farm_id=farm, items=items, evidence=evidence,
                models=keys("SELECT id FROM dev_model ORDER BY id"),
                devices=[dict(row) for row in db.execute(
                    "SELECT id,model_id FROM inst_device WHERE farm_id=? ORDER BY id", (farm,))],
                points=keys("SELECT name FROM pt_business_point ORDER BY name"),
                units=keys("SELECT unit FROM meta_unit ORDER BY unit"),
                infrastructure=keys("SELECT id FROM inst_infrastructure ORDER BY id"))


def proof(r: Request, payload: dict) -> list:
    project = r.app.state.project
    project.check(payload["base_digest"])
    ids = payload["policy_ids"]
    require(ids and isinstance(ids, list) and len(ids) == len(set(ids)))
    with closing(read(project.path)) as db:
        evidence = catalog(db, payload["farm_id"], payload["base_digest"])["evidence"]
    require(all(key in evidence for key in ids), 412, "缺少绑定元数据")
    return [evidence[key]["digest"] for key in ids]


@router.post("/project/approvals")
def approve(r: Request, payload: dict) -> dict:
    from configuration_service.domain_policy import validate_policies

    from .governance import consume

    require(admin(r), 403)
    project = r.app.state.project
    hashes = proof(r, payload)
    consume(r, "project.approve", payload)
    with project.edit(payload["base_digest"], approval=True) as db:
        policies = validate_policies(db)
        for key, value in zip(payload["policy_ids"], hashes, strict=True):
            policy = policies[key]
            require(not policy.enabled, 409)
            policy.signal_spec.approved_digest = value
            policy.signal_spec.reviewer_id = r.state.actor
            policy.signal_spec.reviewed_ms = now()
            db.execute("UPDATE serv_domain_policy SET payload=? WHERE id=?",
                       (policy.SerializeToString(deterministic=True), key))
    return dict(base_digest=digest(project.path.read_bytes()), policy_ids=payload["policy_ids"])
