"""离线场景切换设备端点时，同事务发布分发身份并迁移引用。"""

import sqlite3

from configuration_service.offline import delivery_catalog
from contracts import configuration_pb2 as pb


def rebind(db: sqlite3.Connection, suffix: str) -> None:
    """仅在生成隔离副本时调用，旧任务及历史解释均保留。"""
    if not db.in_transaction:
        raise ValueError("需要独占配置事务")
    rows = db.execute("SELECT * FROM task_delivery WHERE NOT retired")
    fields = [col[0] for col in rows.description]
    mapping = {}
    for row in rows.fetchall():
        values = dict(zip(fields, row, strict=True))
        old = values["id"]
        db.execute("UPDATE task_delivery SET enabled=0,retired=1 WHERE id=?", (old,))
        values["id"] = old + suffix
        db.execute(
            f"INSERT INTO task_delivery VALUES ({','.join('?' for _ in values)})",
            tuple(values.values()),
        )
        mapping[old] = values["id"]
        db.execute(
            "UPDATE task_evaluation SET kafka_delivery_id=? WHERE kafka_delivery_id=?",
            (values["id"], old),
        )
    for key, raw in db.execute(
        "SELECT id,payload FROM serv_domain_policy WHERE kind='resource'"
    ).fetchall():
        policy = pb.DomainPolicy.FromString(raw)
        old = policy.resource_spec.delivery_id
        if old in mapping:
            policy.resource_spec.delivery_id = mapping[old]
            db.execute(
                "UPDATE serv_domain_policy SET payload=? WHERE id=?",
                (policy.SerializeToString(deterministic=True), key),
            )
    delivery_catalog(db, register=True)
