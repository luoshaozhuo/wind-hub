"""仿真场 EM 的只读业务值绑定，沿用实际分发的库号与键前缀。"""

import sqlite3

import contracts.configuration_pb2 as config


def bind_redis(db: sqlite3.Connection, service_id: str | None, farm: str) -> None:
    instance, index, prefix = db.execute("""SELECT d.infrastructure_id,r.db_index,r.key_prefix
        FROM inst_dependency d JOIN inst_sink_ext_redis r ON r.sink_id=d.sink_id
        WHERE r.sink_id='ems_redis'""").fetchone()
    for kind in ("resource", "binding") if service_id else ("resource",):
        policy = config.DomainPolicy(
            id=kind,
            farm_id=farm,
            scope="farm",
            object_id=farm,
            kind=kind,
            name=kind,
            revision=1,
            enabled=True,
        )
        if kind == "resource":
            policy.resource_spec.CopyFrom(
                config.ResourceSpec(
                    kind="redis",
                    infrastructure_id=instance,
                    db_index=index,
                    key_prefix=prefix,
                    sink_id="ems_redis",
                    delivery_id="ems_power_sim-wtg_sim_physical-acq",
                )
            )
        else:
            policy.binding_spec.CopyFrom(
                config.BindingSpec(
                    resource_id="resource",
                    consumer=service_id or "",
                    purpose="realtime",
                    access="read",
                )
            )
        db.execute(
            """INSERT INTO serv_domain_policy VALUES(?,?,'farm',?,?,?,1,0,NULL,1,?)""",
            (kind, farm, farm, kind, kind, policy.SerializeToString(deterministic=True)),
        )
