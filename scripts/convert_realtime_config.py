"""将旧配置离线转换至新文件。原文件、业务数据和旧审计库保持不变。"""

from __future__ import annotations

import argparse
import sqlite3
from contextlib import closing
from pathlib import Path

_REMOVED = {
    "serv_commander": {
        "storage_warning_ratio",
        "audit_subject",
        "cleanup_interval_seconds",
        "audit_nats_servers",
        "audit_retry_max_ms",
        "audit_retry_base_ms",
        "retention_seconds",
        "audit_stream",
    },
    "serv_data_generator": {"buffer_max_batches", "recording_directory", "recording_enabled"},
    "inst_dependency": {"commander_id"},
}


def convert(source: Path, destination: Path) -> None:
    schema = (
        Path(__file__).resolve().parents[1] / "src/web_admin/src/native-config/configuration.sql"
    )
    uri = source.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(":memory:")) as model:
        model.executescript(schema.read_text(encoding="utf-8"))
        objects = model.execute(
            "SELECT type,name,sql FROM sqlite_master WHERE sql IS NOT NULL"
            " AND name NOT LIKE 'sqlite_%' ORDER BY type!='table'"
        ).fetchall()
    destination.touch(exist_ok=False)
    try:
        with closing(sqlite3.connect(destination, uri=True)) as db, db:
            db.execute("ATTACH DATABASE ? AS old", (uri,))
            tables = {name for kind, name, _ in objects if kind == "table"}
            if tables != {
                name
                for (name,) in db.execute(
                    "SELECT name FROM old.sqlite_master WHERE type='table'"
                    " AND name NOT LIKE 'sqlite_%'"
                )
            }:
                raise ValueError("unexpected configuration tables")
            db.execute("BEGIN")
            for kind, name, sql in objects:
                db.execute(sql)
                if kind != "table":
                    continue
                target = [row[1] for row in db.execute(f'PRAGMA main.table_info("{name}")')]
                source_cols = {row[1] for row in db.execute(f'PRAGMA old.table_xinfo("{name}")')}
                schema_cols = {row[1] for row in db.execute(f'PRAGMA main.table_xinfo("{name}")')}
                if name == "serv_collector" and "redis_connection_ratio" not in source_cols:
                    target.remove("redis_connection_ratio")
                    schema_cols.remove("redis_connection_ratio")
                if source_cols not in (schema_cols, schema_cols | _REMOVED.get(name, set())):
                    raise ValueError(f"unexpected configuration columns: {name}")
                cols = ",".join(f'"{column}"' for column in target)
                where = (
                    " WHERE commander_id IS NULL"
                    if name == "inst_dependency" and "commander_id" in source_cols
                    else ""
                )
                db.execute(
                    f'INSERT INTO main."{name}" ({cols}) SELECT {cols} FROM old."{name}"' + where
                )
            for key in ("application_id", "user_version"):
                value = db.execute(f"PRAGMA old.{key}").fetchone()[0]
                db.execute(f"PRAGMA main.{key}={value}")
            if db.execute("PRAGMA foreign_key_check").fetchone() or db.execute(
                "PRAGMA integrity_check"
            ).fetchone() != ("ok",):
                raise ValueError("invalid migrated configuration")
    except BaseException:
        destination.unlink()
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    convert(args.source, args.destination)
