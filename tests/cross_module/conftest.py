"""Real cross-module fixtures: isolated deployment, never a synthetic service."""

from __future__ import annotations

import json
import os
import re
import subprocess
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from tests.e2e.conftest import docker_inspect

_PROJECT = re.compile(r"^windhub-int-[a-z0-9-]{6,}$")
_SHA = re.compile(r"^[a-f0-9]{40}$")
_ROLES: dict[str, tuple[str, ...]] = {
    "XMOD-TC-001-01": (
        "configuration",
        "generator",
        "gateway_g2",
        "collector",
        "nats",
        "sink",
        "redis",
    ),
    "XMOD-TC-003-01": (
        "configuration",
        "generator",
        "gateway_g2",
        "collector",
        "nats",
        "sink",
        "kafka",
        "storage",
        "tdengine",
    ),
    "XMOD-TC-004-01": (
        "configuration",
        "generator",
        "gateway_g2",
        "gateway_g1",
        "commander",
        "dcems",
        "collector",
        "nats",
        "sink",
    ),
}


@pytest.fixture(scope="session")
def int_manifest() -> dict[str, Any]:
    """Require real, running and explicitly isolated participants for each segment.

    The manifest is an execution input, never an inferred deployment. A missing
    entry must block the segment rather than promote unit/adapter evidence.
    """
    location = os.environ.get("WIND_HUB_INT_MANIFEST")
    if not location:
        pytest.fail("BLOCKED: WIND_HUB_INT_MANIFEST is required for real INT", pytrace=False)
    path = Path(location)
    assert path.is_file() and not path.is_symlink(), path
    manifest = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(manifest, dict) and manifest.get("isolated") is True

    def has_placeholders(value: object) -> bool:
        if isinstance(value, str):
            return "REPLACE" in value or value.endswith(":PORT") or "..." in value
        if isinstance(value, dict):
            return any(has_placeholders(item) for item in value.values())
        if isinstance(value, list):
            return any(has_placeholders(item) for item in value)
        return False

    assert not has_placeholders(
        manifest
    ), "BLOCKED: INT manifest has unprovisioned template placeholders"

    assert isinstance(manifest.get("run_id"), str) and re.fullmatch(
        r"int-[a-z0-9-]{12,}", manifest["run_id"]
    )
    project = manifest.get("project")
    assert isinstance(project, str) and _PROJECT.fullmatch(project)
    suffix = manifest["run_id"][4:]
    assert project.endswith(
        "-" + suffix
    ), "BLOCKED: INT Compose ownership must be unique to this run"
    sha = manifest.get("source_sha")
    assert isinstance(sha, str) and _SHA.fullmatch(sha)
    actual = subprocess.run(
        ["git", "rev-parse", "HEAD"], check=True, capture_output=True, text=True, timeout=10
    ).stdout.strip()
    assert actual == sha, "INT source SHA must equal the deployed candidate"
    expected_hash = manifest.get("config_hash")
    assert isinstance(expected_hash, str) and re.fullmatch(r"[0-9a-f]{64}", expected_hash)
    roles = manifest.get("roles")
    assert isinstance(roles, dict) and roles
    assert set(roles) <= {
        "configuration",
        "generator",
        "gateway_g1",
        "gateway_g2",
        "collector",
        "nats",
        "sink",
        "redis",
        "kafka",
        "storage",
        "tdengine",
        "commander",
        "dcems",
        "energy_manager",
    }
    for role, entry in roles.items():
        assert isinstance(entry, dict) and entry.get("container"), role
        owner = entry.get("project", project)
        assert isinstance(owner, str) and _PROJECT.fullmatch(owner), role
        assert owner.endswith(
            "-" + suffix
        ), f"BLOCKED: {role} is not owned by this isolated INT run"
        image_id = entry.get("image_id")
        assert isinstance(image_id, str) and re.fullmatch(r"sha256:[0-9a-f]{64}", image_id)
        state = docker_inspect(entry["container"], owner)
        assert state["Image"] == image_id and state["State"]["Running"], role
        if role not in {"nats", "kafka", "redis", "tdengine", "dcems"}:
            labels = (state.get("Config") or {}).get("Labels") or {}
            assert (
                labels.get("org.opencontainers.image.revision") == sha
            ), f"BLOCKED: {role} image was not built from the pinned source SHA"
    return manifest


@pytest.fixture
def int_segment(int_manifest: dict[str, Any], request: pytest.FixtureRequest) -> dict[str, Any]:
    marker = request.node.get_closest_marker("int_tc")
    assert marker is not None and len(marker.args) == 1
    tc = marker.args[0]
    assert tc in _ROLES
    roles = int_manifest["roles"]
    missing = set(_ROLES[tc]) - set(roles)
    assert not missing, f"BLOCKED: missing real INT participants for {tc}: {sorted(missing)}"
    # A Segment may specify more stringent participants, but may not remove essentials.
    segment = int_manifest.get("segments", {}).get(tc)
    assert isinstance(segment, dict), f"BLOCKED: missing segment configuration {tc}"
    for role in segment.get("additional_roles", []):
        assert role in roles, f"BLOCKED: unavailable participant {role}"
    variants = segment.get("protocols")
    assert isinstance(variants, dict) and set(variants) >= {
        "modbus",
        "iec104",
        "ads",
    }, f"BLOCKED: {tc} requires three real PLC protocol configurations"
    protocol = getattr(getattr(request.node, "callspec", None), "params", {}).get("protocol")
    if protocol is not None:
        variants = segment.get("protocols")
        assert (
            isinstance(variants, dict) and protocol in variants
        ), f"BLOCKED: no real {protocol} PLC configuration for {tc}"
        concrete = variants[protocol]
        assert isinstance(concrete, dict)
        assert concrete.get("protocol") == protocol
        if tc == "XMOD-TC-004-01":
            commander = concrete.get("commander")
            assert isinstance(commander, dict), "BLOCKED: missing Commander control target"
            gateway_token = commander.get("gateway_query_token_env")
            assert isinstance(gateway_token, str) and gateway_token.startswith("WIND_HUB_INT_"), (
                "BLOCKED: missing isolated Gateway-scoped Commander query identity"
            )
            assert gateway_token != commander.get("token_env")
        return concrete
    return segment


@pytest.fixture
def int_evidence_dir(
    int_manifest: dict[str, Any], request: pytest.FixtureRequest
) -> Iterator[Path]:
    root = os.environ.get("WIND_HUB_INT_EVIDENCE_DIR")
    assert root and root.startswith("/tmp/windhub-int-evidence-")
    path = Path(root)
    assert not path.is_symlink() and not any(p.is_symlink() for p in path.parents)
    directory = path / int_manifest["run_id"] / request.node.name
    directory.mkdir(parents=True, exist_ok=True)
    assert not directory.is_symlink()
    yield directory
