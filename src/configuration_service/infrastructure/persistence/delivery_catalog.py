"""配置发布事务内固化任务设备序列，恢复时逐字节检查原定义。"""

from __future__ import annotations

import sqlite3

from contracts import configuration_pb2 as pb

DDL = (
    "CREATE TABLE delivery_catalog (id TEXT PRIMARY KEY NOT NULL REFERENCES task_delivery(id), "
    "definition BLOB NOT NULL CHECK(length(definition)>0))",
    "CREATE TRIGGER delivery_catalog_immutable BEFORE UPDATE ON delivery_catalog "
    "BEGIN SELECT RAISE(ABORT,'immutable delivery'); END",
    "CREATE TRIGGER delivery_catalog_retain BEFORE DELETE ON delivery_catalog "
    "BEGIN SELECT RAISE(ABORT,'retain delivery'); END",
)


def _freeze(db: sqlite3.Connection, row: sqlite3.Row) -> pb.FrozenDelivery:
    from configuration_service.infrastructure.persistence.runtime_tables import device as _device

    result = pb.FrozenDelivery(
        delivery_id=row["id"],
        farm_id=row["farm_id"],
        collector_id=row["collector_id"],
        collector_task_id=row["collector_task_id"],
        point_group=row["point_group"],
        data_level=row["data_level"],
        interval_ms=row["interval_ms"],
        sampling_multiplier=row["sampling_multiplier"],
        source_point_group=row["source_group"],
        sink_id=row["sink_id"],
    )
    result.point_table.ParseFromString(row["point_snapshot"])
    for device in db.execute(
        """SELECT i.*,g.device_group AS "group" FROM inst_device i
        JOIN dev_group_member g ON g.farm_id=i.farm_id AND g.device_id=i.id
        WHERE i.farm_id=? AND g.device_group=? AND i.model_id=? ORDER BY i.id COLLATE BINARY""",
        (row["farm_id"], row["device_group"], row["model_id"]),
    ):
        item = result.devices.add()
        _device(db, device, item)
        # 停用设备保留原索引，运行开关不参与解释。
        item.enabled = True
    if not result.devices:
        raise ValueError(f"分发任务没有设备 {row['id']}")
    return result


def catalog(db: sqlite3.Connection, *, register: bool = False) -> dict[str, pb.FrozenDelivery]:
    """只在新任务发布时写入。读路径及退役任务不得根据现状补造定义。"""
    old = db.row_factory
    db.row_factory = sqlite3.Row
    try:
        result = {}
        for row in db.execute("""SELECT d.*,c.farm_id,t.interval_ms,t.model_id,
            t.point_group AS source_group,t.point_snapshot,a.definition
            FROM task_delivery d JOIN task_collector t ON t.id=d.collector_task_id
            JOIN serv_collector c ON c.id=t.collector_id
            LEFT JOIN delivery_catalog a ON a.id=d.id ORDER BY d.id"""):
            data = row["definition"]
            if not row["retired"]:
                expected = _freeze(db, row).SerializeToString(deterministic=True)
                if data is None and register:
                    db.execute("INSERT INTO delivery_catalog VALUES (?,?)", (row["id"], expected))
                    data = expected
                if data != expected:
                    raise ValueError(f"分发解释变化，须新建任务 {row['id']}")
            if not data:
                raise ValueError("缺失退役任务的冻结定义")
            task = pb.FrozenDelivery.FromString(data)
            if task.delivery_id != row["id"] or task.sink_id != row["sink_id"]:
                raise ValueError("冻结任务身份冲突")
            result[task.delivery_id] = task
        return result
    finally:
        db.row_factory = old
