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
_DESIGN = _ROOT / "docs/design/Configuration_Service_软件设计_v2_20.md"
_SEED = _ROOT / "deploy/windhub_configuration.sqlite3"
_NEW_TABLES = {
    "serv_energy_manager",
    "serv_energy_manager_mode",
    "serv_energy_manager_policy",
    "serv_energy_manager_device",
    "serv_energy_manager_point",
}
_NEW_VIEWS = {name + "_view" for name in _NEW_TABLES}
_SCHEMA_VERSION = "2.1.0"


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


def _design_sql(design: Path) -> tuple[str, str, str, set[str], set[str]]:
    source = design.read_text(encoding="utf-8")
    snippets = re.findall(r"```sql\s*\n([\s\S]*?)```", source)
    if not snippets:
        raise ValueError("Configuration design has no SQL blocks")
    all_sql = "\n".join(snippets)
    meta_version_sql = re.search(r'(CREATE TABLE "meta_db_version" \([\s\S]*?\) STRICT)', all_sql)
    if meta_version_sql is None:
        raise ValueError("meta_db_version DDL missing from Configuration design")
    wanted_tables = set(re.findall(r'CREATE TABLE\s+(?:"([^"]+)"|([a-z_]+))', all_sql))
    table_names = {quoted or plain for quoted, plain in wanted_tables}
    view_names = set(re.findall(r"CREATE VIEW\s+([a-z_]+)", all_sql))
    if len(table_names) != 49 or len(view_names) != 22:
        raise ValueError("Configuration design Schema expected 49 tables and 22 Views")
    table_sql = re.search(
        r"(CREATE TABLE serv_energy_manager \([\s\S]*?"
        r"CREATE UNIQUE INDEX ux_energy_manager_point_scope_role[\s\S]*?;)",
        all_sql,
    )
    view_sql = re.search(
        r"(CREATE VIEW serv_energy_manager_view AS[\s\S]*?"
        r"CREATE VIEW serv_energy_manager_point_view AS[\s\S]*?;)",
        all_sql,
    )
    if table_sql is None or view_sql is None:
        raise ValueError("EnergyManager DDL missing from Configuration design")
    if (
        len(re.findall(r"CREATE TABLE serv_energy_manager", table_sql.group(1))) != 5
        or len(re.findall(r"CREATE VIEW serv_energy_manager", view_sql.group(1))) != 5
    ):
        raise ValueError("EnergyManager Schema is not exactly five tables and Views")
    return (
        table_sql.group(1),
        view_sql.group(1),
        meta_version_sql.group(1),
        table_names,
        view_names,
    )


def _execute_statements(db: sqlite3.Connection, sql: str) -> None:
    # This frozen excerpt has no triggers or semicolons inside SQL literals.
    # Execute individual statements to preserve one atomic transaction.
    for statement in sql.split(";"):
        if statement.strip():
            db.execute(statement)


def rehearse(source: Path, design: Path, output: Path | None) -> dict[str, object]:
    if output is not None and (output.exists() or output.resolve() == source.resolve()):
        raise ValueError("refusing to overwrite a configuration database")
    table_sql, view_sql, meta_version_sql, required_tables, required_views = _design_sql(design)
    source_sha256 = hashlib.sha256(source.read_bytes()).hexdigest()
    with closing(sqlite3.connect(f"file:{source.resolve()}?mode=ro", uri=True)) as original:
        _check(original)
        old_tables = _schema(original, "table")
        old_views = _schema(original, "view")
        old_triggers = _schema(original, "trigger")
        versions = original.execute("SELECT version FROM meta_db_version").fetchall()
        upgrade = versions == [("1.0.0",)]
        if not upgrade and versions != [(_SCHEMA_VERSION,)]:
            raise ValueError("unexpected existing SQLite Schema version")
        trigger_count = 56
        if not upgrade and "inst_server" in old_tables:
            ddl = _ROOT / "src/web_admin/src/native-config/infrastructure.sql"
            with closing(sqlite3.connect(":memory:")) as extension:
                extension.executescript(ddl.read_text(encoding="utf-8"))
                actual = _definitions(original)
                for name, definition in _definitions(extension).items():
                    if actual.get(name) != definition:
                        raise ValueError(f"deployment schema mismatch: {name}")
                required_tables |= _schema(extension, "table")
                required_views |= _schema(extension, "view")
                trigger_count += len(_schema(extension, "trigger"))
        expected_tables = required_tables
        expected_views = required_views
        if upgrade:
            expected_tables = (required_tables - _NEW_TABLES) | {"meta_config_revision"}
            expected_views = required_views - _NEW_VIEWS
        if (
            old_tables != expected_tables
            or old_views != expected_views
            or len(old_triggers) != trigger_count
        ):
            raise ValueError("seed Schema differs from the frozen migration baseline")
        preserved = _inventory(original)
        old_definitions = _definitions(original)

        with tempfile.TemporaryDirectory(prefix="configuration-schema-rehearsal-") as temp:
            candidate = Path(temp) / "candidate.sqlite3"
            with closing(sqlite3.connect(candidate)) as target:
                original.backup(target)
                target.execute("PRAGMA foreign_keys=ON")
                target.execute("BEGIN IMMEDIATE")
                try:
                    if upgrade:
                        _execute_statements(target, table_sql)
                        _execute_statements(target, view_sql)
                        # meta_db_version is definition-bound to the target Schema:
                        # replace the 1.0.0 CHECK bound with the frozen 2.1.0 DDL.
                        target.execute("DROP TABLE meta_config_revision")
                        target.execute("DROP TABLE meta_db_version")
                        target.execute(meta_version_sql)
                        target.execute(
                            "INSERT INTO meta_db_version (version) VALUES (?)",
                            (_SCHEMA_VERSION,),
                        )
                    _check(target)
                    if _schema(target, "table") != required_tables:
                        raise ValueError("migrated table inventory is incomplete")
                    if _schema(target, "view") != required_views:
                        raise ValueError("migrated View inventory is incomplete")
                    if _schema(target, "trigger") != old_triggers:
                        raise ValueError("existing Triggers have changed")
                    after_definitions = _definitions(target)
                    sanctioned = {"meta_config_revision", "meta_db_version"}
                    for name, definition in old_definitions.items():
                        if name in sanctioned:
                            continue
                        if after_definitions.get(name) != definition:
                            raise ValueError(f"existing SQLite Schema object changed: {name}")
                    if "ux_energy_manager_point_scope_role" not in after_definitions:
                        raise ValueError("EnergyManager point uniqueness index is missing")
                    if target.execute("SELECT version FROM meta_db_version").fetchall() != [
                        (_SCHEMA_VERSION,)
                    ]:
                        raise ValueError("Schema version update failed")
                    updated = _inventory(target)
                    for table, signature in preserved.items():
                        if table in {"meta_db_version", "meta_config_revision"}:
                            continue
                        if updated.get(table) != signature:
                            raise ValueError(f"existing data changed: {table}")
                    target.commit()
                except Exception:
                    target.rollback()
                    raise
                _check(target)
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
                        _check(published)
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
                "preserved_business_tables": len(preserved.keys() - sanctioned),
                "target_tables": len(required_tables),
                "target_views": len(required_views),
                "target_schema_version": _SCHEMA_VERSION,
                "output": str(output) if output is not None else None,
                "source_modified": False,
            }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=_SEED)
    parser.add_argument("--design", type=Path, default=_DESIGN)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = rehearse(args.source, args.design, args.output)
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
