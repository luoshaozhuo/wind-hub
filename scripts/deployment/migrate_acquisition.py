"""离线将存量全点采集任务迁移为保留组，保留原任务及点表快照。"""

from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

from configuration_service.infrastructure.persistence.delivery_catalog import DDL, catalog
from configuration_service.infrastructure.persistence.task_revision import (
    snapshot,
    validate_bindings,
)
from contracts import configuration_pb2 as pb
from core.configuration.iec104_history import historical_point_readable


def migrate(db: sqlite3.Connection) -> None:
    """在独占事务内退役旧任务，新建采集与分发身份并转移评价引用。"""
    if db.in_transaction:
        raise ValueError("迁移需要独占事务")
    db.execute("PRAGMA foreign_keys=ON")
    old = db.row_factory
    db.row_factory = sqlite3.Row
    try:
        with db:
            db.execute("BEGIN EXCLUSIVE")
            if "key_field" in {r[1] for r in db.execute("PRAGMA table_info(inst_sink_ext_kafka)")}:
                view = db.execute(
                    "SELECT sql FROM sqlite_schema WHERE name='inst_sink_view'"
                ).fetchone()[0]
                db.execute("DROP VIEW inst_sink_view")
                db.execute("ALTER TABLE inst_sink_ext_kafka DROP COLUMN key_field")
                for column in [
                    "batch INTEGER NOT NULL DEFAULT 128 CHECK(batch BETWEEN 1 AND 65535)",
                    "max_batch_bytes INTEGER NOT NULL DEFAULT 131072 "
                    "CHECK(max_batch_bytes BETWEEN 1024 AND 1048576)",
                    "linger_ms INTEGER NOT NULL DEFAULT 5 CHECK(linger_ms BETWEEN 0 AND 60000)",
                    "partitions INTEGER NOT NULL DEFAULT 3 CHECK(partitions BETWEEN 1 AND 65535)",
                ]:
                    db.execute("ALTER TABLE inst_sink_ext_kafka ADD COLUMN " + column)
                db.execute(
                    view.replace(
                        "k.key_field", "k.batch,k.max_batch_bytes,k.linger_ms,k.partitions"
                    )
                )
                for ddl in DDL:
                    db.execute(ddl)
                catalog(db, register=True)
            sources = list(
                db.execute(
                    "SELECT * FROM task_collector WHERE NOT retired AND point_group!='acquisition'"
                )
            )
            if not sources:
                db.execute(
                    "INSERT OR IGNORE INTO pt_group VALUES('acquisition','实际采集的可读测点')"
                )
                catalog(db)
                validate_bindings(db)
                return
            validate = {r["model_id"]: snapshot(db, r["model_id"]) for r in sources}
            if any(r["point_snapshot"] != validate[r["model_id"]] for r in sources):
                raise ValueError("存量快照不匹配，不能自动迁移")
            db.execute("INSERT INTO pt_group VALUES('acquisition','实际采集的可读测点')")
            members = set()
            excluded = set()
            for source in sources:
                table = pb.RuntimePointTable.FromString(source["point_snapshot"])
                group = source["point_group"]
                for point in table.points:
                    if historical_point_readable(table.protocol, point):
                        chosen = group == "all" or group in point.point_groups
                        (members if chosen else excluded).add(
                            (point.point_name, point.point_set_id)
                        )
            if members & excluded:
                raise ValueError("共享点定义存在互斥采集范围，须先拆分点表")
            db.executemany("INSERT INTO pt_point_group VALUES (?,?,'acquisition')", sorted(members))
            for source in sources:
                children = list(
                    db.execute(
                        "SELECT * FROM task_delivery WHERE collector_task_id=? AND NOT retired",
                        (source["id"],),
                    )
                )
                db.execute(
                    "UPDATE task_delivery SET retired=1,enabled=0 "
                    "WHERE collector_task_id=? AND NOT retired",
                    (source["id"],),
                )
                db.execute(
                    "UPDATE task_collector SET retired=1,enabled=0 WHERE id=?", (source["id"],)
                )
                task = dict(source)
                task.update(
                    id=source["id"] + "-acq",
                    point_group="acquisition",
                    point_snapshot=snapshot(db, source["model_id"]),
                )
                db.execute(
                    "INSERT INTO task_collector VALUES(" + ",".join("?" for _ in task) + ")",
                    tuple(task.values()),
                )
                for child in children:
                    delivery = dict(child)
                    delivery.update(id=child["id"] + "-acq", collector_task_id=task["id"])
                    db.execute(
                        "INSERT INTO task_delivery VALUES(" + ",".join("?" for _ in delivery) + ")",
                        tuple(delivery.values()),
                    )
                    db.execute(
                        "UPDATE task_evaluation SET kafka_delivery_id=? "
                        "WHERE kafka_delivery_id=?",
                        (delivery["id"], child["id"]),
                    )
                    for key, raw in db.execute(
                        "SELECT id,payload FROM serv_domain_policy WHERE kind='resource'"
                    ).fetchall():
                        policy = pb.DomainPolicy.FromString(raw)
                        if policy.resource_spec.delivery_id == child["id"]:
                            policy.resource_spec.delivery_id = delivery["id"]
                            db.execute(
                                "UPDATE serv_domain_policy SET payload=? WHERE id=?",
                                (policy.SerializeToString(deterministic=True), key),
                            )
            validate_bindings(db)
            catalog(db, register=True)
            if db.execute("PRAGMA foreign_key_check").fetchone():
                raise ValueError("迁移后存在失效外键")
    finally:
        db.row_factory = old


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    path = parser.parse_args().database.resolve(strict=True)
    connection = sqlite3.connect(path)
    try:
        migrate(connection)
    finally:
        connection.close()
