"""Canonical release Seed alignment must preserve data and remain atomic."""

from __future__ import annotations

import hashlib
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = [pytest.mark.module, pytest.mark.functional]

ROOT = Path(__file__).resolve().parents[3]
SEED = ROOT / "deploy" / "windhub_configuration.sqlite3"
ALIGN = ROOT / "scripts" / "deployment" / "align_standard_seed.py"

# align_standard_seed._RENAMES 的逆向映射（规范形态 -> 发行形态），
# 仅用于构造迁移程序的真实输入夹具；按无碰撞顺序执行。
_INVERSE_RENAMES: tuple[tuple[str, str, str], ...] = (
    ("serv_gateway", "gateway-g2", "gateway-sim"),
    ("serv_gateway", "gateway-g1", "gateway"),
    ("serv_sink", "sink-main", "sink-west"),
    ("serv_commander", "commander-main", "commander-sim"),
    ("serv_commander", "commander-farm-a", "commander"),
    ("serv_data_generator", "data-generator", "data-generator-sim"),
    ("serv_data_generator", "data-generator-farm-a", "data-generator"),
    ("serv_collector", "collector-realtime", "collector-sim"),
    ("serv_collector", "collector-farm-a", "collector-realtime"),
)
_INVERSE_REFERENCES: dict[str, tuple[tuple[str, str], ...]] = {
    "serv_gateway": (("task_gateway", "gateway_id"),),
    "serv_sink": (("task_delivery", "sink_service_id"),),
    "serv_commander": (("task_commander", "commander_id"),),
    "serv_data_generator": (("task_data_generator", "generator_id"),),
    "serv_collector": (("task_collector", "collector_id"), ("task_delivery", "collector_id")),
}


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _release_form(source: Path, target: Path) -> None:
    """Rename canonical identities back to the release layout as migration input.

    Mirrors the program's insert/rebind/delete ordering so the Seed's own
    business triggers stay consistent at every step.
    """
    shutil.copy(source, target)
    with sqlite3.connect(target) as database:
        database.execute("PRAGMA foreign_keys=OFF")
        for table, canonical, release in _INVERSE_RENAMES:
            columns = [row[1] for row in database.execute(f"PRAGMA table_info({table})")]
            row = database.execute(f"SELECT * FROM {table} WHERE id=?", (canonical,)).fetchone()
            assert row is not None
            values = dict(zip(columns, row, strict=True))
            values.update(id=release, name=release, hostname=release)
            names = ",".join(f'"{column}"' for column in columns)
            placeholders = ",".join("?" for _ in columns)
            database.execute(
                f"INSERT INTO {table} ({names}) VALUES ({placeholders})",
                tuple(values[column] for column in columns),
            )
            for child, field in _INVERSE_REFERENCES[table]:
                database.execute(
                    f"UPDATE {child} SET {field}=? WHERE {field}=?", (release, canonical)
                )
            database.execute(f"DELETE FROM {table} WHERE id=?", (canonical,))
        database.commit()


@pytest.mark.parametrize("script", ["align_standard_seed", "align_dcems_seed"])
def test_shipped_seed_is_canonical(script: str) -> None:
    before = SEED.read_bytes()
    result = subprocess.run(
        [sys.executable, "-m", f"scripts.deployment.{script}", "--source", str(SEED), "--verify"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert SEED.read_bytes() == before


def test_migrated_seed_is_canonical(migrated_seed: Path) -> None:
    result = subprocess.run(
        [sys.executable, str(ALIGN), "--source", str(migrated_seed), "--verify"],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr


def test_apply_is_idempotent_and_preserves_source(migrated_seed: Path, tmp_path: Path) -> None:
    copy = tmp_path / "seed.sqlite3"
    shutil.copy(migrated_seed, copy)
    before = _digest(copy)
    result = subprocess.run(
        [sys.executable, str(ALIGN), "--source", str(copy), "--apply"],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert "0 Service IDs normalized" in result.stdout
    assert _digest(copy) == before
    with sqlite3.connect(f"file:{copy}?mode=ro", uri=True) as database:
        assert database.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert database.execute("PRAGMA foreign_key_check").fetchall() == []


def test_seed_alignment_preserves_source_and_all_foreign_keys(
    migrated_seed: Path, tmp_path: Path
) -> None:
    release = tmp_path / "release.sqlite3"
    _release_form(migrated_seed, release)
    prior_digest = _digest(release)
    target = tmp_path / "aligned.sqlite3"
    result = subprocess.run(
        [
            sys.executable,
            str(ALIGN),
            "--source",
            str(release),
            "--output",
            str(target),
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert _digest(release) == prior_digest
    with sqlite3.connect(f"file:{target}?mode=ro", uri=True) as database:
        assert database.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert database.execute("PRAGMA foreign_key_check").fetchall() == []
        for table, identity in (
            ("serv_collector", "collector-realtime"),
            ("serv_sink", "sink-main"),
            ("serv_commander", "commander-main"),
            ("serv_gateway", "gateway-g1"),
            ("serv_gateway", "gateway-g2"),
            ("serv_data_generator", "data-generator"),
        ):
            assert database.execute(
                f"SELECT farm_id FROM {table} WHERE id=?",
                (identity,),
            ).fetchone() == ("simulation",)
        assert (
            database.execute(
                "SELECT count(*) FROM task_gateway WHERE gateway_id='gateway-g2'"
            ).fetchone()[0]
            >= 5
        )
        assert (
            database.execute(
                "SELECT count(*) FROM task_gateway WHERE gateway_id='gateway-g1'"
            ).fetchone()[0]
            >= 1
        )
        assert database.execute(
            "SELECT gateway_id FROM inst_sink_ext_gateway WHERE sink_id='gateway_view'"
        ).fetchone() == ("gateway:gw-g1-wtg",)


def test_alignment_refuses_to_overwrite_existing_database(tmp_path: Path) -> None:
    destination = tmp_path / "exists.sqlite3"
    destination.write_bytes(b"untouched")
    result = subprocess.run(
        [
            sys.executable,
            str(ALIGN),
            "--source",
            str(SEED),
            "--output",
            str(destination),
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=15,
    )
    assert result.returncode != 0
    assert destination.read_bytes() == b"untouched"
