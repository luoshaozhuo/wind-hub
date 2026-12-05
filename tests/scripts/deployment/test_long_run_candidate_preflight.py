"""Offline preflight for the current immutable Compose and SQLite deployment.

Real long-run/capacity outcomes must be measured separately against this candidate.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
DEPLOY = ROOT / "deploy"
pytestmark = pytest.mark.module


def _yaml(name: str) -> dict:
    payload = yaml.safe_load((DEPLOY / name).read_text(encoding="utf-8"))
    assert isinstance(payload, dict), name
    return payload


def test_candidate_uses_one_image_and_explicit_configuration_owner() -> None:
    compose = _yaml("compose.yaml")
    services = compose["services"]
    assert len(services) == len(set(services))
    assert {
        "configuration",
        "collector-realtime",
        "collector-reliable",
        "sink",
        "storage",
        "commander",
        "gateway-g1",
        "gateway-g2",
        "data-generator",
        "cli",
    } <= set(services)
    assert services["configuration"]["profiles"] == ["configuration"]
    assert "management" in services["cli"]["profiles"]
    first_party = {
        "configuration",
        "collector-realtime",
        "collector-reliable",
        "sink",
        "storage",
        "commander",
        "gateway-g1",
        "gateway-g2",
        "data-generator",
        "cli",
    }
    images = {services[name]["image"] for name in first_party}
    assert len(images) == 1, "all first-party services must use the same pinned image"
    assert all(services[name]["command"] for name in first_party)
    for name in first_party:
        if name in {"configuration", "cli"}:
            continue
        service = services[name]
        assert service["environment"]["CONFIGURATION_ENDPOINT"] == "configuration:50051"
        assert "configuration" not in service.get("depends_on", {})


def test_independent_configuration_database_is_read_only_seed() -> None:
    compose = _yaml("compose.yaml")
    configuration = _yaml("configuration.yaml")
    database = configuration["database"]
    assert database["seed_path"] == "/app/bootstrap/windhub_configuration.sqlite3"
    assert database["sqlite_path"] != database["seed_path"]
    mounts = compose["services"]["configuration"]["volumes"]
    assert (
        "./windhub_configuration.sqlite3:/app/bootstrap/windhub_configuration.sqlite3:ro" in mounts
    )
    assert "configuration-data:/app/data/configuration" in mounts
    assert "configuration-data" in compose["volumes"]


def test_sqlite_seed_schema_is_queryable_and_consistent() -> None:
    seed = DEPLOY / "windhub_configuration.sqlite3"
    assert seed.is_file() and not seed.is_symlink()
    with sqlite3.connect(f"file:{seed.as_posix()}?mode=ro", uri=True) as db:
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        objects = db.execute(
            "SELECT type, name FROM sqlite_master "
            "WHERE type IN ('table', 'view', 'trigger') AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
        names = {(kind, name) for kind, name in objects}
        assert ("table", "meta_db_version") in names
        version = db.execute("SELECT version FROM meta_db_version").fetchall()
        assert version == [("1.0.0",)]
        tables = {name for kind, name in names if kind == "table"}
        for prefix in ("meta_", "pt_", "dev_", "inst_", "serv_", "task_"):
            assert any(name.startswith(prefix) for name in tables), prefix
        assert any(kind == "view" for kind, _ in names)
        assert any(kind == "trigger" for kind, _ in names)


def test_cli_is_compose_managed_and_does_not_own_configuration() -> None:
    cli = _yaml("cli.yaml")
    compose = _yaml("compose.yaml")
    assert cli["configuration"]["endpoint"] == "configuration:50051"
    assert cli["docker"]["project"] == "windhub-business"
    assert cli["docker"]["compose_file"] == "/srv/wind-hub/deploy/compose.yaml"
    assert "/var/run/docker.sock:/var/run/docker.sock" in compose["services"]["cli"]["volumes"]
    assert "configuration" not in cli.get("services", {})
