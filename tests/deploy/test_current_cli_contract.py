"""CLI must not mutate Configuration or third-party infrastructure via Compose."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from cli.main import _bootstrap, app

pytestmark = pytest.mark.unit
RUNNER = CliRunner()


@pytest.mark.parametrize(
    ("action", "service"),
    [
        ("up", "configuration"),
        ("stop", "configuration"),
        ("start", "configuration"),
        ("down", "configuration"),
        ("up", "kafka"),
        ("stop", "redis"),
        ("up", "tdengine"),
        ("up", "cli"),
        ("down", "gateway-g1"),
        ("restart", "gateway-g2"),
    ],
)
def test_service_compose_rejects_nonbusiness_and_unsafe_actions(
    action: str, service: str
) -> None:
    """A rejected command must fail before loading configs or invoking Docker."""
    result = RUNNER.invoke(app, ["service", "compose", action, service])
    assert result.exit_code != 0
    assert (\n        "are allowed" in result.output\n        or "CLI-managed" in result.output\n    ), result.output


def test_service_commands_expose_only_current_lifecycle() -> None:
    result = RUNNER.invoke(app, ["service", "--help"])
    assert result.exit_code == 0
    assert "compose" in result.output
    assert "status" in result.output
    assert "service start" not in result.output


def test_current_cli_bootstrap_accepts_only_explicit_business_compose(tmp_path: Path) -> None:
    compose_file = tmp_path / "compose.yaml"
    compose_file.write_text("services: {}\\n", encoding="utf-8")
    configuration = {
        "schema_version": "1.0.0",
        "file_version": "1.0.0",
        "configuration": {"endpoint": "configuration:50051"},
        "docker": {
            "compose_file": str(compose_file),
            "project": "windhub-business",
        },
    }
    bootstrap = tmp_path / "cli.yaml"
    bootstrap.write_text(yaml.safe_dump(configuration), encoding="utf-8")
    assert _bootstrap(bootstrap) == configuration

    configuration["docker"]["project"] = "windhub-config"
    bootstrap.write_text(yaml.safe_dump(configuration), encoding="utf-8")
    with pytest.raises(ValueError, match="windhub-business"):
        _bootstrap(bootstrap)

    configuration["docker"]["project"] = "windhub-business"
    configuration["legacy_repository_root"] = "configs/"
    bootstrap.write_text(yaml.safe_dump(configuration), encoding="utf-8")
    with pytest.raises(ValueError, match="unexpected fields"):
        _bootstrap(bootstrap)


def test_current_cli_bootstrap_rejects_symlink(tmp_path: Path) -> None:
    source = tmp_path / "actual.yaml"
    source.write_text("schema_version: 1\\n", encoding="utf-8")
    link = tmp_path / "cli.yaml"
    link.symlink_to(source)
    with pytest.raises(ValueError, match="symlink"):
        _bootstrap(link)

@pytest.mark.parametrize(
    ("payload", "expected"),
    [(b"", "empty"), (b"not a SQLite file", "not a SQLite")],
)
def test_restore_rejects_invalid_backup_before_rpc(
    tmp_path: Path, payload: bytes, expected: str
) -> None:
    source = tmp_path / "bad.sqlite3"
    source.write_bytes(payload)
    result = RUNNER.invoke(
        app,
        [
            "config", "restore", "--source", str(source),
            "--endpoint", "127.0.0.1:1", "--yes",
        ],
    )
    assert result.exit_code != 0
    assert expected in result.output


def test_restore_rejects_symlink_backup_before_rpc(tmp_path: Path) -> None:
    source = tmp_path / "backup.sqlite3"
    source.write_bytes(b"SQLite format 3" + bytes([0]) + b"tail")
    link = tmp_path / "linked.sqlite3"
    link.symlink_to(source)
    result = RUNNER.invoke(
        app,
        ["config", "restore", "--source", str(link), "--endpoint", "127.0.0.1:1", "--yes"],
    )
    assert result.exit_code != 0
    assert "regular file" in result.output
