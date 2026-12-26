"""Sign a manually provisioned *real* isolated INT stack for independent tests.

Never starts services, invents a PLC task, supplies a Vendor image/license or
writes production data. Docker identity and Configuration Hash are read live.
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
from contracts import configuration_pb2_grpc as config_rpc
from tests.cross_module.requirements import DATA_SEGMENTS, segment_issues
from tests.e2e.conftest import docker_inspect, require_token

_PROJECT = re.compile(r"^windhub-int-[a-z0-9-]{6,}$")
_SHA = re.compile(r"^[a-f0-9]{40}$")
_IMAGE = re.compile(r"^sha256:[a-f0-9]{64}$")
_EXTERNAL = frozenset({"nats", "kafka", "redis", "tdengine", "dcems"})


def _git_sha() -> str:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
    ).stdout.strip()
    assert _SHA.fullmatch(result)
    return result


def _configuration_hash(entry: dict[str, Any]) -> str:
    endpoint = entry["endpoint"]
    assert endpoint.startswith(("localhost:", "127.0.0.1:"))
    with grpc.insecure_channel(endpoint) as channel:
        response = config_rpc.ConfigurationServiceStub(channel).GetDatabaseInfo(
            common.Empty(),
            metadata=(("authorization", f"Bearer {require_token(entry['token_env'])}"),),
            timeout=15,
        )
    assert response.ready and _SHA256.fullmatch(response.config_hash)
    return response.config_hash


_SHA256 = re.compile(r"^[a-f0-9]{64}$")


def _has_placeholders(value: object) -> bool:
    if isinstance(value, str):
        return "REPLACE" in value or value.endswith(":PORT") or "..." in value
    if isinstance(value, dict):
        return any(_has_placeholders(child) for child in value.values())
    if isinstance(value, list):
        return any(_has_placeholders(child) for child in value)
    return False


def _validate_control(segments: object) -> None:
    control = segments.get("XMOD-TC-004-01") if isinstance(segments, dict) else None
    variants = control.get("protocols") if isinstance(control, dict) else None
    if not isinstance(variants, dict) or not {"modbus", "ads", "iec104"} <= set(variants):
        raise ValueError("INT-004 requires all three real PLC protocol configurations")
    for protocol in ("modbus", "ads", "iec104"):
        variant = variants[protocol]
        entry = variant.get("commander") if isinstance(variant, dict) else None
        if not isinstance(entry, dict):
            raise ValueError(f"INT-004 {protocol} lacks Commander configuration")
        query_token = entry.get("gateway_query_token_env")
        if (
            not isinstance(query_token, str)
            or not query_token.startswith("WIND_HUB_INT_")
            or query_token == entry.get("token_env")
        ):
            raise ValueError(f"INT-004 {protocol} lacks Gateway-scoped Commander query identity")


def attest(
    draft: dict[str, Any], *, data_only: bool = False, common_only: bool = False
) -> dict[str, Any]:
    """Verify isolation and live identities; refuse incomplete operator inputs."""
    assert draft.get("isolated") is True
    run_id = draft.get("run_id")
    assert isinstance(run_id, str) and re.fullmatch(r"int-[a-z0-9-]{12,}", run_id)
    suffix = run_id[4:]
    project = draft.get("project")
    assert isinstance(project, str) and _PROJECT.fullmatch(project)
    assert project.endswith("-" + suffix)
    roles = draft.get("roles")
    assert isinstance(roles, dict) and "configuration" in roles
    segments = draft.get("segments")
    if common_only:
        required = {
            "configuration",
            "generator",
            "collector",
            "sink",
            "storage",
            "commander",
            "gateway_g1",
            "gateway_g2",
            "energy_manager",
        }
        if data_only or not required <= roles.keys() or segments:
            raise ValueError("common RPC requires all nine roles and no data or control claims")
    elif data_only:
        if (
            not isinstance(segments, dict)
            or not segments
            or not set(segments) <= set(DATA_SEGMENTS)
        ):
            raise ValueError("data-only requires exclusively INT-001 or INT-003 segments")
        errors = segment_issues(roles, segments, tuple(segments))
        if errors:
            raise ValueError(", ".join(errors))
    else:
        _validate_control(segments)
    result = dict(draft)
    sha = _git_sha()
    verified: dict[str, dict[str, Any]] = {}
    for role, source in roles.items():
        assert isinstance(source, dict) and source.get("container")
        entry = dict(source)
        owner = entry.get("project", project)
        assert isinstance(owner, str) and _PROJECT.fullmatch(owner)
        assert owner.endswith("-" + suffix), f"{role}: outside isolated run"
        assert not _has_placeholders({k: v for k, v in entry.items() if k != "image_id"})
        state = docker_inspect(entry["container"], owner)
        assert state["State"]["Running"] is True, f"{role}: not running"
        image_id = state["Image"]
        assert isinstance(image_id, str) and _IMAGE.fullmatch(image_id)
        if role not in _EXTERNAL:
            revision = (state.get("Config") or {}).get("Labels") or {}
            assert (
                revision.get("org.opencontainers.image.revision") == sha
            ), f"{role}: OCI image revision does not match the current committed source"
        entry["image_id"] = image_id
        verified[role] = entry
    result["roles"] = verified
    result["source_sha"] = sha
    result["config_hash"] = _configuration_hash(verified["configuration"])
    assert not _has_placeholders(result)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draft", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--data-only", action="store_true", help="仅签发 INT-001/003，不接受控制段")
    args = parser.parse_args()
    if not args.draft.is_file() or args.draft.is_symlink():
        raise ValueError("draft must be a regular operator-owned JSON file")
    if args.output.exists() or args.output.is_symlink():
        raise FileExistsError("refusing to overwrite signed INT manifest")
    draft = json.loads(args.draft.read_text(encoding="utf-8"))
    manifest = attest(draft, data_only=args.data_only)
    payload = (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode()
    fd = os.open(args.output, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())
    # The manifest is a private file, not a stdout payload. Emit only
    # non-secret provenance so the operator can distinguish a successful
    # signature from a failed invocation with empty stdout.
    print("INT_DATA_MANIFEST_SIGNED=YES" if args.data_only else "INT_MANIFEST_SIGNED=YES")
    print(f"INT_MANIFEST_PATH={args.output}")
    print(f"INT_SOURCE_SHA={manifest['source_sha']}")
    print(f"INT_CONFIG_HASH={manifest['config_hash']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
