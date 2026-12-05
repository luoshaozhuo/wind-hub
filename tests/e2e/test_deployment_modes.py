"""E2E-09: start identical real OCI business stack manually and via production CLI.

Two separately owned, isolated Docker engines are mandatory. The CLI's
hard-coded 'windhub-business' project is NEVER permitted on the host daemon.
"""

from __future__ import annotations

import json
import os
import re
import stat
import subprocess
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import patch

import grpc
import pytest

from contracts import common_pb2 as common
from contracts import common_pb2_grpc as common_rpc
from contracts import data_generator_pb2 as dg
from contracts import data_generator_pb2_grpc as dg_rpc
from tests.e2e.conftest import require_token
from tests.e2e.test_full_chain_fault import (
    _one_source_at_every_exit,
    _outlets,
)
from tests.e2e.test_three_exit import _truth

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.real_service,
    pytest.mark.docker,
    pytest.mark.slow,
]

BUSINESS_SERVICES = (
    "storage",
    "commander",
    "gateway-g1",
    "gateway-g2",
    "data-generator",
    "collector-realtime",
    "collector-reliable",
    "sink",
)


def _engine_context(entry: dict[str, Any]) -> dict[str, str]:
    host = os.environ[entry["docker_host_env"]]
    assert host.startswith(
        "unix:///tmp/windhub-d12-"
    ), "test Docker daemon must use a dedicated unix socket under /tmp/windhub-d12-*"
    socket = Path(host.removeprefix("unix://"))
    assert socket.is_socket() and not socket.is_symlink(), socket
    assert stat.S_ISSOCK(socket.stat().st_mode)
    env = {**os.environ, "DOCKER_HOST": host}
    env.pop("DOCKER_CONTEXT", None)
    actual = subprocess.run(
        ["docker", "info", "--format", "{{.Name}}"],
        env=env,
        capture_output=True,
        text=True,
        check=True,
        timeout=20,
    ).stdout.strip()
    assert actual == entry["engine_name"]
    assert re.fullmatch(r"windhub-d12-[a-z0-9-]{8,}", actual)
    return env


def _docker(env: dict[str, str], arguments: list[str], *, timeout: int = 120) -> str:
    completed = subprocess.run(
        ["docker", *arguments],
        env=env,
        capture_output=True,
        text=True,
        check=True,
        timeout=timeout,
    )
    return completed.stdout


def _owner(env: dict[str, str], container: str, project: str, image_id: str) -> None:
    payload = json.loads(
        _docker(
            env,
            ["inspect", "--format", "{{json .}}", container],
        )
    )
    assert payload["Config"]["Labels"]["com.docker.compose.project"] == project
    assert payload["Image"] == image_id
    assert payload["State"]["Running"], container


def _start(mode: str, entry: dict[str, Any], service: str, env: dict[str, str]) -> None:
    if mode == "manual":
        _docker(
            env,
            [
                "compose",
                "-p",
                entry["business_project"],
                "-f",
                entry["compose_file"],
                "up",
                "-d",
                "--no-deps",
                service,
            ],
        )
    else:
        completed = subprocess.run(
            [
                sys.executable,
                "-m",
                "cli",
                "service",
                "compose",
                "up",
                service,
                "--config",
                entry["cli_bootstrap"],
            ],
            env={**env, "WIND_HUB_CLI_BOOTSTRAP": entry["cli_bootstrap"]},
            check=True,
            capture_output=True,
            text=True,
            timeout=120,
        )
        assert completed.returncode == 0


def _isolated_outlets(
    env: dict[str, str],
    settings: dict[str, Any],
    start: datetime,
    end: datetime,
) -> dict[str, list[dict[str, Any]]]:
    # _dcems() uses docker inspect/exec: route those calls through the same
    # attested test-only daemon, never through the host's default engine.
    with patch.dict(os.environ, env, clear=True):
        return _outlets(settings, start, end)


