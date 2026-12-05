"""Offline deployment and release contracts for the current Compose-based layout."""

from __future__ import annotations

import hashlib
import importlib.util
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
DEPLOY = ROOT / "deploy"
pytestmark = pytest.mark.module


def _release_module():
    spec = importlib.util.spec_from_file_location(
        "windhub_build_release", DEPLOY / "build_release.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_release_inputs_match_shipped_compose_and_configuration() -> None:
    module = _release_module()
    required = {
        "compose.yaml",
        "configuration.yaml",
        "cli.yaml",
        "env.example",
        "windhub_configuration.sqlite3",
        "USAGE.txt",
    }
    assert set(module._FILES) == required
    for name in required:
        path = DEPLOY / name
        assert path.is_file() and not path.is_symlink(), name
        assert path.stat().st_size > 0, name
        assert module._file_digest(path) == hashlib.sha256(path.read_bytes()).hexdigest()

    document = yaml.safe_load((DEPLOY / "compose.yaml").read_text(encoding="utf-8"))
    assert {
        "configuration",
        "cli",
        "gateway-g1",
        "gateway-g2",
        "data-generator",
        "commander",
        "storage",
        "sink",
        "collector-realtime",
        "collector-reliable",
    } <= set(document["services"])
    assert "configuration" in document["services"]["configuration"]["profiles"]
    assert "management" in document["services"]["cli"]["profiles"]


def test_configuration_sqlite_seed_and_cli_endpoint_are_consistent() -> None:
    configuration = yaml.safe_load((DEPLOY / "configuration.yaml").read_text(encoding="utf-8"))
    cli = yaml.safe_load((DEPLOY / "cli.yaml").read_text(encoding="utf-8"))
    compose = yaml.safe_load((DEPLOY / "compose.yaml").read_text(encoding="utf-8"))
    assert configuration["database"]["seed_path"] == "/app/bootstrap/windhub_configuration.sqlite3"
    assert configuration["database"]["sqlite_path"] != configuration["database"]["seed_path"]
    endpoint = f"configuration:{configuration['grpc']['port']}"
    assert cli["configuration"]["endpoint"] == endpoint
    third_party = {"nats", "kafka", "redis", "tdengine"}
    assert third_party <= set(compose["services"])
    for name, service in compose["services"].items():
        if name in {"configuration", "cli"} | third_party:
            continue
        assert service["environment"]["CONFIGURATION_ENDPOINT"] == endpoint
    assert compose["services"]["cli"]["environment"]["CONFIGURATION_ENDPOINT"] == endpoint


def test_release_rejects_unpinned_image_without_docker(tmp_path: Path) -> None:
    module = _release_module()
    with pytest.raises(ValueError, match="pinned"):
        module.build_release("wind-hub:latest", tmp_path / "release", ubuntu_packages=None)
    assert not (tmp_path / "release").exists()


def test_release_does_not_embed_third_party_images_or_secrets() -> None:
    module = _release_module()
    assert set(module._FILES).isdisjoint({"docker-compose.r5.yml", ".env", "credentials.yaml"})
    assert not any("third_party" in name for name in module._FILES)
    assert not any("secret" in name for name in module._FILES)
