"""The image composition root keeps business processes out of the CLI package."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = [pytest.mark.module, pytest.mark.functional]

_ROOT = Path(__file__).resolve().parents[3]


def _run(*arguments: str) -> subprocess.CompletedProcess[str]:
    environment = dict(os.environ)
    environment["PYTHONPATH"] = str(_ROOT / "src")
    return subprocess.run(
        [sys.executable, "-m", "windhub_entrypoint", *arguments],
        cwd=_ROOT,
        env=environment,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )


def test_cli_help_exits_without_configuration_or_docker() -> None:
    result = _run("cli", "--help")
    assert result.returncode == 0, result.stderr
    assert "config" in result.stdout
    assert "deploy" in result.stdout


def test_image_entrypoint_rejects_unknown_role_before_loading_configuration() -> None:
    result = _run("serve", "not-a-service")
    assert result.returncode != 0
    assert "unknown role" in result.stderr


def test_image_entrypoint_rejects_service_yaml_for_business_roles() -> None:
    result = _run("serve", "collector", "--config", "obsolete.yaml")
    assert result.returncode != 0
    assert "only SERVICE_ID and CONFIGURATION_ENDPOINT" in result.stderr
