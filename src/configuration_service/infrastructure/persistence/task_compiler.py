"""将 2.3 配置副本编译成独立的 2.5 任务库，不修改输入文件或覆盖已有输出。"""

from __future__ import annotations

import json
import re
import sqlite3
from typing import Any

from configuration_service.infrastructure.persistence.task_revision import (
    snapshot,
    validate_bindings,
)


def _insert(db: sqlite3.Connection, table: str, values: dict[str, Any]) -> None:
    names = ",".join('"' + key + '"' for key in values)
    params = ",".join("?" for _ in values)
    db.execute(f"INSERT INTO {table} ({names}) VALUES ({params})", tuple(values.values()))


def _schema(db: sqlite3.Connection) -> None:
    """重建三张表，保留已有约束、同场校验及来源外键。"""
    tables = ("serv_collector", "task_collector", "task_delivery")
    resources = list(
        db.execute(
            "SELECT type,name,sql FROM sqlite_schema WHERE (type='view' AND name "
            "IN "
            "('serv_collector_view','task_collector_view','task_delivery_view')) "
            "OR (type='trigger' AND tbl_name IN "
            "('serv_collector','task_collector','task_delivery'))"
        )
    )
    for kind, name, _ in resources:
        db.execute(f'DROP {kind} "{name}"')
    for t in reversed(tables):
        sql = db.execute("SELECT sql FROM sqlite_schema WHERE name=?", (t,)).fetchone()[0]
        db.execute(f"DROP TABLE {t}")
        if t == "serv_collector":
            sql = re.sub(r'(?m)^"delivery_mode".*\n', "", sql)
            sql = sql[: sql.index("CHECK((delivery_mode=")].rstrip().removesuffix(",") + ") STRICT"
        elif t == "task_collector":
            sql = sql.replace(
                "UNIQUE(collector_id,device_group,point_group)",
                "model_id TEXT NOT NULL REFERENCES dev_model(id), point_snapshot BLOB "
                "NOT NULL, retired INTEGER NOT NULL DEFAULT 0 CHECK(retired IN(0,1) "
                "AND retired+enabled<=1)",
            )
        else:
            sql = sql.replace(
                " CHECK(enabled=0 OR",
                " collector_task_id TEXT NOT NULL REFERENCES task_collector(id), "
                "retired INTEGER NOT NULL DEFAULT 0 CHECK(retired IN(0,1) AND "
                "retired+enabled<=1), CHECK(enabled=0 OR",
            )
        db.execute(sql)
    for _, _, sql in resources:
        sql = sql.replace(
            "AND NEW.delivery_mode=c.delivery_mode",
            "AND EXISTS(SELECT 1 FROM task_collector a WHERE "
            "a.id=NEW.collector_task_id AND a.collector_id=c.id AND "
            "a.device_group=NEW.device_group)",
        )
        db.execute(sql)
    for t in tables[1:]:
        mutable = {"description", "enabled", "retired"}
        fixed = ",".join(r[1] for r in db.execute(f"PRAGMA table_info({t})") if r[1] not in mutable)
        for op, event in (
            ("immutable", "UPDATE OF " + fixed),
            ("retain", "DELETE"),
            ("retired", "UPDATE ON " + t + " WHEN OLD.retired=1"),
        ):
            target = event if op == "retired" else event + " ON " + t
            db.execute(
                f"CREATE TRIGGER {t}_{op} BEFORE {target} BEGIN "
                "SELECT RAISE(ABORT,'immutable task'); END"
            )
    db.execute(
        "CREATE UNIQUE INDEX one_active_source ON "
        "task_collector(collector_id,device_group,model_id) WHERE retired=0"
    )
    db.execute("DROP TABLE meta_db_version")
    db.execute(
        "CREATE TABLE meta_db_version(version TEXT PRIMARY KEY NOT NULL "
        "CHECK(version='2.4.0')) STRICT"
    )
    db.execute("INSERT INTO meta_db_version VALUES('2.4.0')")


