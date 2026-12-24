"""Shared Deployment public contract and CLI adapter unit checks.

These tests exercise application branching with patched external effects;
real Docker/Configuration ownership is verified by the separate B8 suite.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from cli.main import app
from deployment import service
from deployment.infrastructure import configuration_client
from deployment.infrastructure.adapters.outbound.docker import _check_local_business_owners

pytestmark = [pytest.mark.unit, pytest.mark.functional]


def _bootstrap_file(tmp_path: Path) -> Path:
    compose = tmp_path / "compose.yaml"
    compose.write_text(
        yaml.safe_dump(
            {
                "services": {
                    "collector-realtime": {"image": "test:image"},
                    "sink": {"image": "test:image"},
                    "configuration": {"image": "test:image"},
                }
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / ".env").write_text("WINDHUB_IMAGE=test:image\n", encoding="utf-8")
    path = tmp_path / "cli.yaml"
    path.write_text(
        yaml.safe_dump(
            {
                "schema_version": "1.0.0",
                "file_version": "1",
                "configuration": {"endpoint": "127.0.0.1:50051"},
                "docker": {"compose_file": str(compose), "project": "windhub-business"},
            }
        ),
        encoding="utf-8",
    )
    return path


def _settings(path: Path) -> service.DeploymentSettings:
    return service.DeploymentSettings(
        configuration_endpoint="127.0.0.1:50051",
        compose_file=path.parent / "compose.yaml",
        project="windhub-business",
        input_files=(path,),
    )


def test_plan_never_includes_configuration_or_external_services(tmp_path: Path) -> None:
    path = _bootstrap_file(tmp_path)
    assert service.plan(_settings(path)) == {
        "project": "windhub-business",
        "services": ["collector-realtime", "sink"],
    }


@pytest.mark.parametrize(
    "names,all_services",
    [([], False), (["sink", "sink"], False), (["configuration"], False), (["sink"], True)],
)
def test_up_rejects_invalid_selection_before_any_compose(
    tmp_path: Path, names: list[str], all_services: bool
) -> None:
    path = _bootstrap_file(tmp_path)
    with pytest.raises(service.DeploymentError):
        service.up(names, all_services=all_services, settings=_settings(path))


def test_up_routes_only_authorized_selection_through_preflight(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    path = _bootstrap_file(tmp_path)
    accepted: list[list[str]] = []

    def guarded(
        _command: list[str], selected: list[str], _settings: service.DeploymentSettings
    ) -> None:
        accepted.append(selected)

    monkeypatch.setattr(service, "_guarded_business_up", guarded)
    service.up([], all_services=True, settings=_settings(path))
    assert accepted == [["collector-realtime", "sink"]]


def test_single_service_start_cannot_bypass_guarded_preflight(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    path = _bootstrap_file(tmp_path)
    called: list[tuple[list[str], str]] = []

    def guarded(
        _command: list[str],
        selected: list[str],
        _settings: service.DeploymentSettings,
        *,
        action: str,
    ) -> None:
        called.append((selected, action))

    monkeypatch.setattr(service, "_guarded_business_up", guarded)
    service.operate_service("start", "sink", _settings(path))
    assert called == [(["sink"], "start")]


def test_down_requires_confirmation_and_never_removes_volumes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    path = _bootstrap_file(tmp_path)
    commands: list[list[str]] = []
    monkeypatch.setattr(service, "_execute_compose", commands.append)
    with pytest.raises(service.DeploymentError, match="--yes"):
        service.down(confirm=False, settings=_settings(path))
    assert commands == []
    service.down(confirm=True, settings=_settings(path))
    assert commands[0][-1] == "down"
    assert "-v" not in commands[0]


def test_cli_preserves_deployment_exit_code(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    path = _bootstrap_file(tmp_path)

    def failing(_settings: service.DeploymentSettings) -> None:
        raise service.DeploymentExecutionError(23)

    monkeypatch.setattr(service, "status", failing)
    result = CliRunner().invoke(app, ["deploy", "status", "--config", str(path)])
    assert result.exit_code == 23


def test_cli_maps_deployment_preflight_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    path = _bootstrap_file(tmp_path)

    def failing(_settings: service.DeploymentSettings) -> None:
        raise service.DeploymentError("configuration hash drift")

    monkeypatch.setattr(service, "status", failing)
    result = CliRunner().invoke(app, ["deploy", "status", "--config", str(path)])
    assert result.exit_code != 0
    assert "configuration hash drift" in result.output


def test_shared_service_import_does_not_depend_on_cli() -> None:
    import ast
    import inspect

    tree = ast.parse(inspect.getsource(service))
    forbidden: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module is not None:
            if node.module == "cli" or node.module.startswith("cli."):
                forbidden.append(node.module)
        elif isinstance(node, ast.Import):
            forbidden.extend(alias.name for alias in node.names if alias.name.startswith("cli"))
    assert not forbidden


def test_shared_deployment_settings_require_no_cli_bootstrap(tmp_path: Path) -> None:
    """Non-CLI callers may supply only explicit settings and actual Compose files."""
    compose = tmp_path / "compose.yaml"
    compose.write_text("services:\n  sink:\n    image: test:image\n", encoding="utf-8")
    (tmp_path / ".env").write_text("WINDHUB_IMAGE=test:image\n", encoding="utf-8")
    settings = service.DeploymentSettings(
        configuration_endpoint="127.0.0.1:50051",
        compose_file=compose,
        project="windhub-business",
    )
    assert service.plan(settings) == {"project": "windhub-business", "services": ["sink"]}


@pytest.mark.parametrize("mutated", ["compose", "env", "caller"])
def test_caller_input_drift_before_deployment_lock_is_rejected(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, mutated: str
) -> None:
    bootstrap = _bootstrap_file(tmp_path)
    settings = _settings(bootstrap)
    paths = {
        "compose": settings.compose_file,
        "env": settings.compose_file.parent / ".env",
        "caller": bootstrap,
    }
    path = paths[mutated]
    path.write_text(path.read_text(encoding="utf-8") + "\\n# changed\\n", encoding="utf-8")
    invoked: list[list[str]] = []
    monkeypatch.setattr(service, "_execute_compose", invoked.append)
    command = [
        "docker",
        "compose",
        "-p",
        "windhub-business",
        "-f",
        str(settings.compose_file),
        "--env-file",
        str(settings.compose_file.parent / ".env"),
    ]
    with pytest.raises(service.DeploymentError, match="changed after caller configuration"):
        service._guarded_business_up(command, ["sink"], settings)
    assert not invoked, "changed caller inputs must never reach Docker execution"


def test_guarded_up_holds_compose_file_lock_through_docker_mutation(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The actual up path must retain flock across both Docker calls."""
    import fcntl

    bootstrap = _bootstrap_file(tmp_path)
    settings = _settings(bootstrap)
    command = [
        "docker",
        "compose",
        "-p",
        settings.project,
        "-f",
        str(settings.compose_file),
        "--env-file",
        str(settings.compose_file.parent / ".env"),
    ]
    seen: list[list[str]] = []
    monkeypatch.setattr(service, "_configuration_ready", lambda *_args: "a" * 64)
    monkeypatch.setattr(configuration_client, "check_hash", lambda *_args: None)
    with settings.compose_file.open("rb") as second_handle:

        def guarded_execute(args: list[str]) -> None:
            try:
                fcntl.flock(second_handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                seen.append(args)
            else:
                fcntl.flock(second_handle.fileno(), fcntl.LOCK_UN)
                pytest.fail("deployment executed without holding the Compose file lock")

        monkeypatch.setattr(service, "_execute_compose", guarded_execute)
        service._guarded_business_up(command, ["sink"], settings)
    assert len(seen) == 2
    assert seen[0][-2:] == ["config", "--quiet"]
    assert seen[1][-5:] == ["up", "-d", "--no-deps", "--no-recreate", "sink"]


def _fake_local_docker(
    monkeypatch: pytest.MonkeyPatch,
    containers: list[tuple[str, str, str]],
    *,
    incomplete: bool = False,
    running: bool = True,
) -> list[list[str]]:
    """Return real-shaped Docker ps/inspect JSON without starting containers."""
    commands: list[list[str]] = []

    def run(command: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        commands.append(command)
        if command[:2] == ["docker", "ps"]:
            return subprocess.CompletedProcess(
                command, 0, "\n".join(f"container-{i}" for i in range(len(containers))), ""
            )
        assert command[:2] == ["docker", "inspect"]
        records = containers[:-1] if incomplete else containers
        entries = [
            json.dumps(
                {
                    "State": {"Running": running},
                    "Config": {
                        "Labels": {
                            "com.docker.compose.project": project,
                            "com.docker.compose.service": service_name,
                        },
                        "Env": ["SERVICE_ID=" + service_id],
                    },
                }
            )
            for project, service_name, service_id in records
        ]
        return subprocess.CompletedProcess(command, 0, "\n".join(entries), "")

    monkeypatch.setattr(subprocess, "run", run)
    return commands


@pytest.mark.parametrize(
    ("containers", "allowed", "message"),
    [
        ([], True, ""),
        ([("windhub-business", "storage", "storage-main")], True, ""),
        ([("windhub-business", "storage", "stale-storage")], False, "stale Service ID"),
        ([("another-project", "storage", "storage-main")], False, "another local"),
        ([("windhub-business", "sink", "storage-main")], False, "another local"),
        (
            [
                ("windhub-business", "storage", "storage-main"),
                ("windhub-business", "storage", "storage-main"),
            ],
            False,
            "multiple local containers",
        ),
        ([("another-project", "sink", "other-sink")], True, ""),
    ],
)
def test_local_single_instance_preflight_covers_storage_and_foreign_projects(
    monkeypatch: pytest.MonkeyPatch,
    containers: list[tuple[str, str, str]],
    allowed: bool,
    message: str,
) -> None:
    commands = _fake_local_docker(monkeypatch, containers)
    selected = {"storage": "storage-main"}
    if allowed:
        _check_local_business_owners(selected, ["docker"])
    else:
        with pytest.raises(ValueError, match=message):
            _check_local_business_owners(selected, ["docker"])
    assert commands[0][:2] == ["docker", "ps"]
    assert all(command[0] == "docker" for command in commands)


def test_local_owner_preflight_rejects_incomplete_docker_inspection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _fake_local_docker(
        monkeypatch,
        [
            ("windhub-business", "storage", "storage-main"),
            ("windhub-business", "sink", "sink-main"),
        ],
        incomplete=True,
    )
    with pytest.raises(ValueError, match="incomplete"):
        _check_local_business_owners({"storage": "storage-main", "sink": "sink-main"}, ["docker"])


def test_local_owner_preflight_does_not_require_cli_configuration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _fake_local_docker(monkeypatch, [("windhub-business", "collector-realtime", "collector-a")])
    _check_local_business_owners({"collector-realtime": "collector-a"}, ["docker"])


def test_configuration_preflight_checks_all_selected_local_owners(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Storage/Sink use the shared guard; Configuration authority stays separate."""
    path = _bootstrap_file(tmp_path)
    compose = path.parent / "compose.yaml"
    compose.write_text(
        yaml.safe_dump(
            {
                "services": {
                    "sink": {"image": "test:image"},
                    "storage": {"image": "test:image"},
                }
            }
        ),
        encoding="utf-8",
    )
    settings = _settings(path)
    config = {
        "services": {
            "sink": {
                "environment": {
                    "SERVICE_ID": "sink-main",
                    "CONFIGURATION_ENDPOINT": settings.configuration_endpoint,
                }
            },
            "storage": {
                "environment": {
                    "SERVICE_ID": "storage-main",
                    "CONFIGURATION_ENDPOINT": settings.configuration_endpoint,
                }
            },
        }
    }
    observed: list[dict[str, str]] = []

    def run(command: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        assert command[-3:] == ["config", "--format", "json"]
        return subprocess.CompletedProcess(command, 0, json.dumps(config), "")

    def observe(selection: dict[str, str], docker: list[str]) -> None:
        assert docker == ["docker"]
        observed.append(selection)

    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(service, "_check_local_business_owners", observe)
    monkeypatch.setattr(
        configuration_client,
        "verify_runtime_configuration",
        lambda *_args: "a" * 64,
    )
    assert service._configuration_ready(settings, ["sink", "storage"]) == "a" * 64
    assert observed == [{"sink": "sink-main", "storage": "storage-main"}]


@pytest.mark.parametrize(
    ("project", "business_name", "service_id", "message"),
    [
        ("another-project", "storage", "storage-main", "another local"),
        ("windhub-business", "storage", "old-storage-id", "stale Service ID"),
    ],
)
def test_stopped_local_containers_cannot_hide_stale_compose_identity(
    monkeypatch: pytest.MonkeyPatch,
    project: str,
    business_name: str,
    service_id: str,
    message: str,
) -> None:
    _fake_local_docker(
        monkeypatch,
        [(project, business_name, service_id)],
        running=False,
    )
    with pytest.raises(ValueError, match=message):
        _check_local_business_owners({"storage": "storage-main"}, ["docker"])


def test_managed_kafka_volume_and_legacy_container() -> None:
    from deployment.application.use_cases.plan import _validate_kafka_storage
    from deployment.domain.services.policy import DeploymentError

    compose = yaml.safe_load(Path("deploy/compose.yaml").read_text())
    kafka = compose["services"]["kafka"]
    root = "/var/lib/kafka/data"
    assert f"kafka-data:{root}" in kafka["volumes"]
    env = {
        key: kafka["environment"][key]
        for key in ("CLUSTER_ID", "KAFKA_LOG_DIRS", "KAFKA_METADATA_LOG_DIR")
    }
    mount = {"type": "volume", "source": "kafka-data", "target": root}
    volumes = {"kafka-data": {"name": "project_kafka-data"}}
    spec = {"environment": env, "volumes": [mount]}
    current = {"kafka_env": env, "kafka_mounts": [(root, "project_kafka-data", "volume", True)]}
    _validate_kafka_storage(spec, volumes, None)
    _validate_kafka_storage(spec, volumes, current)
    changes: tuple[dict[str, object], ...] = (
        {"kafka_env": {}},
        {"kafka_mounts": []},
        {"kafka_mounts": [(root, "other", "volume", True)]},
    )
    for changed in changes:
        with pytest.raises(DeploymentError):
            _validate_kafka_storage(spec, volumes, {**current, **changed})
    for bad in ([], [dict(mount, read_only=True)], [mount, dict(mount, target=root + "/meta")]):
        with pytest.raises(DeploymentError):
            _validate_kafka_storage(dict(spec, volumes=bad), volumes, None)
