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


@pytest.mark.parametrize(
    ("role", "module_name"),
    [
        ("collector", "collector.main"),
        ("sink", "sink_service.main"),
        ("storage", "storage_service.main"),
        ("commander", "commander.main"),
        ("gateway", "industrial_gateway.main"),
        ("data-generator", "data_generator.main"),
        ("energy-evaluator", "energy_evaluator.main"),
        ("energy-manager", "energy_manager.main"),
    ],
)
def test_business_entrypoint_removes_dispatch_arguments(
    monkeypatch: pytest.MonkeyPatch,
    role: str,
    module_name: str,
) -> None:
    import types

    import windhub_entrypoint

    called: list[list[str]] = []
    module = types.ModuleType(module_name)

    def run() -> int:
        called.append(list(sys.argv))
        return 0

    module.main = run  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, module_name, module)
    monkeypatch.setattr(sys, "argv", ["windhub", "serve", role])
    assert windhub_entrypoint.main() == 0
    assert called == [[f"windhub-{role}"]]
