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
    assert (
        "are allowed" in result.output
        or "CLI-managed" in result.output
    ), result.output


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


def test_deploy_all_selects_only_services_present_in_compose(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from cli import main as cli_main

    compose = tmp_path / "compose.yaml"
    compose.write_text(
        yaml.safe_dump({"services": {
            "configuration": {}, "cli": {}, "collector-realtime": {}, "sink": {},
        }}),
        encoding="utf-8",
    )
    (tmp_path / ".env").write_text("WINDHUB_IMAGE=example@sha256:" + "a" * 64 + "\n", encoding="utf-8")
    bootstrap = tmp_path / "cli.yaml"
    bootstrap.write_text(yaml.safe_dump({
        "schema_version": "1.0.0",
        "file_version": "1.0.0",
        "configuration": {"endpoint": "configuration:50051"},
        "docker": {"compose_file": str(compose), "project": "windhub-business"},
    }), encoding="utf-8")
    recorded: list[list[str]] = []

    def capture(command: list[str]) -> None:
        recorded.append(command)

    monkeypatch.setattr(cli_main, "_execute_compose", capture)
    monkeypatch.setattr(cli_main, "_configuration_ready", lambda *_: None)
    result = RUNNER.invoke(app, ["deploy", "up", "--all", "--config", str(bootstrap)])
    assert result.exit_code == 0, result.output
    assert len(recorded) == 2
    assert recorded[0][-2:] == ["config", "--quiet"]
    assert recorded[1][-5:] == [
        "up", "-d", "--no-deps", "collector-realtime", "sink",
    ]
    assert "configuration" not in recorded[1]
    assert "cli" not in recorded[1]

    recorded.clear()
    rejected = RUNNER.invoke(
        app, ["deploy", "up", "gateway-g1", "--config", str(bootstrap)],
    )
    assert rejected.exit_code != 0
    assert not recorded

    denied = RUNNER.invoke(
        app, ["deploy", "down", "--config", str(bootstrap)],
    )
    assert denied.exit_code != 0
    assert not recorded

    approved = RUNNER.invoke(
        app, ["deploy", "down", "--yes", "--config", str(bootstrap)],
    )
    assert approved.exit_code == 0, approved.output
    assert recorded[0][-1:] == ["down"]


def test_deploy_plan_reports_only_business_services(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    import json
    from cli import main as cli_main

    compose_file = tmp_path / "compose.yaml"
    compose_file.write_text(
        yaml.safe_dump({"services": {
            "configuration": {}, "cli": {}, "sink": {}, "nats": {},
        }}),
        encoding="utf-8",
    )
    (tmp_path / ".env").write_text("WINDHUB_IMAGE=example@sha256:" + "b" * 64 + "\n")
    bootstrap = tmp_path / "cli.yaml"
    bootstrap.write_text(yaml.safe_dump({
        "schema_version": "1.0.0",
        "file_version": "1.0.0",
        "configuration": {"endpoint": "configuration:50051"},
        "docker": {"compose_file": str(compose_file), "project": "windhub-business"},
    }), encoding="utf-8")
    result = RUNNER.invoke(app, ["deploy", "plan", "--config", str(bootstrap)])
    assert result.exit_code == 0, result.output
    assert json.loads(result.output) == {
        "project": "windhub-business", "services": ["sink"],
    }
    calls: list[list[str]] = []
    monkeypatch.setattr(cli_main, "_execute_compose", calls.append)
    validated = RUNNER.invoke(app, ["deploy", "validate", "--config", str(bootstrap)])
    assert validated.exit_code == 0, validated.output
    assert calls[0][-2:] == ["config", "--quiet"]


def test_deploy_rejects_runtime_endpoint_drift_before_network(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    import json
    import subprocess
    from cli import main as cli_main

    compose_file = tmp_path / "compose.yaml"
    compose_file.write_text(
        yaml.safe_dump({"services": {"sink": {}}}), encoding="utf-8",
    )
    (tmp_path / ".env").write_text("WINDHUB_IMAGE=test-image\n", encoding="utf-8")
    bootstrap = tmp_path / "cli.yaml"
    bootstrap.write_text(yaml.safe_dump({
        "schema_version": "1.0.0",
        "file_version": "1.0.0",
        "configuration": {"endpoint": "configuration:50051"},
        "docker": {"compose_file": str(compose_file), "project": "windhub-business"},
    }), encoding="utf-8")

    def fake_compose(*_args: object, **_kwargs: object) -> subprocess.CompletedProcess[str]:
        payload = {"services": {"sink": {"environment": {
            "SERVICE_ID": "sink-main",
            "CONFIGURATION_ENDPOINT": "other-configuration:50051",
        }}}}
        return subprocess.CompletedProcess([], 0, stdout=json.dumps(payload))

    monkeypatch.setattr(cli_main.subprocess, "run", fake_compose)
    with pytest.raises(Exception, match="Configuration endpoint mismatch"):
        cli_main._configuration_ready(bootstrap, ["sink"])


def test_deploy_refuses_loopback_only_grpc_listener(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    import json
    import subprocess
    from types import SimpleNamespace

    import typer

    from cli import main as cli_main
    from contracts import configuration_pb2 as config_pb

    compose_file = tmp_path / "compose.yaml"
    compose_file.write_text(
        yaml.safe_dump({"services": {"sink": {}}}), encoding="utf-8",
    )
    (tmp_path / ".env").write_text("WINDHUB_IMAGE=test-image\n", encoding="utf-8")
    bootstrap = tmp_path / "cli.yaml"
    bootstrap.write_text(yaml.safe_dump({
        "schema_version": "1.0.0", "file_version": "1.0.0",
        "configuration": {"endpoint": "configuration:50051"},
        "docker": {"compose_file": str(compose_file), "project": "windhub-business"},
    }), encoding="utf-8")

    def fake_compose(*_args: object, **_kwargs: object) -> subprocess.CompletedProcess[str]:
        payload = {"services": {"sink": {"environment": {
            "SERVICE_ID": "sink-main",
            "CONFIGURATION_ENDPOINT": "configuration:50051",
        }}}}
        return subprocess.CompletedProcess([], 0, stdout=json.dumps(payload))

    class Channel:
        def __enter__(self) -> Channel:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

    class Stub:
        def __init__(self, _channel: object) -> None:
            pass

        def GetDatabaseInfo(self, _request: object, **_kwargs: object) -> object:
            return SimpleNamespace(ready=True)

        def GetServiceRuntimeConfig(
            self, _request: object, **_kwargs: object,
        ) -> config_pb.ServiceRuntimeConfigResponse:
            response = config_pb.ServiceRuntimeConfigResponse(
                service_type=config_pb.SERVICE_SINK, service_id="sink-main",
            )
            response.sink.service.bind_host = "127.0.0.1"
            return response

    monkeypatch.setattr(cli_main.subprocess, "run", fake_compose)
    monkeypatch.setattr(cli_main.grpc, "insecure_channel", lambda _: Channel())
    monkeypatch.setattr(cli_main.configuration_rpc, "ConfigurationServiceStub", Stub)
    with pytest.raises(typer.BadParameter, match="loopback gRPC bind address"):
        cli_main._configuration_ready(bootstrap, ["sink"])
