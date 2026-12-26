"""Strict real E2E configuration: only an explicitly isolated deployed stack is eligible."""

from __future__ import annotations

import json
import os
import re
import subprocess
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import grpc
import pytest

from contracts import common_pb2 as common
from contracts import configuration_pb2_grpc as config_rpc

pytestmark = [pytest.mark.e2e, pytest.mark.real_service]

_PROJECT = re.compile(r"^windhub-d12-[a-z0-9-]{6,}$")
_INT_PROJECT = re.compile(r"^windhub-int-[a-z0-9-]{6,}$")


@pytest.fixture(scope="module")
def live_e2e(request: pytest.FixtureRequest) -> Iterator[dict[str, Any]]:
    yield from live_environment(request)


def live_environment(request: pytest.FixtureRequest) -> Iterator[dict[str, Any]]:
    from tests.support.qualification_inputs import inputs

    count = getattr(request, "param", 0)
    with inputs("d12", request.path.stem, count) as manifest:
        if request.path.stem == "test_deployment_modes":
            yield manifest
            return
        if count:
            manifest["selected_count"] = count
        yield validate_e2e(manifest, request.path.stem)


def validate_e2e(manifest: dict[str, Any], module: str) -> dict[str, Any]:
    from tests.support.qualification_inputs import LOCAL, SECTIONS

    fleet = module in {"test_capacity", "test_soak"}
    local = module in LOCAL
    assert isinstance(manifest, dict)
    assert manifest.get("isolated") is True, "live E2E may never target production"
    run_id = manifest.get("run_id")
    assert isinstance(run_id, str) and re.fullmatch(r"d12-[a-z0-9-]{12,}", run_id)
    expected_sha = manifest.get("source_sha")
    assert isinstance(expected_sha, str) and re.fullmatch(r"[0-9a-f]{40}", expected_sha)
    actual_sha = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
    ).stdout.strip()
    assert expected_sha == actual_sha, "E2E source SHA differs from deployed candidate"
    digest = manifest.get("first_party_image_id")
    assert isinstance(digest, str) and re.fullmatch(r"sha256:[0-9a-f]{64}", digest)
    if not local:
        vendor_digest = manifest["vendor_image_id"]
        assert isinstance(vendor_digest, str) and re.fullmatch(
            r"sha256:[0-9a-f]{64}", vendor_digest
        )
    if module in SECTIONS:
        assert manifest.get(SECTIONS[module]), f"missing {SECTIONS[module]}"

    def no_placeholders(value: object) -> bool:
        if isinstance(value, str):
            return not (
                value.startswith(("REPLACE", "REAL_", "D12_GENERATOR_"))
                or "..." in value
                or value.endswith(":PORT")
                or value == "/path/to/test-owned/generator/recordings"
            )
        if isinstance(value, dict):
            return all(no_placeholders(item) for item in value.values())
        if isinstance(value, list):
            return all(no_placeholders(item) for item in value)
        return True

    assert no_placeholders(
        manifest
    ), "BLOCKED: E2E manifest still contains example or unapproved placeholders"
    project = manifest.get("business_project")
    assert isinstance(project, str) and _PROJECT.fullmatch(project), project
    config_project = manifest.get("configuration_project")
    assert isinstance(config_project, str) and _PROJECT.fullmatch(config_project)
    assert config_project != project
    infra_project = manifest.get("infrastructure_project")
    assert isinstance(infra_project, str) and _PROJECT.fullmatch(infra_project)
    assert infra_project not in {config_project, project}
    groups = ("configuration", "generator", "redis", "storage", "tdengine") + (
        () if local else ("dcems",)
    )
    for group in groups:
        assert isinstance(manifest.get(group), dict), group
    roles = ("generator", "storage", "gateway_g2") + (() if local else ("commander", "gateway_g1"))
    if fleet:
        roles = tuple(r for r in roles if r != "commander")
    if module == "test_energy_manager_loop":
        roles += ("commander",)
        assert "energy-manager" in manifest["services"]
    for group in roles:
        entry = manifest[group]
        assert isinstance(entry, dict), group
        endpoint = entry.get("endpoint")
        assert isinstance(endpoint, str) and endpoint.startswith(("127.0.0.1:", "localhost:"))
        assert entry.get("container"), group
    if not local and not fleet:
        caller_token = manifest["commander"].get("gateway_query_token_env")
        assert isinstance(caller_token, str) and caller_token.startswith(
            "WIND_HUB_D12_"
        ), "BLOCKED: Gateway-scoped Commander query token is required"
        assert caller_token != manifest["commander"]["token_env"]
    assert manifest["generator"]["device_id"] == manifest["storage"]["device_id"]
    assert manifest["generator"]["point_id"] == manifest["storage"]["point_id"]
    assert manifest["configuration"]["container"]
    for name in ("nats", "kafka", "redis", "tdengine"):
        assert manifest[name]["container"]
    groups = ("configuration", "generator", "redis", "storage", "tdengine") + (
        () if local else ("dcems",)
    )
    for group in groups:
        for field, value in manifest[group].items():
            if field.endswith("_env") or field.endswith("_url_env"):
                assert isinstance(value, str) and value.startswith("WIND_HUB_D12_"), (group, field)
            else:
                assert field not in {
                    "password",
                    "secret",
                    "token",
                    "credential",
                }, "secrets belong only in environment variables, never the manifest"
    # Pin the real running OCI images and Compose owners. Never infer deployed
    # build identity from a tag or from the source tree alone.
    first_party: dict[str, dict[str, Any]] = {
        role: manifest[role] for role in ("configuration", *roles)
    }
    services = manifest.get("services")
    assert isinstance(services, dict), "BLOCKED: missing real business service manifest"
    required = {"collector", "sink", "storage"}
    assert required <= set(
        services
    ), f"BLOCKED: full-chain production services missing: {sorted(required - set(services))}"
    if manifest["storage"]["container"] != services["storage"]["container"]:
        raise AssertionError("E2E Storage identity differs between service and data sections")
    assert all(
        owner.endswith("-" + run_id[4:]) for owner in (project, config_project, infra_project)
    )
    if not local:
        vendor_owner = manifest["dcems"]["compose_project"]
        assert vendor_owner.endswith("-" + run_id[4:]) and vendor_owner not in {
            project,
            config_project,
            infra_project,
        }
    assert not (set(first_party) & set(services)) - {"storage"}
    if module == "test_storage_quality":
        first_party["quality_source"] = manifest["quality_source"]
    first_party.update(services)
    for role, entry in first_party.items():
        owner_project = config_project if role == "configuration" else manifest["business_project"]
        result = docker_inspect(entry["container"], owner_project)
        assert (
            result["Image"] == digest
        ), f"{role}: OCI image id does not match immutable test candidate"
        assert result["State"]["Running"] is True, f"{role}: first-party process is not running"
        labels = (result.get("Config") or {}).get("Labels") or {}
        assert (
            labels.get("org.opencontainers.image.revision") == expected_sha
        ), f"{role}: OCI image revision does not match the pinned candidate"
    if not local:
        vendor = docker_inspect(
            manifest["dcems"]["server_container"],
            manifest["dcems"]["compose_project"],
        )
        assert vendor["Image"] == vendor_digest, "DCEMS vendor image mutated"
        assert vendor["State"]["Running"] is True, "DCEMS vendor server is not running"
        vendor_database = docker_inspect(
            manifest["dcems"]["db_container"],
            manifest["dcems"]["compose_project"],
        )
        assert vendor_database["State"]["Running"] is True, "DCEMS database is not running"
    for role in ("nats", "kafka", "redis", "tdengine"):
        container = docker_inspect(manifest[role]["container"], infra_project)
        assert (
            container["State"]["Running"] is True
        ), f"BLOCKED: required {role} infrastructure process is not running"
    configuration = manifest["configuration"]
    with grpc.insecure_channel(configuration["endpoint"]) as channel:
        info = config_rpc.ConfigurationServiceStub(channel).GetDatabaseInfo(
            common.Empty(),
            metadata=(("authorization", f"Bearer {require_token(configuration['token_env'])}"),),
            timeout=15,
        )
    assert info.ready, "Configuration database is not ready"
    assert (
        info.schema_version == configuration["schema_version"]
    ), "deployed SQLite schema differs from approved candidate"
    expected_hash = configuration["expected_config_hash"]
    assert isinstance(expected_hash, str) and re.fullmatch(
        r"[0-9a-f]{64}", expected_hash
    ), "manifest must pin the authoritative global config_hash"
    assert (
        info.config_hash == expected_hash
    ), "deployed Configuration view hash differs from frozen candidate"
    return manifest


