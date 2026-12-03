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
        assert service["environment"]["CONFIGURATION_ENDPOINT"] == "configuration:50051"
        assert "configuration" not in service.get("depends_on", {})

    assert configuration["volumes"]
    assert any(
        "windhub_configuration.sqlite3" in mount and mount.endswith(":ro")
        for mount in configuration["volumes"]
    )
