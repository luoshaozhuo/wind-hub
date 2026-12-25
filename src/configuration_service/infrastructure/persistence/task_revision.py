"""采集与分发定义的增量发布。每条任务固定对应型号、点序和解释规则。"""

from __future__ import annotations

import sqlite3

from configuration_service.infrastructure.persistence.runtime_tables import point_tables
from contracts import configuration_pb2 as pb
from core.configuration.iec104_history import historical_point_readable


def snapshot(db: sqlite3.Connection, model: str) -> bytes:
    """复制完整协议地址、类型、组合单位及业务映射，保留历史解释能力。"""
    device = db.execute(
        "SELECT * FROM inst_device WHERE model_id=? ORDER BY id LIMIT 1", (model,)
    ).fetchone()
    if device is None:
        raise ValueError("采集型号没有设备")
    data = pb.CollectorRuntimeConfig()
    point_tables(db, [device], data.point_tables)
    return data.point_tables[0].SerializeToString(deterministic=True)


def validate_bindings(db: sqlite3.Connection) -> None:
    """只核对当前任务。已退役记录允许引用以往的点表语义。"""
    if db.execute("SELECT version FROM meta_db_version").fetchone()[0] != "2.4.0":
        return
    old = db.row_factory
    db.row_factory = sqlite3.Row
    try:
        seen = set()
        cache: dict[str, bytes] = {}
        for row in db.execute(
            """SELECT t.*,c.farm_id FROM task_collector t
               JOIN serv_collector c ON c.id=t.collector_id WHERE NOT t.retired"""
        ):
            model = row["model_id"]
            if model not in cache:
                cache[model] = snapshot(db, model)
            if row["point_snapshot"] != cache[model]:
                raise ValueError("点表语义变化需要新增采集任务")
            key = (row["farm_id"], row["device_group"], model)
            if key in seen:
                raise ValueError("设备存在重复采集任务")
            seen.add(key)
            if not db.execute(
                'SELECT 1 FROM inst_device WHERE farm_id=? AND "group"=? AND model_id=?', key
            ).fetchone():
                raise ValueError("设备组与型号不匹配")
        for row in db.execute("""SELECT d.*,t.collector_id AS owner,t.device_group AS source_group,
              t.point_group AS source_points,t.retired AS inactive,t.model_id
              FROM task_delivery d JOIN task_collector t ON t.id=d.collector_task_id
              WHERE NOT d.retired"""):
            if (
                row["owner"] != row["collector_id"]
                or row["source_group"] != row["device_group"]
                or row["inactive"]
            ):
                raise ValueError("分发来源不一致或已退役")
            if not row["enabled"]:
                continue
            table = pb.RuntimePointTable.FromString(cache[row["model_id"]])

            readable = [p for p in table.points if historical_point_readable(table.protocol, p)]

            def select(group: str, columns: list[pb.RuntimePoint] = readable) -> set[str]:
                return {p.point_name for p in columns if group == "all" or group in p.point_groups}

            selected = select(row["point_group"])
            if (
                not selected
                or not selected <= select(row["source_points"])
                or (row["delivery_mode"] == "reliable" and len(selected) != len(readable))
            ):
                raise ValueError("分发点集不符合来源点表")
    finally:
        db.row_factory = old


def check_history(current: sqlite3.Connection, candidate: sqlite3.Connection) -> None:
    """在线恢复不得用旧快照撤销退役状态或重新解释历史任务。"""
    if current.execute("SELECT version FROM meta_db_version").fetchone()[0] != "2.4.0":
        return
    if candidate.execute("SELECT version FROM meta_db_version").fetchone()[0] != "2.4.0":
        raise ValueError("禁止在线降级增量任务库")
    for table in ("task_collector", "task_delivery"):
        fixed = [
            col[1]
            for col in current.execute(f"PRAGMA table_info({table})")
            if col[1] not in {"description", "enabled", "retired"}
        ]
        columns = ",".join('"' + name.replace('"', '""') + '"' for name in fixed)
        query = f"SELECT id,retired,{columns} FROM {table}"
        new = {row[0]: tuple(row[1:]) for row in candidate.execute(query)}
        for row in current.execute(query):
            match = new.get(row[0])
            if match is None or match[1:] != tuple(row[2:]) or match[0] < row[1]:
                raise ValueError(f"禁止删除、覆盖或复活历史任务 {table}/{row[0]}")
