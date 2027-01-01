"""隔离场景按型号发布新采集任务，同事务退役原任务和对应分发。"""

import json
import sqlite3

from configuration_service.infrastructure.persistence.task_revision import (
    snapshot,
    validate_bindings,
)
from contracts import configuration_pb2 as pb


def publish_simulation(
    db: sqlite3.Connection,
    *,
    interval: int | None = None,
    only_model: str | None = None,
    work_mode: bool = False,
) -> None:
    """为新增型号复用风机采集策略，保留原点表和历史任务身份。"""
    original = db.row_factory
    db.row_factory = sqlite3.Row
    try:
        tasks = {
            r["model_id"]: r
            for r in db.execute(
                "SELECT * FROM task_collector WHERE collector_id='collector' AND NOT retired "
                "AND enabled"
            )
        }
        models = db.execute(
            "SELECT DISTINCT d.model_id FROM inst_device d JOIN dev_group_member g ON "
            "g.device_id=d.id AND g.farm_id=d.farm_id WHERE g.farm_id='simulation' AND "
            "g.device_group='simulation'"
        ).fetchall()
        for (model,) in models:
            if only_model and model != only_model:
                continue
            template = tasks.get(model, tasks["wtg_sim_physical"])
            task = dict(template)
            frozen = snapshot(db, model)
            period = interval or task["interval_ms"]
            if (
                model in tasks
                and frozen == task["point_snapshot"]
                and period == task["interval_ms"]
            ):
                continue
            routes = list(
                db.execute(
                    "SELECT * FROM task_delivery WHERE collector_task_id=? AND NOT retired "
                    "AND enabled",
                    (template["id"],),
                )
            )
            if model in tasks:
                db.execute(
                    "UPDATE task_delivery SET enabled=0,retired=1 WHERE collector_task_id=? "
                    "AND NOT retired",
                    (template["id"],),
                )
                db.execute(
                    "UPDATE task_collector SET enabled=0,retired=1 WHERE id=?", (template["id"],)
                )
            task.update(
                id=f"simulation:{model}", model_id=model, point_snapshot=frozen, interval_ms=period
            )
            db.execute(
                f"INSERT INTO task_collector VALUES ({','.join('?' for _ in task)})",
                tuple(task.values()),
            )
            for route in routes:
                if model not in tasks and route["target_mappings"] not in (None, "", "[]"):
                    continue
                values = dict(route)
                if work_mode and values["target_mappings"]:
                    mapped = json.loads(values["target_mappings"])
                    if any(item["variable_id"] == "emsPowAct" for item in mapped):
                        source = next(
                            item["source_device_id"]
                            for item in mapped
                            if item["variable_id"] == "emsPowAct"
                        )
                        mapped.append(
                            {
                                "source_device_id": source,
                                "source_point_id": "dcems_work_mode",
                                "variable_id": "emsWorkMode",
                            }
                        )
                        values["target_mappings"] = json.dumps(mapped, separators=(",", ":"))
                values.update(id=f"{route['id']}:{model}", collector_task_id=task["id"])
                db.execute(
                    f"INSERT INTO task_delivery VALUES ({','.join('?' for _ in values)})",
                    tuple(values.values()),
                )
                if model in tasks:
                    db.execute(
                        "UPDATE task_evaluation SET kafka_delivery_id=? "
                        "WHERE kafka_delivery_id=?",
                        (values["id"], route["id"]),
                    )
                    for key, raw in db.execute(
                        "SELECT id,payload FROM serv_domain_policy WHERE kind='resource'"
                    ).fetchall():
                        policy = pb.DomainPolicy.FromString(raw)
                        if policy.resource_spec.delivery_id == route["id"]:
                            policy.resource_spec.delivery_id = values["id"]
                            db.execute(
                                "UPDATE serv_domain_policy SET payload=? WHERE id=?",
                                (policy.SerializeToString(deterministic=True), key),
                            )
            if model not in tasks and any(route["sink_id"] == "ems_redis" for route in routes):
                from tests.support.energy_redis import grant

                grant(db, "simulation", model, "collector", "write")
        from configuration_service.infrastructure.persistence.delivery_catalog import catalog

        validate_bindings(db)
        catalog(db, register=True)
    finally:
        db.row_factory = original