def _compile_24(db: sqlite3.Connection) -> None:
    """单事务按型号拆分，只合并来源范围与周期相同的双通道任务。"""
    db.row_factory = sqlite3.Row
    if db.execute("SELECT version FROM meta_db_version").fetchone()[0] != "2.3.0":
        raise ValueError("需要 2.3.0 配置副本")
    services = {r["id"]: dict(r) for r in db.execute("SELECT * FROM serv_collector")}
    tasks = list(db.execute("SELECT * FROM task_collector ORDER BY id"))
    deliveries = list(db.execute("SELECT * FROM task_delivery ORDER BY id"))
    _schema(db)
    owners: dict[tuple[str, str, str], dict[str, Any]] = {}
    bindings: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for task in tasks:
        c = services[task["collector_id"]]
        group = task["device_group"]
        models = [
            r[0]
            for r in db.execute(
                "SELECT DISTINCT model_id FROM inst_device WHERE farm_id=? AND "
                '"group"=? ORDER BY model_id',
                (c["farm_id"], group),
            )
        ]
        if not models:
            raise ValueError("采集组为空")
        for model in models:
            key = (c["farm_id"], group, model)
            prior = owners.get(key)
            if prior:
                prev = services[prior["collector_id"]]
                if (
                    prev["broker_id"] != c["broker_id"]
                    or prev["enabled"] != c["enabled"]
                    or any(prior[k] != task[k] for k in ("point_group", "interval_ms", "enabled"))
                ):
                    raise ValueError("同设备存在冲突采集周期、范围或状态")
            else:
                prior = dict(
                    task,
                    id=task["id"] + "-" + model,
                    model_id=model,
                    point_snapshot=snapshot(db, model),
                )
                owners[key] = prior
            choices = bindings.setdefault((task["collector_id"], group), [])
            if prior in choices:
                raise ValueError("来源无法唯一解析")
            choices.append(prior)
    active = {r["collector_id"] for r in owners.values()}
    for c in services.values():
        c.pop("delivery_mode")
        if c["id"] not in active:
            c["enabled"] = 0
        c["max_staleness_ms"] = c["max_staleness_ms"] or 500
        _insert(db, "serv_collector", c)
    for task_def in owners.values():
        _insert(db, "task_collector", task_def)
    for d in deliveries:
        choices = bindings[(d["collector_id"], d["device_group"])]
        mappings = json.loads(d["target_mappings"] or "[]")
        mapped = 0
        for src in choices:
            values = dict(d, collector_id=src["collector_id"], collector_task_id=src["id"])
            if len(choices) > 1:
                values["id"] = d["id"] + "-" + src["model_id"]
            if mappings:
                devices = {
                    v[0]
                    for v in db.execute(
                        'SELECT id FROM inst_device WHERE model_id=? AND "group"=? AND '
                        "farm_id=?",
                        (
                            src["model_id"],
                            src["device_group"],
                            services[src["collector_id"]]["farm_id"],
                        ),
                    )
                }
                selected = [m for m in mappings if m["source_device_id"] in devices]
                mapped += len(selected)
                if not selected:
                    continue
                values["target_mappings"] = json.dumps(selected, ensure_ascii=False)
            _insert(db, "task_delivery", values)
        if mapped != len(mappings):
            raise ValueError("存在未绑定的网关映射")
    if db.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError("拆分任务后存在未重绑引用，拒绝发布")


