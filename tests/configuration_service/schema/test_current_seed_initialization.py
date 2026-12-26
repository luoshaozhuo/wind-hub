"""Atomic, fail-closed bootstrap of the standalone Configuration database."""

from __future__ import annotations

import shutil
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from configuration_service.main import _initialize_database

SEED = Path(__file__).resolve().parents[3] / "deploy" / "windhub_configuration.sqlite3"
pytestmark = pytest.mark.module


def test_initialization_publishes_valid_complete_seed(isolated_seed: Path, tmp_path: Path) -> None:
    path = tmp_path / "data" / "configuration.sqlite3"
    _initialize_database(path, isolated_seed)
    assert path.is_file() and path.read_bytes() == isolated_seed.read_bytes()
    with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as db:
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
    assert not list(path.parent.glob(".configuration-seed-*"))


def test_invalid_seed_never_exposes_partial_live_database(tmp_path: Path) -> None:
    invalid = tmp_path / "invalid.sqlite3"
    invalid.write_bytes(b"not a SQLite database")
    path = tmp_path / "data" / "configuration.sqlite3"
    with pytest.raises((ValueError, sqlite3.DatabaseError)):
        _initialize_database(path, invalid)
    assert not path.exists()
    assert not list(path.parent.glob(".configuration-seed-*"))


def test_missing_seed_never_creates_live_database(tmp_path: Path) -> None:
    path = tmp_path / "data" / "configuration.sqlite3"
    with pytest.raises(FileNotFoundError):
        _initialize_database(path, tmp_path / "missing.sqlite3")
    assert not path.exists()
    assert not list(path.parent.glob(".configuration-seed-*"))


def test_existing_database_is_not_overwritten_by_invalid_seed(
    isolated_seed: Path, tmp_path: Path
) -> None:
    path = tmp_path / "configuration.sqlite3"
    shutil.copyfile(isolated_seed, path)
    prior = path.read_bytes()
    invalid = tmp_path / "invalid.sqlite3"
    invalid.write_bytes(b"this must never replace live Configuration")
    _initialize_database(path, invalid)
    assert path.read_bytes() == prior
    assert not list(tmp_path.glob(".configuration-seed-*"))


def test_existing_symlink_is_rejected(tmp_path: Path) -> None:
    target = tmp_path / "outside.sqlite3"
    shutil.copyfile(SEED, target)
    database = tmp_path / "configuration.sqlite3"
    database.symlink_to(target)
    with pytest.raises(ValueError, match="symlink"):
        _initialize_database(database, SEED)
    assert database.is_symlink()
    assert target.read_bytes() == SEED.read_bytes()


def test_concurrent_initializers_never_expose_partial_database(
    isolated_seed: Path, tmp_path: Path
) -> None:
    path = tmp_path / "shared" / "configuration.sqlite3"
    with ThreadPoolExecutor(max_workers=4) as executor:
        tasks = [executor.submit(_initialize_database, path, isolated_seed) for _ in range(4)]
        for task in tasks:
            task.result(timeout=30)
    assert path.read_bytes() == isolated_seed.read_bytes()
    assert not list(path.parent.glob(".configuration-seed-*"))


def test_seeded_storage_batch_matches_current_design() -> None:
    """The authoritative SQLite seed must match runtime Pydantic batch limits."""
    with sqlite3.connect(f"file:{SEED}?mode=ro", uri=True) as db:
        rows = db.execute("SELECT batch_max_rows, batch_wait_ms FROM serv_storage").fetchall()
        assert rows
        assert all(row == (2000, 5000) for row in rows)


def test_startup_rejects_legacy_database_without_migration(tmp_path: Path) -> None:
    """启动拒绝不兼容版本，已有库与待安装 Seed 均不得自动升级。"""
    legacy = tmp_path / "legacy.sqlite3"
    shutil.copyfile(SEED, legacy)
    with sqlite3.connect(legacy) as db:
        db.execute("DROP TABLE meta_db_version")
        db.execute("CREATE TABLE meta_db_version(version TEXT PRIMARY KEY CHECK(version='1.0.0'))")
        db.execute("INSERT INTO meta_db_version VALUES ('1.0.0')")
    before = legacy.read_bytes()
    live = tmp_path / "live.sqlite3"
    with pytest.raises(ValueError, match="invalid Wind Hub database format"):
        _initialize_database(live, legacy)
    assert not live.exists()
    with pytest.raises(ValueError, match="invalid Wind Hub database format"):
        _initialize_database(legacy, SEED)
    assert legacy.read_bytes() == before
    assert not list(tmp_path.glob(".configuration-seed-*"))
