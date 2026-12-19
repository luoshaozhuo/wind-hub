"""Rehearse the frozen Configuration Schema upgrade on an isolated SQLite copy.

The committed seed is always opened read-only. Without --output the migrated
copy is discarded. With --output an existing path is never overwritten.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_TEMPLATE = _ROOT / "src/web_admin/src/native-config/template-2.3.0.sql"
_SEED = _ROOT / "deploy/windhub_configuration.sqlite3"
_SCHEMA_VERSION = "2.3.0"
# 除外键外，成员、依赖的插入触发器还要求所有相关协议扩展先就绪。
_COPY_ORDER = """
dev_farm inst_broker inst_server inst_sink meta_datatype meta_iec104_cot meta_iec104_type
meta_protocol meta_quantity pt_group pt_set serv_configuration dev_group inst_infrastructure
inst_server_farm inst_sink_ext_gateway inst_sink_ext_kafka inst_sink_ext_modbus inst_sink_ext_redis
meta_protocol_datatype meta_unit pt_table serv_collector serv_commander serv_data_generator
serv_energy_manager serv_gateway serv_sink dev_model pt_business_point serv_energy_manager_mode
serv_storage task_collector task_data_generator task_delivery inst_dependency inst_device pt_point
serv_energy_manager_policy serv_storage_farm inst_dev_ext_ads inst_dev_ext_iec104
inst_dev_ext_modbus
pt_point_ext_ads pt_point_ext_iec104 pt_point_ext_modbus pt_point_group serv_energy_manager_device
serv_energy_manager_point task_gateway pt_member task_commander
serv_energy_evaluator serv_evaluation_basis serv_evaluation_rule task_evaluation
serv_energy_trial serv_domain_policy
""".split()


def _check(db: sqlite3.Connection) -> None:
    db.execute("PRAGMA foreign_keys=ON")
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("SQLite integrity_check failed")
    if db.execute("PRAGMA foreign_key_check").fetchone() is not None:
        raise ValueError("SQLite foreign_key_check failed")


def _schema(db: sqlite3.Connection, kind: str) -> set[str]:
    return {
        name
        for (name,) in db.execute("SELECT name FROM sqlite_schema WHERE type=?", (kind,))
        if not name.startswith("sqlite_")
    }


def _digest_rows(db: sqlite3.Connection, table: str) -> tuple[int, str]:
    if re.fullmatch(r"[a-z][a-z0-9_]*", table) is None:
        raise ValueError(f"unsafe SQLite identifier: {table}")
    rows = [repr(tuple(row)).encode("utf-8") for row in db.execute(f'SELECT * FROM "{table}"')]
    digest = hashlib.sha256()
    for row in sorted(rows):
        digest.update(len(row).to_bytes(8, "big"))
        digest.update(row)
    return len(rows), digest.hexdigest()


def _inventory(db: sqlite3.Connection) -> dict[str, tuple[int, str]]:
    return {name: _digest_rows(db, name) for name in sorted(_schema(db, "table"))}


def _definitions(db: sqlite3.Connection) -> dict[str, tuple[str, str | None]]:
    """Capture every existing user-defined Schema object, including Triggers."""
    return {
        name: (kind, sql)
        for kind, name, sql in db.execute(
            "SELECT type,name,sql FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%'"
        )
    }


def _verify_source(db: sqlite3.Connection, version: str) -> None:
    """仅接受冻结的旧库或完整目标库，旧库可缺整套部署扩展。"""
    if version not in {"2.1.0", _SCHEMA_VERSION}:
        raise ValueError("unexpected existing SQLite Schema version")
    with closing(sqlite3.connect(":memory:")) as reference:
        template = _TEMPLATE.with_name(f"template-{version}.sql")
        reference.executescript(template.read_text(encoding="utf-8"))
        if version == "2.1.0" and "inst_server" in _schema(db, "table"):
            reference.executescript(
                _TEMPLATE.with_name("infrastructure.sql").read_text(encoding="utf-8")
            )
        expected = _definitions(reference)
        actual = _definitions(db)
        # SQLite ALTER TABLE 将三个拉取字段放在同一行。
        if version == "2.1.0" and "serv_sink" in actual:
            with closing(sqlite3.connect(":memory:")) as current:
                current.executescript(_TEMPLATE.read_text(encoding="utf-8"))
                expected["serv_sink"] = _definitions(current)["serv_sink"]
            kind, sql = actual["serv_sink"]
            actual["serv_sink"] = kind, (sql or "").replace(', "pull_max_', ',\n"pull_max_')
        if actual != expected:
            raise ValueError("seed Schema differs from the frozen migration baseline")


def _verify_copy(db: sqlite3.Connection, inventory: dict[str, tuple[int, str]]) -> None:
    _check(db)
    if _inventory(db) != inventory:
        raise ValueError("restored data differs from migrated database")
    for view in _schema(db, "view"):
        db.execute(f'SELECT count(*) FROM "{view}"').fetchone()
    if db.execute("SELECT 1 FROM infrastructure_conflict LIMIT 1").fetchone():
        raise ValueError("deployment resource conflict")


def rehearse(source: Path, output: Path | None) -> dict[str, object]:
    """只读打开源库，在隔离空库中迁移并复核恢复结果。"""
    if output is not None and (output.exists() or output.resolve() == source.resolve()):
        raise ValueError("refusing to overwrite a configuration database")
    source_sha256 = hashlib.sha256(source.read_bytes()).hexdigest()
    uri = source.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as original:
        original.execute("BEGIN")
        _check(original)
        versions = original.execute("SELECT version FROM meta_db_version").fetchall()
        if len(versions) != 1:
            raise ValueError("expected exactly one schema version")
        _verify_source(original, versions[0][0])
        old_tables = _schema(original, "table")
        old_views = _schema(original, "view")
        old_triggers = _schema(original, "trigger")
        preserved = _inventory(original)
        del preserved["meta_db_version"]
        with tempfile.TemporaryDirectory(prefix="configuration-schema-rehearsal-") as temp:
            candidate = Path(temp) / "candidate.sqlite3"
            with closing(sqlite3.connect(candidate, uri=True)) as target:
                target.execute("PRAGMA foreign_keys=ON")
                target.executescript(_TEMPLATE.read_text(encoding="utf-8"))
                required_tables = _schema(target, "table")
                required_views = _schema(target, "view")
                if (
                    required_tables != set(_COPY_ORDER) | {"meta_db_version"}
                    or len(required_tables) != 59
                    or len(required_views) != 30
                    or len(_schema(target, "trigger")) != 60
                ):
                    raise ValueError("incomplete migration template")
                target.execute("ATTACH DATABASE ? AS legacy", (uri,))
                with target:
                    target.execute("BEGIN")
                    target.execute("PRAGMA defer_foreign_keys=ON")
                    target.execute(
                        "INSERT INTO meta_db_version(version) VALUES (?)", (_SCHEMA_VERSION,)
                    )
                    for table in _COPY_ORDER:
                        if table not in preserved:
                            continue
                        cols = ",".join(
                            f'"{r[1]}"' for r in original.execute(f'PRAGMA table_info("{table}")')
                        )
                        target.execute(
                            f'INSERT INTO main."{table}" ({cols}) '
                            f'SELECT {cols} FROM legacy."{table}"'
                        )
                    updated = _inventory(target)
                    for table, signature in preserved.items():
                        if updated[table] != signature:
                            raise ValueError(f"existing data changed: {table}")
                        for left, right in (("main", "legacy"), ("legacy", "main")):
                            if target.execute(
                                f'SELECT * FROM {left}."{table}" EXCEPT '
                                f'SELECT * FROM {right}."{table}" LIMIT 1'
                            ).fetchone():
                                raise ValueError(f"migration mismatch: {table}")
                    _verify_copy(target, updated)
            with (
                closing(sqlite3.connect(candidate.as_uri() + "?mode=ro", uri=True)) as reopened,
                closing(sqlite3.connect(":memory:")) as restored,
            ):
                _verify_copy(reopened, updated)
                reopened.backup(restored)
                _verify_copy(restored, updated)
            if hashlib.sha256(source.read_bytes()).hexdigest() != source_sha256:
                raise ValueError("source changed during migration")
            if output is not None:
                output.parent.mkdir(parents=True, exist_ok=True)
                created = False
                try:
                    with output.open("xb") as outgoing:
                        created = True
                        with candidate.open("rb") as incoming:
                            shutil.copyfileobj(incoming, outgoing)
                        outgoing.flush()
                        os.fsync(outgoing.fileno())
                    with closing(
                        sqlite3.connect(f"file:{output.resolve()}?mode=ro", uri=True)
                    ) as published:
                        _verify_copy(published, updated)
                        if _schema(published, "table") != required_tables:
                            raise ValueError("published candidate has an incomplete Schema")
                except Exception:
                    if created:
                        output.unlink(missing_ok=True)
                    raise
            if hashlib.sha256(source.read_bytes()).hexdigest() != source_sha256:
                raise ValueError("source seed changed during migration rehearsal")
            return {
                "source": str(source),
                "source_tables": len(old_tables),
                "source_views": len(old_views),
                "source_triggers": len(old_triggers),
                "preserved_business_tables": len(preserved),
                "target_tables": len(required_tables),
                "target_views": len(required_views),
                "target_schema_version": _SCHEMA_VERSION,
                "output": str(output) if output is not None else None,
                "source_modified": False,
            }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=_SEED)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = rehearse(args.source, args.output)
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
