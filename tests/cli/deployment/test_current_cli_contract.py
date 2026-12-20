"""CLI must not mutate Configuration or third-party infrastructure via Compose."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from typer.testing import CliRunner

from cli.deployment_config import _bootstrap, _deployment_settings
from cli.main import app
from deployment import service as deployment_service

pytestmark = [pytest.mark.unit, pytest.mark.functional]
RUNNER = CliRunner()


def _fake_compose_with_empty_local_owners(
    command: list[str],
    *,
    services_payload: dict[str, object],
) -> subprocess.CompletedProcess[str]:
    """Model Compose configuration and an empty local Docker owner inventory."""
    if command[:2] == ["docker", "ps"] and "--all" in command:
        return subprocess.CompletedProcess(command, 0, stdout="")
    if command[:2] == ["docker", "compose"] and command[-3:] == ["config", "--format", "json"]:
        return subprocess.CompletedProcess(
            command,
            0,
            stdout=json.dumps({"services": services_payload}),
        )
    raise AssertionError(f"unexpected Docker operation: {command!r}")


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
def test_service_compose_rejects_nonbusiness_and_unsafe_actions(action: str, service: str) -> None:
    """A rejected command must fail before loading configs or invoking Docker."""
    result = RUNNER.invoke(app, ["service", "compose", action, service])
    assert result.exit_code != 0
    assert "are allowed" in result.output or "not managed" in result.output, result.output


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
            "config",
            "restore",
            "--source",
            str(source),
            "--endpoint",
            "127.0.0.1:1",
            "--yes",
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
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    compose = tmp_path / "compose.yaml"
    compose.write_text(
        yaml.safe_dump(
            {
                "services": {
                    "configuration": {},
                    "cli": {},
                    "collector-realtime": {},
                    "sink": {},
                }
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / ".env").write_text(
        "WINDHUB_IMAGE=example@sha256:" + "a" * 64 + "\n", encoding="utf-8"
    )
    bootstrap = tmp_path / "cli.yaml"
    bootstrap.write_text(
        yaml.safe_dump(
            {
                "schema_version": "1.0.0",
                "file_version": "1.0.0",
                "configuration": {"endpoint": "configuration:50051"},
                "docker": {"compose_file": str(compose), "project": "windhub-business"},
            }
        ),
        encoding="utf-8",
    )
    recorded: list[list[str]] = []

    def capture(command: list[str]) -> None:
        recorded.append(command)

    class Channel:
        def __enter__(self) -> Channel:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

    class Stub:
        def __init__(self, _channel: object) -> None:
            pass

        def GetDatabaseInfo(self, _request: object, **_kwargs: object) -> object:
            return SimpleNamespace(ready=True, config_hash="0" * 64)

    monkeypatch.setattr(deployment_service, "_execute_compose", capture)
    monkeypatch.setattr(deployment_service, "_configuration_ready", lambda *_: "0" * 64)
    monkeypatch.setattr(deployment_service.grpc, "insecure_channel", lambda _: Channel())
    monkeypatch.setattr(
        deployment_service.configuration_client.configuration_rpc,
        "ConfigurationServiceStub",
        Stub,
    )
    result = RUNNER.invoke(app, ["deploy", "up", "--all", "--config", str(bootstrap)])
    assert result.exit_code == 0, result.output
    assert len(recorded) == 2
    assert recorded[0][-2:] == ["config", "--quiet"]
    assert recorded[1][-6:] == [
        "up",
        "-d",
        "--no-deps",
        "--no-recreate",
        "collector-realtime",
        "sink",
    ]
    assert "configuration" not in recorded[1]
    assert "cli" not in recorded[1]

    recorded.clear()
    rejected = RUNNER.invoke(
        app,
        ["deploy", "up", "gateway-g1", "--config", str(bootstrap)],
    )
    assert rejected.exit_code != 0
    assert not recorded

    denied = RUNNER.invoke(
        app,
        ["deploy", "down", "--config", str(bootstrap)],
    )
    assert denied.exit_code != 0
    assert not recorded

    approved = RUNNER.invoke(
        app,
        ["deploy", "down", "--yes", "--config", str(bootstrap)],
    )
    assert approved.exit_code == 0, approved.output
    assert recorded[0][-1:] == ["down"]


def test_deploy_plan_reports_only_business_services(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import json

    compose_file = tmp_path / "compose.yaml"
    compose_file.write_text(
        yaml.safe_dump(
            {
                "services": {
                    "configuration": {},
                    "cli": {},
                    "sink": {},
                    "nats": {},
                }
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / ".env").write_text("WINDHUB_IMAGE=example@sha256:" + "b" * 64 + "\n")
    bootstrap = tmp_path / "cli.yaml"
    bootstrap.write_text(
        yaml.safe_dump(
            {
                "schema_version": "1.0.0",
                "file_version": "1.0.0",
                "configuration": {"endpoint": "configuration:50051"},
                "docker": {"compose_file": str(compose_file), "project": "windhub-business"},
            }
        ),
        encoding="utf-8",
    )
    result = RUNNER.invoke(app, ["deploy", "plan", "--config", str(bootstrap)])
    assert result.exit_code == 0, result.output
    assert json.loads(result.output) == {
        "project": "windhub-business",
        "services": ["sink"],
    }
    calls: list[list[str]] = []
    monkeypatch.setattr(deployment_service, "_execute_compose", calls.append)
    # _configuration_ready 是对真实 Docker/Configuration 的外部校验（会跑真实
    # `docker compose config` 与 gRPC）；本用例只验证 validate 通过正式入口
    # 发出 `config --quiet`，外部校验以契约替身隔离，与 deploy up 用例一致。
    monkeypatch.setattr(deployment_service, "_configuration_ready", lambda *_: "0" * 64)
    validated = RUNNER.invoke(app, ["deploy", "validate", "--config", str(bootstrap)])
    assert validated.exit_code == 0, validated.output
    assert calls[0][-2:] == ["config", "--quiet"]


def test_deploy_rejects_runtime_endpoint_drift_before_network(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import json
    import subprocess

    compose_file = tmp_path / "compose.yaml"
    compose_file.write_text(
        yaml.safe_dump({"services": {"sink": {}}}),
        encoding="utf-8",
    )
    (tmp_path / ".env").write_text("WINDHUB_IMAGE=test-image\n", encoding="utf-8")
    bootstrap = tmp_path / "cli.yaml"
    bootstrap.write_text(
        yaml.safe_dump(
            {
                "schema_version": "1.0.0",
                "file_version": "1.0.0",
                "configuration": {"endpoint": "configuration:50051"},
                "docker": {"compose_file": str(compose_file), "project": "windhub-business"},
            }
        ),
        encoding="utf-8",
    )

    def fake_compose(*_args: object, **_kwargs: object) -> subprocess.CompletedProcess[str]:
        payload = {
            "services": {
                "sink": {
                    "environment": {
                        "SERVICE_ID": "sink-main",
                        "CONFIGURATION_ENDPOINT": "other-configuration:50051",
                    }
                }
            }
        }
        return subprocess.CompletedProcess([], 0, stdout=json.dumps(payload))

    monkeypatch.setattr(deployment_service.subprocess, "run", fake_compose)
    with pytest.raises(Exception, match="Configuration endpoint mismatch"):
        deployment_service._configuration_ready(_deployment_settings(bootstrap), ["sink"])


def test_deploy_refuses_loopback_only_grpc_listener(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from types import SimpleNamespace

    from contracts import configuration_pb2 as config_pb

    compose_file = tmp_path / "compose.yaml"
    compose_file.write_text(
        yaml.safe_dump({"services": {"sink": {}}}),
        encoding="utf-8",
    )
    (tmp_path / ".env").write_text("WINDHUB_IMAGE=test-image\n", encoding="utf-8")
    bootstrap = tmp_path / "cli.yaml"
    bootstrap.write_text(
        yaml.safe_dump(
            {
                "schema_version": "1.0.0",
                "file_version": "1.0.0",
                "configuration": {"endpoint": "configuration:50051"},
                "docker": {"compose_file": str(compose_file), "project": "windhub-business"},
            }
        ),
        encoding="utf-8",
    )

    def fake_compose(command: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        return _fake_compose_with_empty_local_owners(
            command,
            services_payload={
                "sink": {
                    "environment": {
                        "SERVICE_ID": "sink-main",
                        "CONFIGURATION_ENDPOINT": "configuration:50051",
                    }
                }
            },
        )

    class Channel:
        def __enter__(self) -> Channel:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

    class Stub:
        def __init__(self, _channel: object) -> None:
            pass

        def GetDatabaseInfo(self, _request: object, **_kwargs: object) -> object:
            return SimpleNamespace(ready=True, config_hash="0" * 64)

        def GetServiceRuntimeConfig(
            self,
            _request: object,
            **_kwargs: object,
        ) -> config_pb.ServiceRuntimeConfigResponse:
            response = config_pb.ServiceRuntimeConfigResponse(
                config_hash="0" * 64,
                service_type=config_pb.SERVICE_SINK,
                service_id="sink-main",
            )
            response.sink.service.service_id = response.service_id
            response.sink.service.bind_host = "127.0.0.1"
            return response

    monkeypatch.setattr(deployment_service.subprocess, "run", fake_compose)
    monkeypatch.setattr(deployment_service.grpc, "insecure_channel", lambda _: Channel())
    monkeypatch.setattr(
        deployment_service.configuration_client.configuration_rpc,
        "ConfigurationServiceStub",
        Stub,
    )
    with pytest.raises(deployment_service.DeploymentError, match="loopback gRPC bind address"):
        deployment_service._configuration_ready(_deployment_settings(bootstrap), ["sink"])


def _gateway_compose_scaffold(tmp_path: Path) -> Path:
    compose_file = tmp_path / "compose.yaml"
    compose_file.write_text(
        yaml.safe_dump({"services": {"gateway-g1": {}, "gateway-g2": {}}}),
        encoding="utf-8",
    )
    (tmp_path / ".env").write_text("WINDHUB_IMAGE=test-image\n", encoding="utf-8")
    bootstrap = tmp_path / "cli.yaml"
    bootstrap.write_text(
        yaml.safe_dump(
            {
                "schema_version": "1.0.0",
                "file_version": "1.0.0",
                "configuration": {"endpoint": "configuration:50051"},
                "docker": {"compose_file": str(compose_file), "project": "windhub-business"},
            }
        ),
        encoding="utf-8",
    )
    return bootstrap


def _gateway_identity(name: str, service_id: str, networks: dict[str, object]) -> dict[str, object]:
    return {
        "environment": {
            "SERVICE_ID": service_id,
            "CONFIGURATION_ENDPOINT": "configuration:50051",
        },
        "networks": networks,
    }


def _wire_gateway_fakes(
    monkeypatch: pytest.MonkeyPatch,
    services_payload: dict[str, object],
    bind_by_service: dict[str, str],
) -> None:
    from types import SimpleNamespace

    from contracts import configuration_pb2 as config_pb

    def fake_compose(command: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        return _fake_compose_with_empty_local_owners(command, services_payload=services_payload)

    class Channel:
        def __enter__(self) -> Channel:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

    class Stub:
        def __init__(self, _channel: object) -> None:
            pass

        def GetDatabaseInfo(self, _request: object, **_kwargs: object) -> object:
            return SimpleNamespace(ready=True, config_hash="0" * 64)

        def GetServiceRuntimeConfig(
            self,
            request: object,
            **_kwargs: object,
        ) -> config_pb.ServiceRuntimeConfigResponse:
            service_id = request.service_id
            response = config_pb.ServiceRuntimeConfigResponse(
                config_hash="0" * 64,
                service_type=config_pb.SERVICE_GATEWAY,
                service_id=service_id,
            )
            bind = bind_by_service[service_id]
            response.gateway.service.service_id = response.service_id
            response.gateway.service.bind_host = bind
            task = response.gateway.tasks.add()
            task.id = f"task-{service_id}"
            task.listen_host = bind
            task.effective_enabled = True
            return response

    monkeypatch.setattr(deployment_service.subprocess, "run", fake_compose)
    monkeypatch.setattr(deployment_service.grpc, "insecure_channel", lambda _: Channel())
    monkeypatch.setattr(
        deployment_service.configuration_client.configuration_rpc,
        "ConfigurationServiceStub",
        Stub,
    )


def test_deploy_rejects_duplicate_gateway_service_ids(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bootstrap = _gateway_compose_scaffold(tmp_path)
    payload = {
        "gateway-g1": _gateway_identity("gateway-g1", "gw-shared", {"plant_control": {}}),
        "gateway-g2": _gateway_identity("gateway-g2", "gw-shared", {"device_field": {}}),
    }
    _wire_gateway_fakes(monkeypatch, payload, {"gw-shared": "10.64.0.10"})
    with pytest.raises(
        deployment_service.DeploymentError, match="G1 and G2 must use distinct Service IDs"
    ):
        deployment_service._configuration_ready(_deployment_settings(bootstrap), ["gateway-g1"])


def test_deploy_rejects_gateway_role_crossed_industrial_networks(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bootstrap = _gateway_compose_scaffold(tmp_path)
    payload = {
        "gateway-g1": _gateway_identity(
            "gateway-g1",
            "gw-g1-main",
            {"plant_control": {"ipv4_address": "10.64.0.10"}, "device_field": {}},
        ),
        "gateway-g2": _gateway_identity(
            "gateway-g2",
            "gw-g2-main",
            {"device_field": {"ipv4_address": "10.64.0.20"}},
        ),
    }
    _wire_gateway_fakes(monkeypatch, payload, {"gw-g1-main": "10.64.0.10"})
    with pytest.raises(deployment_service.DeploymentError, match="cannot attach to device_field"):
        deployment_service._configuration_ready(_deployment_settings(bootstrap), ["gateway-g1"])


def test_deploy_rejects_gateway_missing_role_industrial_network(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bootstrap = _gateway_compose_scaffold(tmp_path)
    payload = {
        "gateway-g1": _gateway_identity(
            "gateway-g1",
            "gw-g1-main",
            {"plant_control": {"ipv4_address": "10.64.0.10"}},
        ),
        "gateway-g2": _gateway_identity("gateway-g2", "gw-g2-main", {"device_field": {}}),
    }
    _wire_gateway_fakes(monkeypatch, payload, {"gw-g2-main": "10.64.0.20"})
    with pytest.raises(
        deployment_service.DeploymentError, match="missing device_field industrial address"
    ):
        deployment_service._configuration_ready(_deployment_settings(bootstrap), ["gateway-g2"])


def test_deploy_accepts_distinct_gateway_roles_with_role_industrial_bindings(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bootstrap = _gateway_compose_scaffold(tmp_path)
    payload = {
        "gateway-g1": _gateway_identity(
            "gateway-g1",
            "gw-g1-main",
            {"plant_control": {"ipv4_address": "10.64.0.10"}},
        ),
        "gateway-g2": _gateway_identity(
            "gateway-g2",
            "gw-g2-main",
            {"device_field": {"ipv4_address": "10.64.0.20"}},
        ),
    }
    _wire_gateway_fakes(
        monkeypatch,
        payload,
        {"gw-g1-main": "10.64.0.10", "gw-g2-main": "10.64.0.20"},
    )
    deployment_service._configuration_ready(
        _deployment_settings(bootstrap), ["gateway-g1", "gateway-g2"]
    )
