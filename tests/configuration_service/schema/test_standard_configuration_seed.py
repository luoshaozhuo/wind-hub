"""The standard Configuration seed is shared by deployment and integration tests."""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

import pytest

pytestmark = [pytest.mark.module, pytest.mark.functional]

_ROOT = Path(__file__).resolve().parents[3]
_SEED = _ROOT / "deploy" / "windhub_configuration.sqlite3"
_SOURCE_TABLES = (
    "meta_db_version",
    "serv_energy_manager",
    "serv_energy_manager_mode",
    "serv_energy_manager_policy",
    "serv_energy_manager_device",
    "serv_energy_manager_point",
    "pt_table",
    "dev_farm",
    "dev_model",
    "inst_device",
    "inst_sink",
    "serv_configuration",
    "serv_collector",
    "serv_sink",
    "serv_storage",
    "serv_gateway",
    "serv_commander",
    "serv_data_generator",
    "task_collector",
    "task_delivery",
    "task_gateway",
    "task_commander",
    "task_data_generator",
)


def _open_seed() -> sqlite3.Connection:
    assert _SEED.is_file(), "missing canonical release SQLite"
    return sqlite3.connect(f"file:{_SEED}?mode=ro&immutable=1", uri=True)


def test_release_and_test_share_one_sqlite_schema() -> None:
    with _open_seed() as connection:
        assert connection.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
        source_tables = {
            name
            for (name,) in connection.execute("SELECT name FROM sqlite_schema WHERE type='table'")
        }
        assert not set(_SOURCE_TABLES).difference(source_tables)
        version = connection.execute("SELECT version FROM meta_db_version").fetchall()
        assert version == [("wind-hub",)]
        assert "meta_config_revision" not in source_tables
        point_columns = {row[1] for row in connection.execute("PRAGMA table_info(pt_table)")}
        assert "name" in point_columns
        assert "version" not in point_columns


def test_point_table_ids_never_encode_retired_config_versions() -> None:
    with _open_seed() as connection:
        names = [name for (name,) in connection.execute("SELECT name FROM pt_table")]
    assert names, "standard seed must provide reusable protocol point tables"
    version_suffix = re.compile(r"(?i)(?:[_-]v)\d+(?:[._]\d+){1,3}$")
    assert not [name for name in names if version_suffix.search(name)]


def test_single_seed_is_release_input_not_per_case_copy() -> None:
    release_builder = (_ROOT / "deploy" / "build_release.py").read_text(encoding="utf-8")
    assert '"windhub_configuration.sqlite3"' in release_builder
    assert not list((_ROOT / "tests").rglob("windhub_configuration.sqlite3"))
