"""Compose project isolation contract for the independent Configuration service."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

pytestmark = pytest.mark.module
COMPOSE = Path(__file__).resolve().parents[3] / "deploy" / "compose.yaml"


def test_configuration_not_in_default_business_project() -> None:
    """An unqualified business project up must not create a second database owner."""
    document = yaml.safe_load(COMPOSE.read_text(encoding="utf-8"))
    services = document["services"]
    configuration = services["configuration"]

    assert "configuration" in configuration["profiles"]
    assert "management" in services["cli"]["profiles"]
    infrastructure = {"nats", "kafka", "redis", "tdengine"}
    for name in infrastructure:
        assert services[name]["profiles"] == ["infrastructure"]
        assert services[name]["networks"] == ["windhub"]
    for name, service in services.items():
        if name in {"configuration", "cli"} | infrastructure:
            continue
        assert "configuration" not in service.get("profiles", [])
        if name == "web-server":
            assert service["profiles"] == ["web"]
            assert service["networks"] == ["windhub"]
            assert service["read_only"] is True
        else:
            assert service["environment"]["CONFIGURATION_ENDPOINT"] == "configuration:50051"
        assert "configuration" not in service.get("depends_on", {})

    assert configuration["volumes"]
    assert any(
        "windhub_configuration.sqlite3" in mount and mount.endswith(":ro")
        for mount in configuration["volumes"]
    )


def test_evaluator_profile_requires_explicit_selection(tmp_path: Path) -> None:
    from dataclasses import replace

    from contracts import configuration_pb2 as config
    from deployment.infrastructure.configuration_client import _check_evaluator
    from deployment.service import DeploymentSettings, plan

    manifest = tmp_path / "compose.yaml"
    manifest.write_bytes(COMPOSE.read_bytes())
    (tmp_path / ".env").write_text("")
    settings = DeploymentSettings("configuration:50051", manifest, "windhub-business")
    assert "energy-evaluator" not in plan(settings)["services"]
    assert "energy-evaluator" in plan(replace(settings, enable_evaluator=True))["services"]
    source = config.ServiceRuntimeConfigResponse()
    source.energy_evaluator.options.storage_id = "storage-main"
    source.energy_evaluator.options.result_path = "/var/lib/windhub/ee/results.db"
    env = {
        f"WIND_HUB_ENERGY_EVALUATOR_{role}_TOKEN": str(i) * 32
        for i, role in enumerate(["QUERY", "CONFIG", "TASK", "DELETE"])
    }
    env["WIND_HUB_DEPLOYMENT_DOMAIN"] = "test"
    env["WIND_HUB_STORAGE_EE_TOKEN"] = "4" * 32
    env["WIND_HUB_ENERGY_EVALUATOR_REPLAY_TOKEN"] = "5" * 32
    service = {
        "environment": env,
        "volumes": [{"type": "volume", "target": "/var/lib/windhub/ee", "source": "data"}],
    }
    _check_evaluator(source, service)
    source.energy_evaluator.options.result_path = "/unmanaged/ee.db"
    with pytest.raises(ValueError, match="dedicated"):
        _check_evaluator(source, service)
    env["WIND_HUB_ENERGY_EVALUATOR_TASK_TOKEN"] = env["WIND_HUB_ENERGY_EVALUATOR_QUERY_TOKEN"]
    with pytest.raises(ValueError, match="credentials"):
        _check_evaluator(source, service)


def test_single_engine_projects_cannot_share_or_target_production(monkeypatch):
    from deployment.service import validate_project
    from tests.e2e.test_deployment_modes import BUSINESS_SERVICES, _check_projects

    run = "d12-0123456789ab"
    modes = {
        name: {
            "business_project": f"windhub-{run}-{name}",
            "configuration_project": f"windhub-{run}-config",
            "endpoints": {"dcems": {"compose_project": f"windhub-{run}-vendor"}},
            "containers": {s: f"{name}-{s}" for s in BUSINESS_SERVICES},
        }
        for name in ("cli", "manual", "web")
    }
    _check_projects(run, modes)
    cli = modes["cli"]["business_project"]
    monkeypatch.delenv("WIND_HUB_DEPLOYMENT_TEST_PROJECT", raising=False)
    with pytest.raises(ValueError):
        validate_project(cli)
    monkeypatch.setenv("WIND_HUB_DEPLOYMENT_TEST_PROJECT", cli)
    validate_project(cli)
    for invalid in ("windhub-business", "windhub-config", cli + "-extra", "windhub-d12-other-cli"):
        with pytest.raises(ValueError):
            validate_project(invalid)
    modes["manual"]["containers"]["sink"] = modes["cli"]["containers"]["sink"]
    with pytest.raises(AssertionError):
        _check_projects(run, modes)
    modes["cli"]["business_project"] = "windhub-business"
    with pytest.raises(AssertionError):
        _check_projects(run, modes)


def test_web_can_only_use_its_pinned_project(monkeypatch, tmp_path):
    from web_server.infrastructure.adapters.outbound.deployment import settings

    project = "windhub-d12-0123456789ab-web"
    monkeypatch.setenv("WIND_HUB_DEPLOYMENT_TEST_PROJECT", project)
    for name in ("compose.yaml", ".env"):
        (tmp_path / name).touch()
    config = {
        "configuration_endpoint": "127.0.0.1:55001",
        "compose_file": tmp_path / "compose.yaml",
    }
    with pytest.raises(ValueError):
        settings(config, [])
    assert settings(dict(config, project=project), []).project == project
    with pytest.raises(ValueError):
        settings(dict(config, project=project.replace("-web", "-cli")), [])


def test_web_actions_bind_to_registered_project(tmp_path, monkeypatch):
    import os

    from deployment import service
    from tests.support.web_deployment import start_web, web_session

    project = "windhub-d12-0123456789ab-web"
    env = {**os.environ, "WIND_HUB_DEPLOYMENT_TEST_PROJECT": project}
    path = tmp_path / "compose.yaml"
    path.write_text("services: {sink: {image: candidate}}")
    (tmp_path / ".env").touch()
    entry = {
        "business_project": project,
        "engine_id": "engine",
        "compose_file": str(path),
        "configuration": {"endpoint": "127.0.0.1:50051"},
        "limits": {"sink": [500, 67108864]},
    }
    history = []

    def observe(names, settings):
        assert settings.project == project and names == ["sink"]
        with pytest.raises(ValueError, match="isolated deployment"):
            service._managed_command(["configuration"], settings)
        current = {"state": history[-1]} if history else None
        return {
            "host": "engine",
            "plan_digest": str(len(history)),
            "instances": {
                "sink": {
                    "image": "candidate",
                    "current": current,
                    "service_id": "s",
                    "networks": [],
                }
            },
        }

    def act(names, digest, settings):
        assert names == ["sink"] and settings.project == project and digest == str(len(history))
        history.append("created" if not history else "running")
        return {"sink": {"state": history[-1]}}

    monkeypatch.setattr(service, "managed_plan", observe)
    monkeypatch.setattr(service, "create_stopped", act)
    monkeypatch.setattr(service, "start_managed", act)
    with web_session(entry, env, ("sink",)) as client:
        assert len(set(start_web(client, entry, "sink"))) == 2
        with pytest.raises(AssertionError):
            start_web(client, entry, "sink")
    assert history == ["created", "running"]