def _upgrade_graph(db: sqlite3.Connection) -> None:
    """从旧成员列构造同场多对多关系。调用方控制事务。"""
    devices = [dict(r) for r in db.execute("SELECT * FROM inst_device")]
    deliveries = [dict(r) for r in db.execute("SELECT * FROM task_delivery")]
    periods = dict(db.execute("SELECT id,interval_ms FROM task_collector"))
    for table in ("inst_device", "task_delivery"):
        sql = db.execute("SELECT sql FROM sqlite_schema WHERE name=?", (table,)).fetchone()[0]
        triggers = list(
            db.execute(
                "SELECT name,sql FROM sqlite_schema WHERE type='trigger' AND tbl_name=?", (table,)
            )
        )
        db.execute(f"DROP TABLE {table}")
        if table == "inst_device":
            sql = sql.replace('"group" TEXT NOT NULL,', "")
            sql = sql[: sql.index('FOREIGN KEY(farm_id,"group")')] + "UNIQUE(farm_id,id))"
        else:
            sql = (
                sql.replace("period_ms", "heartbeat_ms")
                .replace(
                    "heartbeat_ms INTEGER CHECK(heartbeat_ms>0),",
                    "heartbeat_ms INTEGER CHECK(heartbeat_ms>0), "
                    "sampling_multiplier INTEGER NOT NULL DEFAULT 1 "
                    "CHECK(sampling_multiplier BETWEEN 1 AND 2147483647),",
                )
                .replace(
                    "policy IS NOT NULL AND heartbeat_ms IS NOT NULL",
                    "policy IS NOT NULL AND ((policy='change_with_heartbeat')"
                    "=(heartbeat_ms IS NOT NULL))",
                )
            )
        db.execute(sql)
        for name, statement in triggers:
            if name.startswith("inst_device_scope_"):
                continue
            db.execute(statement.replace("period_ms,", "heartbeat_ms,sampling_multiplier,"))
    db.execute("""CREATE TABLE dev_group_member(
        farm_id TEXT NOT NULL,device_group TEXT NOT NULL,device_id TEXT NOT NULL,
        PRIMARY KEY(farm_id,device_group,device_id),
        FOREIGN KEY(farm_id,device_group) REFERENCES dev_group(farm_id,"group"),
        FOREIGN KEY(farm_id,device_id) REFERENCES inst_device(farm_id,id) ON DELETE CASCADE
        ) STRICT""")
    db.execute("CREATE INDEX member_device ON dev_group_member(device_id)")
    db.execute("DROP INDEX one_active_source")
    db.execute("DROP VIEW inst_device_view")
    db.execute("""CREATE VIEW inst_device_view AS
        SELECT d.*,f.name AS farm_name,m.device_type,m.point_table_name,
        COALESCE((SELECT g.device_group FROM dev_group_member g
          JOIN task_collector t ON t.device_group=g.device_group AND t.model_id=d.model_id
          JOIN serv_collector c ON c.id=t.collector_id AND c.farm_id=g.farm_id
          WHERE g.device_id=d.id AND t.enabled AND NOT t.retired AND c.enabled
          ORDER BY t.id LIMIT 1),'') AS "group"
        FROM inst_device d JOIN dev_farm f ON f.id=d.farm_id JOIN dev_model m ON m.id=d.model_id""")
    for device in devices:
        group = device.pop("group")
        _insert(db, "inst_device", device)
        db.execute(
            "INSERT INTO dev_group_member VALUES(?,?,?)", (device["farm_id"], group, device["id"])
        )
    for d in deliveries:
        period = d.pop("period_ms")
        d["heartbeat_ms"] = period if d["policy"] == "change_with_heartbeat" else None
        if d["policy"] == "periodic":
            multiple, rem = divmod(period, periods[d["collector_task_id"]])
            if rem or multiple < 1:
                raise ValueError(f"分发周期非采样周期正整数倍: {d['id']}")
            d["sampling_multiplier"] = multiple
        _insert(db, "task_delivery", d)
    db.execute("DROP TABLE meta_db_version")
    db.execute("""CREATE TABLE meta_db_version(version TEXT PRIMARY KEY NOT NULL
                  CHECK(version='2.5.0')) STRICT""")
    db.execute("INSERT INTO meta_db_version VALUES('2.5.0')")


def compile_tasks(db: sqlite3.Connection) -> None:
    """在离线副本编译 2.3 或 2.4 任务。升级失败不可发布中间副本。"""
    version = db.execute("SELECT version FROM meta_db_version").fetchone()[0]
    if version not in {"2.3.0", "2.4.0"}:
        raise ValueError("需要 2.3.0 或 2.4.0 配置副本")
    if db.in_transaction:
        raise ValueError("升级需独占配置副本")
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=OFF")
    try:
        db.execute("BEGIN IMMEDIATE")
        if version == "2.3.0":
            _compile_24(db)
        _upgrade_graph(db)
        validate_bindings(db)
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("2.5 配置存在无效关联")
        db.commit()
    except BaseException:
        db.rollback()
        raise
    finally:
        db.execute("PRAGMA foreign_keys=ON")
