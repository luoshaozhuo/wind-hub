"""由同一事务核对计划和数据集版本并固化计算输入。"""

import json
import sqlite3
from typing import Any

from web_server.domain.exceptions import Reason, require
from web_server.infrastructure.persistence.store import encode, now


def freeze_job(
    connection: sqlite3.Connection,
    key: str,
    farm: str,
    actor: str,
    operation: str,
    body: dict[str, Any],
    config: dict[str, Any],
) -> None:
    with connection as db:
        plan = db.execute(
            "SELECT * FROM analysis_plan WHERE id=? AND version=? AND farm_id=?",
            (body["plan_id"], body["version"], farm),
        ).fetchone()
        item = db.execute(
            "SELECT * FROM dataset WHERE version=? AND owner=? AND farm=? AND expires>?",
            (body["dataset_version"], actor, farm, now()),
        ).fetchone()
        require(
            plan and item and item["selection"] == encode(body["selection"]),
            Reason.CONFLICT,
            "输入快照已变化",
        )
        material = config["analysis"][farm]["devices"][body["selection"]["device"]].get("material")
        data = {
            "actor": actor,
            "farm_id": farm,
            "dataset_version": item["version"],
            "selection": body["selection"],
            "series": json.loads(item["data"]),
            "material": material or {},
            "method": plan["method"],
            "parameter": json.loads(plan["params"])["parameter"],
        }
        db.execute(
            "INSERT INTO analysis_job VALUES(?,?,?,?,?,'pending',0,?,NULL)",
            (key, plan["id"], plan["version"], operation, encode(data), now()),
        )


def cancel_job(db: sqlite3.Connection, key: str) -> bool:
    with db:
        return (
            db.execute(
                "UPDATE analysis_job SET state='cancelled',ended_ms=? WHERE id=? "
                "AND state IN ('pending','running')",
                (now(), key),
            ).rowcount
            == 1
        )
