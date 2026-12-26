"""Attest an operator-provisioned, isolated real D12 E2E deployment.

The signer observes Docker/Configuration; it never provisions processes, fakes
PLC endpoints, changes Vendor images or writes data into target databases.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any

import grpc

from contracts import common_pb2 as common
from contracts import configuration_pb2_grpc as configuration_rpc
from tests.e2e.conftest import docker_inspect, require_token

_SHA = re.compile(r"[a-f0-9]{40}")
_IMAGE = re.compile(r"sha256:[a-f0-9]{64}")
_HASH = re.compile(r"[a-f0-9]{64}")
_PROJECT = re.compile(r"windhub-d12-[a-z0-9-]{6,}")
_RUN = re.compile(r"d12-[a-z0-9-]{12,}")
_REQUIRED_BUSINESS = frozenset({"collector", "sink", "storage"})
_FIRST_PARTY = ("configuration", "generator", "commander", "gateway_g1", "gateway_g2")
_INFRASTRUCTURE = ("nats", "kafka", "redis", "tdengine")


def _git_sha() -> str:
    completed = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        capture_output=True,
        check=True,
        text=True,
        timeout=10,
    )
    sha = completed.stdout.strip()
    if not _SHA.fullmatch(sha):
        raise ValueError("invalid committed source revision")
    return sha


def _placeholder(value: object) -> bool:
    if isinstance(value, str):
        return (
            value.startswith(("REPLACE", "REAL_", "D12_GENERATOR_"))
            or "..." in value
            or value.endswith(":PORT")
            or value == "/path/to/test-owned/generator/recordings"
        )
    if isinstance(value, dict):
        return any(_placeholder(item) for item in value.values())
    if isinstance(value, list):
        return any(_placeholder(item) for item in value)
    return False


def _image_identity(container: str, project: str) -> tuple[str, dict[str, Any]]:
    observed = docker_inspect(container, project)
    if observed["State"]["Running"] is not True:
        raise ValueError(f"{container}: container is not running")
    image = observed["Image"]
    if not isinstance(image, str) or not _IMAGE.fullmatch(image):
        raise ValueError(f"{container}: invalid OCI image identity")
    return image, observed


def _configuration_identity(entry: dict[str, Any]) -> tuple[str, str]:
    endpoint = entry.get("endpoint")
    if not isinstance(endpoint, str) or not endpoint.startswith(("127.0.0.1:", "localhost:")):
        raise ValueError("Configuration endpoint must be a local test port")
    token_env = entry.get("token_env")
    if not isinstance(token_env, str) or not token_env.startswith("WIND_HUB_D12_"):
        raise ValueError("Configuration token must use the isolated D12 environment")
    with grpc.insecure_channel(endpoint) as channel:
        response = configuration_rpc.ConfigurationServiceStub(channel).GetDatabaseInfo(
            common.Empty(),
            metadata=(("authorization", f"Bearer {require_token(token_env)}"),),
            timeout=15,
        )
    if response.ready is not True or not _HASH.fullmatch(response.config_hash):
        raise ValueError("Configuration is not ready with a valid global Hash")
    if not isinstance(response.schema_version, str) or not response.schema_version:
        raise ValueError("Configuration schema version is missing")
    return response.schema_version, response.config_hash


def attest(draft: dict[str, Any], *, module: str | None = None) -> dict[str, Any]:
    """Pin existing real containers and Configuration; fail before signing gaps."""
    if draft.get("isolated") is not True:
        raise ValueError("D12 stack must be explicitly isolated")
    if not isinstance(draft.get("run_id"), str) or not _RUN.fullmatch(draft["run_id"]):
        raise ValueError("invalid isolated D12 run ID")
    from tests.support.qualification_inputs import LOCAL, SECTIONS

    local = module in LOCAL
    if module is not None and module in SECTIONS and not draft.get(SECTIONS[module]):
        raise ValueError(f"missing {SECTIONS[module]} for selected group")
    operator_fields = {
        key: value
        for key, value in draft.items()
        if key not in {"source_sha", "first_party_image_id", "vendor_image_id"}
    }
    configuration_fields = operator_fields.get("configuration")
    if isinstance(configuration_fields, dict):
        operator_fields["configuration"] = {
            key: value
            for key, value in configuration_fields.items()
            if key != "expected_config_hash"
        }
    if _placeholder(operator_fields):
        raise ValueError("unprovisioned D12 placeholder")
    project_keys = ("business_project", "configuration_project", "infrastructure_project")
    projects = [draft.get(key) for key in project_keys]
    if any(not isinstance(p, str) or not _PROJECT.fullmatch(p) for p in projects):
        raise ValueError("invalid isolated D12 Compose project")
    if len(set(projects)) != len(projects):
        raise ValueError("D12 business, Configuration and infrastructure must be separate")
    suffix = draft["run_id"][4:]
    if any(not isinstance(p, str) or not p.endswith("-" + suffix) for p in projects):
        raise ValueError("D12 Compose projects must belong to the same isolated run")
    services = draft.get("services")
    if not isinstance(services, dict) or not set(services) >= _REQUIRED_BUSINESS:
        raise ValueError("D12 manifest lacks required actual business services")
    top_storage = draft.get("storage")
    generator = draft.get("generator")
    if (
        not isinstance(top_storage, dict)
        or not isinstance(generator, dict)
        or not isinstance(services["storage"], dict)
        or top_storage.get("container") != services["storage"].get("container")
        or any(
            not isinstance(entry.get(field), str) or not entry[field]
            for entry in (generator, top_storage)
            for field in ("device_id", "point_id")
        )
        or any(generator[field] != top_storage[field] for field in ("device_id", "point_id"))
    ):
        raise ValueError("D12 generator and Storage must identify one real device/point")
    for key, required in (
        ("scenarios", {f"E2E-{i:02d}" for i in range(1, 7)}),
        ("control_cases", {f"CTRL-{i:02d}" for i in range(1, 7)}),
        ("control_safety", {f"CTRL-{i:02d}" for i in range(7, 11)}),
    ):
        if module is not None and SECTIONS.get(module) != key:
            continue
        section = draft.get(key)
        if not isinstance(section, dict) or not required <= set(section):
            raise ValueError(f"D12 manifest lacks required {key} scenarios")
    sha = _git_sha()
    first_party_image: str | None = None
    roles = {
        role: draft.get(role)
        for role in _FIRST_PARTY
        if not local or role in {"configuration", "generator", "gateway_g2"}
    }
    if module == "test_energy_manager_loop":
        roles["commander"] = draft.get("commander")
        if "energy-manager" not in services:
            raise ValueError("missing EM")
    if module == "test_storage_quality":
        roles["quality_source"] = draft.get("quality_source")
    if (roles.keys() & services.keys()) - {"storage"}:
        raise ValueError("duplicate participant role")
    roles.update(services)
    if module in {"test_capacity", "test_soak"}:
        roles.pop("commander", None)
    elif not local:
        commander_entry = draft.get("commander")
        if not isinstance(commander_entry, dict):
            raise ValueError("D12 Commander is required")
        gateway_query = commander_entry.get("gateway_query_token_env")
        if (
            not isinstance(gateway_query, str)
            or not gateway_query.startswith("WIND_HUB_D12_")
            or gateway_query == commander_entry.get("token_env")
        ):
            raise ValueError("D12 requires a separate Gateway-scoped Commander query credential")
    for role, entry in roles.items():
        if not isinstance(entry, dict) or not isinstance(entry.get("container"), str):
            raise ValueError(f"{role}: missing deployed container")
        project = (
            draft["configuration_project"] if role == "configuration" else draft["business_project"]
        )
        image, observed = _image_identity(entry["container"], project)
        revision = (observed.get("Config") or {}).get("Labels") or {}
        if revision.get("org.opencontainers.image.revision") != sha:
            raise ValueError(f"{role}: OCI candidate revision differs from source")
        if first_party_image is None:
            first_party_image = image
        elif first_party_image != image:
            raise ValueError(f"{role}: first-party roles use different OCI images")
    for role in _INFRASTRUCTURE:
        entry = draft.get(role)
        if not isinstance(entry, dict) or not isinstance(entry.get("container"), str):
            raise ValueError(f"{role}: missing real infrastructure container")
        _image_identity(entry["container"], draft["infrastructure_project"])
    if not local:
        vendor = draft.get("dcems")
        if not isinstance(vendor, dict):
            raise ValueError("D12 requires a real external DCEMS")
        vendor_project = vendor.get("compose_project")
        if not isinstance(vendor_project, str) or not _PROJECT.fullmatch(vendor_project):
            raise ValueError("DCEMS must use an isolated D12 Compose project")
        if vendor_project in projects or not vendor_project.endswith("-" + suffix):
            raise ValueError("DCEMS must use a separate project owned by this run")
        server_container = vendor.get("server_container")
        db_container = vendor.get("db_container")
        if not isinstance(server_container, str) or not isinstance(db_container, str):
            raise ValueError("DCEMS server and database containers are required")
        vendor_image, _ = _image_identity(server_container, vendor_project)
        _image_identity(db_container, vendor_project)
    configuration = draft.get("configuration")
    if not isinstance(configuration, dict):
        raise ValueError("missing Configuration manifest")
    schema, config_hash = _configuration_identity(configuration)
    if configuration.get("schema_version") != schema:
        raise ValueError("Configuration schema does not match deployed authority")
    result = dict(draft)
    result["source_sha"] = sha
    result["first_party_image_id"] = first_party_image
    if not local:
        result["vendor_image_id"] = vendor_image
    result["configuration"] = {
        **configuration,
        "expected_config_hash": config_hash,
    }
    if _placeholder(result):
        raise ValueError("unprovisioned D12 placeholder after attestation")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draft", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not args.draft.is_file() or args.draft.is_symlink():
        raise ValueError("draft must be a regular operator-owned JSON file")
    if args.output.exists() or args.output.is_symlink():
        raise FileExistsError("refusing to replace an existing D12 attestation")
    result = attest(json.loads(args.draft.read_text(encoding="utf-8")))
    payload = (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode()
    fd = os.open(args.output, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
