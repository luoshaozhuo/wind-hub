"""Canonical release Seed alignment must preserve data and remain atomic."""

from __future__ import annotations

import hashlib
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = [pytest.mark.module, pytest.mark.functional]

ROOT = Path(__file__).resolve().parents[3]
SEED = ROOT / "deploy" / "windhub_configuration.sqlite3"
ALIGN = ROOT / "deploy" / "align_standard_seed.py"


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_seed_alignment_preserves_source_and_all_foreign_keys(tmp_path: Path) -> None:
    prior_digest = _digest(SEED)
    target = tmp_path / "aligned.sqlite3"
    result = subprocess.run(
        [
            sys.executable, str(ALIGN),
            "--source", str(SEED),
            "--output", str(target),
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert _digest(SEED) == prior_digest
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
                f"SELECT farm_id FROM {table} WHERE id=?", (identity,),
            ).fetchone() == ("simulation",)
        assert database.execute(
            "SELECT count(*) FROM task_gateway WHERE gateway_id='gateway-g2'"
        ).fetchone()[0] >= 5
        assert database.execute(
            "SELECT count(*) FROM task_gateway WHERE gateway_id='gateway-g1'"
        ).fetchone()[0] >= 1
        assert database.execute(
            "SELECT gateway_id FROM inst_sink_ext_gateway WHERE sink_id='gateway_view'"
        ).fetchone() == ("gateway:gw-g1-wtg",)


def test_alignment_refuses_to_overwrite_existing_database(tmp_path: Path) -> None:
    destination = tmp_path / "exists.sqlite3"
    destination.write_bytes(b"untouched")
    result = subprocess.run(
        [
            sys.executable, str(ALIGN),
            "--source", str(SEED),
            "--output", str(destination),
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=15,
    )
    assert result.returncode != 0
    assert destination.read_bytes() == b"untouched"
