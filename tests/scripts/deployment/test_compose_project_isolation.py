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
    source.energy_evaluator.options.result_path = "/var/lib/windhub/ee/results.db"
    env = {
        f"WIND_HUB_ENERGY_EVALUATOR_{role}_TOKEN": str(i) * 32
        for i, role in enumerate(["QUERY", "CONFIG", "TASK", "REVIEW", "ADOPT"])
    }
    env["WIND_HUB_DEPLOYMENT_DOMAIN"] = "test"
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
