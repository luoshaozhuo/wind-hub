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


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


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


def test_isolated_seed_is_canonical(isolated_seed: Path) -> None:
    result = subprocess.run(
        [sys.executable, str(ALIGN), "--source", str(isolated_seed), "--verify"],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr


def test_verify_is_idempotent_and_preserves_source(isolated_seed: Path, tmp_path: Path) -> None:
    copy = tmp_path / "seed.sqlite3"
    shutil.copy(isolated_seed, copy)
    before = _digest(copy)
    result = subprocess.run(
        [sys.executable, str(ALIGN), "--source", str(copy), "--verify"],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert "Standard Seed verified" in result.stdout
    assert _digest(copy) == before
    with sqlite3.connect(f"file:{copy}?mode=ro", uri=True) as database:
        assert database.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert database.execute("PRAGMA foreign_key_check").fetchall() == []


def test_seed_alignment_preserves_source_and_all_foreign_keys(
    isolated_seed: Path, tmp_path: Path
) -> None:
    release = tmp_path / "release.sqlite3"
    shutil.copyfile(isolated_seed, release)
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
            ("serv_collector", "collector"),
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
