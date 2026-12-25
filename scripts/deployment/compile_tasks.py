"""将 2.3 配置副本编译成独立的 2.4 任务库，不修改输入文件或覆盖已有输出。"""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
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


def compile_tasks(db: sqlite3.Connection) -> None:
    """单事务按型号拆分，只合并来源范围与周期相同的双通道任务。"""
    db.row_factory = sqlite3.Row
    if db.execute("SELECT version FROM meta_db_version").fetchone()[0] != "2.3.0":
        raise ValueError("需要 2.3.0 配置副本")
    services = {r["id"]: dict(r) for r in db.execute("SELECT * FROM serv_collector")}
    tasks = list(db.execute("SELECT * FROM task_collector ORDER BY id"))
    deliveries = list(db.execute("SELECT * FROM task_delivery ORDER BY id"))
    db.execute("PRAGMA foreign_keys=OFF")
    db.execute("BEGIN IMMEDIATE")
    try:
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
                        or any(
                            prior[k] != task[k] for k in ("point_group", "interval_ms", "enabled")
                        )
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
        validate_bindings(db)
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("拆分任务后存在未重绑引用，拒绝发布")
        db.commit()
    except BaseException:
        db.rollback()
        raise
    finally:
        db.execute("PRAGMA foreign_keys=ON")


def compile_copy(source: Path, target: Path) -> None:
    """只读打开原库，在独立目录生成并校验目标库。"""
    if target.exists() or target.is_symlink():
        raise FileExistsError(target)
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        output = Path(temp) / "config.db"
        with (
            closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as src,
            closing(sqlite3.connect(output)) as dst,
        ):
            src.backup(dst)
            compile_tasks(dst)
            if dst.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("配置库完整性检查失败")
        os.link(output, target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    compile_copy(args.source, args.target)