def require_token(env_name: str) -> str:
    assert env_name.startswith(("WIND_HUB_D12_", "WIND_HUB_INT_")), env_name
    token = os.environ.get(env_name, "")
    assert len(token) >= 32, f"BLOCKED: missing token environment {env_name}"
    return token


def docker_inspect(container: str, project: str) -> dict[str, Any]:
    """Only act on test-owned Compose containers; no global Docker commands."""
    assert _PROJECT.fullmatch(project) or _INT_PROJECT.fullmatch(project)
    assert container and all(char.isalnum() or char in "-_." for char in container)
    proc = subprocess.run(
        ["docker", "inspect", "--format", "{{json .}}", container],
        capture_output=True,
        text=True,
        check=True,
        timeout=20,
    )
    payload = json.loads(proc.stdout)
    assert isinstance(payload, dict)
    labels = payload["Config"]["Labels"]
    assert (
        labels["com.docker.compose.project"] == project
    ), "test container is not owned by the declared isolated project"
    return payload


@pytest.fixture(scope="module")
def evidence_dir(
    live_e2e: dict[str, Any],
    request: pytest.FixtureRequest,
) -> Iterator[Path]:
    yield from evidence_directory(live_e2e, request)


def evidence_directory(
    live_e2e: dict[str, Any],
    request: pytest.FixtureRequest,
) -> Iterator[Path]:
    """Preserve evidence for independent review without reading any secrets."""
    location = os.environ.get("WIND_HUB_D12_EVIDENCE_DIR", "")
    assert location.startswith(
        "/tmp/windhub-d12-evidence-"
    ), "BLOCKED: evidence root must be an approved, isolated /tmp directory"
    root = Path(location)
    assert not root.is_symlink() and not any(parent.is_symlink() for parent in root.parents)
    module_name = request.module.__name__.replace(".", "_")
    assert re.fullmatch(r"[a-zA-Z0-9_]+", module_name)
    directory = root / live_e2e["run_id"] / module_name
    directory.mkdir(parents=True, exist_ok=True)
    assert not directory.is_symlink()
    if request.path.stem == "test_deployment_modes":
        summary = {
            k: {
                field: v[field]
                for field in (
                    "engine_id",
                    "configuration_project",
                    "business_project",
                    "vendor_image_id",
                )
            }
            for k, v in live_e2e["deployment_modes"].items()
        }
        (directory / "deployment-summary.json").write_text(json.dumps(summary, indent=2))
        yield directory
        return
    (directory / "manifest-summary.json").write_text(
        json.dumps(
            {
                "run_id": live_e2e["run_id"],
                "isolated": True,
                "source_sha": live_e2e["source_sha"],
                "first_party_image_id": live_e2e["first_party_image_id"],
                "vendor_image_id": live_e2e.get("vendor_image_id"),
                "business_project": live_e2e["business_project"],
                "configuration_project": live_e2e["configuration_project"],
                "config_hash": live_e2e["configuration"]["expected_config_hash"],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    yield directory
