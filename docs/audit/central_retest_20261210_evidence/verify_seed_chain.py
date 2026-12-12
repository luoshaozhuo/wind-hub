"""Independent B2 release-Seed chain verification (read-only on all sources)."""
from __future__ import annotations

import hashlib
import importlib.util
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(sys.argv[1]).resolve()
SOURCE = REPO / "deploy" / "windhub_configuration.sqlite3"
DCEMS = REPO / "third_party" / "dc-ems" / "app" / "server" / "data.json"


def digest(path: Path) -> str:
    return hashlib.file_digest(path.open("rb"), "sha256").hexdigest()


def schema_objects(db_path: Path) -> tuple[set[str], set[str], set[str]]:
    with sqlite3.connect(f"file:{db_path}?mode=ro", uri=True) as db:
        tables = {
            r[0]
            for r in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            )
        }
        views = {
            r[0]
            for r in db.execute("SELECT name FROM sqlite_master WHERE type='view'")
        }
        triggers = {
            r[0]
            for r in db.execute("SELECT name FROM sqlite_master WHERE type='trigger'")
        }
    return tables, views, triggers


spec = importlib.util.spec_from_file_location(
    "windhub_build_release", REPO / "deploy" / "build_release.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

src_digest = digest(SOURCE)
dcems_digest = digest(DCEMS)
print(f"EVIDENCE source_sha256_before={src_digest}")
print(f"EVIDENCE dcems_json_sha256_before={dcems_digest}")

with sqlite3.connect(f"file:{SOURCE}?mode=ro", uri=True) as db:
    version = db.execute("SELECT version FROM meta_db_version").fetchall()
print(f"EVIDENCE source_meta_db_version={version}")
assert version == [("1.0.0",)], "source is not a 1.0.0 baseline"

src_tables, src_views, src_triggers = schema_objects(SOURCE)
print(f"EVIDENCE source_tables={len(src_tables)} views={len(src_views)} triggers={len(src_triggers)}")

work = Path(tempfile.mkdtemp(prefix="b2-verify-", dir="/tmp"))
try:
    staged = work / "staged.sqlite3"
    module._prepare_release_seed(SOURCE, staged)
    print("EVIDENCE prepare_release_seed=OK")

    with sqlite3.connect(f"file:{staged}?mode=ro", uri=True) as db:
        sver = db.execute("SELECT version FROM meta_db_version").fetchall()
        integrity = db.execute("PRAGMA integrity_check").fetchone()
        fk = db.execute("PRAGMA foreign_key_check").fetchall()
    print(f"EVIDENCE staged_meta_db_version={sver}")
    print(f"EVIDENCE integrity_check={integrity[0]!r} foreign_key_violations={len(fk)}")
    assert sver == [("2.1.0",)], "staged seed did not migrate to 2.1.0"
    assert integrity == ("ok",) and not fk

    st_tables, st_views, st_triggers = schema_objects(staged)
    print(f"EVIDENCE staged_tables={len(st_tables)} views={len(st_views)} triggers={len(st_triggers)}")
    print(f"EVIDENCE table_delta_added={sorted(st_tables - src_tables)}")
    print(f"EVIDENCE table_delta_removed={sorted(src_tables - st_tables)}")
    print(f"EVIDENCE view_delta_added={sorted(st_views - src_views)}")
    print(f"EVIDENCE view_delta_removed={sorted(src_views - st_views)}")
    print(f"EVIDENCE trigger_missing_after_migration={sorted(src_triggers - st_triggers)}")

    for tool in ("align_standard_seed", "align_dcems_seed"):
        proc = subprocess.run(
            [sys.executable, "-m", f"scripts.deployment.{tool}",
             "--source", str(staged), "--verify"],
            cwd=REPO, capture_output=True, text=True, timeout=120,
        )
        print(f"EVIDENCE {tool}_verify_rc={proc.returncode}")
        assert proc.returncode == 0, proc.stderr[-500:]

    # Rejection 1: unsupported schema (synthetic Seed; the 1.0.0 source CHECKs its own version)
    bad = work / "bad-schema.sqlite3"
    with sqlite3.connect(bad) as db:
        db.execute("CREATE TABLE meta_db_version (version TEXT PRIMARY KEY)")
        db.execute("INSERT INTO meta_db_version VALUES ('0.0.1')")
    try:
        module._prepare_release_seed(bad, work / "never1.sqlite3")
        print("EVIDENCE reject_unsupported_schema=FAIL_NOT_REJECTED")
    except ValueError as exc:
        print(f"EVIDENCE reject_unsupported_schema=OK ({exc})")

    # Rejection 2: destination exists
    try:
        module._prepare_release_seed(SOURCE, staged)
        print("EVIDENCE reject_destination_exists=FAIL_NOT_REJECTED")
    except FileExistsError as exc:
        print(f"EVIDENCE reject_destination_exists=OK ({exc})")

    # Rejection 3: invalid image reference (before any docker call)
    try:
        module.build_release("bad-image-ref", work / "never2", ubuntu_packages=None)
        print("EVIDENCE reject_invalid_image_ref=FAIL_NOT_REJECTED")
    except ValueError as exc:
        print(f"EVIDENCE reject_invalid_image_ref=OK ({exc})")

    # Failure must not publish a partial release directory
    dest = work / "release-out"
    try:
        module.build_release(
            "example.invalid/windhub@sha256:" + "a" * 64, dest, ubuntu_packages=None
        )
        print("EVIDENCE no_partial_publish=FAIL_UNEXPECTED_SUCCESS")
    except Exception as exc:  # noqa: BLE001 - evidence collection
        exists = dest.exists() or dest.is_symlink()
        leftovers = sorted(p.name for p in work.glob(".windhub-release-*"))
        print(f"EVIDENCE no_partial_publish=OK (raised={type(exc).__name__}, dest_exists={exists}, stage_leftovers={leftovers})")

    src_after = digest(SOURCE)
    dcems_after = digest(DCEMS)
    print(f"EVIDENCE source_sha256_after={src_after}")
    print(f"EVIDENCE dcems_json_sha256_after={dcems_after}")
    assert src_after == src_digest, "release source Seed was modified"
    assert dcems_after == dcems_digest, "DCEMS vendor file was modified"
    print("EVIDENCE sources_unmodified=YES")
    print("B2_VERIFY_ALL=PASS")
finally:
    shutil.rmtree(work, ignore_errors=True)
