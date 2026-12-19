"""Normalize one release SQLite Seed to the deployed Service IDs without data loss.

Operate only on a NEW output file.  Every FK, trigger, Task and existing Farm
record is preserved, including the distinct non-simulation Farm resources.
"""

from __future__ import annotations

import argparse
import os
import sqlite3
import stat
import tempfile
from pathlib import Path

# The order moves occupied canonical IDs out of the way before reassigning the
# real simulation Service.  Rename is implemented as copy/rebind/delete because
# service primary keys are deliberately referenced with ON UPDATE RESTRICT.
_RENAMES: tuple[tuple[str, str, str, str], ...] = (
    ("serv_collector", "collector-realtime", "collector-farm-a", "collector-farm-a"),
    ("serv_collector", "collector-sim", "collector-realtime", "collector-realtime"),
    ("serv_data_generator", "data-generator", "data-generator-farm-a", "data-generator-farm-a"),
    ("serv_data_generator", "data-generator-sim", "data-generator", "data-generator"),
    ("serv_commander", "commander", "commander-farm-a", "commander-farm-a"),
    ("serv_commander", "commander-sim", "commander-main", "commander"),
    ("serv_sink", "sink-west", "sink-main", "sink"),
    ("serv_gateway", "gateway", "gateway-g1", "gateway-g1"),
    ("serv_gateway", "gateway-sim", "gateway-g2", "gateway-g2"),
)
_REFERENCES: dict[str, tuple[tuple[str, str], ...]] = {
    "serv_collector": (("task_collector", "collector_id"), ("task_delivery", "collector_id")),
    "serv_commander": (("task_commander", "commander_id"),),
    "serv_data_generator": (("task_data_generator", "generator_id"),),
    "serv_sink": (("task_delivery", "sink_service_id"),),
    "serv_gateway": (("task_gateway", "gateway_id"),),
}
_EXPECTED: tuple[tuple[str, str], ...] = (
    ("serv_collector", "collector-realtime"),
    ("serv_collector", "collector-reliable"),
    ("serv_sink", "sink-main"),
    ("serv_storage", "storage-main"),
    ("serv_commander", "commander-main"),
    ("serv_gateway", "gateway-g1"),
    ("serv_gateway", "gateway-g2"),
    ("serv_data_generator", "data-generator"),
)


def _one(db: sqlite3.Connection, table: str, service_id: str) -> bool:
    return db.execute(f"SELECT 1 FROM {table} WHERE id=?", (service_id,)).fetchone() is not None


def _rebind(
    db: sqlite3.Connection,
    table: str,
    old: str,
    new: str,
    hostname: str,
) -> bool:
    if old == new:
        return False
    if not _one(db, table, old):
        if _one(db, table, new):
            return False
        raise ValueError(f"missing Source and Target Service {table}:{old} -> {new}")
    if _one(db, table, new):
        raise ValueError(f"both Source and Target Service exist: {table}:{old} / {new}")
    columns = [row[1] for row in db.execute(f"PRAGMA table_info({table})")]
    source = db.execute(f"SELECT * FROM {table} WHERE id=?", (old,)).fetchone()
    if source is None:
        raise AssertionError("source disappeared during transaction")
    values = dict(zip(columns, source, strict=True))
    values.update(id=new, name=new, hostname=hostname)
    names = ",".join(f'"{column}"' for column in columns)
    placeholders = ",".join("?" for _ in columns)
    db.execute(
        f"INSERT INTO {table} ({names}) VALUES ({placeholders})",
        tuple(values[column] for column in columns),
    )
    for child, field in _REFERENCES[table]:
        db.execute(f"UPDATE {child} SET {field}=? WHERE {field}=?", (new, old))
    db.execute(f"DELETE FROM {table} WHERE id=?", (old,))
    return True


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
    modes = dict(
        db.execute(
            "SELECT id, delivery_mode FROM serv_collector "
            "WHERE id IN ('collector-realtime','collector-reliable')"
        )
    )
    if modes != {"collector-realtime": "realtime", "collector-reliable": "reliable"}:
        raise ValueError(f"Collector channel identity/mode mismatch: {modes}")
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
    if len(triggers) != 56:
        raise ValueError("unexpected Configuration Trigger inventory")
    if db.execute("SELECT version FROM meta_db_version").fetchall() != [("2.3.0",)]:
        raise ValueError("unsupported SQLite Schema version")


def validate_standard_seed(source: Path) -> None:
    """Reject a release Seed that has not been normalized and verified."""
    if source.is_symlink() or not source.is_file():
        raise ValueError("standard Seed must be a regular file")
    source = source.resolve(strict=True)
    with sqlite3.connect(f"file:{source}?mode=ro", uri=True) as db:
        _verify(db)


def align_seed(source: Path, output: Path) -> int:
    """Write an atomic, verified output; never mutate the input Seed in-place."""
    source = source.resolve(strict=True)
    output = output.absolute()
    if output.exists() or output.is_symlink() or source == output:
        raise ValueError("output must be a new, separate regular file path")
    if not output.parent.is_dir() or output.parent.is_symlink():
        raise ValueError("output directory must exist and must not be a symlink")
    fd, name = tempfile.mkstemp(prefix=".windhub-seed-", dir=output.parent)
    os.close(fd)
    tmp = Path(name)
    changes = 0
    try:
        with (
            sqlite3.connect(f"file:{source}?mode=ro", uri=True) as origin,
            sqlite3.connect(tmp) as target,
        ):
            origin.backup(target)
        with sqlite3.connect(tmp) as db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            try:
                for table, old, new, hostname in _RENAMES:
                    changes += int(_rebind(db, table, old, new, hostname))
                _verify(db)
                db.commit()
            except BaseException:
                db.rollback()
                raise
            _verify(db)
        os.chmod(tmp, 0o600)
        os.replace(tmp, output)
    finally:
        tmp.unlink(missing_ok=True)
    return changes


def normalize_standard_seed(source: Path) -> int:
    """Atomically replace a Seed only after an independently verified migration."""
    if source.is_symlink() or not source.is_file():
        raise ValueError("standard Seed must be an existing regular file")
    source = source.absolute()
    file_mode = stat.S_IMODE(source.stat().st_mode)
    try:
        validate_standard_seed(source)
    except (ValueError, sqlite3.DatabaseError):
        pass
    else:
        return 0

    with tempfile.TemporaryDirectory(prefix=".windhub-normalized-", dir=source.parent) as path:
        staged = Path(path) / "seed.sqlite3"
        changes = align_seed(source, staged)
        validate_standard_seed(staged)
        os.chmod(staged, file_mode)
        os.replace(staged, source)
    return changes


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--output", type=Path)
    action.add_argument("--verify", action="store_true")
    action.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    if args.verify:
        validate_standard_seed(args.source)
        print(f"Standard Seed verified: {args.source}")
        return 0
    if args.apply:
        count = normalize_standard_seed(args.source)
        print(f"Standard Seed verified and applied; {count} Service IDs normalized: {args.source}")
        return 0
    count = align_seed(args.source, args.output)
    print(f"Seed verified; {count} Service IDs normalized: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
