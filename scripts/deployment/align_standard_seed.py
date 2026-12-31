"""只读校验种子库或创建独立副本，拒绝覆盖。"""

from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

_EXPECTED: tuple[tuple[str, str], ...] = (
    ("serv_collector", "collector"),
    ("serv_sink", "sink-main"),
    ("serv_storage", "storage-main"),
    ("serv_commander", "commander-main"),
    ("serv_gateway", "gateway-g1"),
    ("serv_gateway", "gateway-g2"),
    ("serv_data_generator", "data-generator"),
)


def _one(db: sqlite3.Connection, table: str, service_id: str) -> bool:
    return db.execute(f"SELECT 1 FROM {table} WHERE id=?", (service_id,)).fetchone() is not None


def _verify(db: sqlite3.Connection) -> None:
    if db.execute("PRAGMA integrity_check").fetchone() != ("ok",):
        raise ValueError("SQLite integrity check failed")
    violations = db.execute("PRAGMA foreign_key_check").fetchall()
    if violations:
        raise ValueError(f"SQLite foreign key violations: {violations[:5]}")
    for table, identity in _EXPECTED:
        if not _one(db, table, identity):
            raise ValueError(f"missing standard Service {table}:{identity}")
    # The canonical execution world is the simulation Farm.  Other Farm
    # records remain available under their own IDs, not copied per test.
    for table, identity in _EXPECTED:
        if table == "serv_storage":
            continue
        farm = db.execute(f"SELECT farm_id FROM {table} WHERE id=?", (identity,)).fetchone()
        if farm != ("simulation",):
            raise ValueError(f"{identity} is not in simulation Farm: {farm}")
    storage_farms = set(
        db.execute(
            "SELECT farm_id FROM serv_storage_farm WHERE storage_id='storage-main'"
        ).fetchall()
    )
    if ("simulation",) not in storage_farms:
        raise ValueError("Storage does not serve the simulation Farm")
    if db.execute(
        "SELECT id FROM serv_collector WHERE enabled AND farm_id='simulation'"
    ).fetchall() != [("collector",)]:
        raise ValueError("expected a single active collector")
    required_tasks = (
        ("task_gateway", "gateway_id", "gateway-g1", 1),
        ("task_gateway", "gateway_id", "gateway-g2", 5),
        ("task_commander", "commander_id", "commander-main", 1),
        ("task_data_generator", "generator_id", "data-generator", 1),
        ("task_delivery", "sink_service_id", "sink-main", 3),
    )
    for task_table, column, identity, minimum in required_tasks:
        count = db.execute(
            f"SELECT COUNT(*) FROM {task_table} WHERE {column}=?",
            (identity,),
        ).fetchone()[0]
        if count < minimum:
            raise ValueError(f"Missing standard {task_table} tasks for {identity}")
    triggers = {row[0] for row in db.execute("SELECT name FROM sqlite_schema WHERE type='trigger'")}
    if db.execute("SELECT 1 FROM sqlite_schema WHERE name='inst_server'").fetchone():
        extra = {"dependency_connect", "dependency_rebind", "infrastructure_bound", "server_bound"}
        if not extra.issubset(triggers):
            raise ValueError("incomplete infrastructure trigger inventory")
        triggers -= extra
        if db.execute("SELECT 1 FROM infrastructure_conflict LIMIT 1").fetchone():
            raise ValueError("inconsistent infrastructure binding")
    if (
        len(triggers) != 60
        or not {"delivery_catalog_retain", "delivery_catalog_immutable"} <= triggers
    ):
        raise ValueError("unexpected Configuration Trigger inventory")
    if db.execute("SELECT version FROM meta_db_version").fetchall() != [("wind-hub",)]:
        raise ValueError("unsupported SQLite Schema version")


def validate_standard_seed(source: Path) -> None:
    """Reject a release Seed that has not been normalized and verified."""
    if source.is_symlink() or not source.is_file():
        raise ValueError("standard Seed must be a regular file")
    source = source.resolve(strict=True)
    with sqlite3.connect(f"file:{source}?mode=ro", uri=True) as db:
        _verify(db)


def align_seed(source: Path, output: Path) -> int:
    """复制已通过验证的种子，绝不重写服务身份。"""
    validate_standard_seed(source)
    with output.open("xb") as f:
        f.write(source.read_bytes())
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--output", type=Path)
    action.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if args.verify:
        validate_standard_seed(args.source)
        print(f"Standard Seed verified: {args.source}")
        return 0
    align_seed(args.source, args.output)
    print(f"Seed verified: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
