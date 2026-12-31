#!/usr/bin/env python3
"""Build a release baseline from a trusted, checked-in WindHub SQLite snapshot."""

import argparse
import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

SEED_TABLES = (
    "meta_db_version",
    "meta_protocol",
    "meta_datatype",
    "meta_protocol_datatype",
    "meta_iec104_type",
    "meta_iec104_cot",
    "meta_quantity",
    "meta_unit",
    "pt_business_point",
)
# Schema wind-hub requires the Config Service self-record. These are project
# bootstrap defaults, not copied site deployment settings.
BOOTSTRAP = (
    "configuration",
    "configuration",
    "configuration",
    51060,
    "127.0.0.1",
    "WindHub release baseline; unconfigured site.",
    "/var/lib/wind-hub/configuration/configuration.db",
    "/var/backups/wind-hub/configuration",
    1048576,
    10000,
    1,
    32,
    100,
    16,
)


def ident(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def catalog(db: sqlite3.Connection) -> list[tuple[str, str, str, str]]:
    return db.execute(
        """SELECT type,name,tbl_name,sql FROM sqlite_schema
           WHERE name NOT GLOB 'sqlite_*' ORDER BY type,name"""
    ).fetchall()


def stable_rows(db: sqlite3.Connection, table: str) -> list[tuple[object, ...]]:
    return db.execute(f"SELECT * FROM {ident(table)} ORDER BY rowid").fetchall()


def verify(db: sqlite3.Connection) -> None:
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("SQLite integrity check failed")
    if db.execute("PRAGMA foreign_key_check").fetchall():
        raise ValueError("SQLite foreign key check failed")


def build(source: Path, output: Path, revision: str) -> dict[str, object]:
    if source.resolve() == output.resolve():
        raise ValueError("Input and output must be different files")
    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as original:
        verify(original)
        if stable_rows(original, "meta_db_version") != [("wind-hub",)]:
            raise ValueError("This baseline builder expects exactly schema wind-hub")
        objects = catalog(original)
        tables = [name for kind, name, _, _ in objects if kind == "table"]
        seeds = {name: stable_rows(original, name) for name in SEED_TABLES}
        with TemporaryDirectory(dir=output.resolve().parent) as tmp:
            candidate = Path(tmp) / "candidate.sqlite3"
            with closing(sqlite3.connect(candidate)) as clean:
                clean.execute(
                    f"PRAGMA page_size={original.execute('PRAGMA page_size').fetchone()[0]}"
                )
                clean.execute("PRAGMA foreign_keys=OFF")
                with clean:
                    for kind, _, _, sql in objects:
                        if kind == "table":
                            clean.execute(sql)
                    for table, rows in seeds.items():
                        if rows:
                            placeholders = ",".join("?" * len(rows[0]))
                            clean.executemany(
                                f"INSERT INTO {ident(table)} VALUES ({placeholders})",
                                rows,
                            )
                    clean.execute(
                        'INSERT INTO pt_group ("group",description) VALUES (?,?)',
                        ("acquisition", "采集点"),
                    )
                    clean.execute(
                        "INSERT INTO serv_configuration VALUES ("
                        + ",".join("?" * len(BOOTSTRAP))
                        + ")",
                        BOOTSTRAP,
                    )
                    for kind, _, _, sql in objects:
                        if kind != "table":
                            clean.execute(sql)
                clean.execute("PRAGMA foreign_keys=ON")
                verify(clean)
                if catalog(clean) != objects:
                    raise ValueError("Release and baseline schema differ")
                for table, rows in seeds.items():
                    if stable_rows(clean, table) != rows:
                        raise ValueError(f"Release seed mismatch: {table}")
                non_seed = [
                    name
                    for name in tables
                    if name not in seeds and name not in ("serv_configuration", "pt_group")
                ]
                for table in non_seed:
                    if clean.execute(f"SELECT count(*) FROM {ident(table)}").fetchone() != (0,):
                        raise ValueError(f"Unexpected project or site records: {table}")
            candidate.replace(output)
    return {
        "schema_version": "wind-hub",
        "source_revision": revision,
        "source_path": "deploy/windhub_configuration.sqlite3",
        "source_sha256": digest(source),
        "original_db_sha256": digest(output),
        "original_db_size": output.stat().st_size,
        "schema_objects": {
            kind: sum(row[0] == kind for row in objects)
            for kind in ("table", "view", "trigger", "index")
        },
        "seed_rows": {table: len(rows) for table, rows in seeds.items()},
        "bootstrap_rows": {"serv_configuration": 1, "pt_group": 1},
        "empty_tables": non_seed,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--manifest", type=Path)
    args = parser.parse_args()
    manifest = build(args.source, args.output, args.source_revision)
    result = json.dumps(manifest, indent=2) + "\n"
    if args.manifest:
        args.manifest.write_text(result, encoding="utf-8")
    print(result, end="")


if __name__ == "__main__":
    main()
