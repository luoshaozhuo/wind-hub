"""Shared fixtures for Configuration SQLite tests.

The shipped deploy seed stays untouched; tests that need the frozen Schema
2.1.0 database operate on a migrated copy produced by the rehearsal script.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SEED = ROOT / "deploy" / "windhub_configuration.sqlite3"
REHEARSE = ROOT / "scripts" / "rehearse_configuration_schema.py"


@pytest.fixture
def migrated_seed(tmp_path: Path) -> Path:
    """Return a Schema 2.1.0 copy of the shipped seed without modifying the source."""
    output = tmp_path / "windhub_configuration_2_1_0.sqlite3"
    result = subprocess.run(
        [sys.executable, str(REHEARSE), "--source", str(SEED), "--output", str(output)],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    return output
