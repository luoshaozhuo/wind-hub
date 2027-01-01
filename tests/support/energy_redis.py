"""在隔离的仿真库中显式声明采集写权和被测服务所需的读权。"""

import sqlite3

from contracts import configuration_pb2 as pb
from contracts.energy_manager_config_pb2 import EnergyPointBinding


def grant(db: sqlite3.Connection, farm: str, model: str, consumer: str, access: str) -> None:
    """通过发布后的分发身份绑定指定模型，禁止自动扩大至同组的其他模型。"""
    ((route, infra, index, prefix),) = db.execute(
        """SELECT t.id,d.infrastructure_id,r.db_index,r.key_prefix
        FROM task_delivery t JOIN task_collector c ON c.id=t.collector_task_id
        JOIN inst_sink_ext_redis r ON r.sink_id=t.sink_id
        JOIN inst_dependency d ON d.sink_id=t.sink_id
        WHERE t.sink_id='ems_redis' AND t.data_level='business' AND NOT t.retired
        AND t.enabled AND c.model_id=? AND c.collector_id='collector'""",
        (model,),
    ).fetchall()
    source = "rt-" + model
    for kind, key in (("resource", source), ("binding", f"{consumer}-{access}-{model}")):
        policy = pb.DomainPolicy(
            id=key,
            farm_id=farm,
            scope="farm",
            object_id=farm,
            kind=kind,
            name=key,
            revision=1,
            enabled=True,
        )
        if kind == "resource":
            policy.resource_spec.CopyFrom(
                pb.ResourceSpec(
                    kind="redis",
                    infrastructure_id=infra,
                    db_index=index,
                    key_prefix=prefix,
                    sink_id="ems_redis",
                    delivery_id=route,
                )
            )
        else:
            policy.binding_spec.CopyFrom(
                pb.BindingSpec(
                    resource_id=source, consumer=consumer, purpose="realtime", access=access
                )
            )
        raw = policy.SerializeToString(deterministic=True)
        row = db.execute("SELECT payload FROM serv_domain_policy WHERE id=?", (key,)).fetchone()
        if row:
            if raw != row[0]:
                raise ValueError("仿真授权冲突")
            continue
        db.execute(
            "INSERT INTO serv_domain_policy VALUES(?,?,'farm',?,?,?,1,0,NULL,1,?)",
            (key, farm, farm, kind, key, raw),
        )


def bind_redis(db: sqlite3.Connection, service_id: str, farm: str) -> None:
    models = set()
    for (raw,) in db.execute(
        "SELECT options FROM serv_energy_manager_point WHERE service_id=?", (service_id,)
    ):
        key = EnergyPointBinding.FromString(raw).redis_key
        if key:
            device = key.rsplit(":", 2)[1]
            ((model,),) = db.execute(
                "SELECT model_id FROM inst_device WHERE id=? AND farm_id=?", (device, farm)
            ).fetchall()
            models.add(model)
    for model in sorted(models):
        grant(db, farm, model, service_id, "read")