def _healthy(entry: dict[str, Any], role: str) -> None:
    endpoint = entry["business_services"][role]
    metadata = (("authorization", f"Bearer {require_token(endpoint['token_env'])}"),)
    deadline = time.monotonic() + 60
    with grpc.insecure_channel(endpoint["endpoint"]) as channel:
        stub = common_rpc.CommonServiceStub(channel)
        while time.monotonic() < deadline:
            try:
                status = stub.GetServiceStatus(
                    common.Empty(),
                    metadata=metadata,
                    timeout=5,
                )
                if status.runtime_state == common.RUNTIME_READY:
                    return
            except grpc.RpcError:
                pass
            time.sleep(1)
    raise AssertionError(f"{role} did not become READY using actual {entry['mode']} rollout")


@pytest.mark.parametrize("mode", ["manual", "cli"])
def test_manual_and_cli_each_deploy_full_stack_and_prove_three_exits(
    live_e2e: dict[str, Any],
    evidence_dir: Path,
    mode: str,
) -> None:
    deployment = live_e2e["deployment_modes"]
    assert set(deployment) == {"manual", "cli"}
    entry = deployment[mode]
    assert entry["mode"] == mode
    env = _engine_context(entry)
    project = entry["business_project"]
    if mode == "manual":
        assert re.fullmatch(r"windhub-d12-[a-z0-9-]{8,}", project)
    else:
        assert project == "windhub-business"
    assert Path(entry["compose_file"]).is_file()
    if mode == "cli":
        bootstrap = Path(entry["cli_bootstrap"])
        assert bootstrap.is_file() and not bootstrap.is_symlink()
    _owner(
        env,
        entry["configuration_container"],
        entry["configuration_project"],
        live_e2e["first_party_image_id"],
    )
    source = entry["generator"]
    settings = {**live_e2e, **entry["endpoints"], "generator": source}
    metadata = (("authorization", f"Bearer {require_token(source['token_env'])}"),)
    started_services: list[str] = []
    try:
        for service in BUSINESS_SERVICES:
            _start(mode, entry, service, env)
            started_services.append(service)
            _owner(
                env,
                entry["containers"][service],
                project,
                live_e2e["first_party_image_id"],
            )
            _healthy(entry, service)

        issued_at = datetime.now(UTC)
        with grpc.insecure_channel(source["endpoint"]) as channel:
            api = dg_rpc.DataGeneratorServiceStub(channel)
            reply = api.StartGeneration(
                dg.StartGenerationRequest(scenario_id=source["scenario_id"]),
                metadata=metadata,
                timeout=15,
            )
            assert reply.accepted and reply.generation_id
            try:
                found: dict[str, Any] | None = None
                deadline = time.monotonic() + 120
                while time.monotonic() < deadline:
                    truth = _truth(source, reply.generation_id, issued_at)
                    if truth:
                        outlets = _isolated_outlets(
                            env,
                            settings,
                            issued_at - timedelta(seconds=2),
                            issued_at + timedelta(minutes=5),
                        )
                        found = _one_source_at_every_exit(
                            truth,
                            outlets,
                            settings["tolerance"],
                        )
                        if found:
                            break
                    time.sleep(2)
                assert found, f"E2E-09 {mode} had no matching physical three-exit sample"
                (evidence_dir / f"e2e09-{mode}.json").write_text(
                    json.dumps(
                        {
                            "mode": mode,
                            "engine_name": entry["engine_name"],
                            "compose_project": project,
                            "source_sha": live_e2e["source_sha"],
                            "image_id": live_e2e["first_party_image_id"],
                            "generation_id": reply.generation_id,
                            "matched_source": {
                                "device": found["device_id"],
                                "point": found["point_id"],
                                "time": found["time"].isoformat(),
                                "value": found["value"],
                            },
                            "business_services": list(BUSINESS_SERVICES),
                        },
                        indent=2,
                    ),
                    encoding="utf-8",
                )
            finally:
                stopped = api.StopGeneration(
                    dg.StopGenerationRequest(generation_id=reply.generation_id),
                    metadata=metadata,
                    timeout=20,
                )
                assert stopped.accepted
    finally:
        # Stop only first-party services started by this test. No volumes or
        # standalone Configuration / Vendor / middleware are ever removed.
        for service in reversed(started_services):
            _docker(
                env,
                [
                    "compose",
                    "-p",
                    project,
                    "-f",
                    entry["compose_file"],
                    "stop",
                    service,
                ],
            )
