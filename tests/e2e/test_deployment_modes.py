"""同一引擎上串行核验三个独立业务项目，禁止使用生产项目。"""

from __future__ import annotations

import fcntl
import json
import os
import re
import stat
import subprocess
import sys
import time
from contextlib import nullcontext
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import patch

import grpc
import pytest
import yaml

from contracts import common_pb2 as common
from contracts import common_pb2_grpc as common_rpc
from contracts import data_generator_pb2 as dg
from contracts import data_generator_pb2_grpc as dg_rpc
from tests.e2e.conftest import require_token
from tests.e2e.test_full_chain_fault import (
    _one_source_at_every_exit,
    _outlets,
)
from tests.e2e.test_three_exit import _RedisWindow, _truth
from tests.support.web_deployment import start_web, web_session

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
    "collector",
    "sink",
)


def _engine_context(entry: dict[str, Any]) -> dict[str, str]:
    host = os.environ[entry["docker_host_env"]]
    assert host.startswith("unix:///") and ".." not in Path(host[7:]).parts
    socket = Path(host.removeprefix("unix://"))
    assert socket.is_socket() and not socket.is_symlink(), socket
    assert stat.S_ISSOCK(socket.stat().st_mode)
    env = {**os.environ, "DOCKER_HOST": host}
    env.pop("DOCKER_CONTEXT", None)
    env.pop("COMPOSE_PROJECT_NAME", None)
    env.pop("COMPOSE_FILE", None)
    env["WIND_HUB_DEPLOYMENT_TEST_PROJECT"] = entry["business_project"]
    actual = subprocess.run(
        ["docker", "info", "--format", "{{.Name}}"],
        env=env,
        capture_output=True,
        text=True,
        check=True,
        timeout=20,
    ).stdout.strip()
    assert actual
    if entry.get("engine_name"):
        assert actual == entry["engine_name"]
    entry["engine_name"] = actual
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


def _check_projects(run_id: str, modes: dict[str, Any]) -> None:
    """三组服务均绑定本轮，拒绝默认项目和复用业务容器名称。"""
    assert re.fullmatch("d12-[a-z0-9]{12,40}", run_id)
    assert set(modes) == {"manual", "cli", "web"}
    seen: set[str] = set()
    for mode, entry in modes.items():
        assert entry["business_project"] == f"windhub-{run_id}-{mode}"
        assert entry["configuration_project"].startswith("windhub-d12-")
        assert entry["endpoints"]["dcems"]["compose_project"].startswith("windhub-d12-")
        names = [entry["containers"][k] for k in BUSINESS_SERVICES]
        assert all(names) and len(names) == len(set(names)) and not seen.intersection(names)
        seen.update(names)


def _preflight(entry: dict[str, Any], env: dict[str, str], image: str) -> None:
    project = entry["business_project"]
    compose = Path(entry["compose_file"])
    assert compose.is_absolute() and compose.is_file() and not compose.is_symlink()
    if entry["mode"] == "cli":
        bootstrap = Path(entry["cli_bootstrap"])
        assert bootstrap.is_absolute() and bootstrap.is_file() and not bootstrap.is_symlink()
        config = yaml.safe_load(bootstrap.read_bytes())
        assert config["docker"] == {"project": project, "compose_file": str(compose)}
        assert config["configuration"]["endpoint"] == entry["configuration"]["endpoint"]
    if entry["mode"] == "web":
        assert set(entry["limits"]) == set(BUSINESS_SERVICES)
    assert not _docker(
        env, ["ps", "-aq", "--filter", "label=com.docker.compose.project=" + project]
    ).strip()
    spec = json.loads(
        _docker(env, ["compose", "-p", project, "-f", str(compose), "config", "--format", "json"])
    )
    assert spec["name"] == project
    for service in BUSINESS_SERVICES:
        item = spec["services"][service]
        assert not any(
            item.get(k)
            for k in ("privileged", "network_mode", "devices", "pid", "cap_add", "build")
        )
        assert (
            not item.get("container_name") or item["container_name"] == entry["containers"][service]
        )
        assert (
            _docker(env, ["image", "inspect", "--format", "{{.Id}}", item["image"]]).strip()
            == image
        )
        for port in item.get("ports", []):
            assert port.get("host_ip") == "127.0.0.1"
        for volume in item.get("volumes", []):
            if volume["type"] == "bind":
                source = Path(volume["source"])
                assert source.resolve().is_relative_to(compose.parent.resolve())
                assert source.exists() and not source.is_socket()
            else:
                assert volume["type"] == "volume"
                actual = spec["volumes"][volume["source"]]
                assert not actual.get("external") and actual["name"].startswith(project + "_")
        for name in item.get("networks", {}):
            network = spec["networks"][name]
            assert network["name"].startswith(project + "_") or network["name"].startswith(
                project.rsplit("-", 1)[0] + "-"
            )


def attest_modes(plan: dict[str, Any]) -> dict[str, Any]:
    """同一引擎、同一候选与两个隔离业务项目。"""
    from tests.e2e.attest_manifest import _configuration_identity, _git_sha, _placeholder

    sha = _git_sha()
    assert plan.get("isolated") is True and plan.get("source_sha", sha) == sha
    assert re.fullmatch("d12-[a-z0-9-]{12,}", plan["run_id"])
    modes = plan["deployment_modes"]
    assert set(modes) == {"manual", "cli", "web"} and not _placeholder(modes)
    _check_projects(plan["run_id"], modes)
    engine_id = None
    configuration_hash = None
    image = plan.get("first_party_image_id")
    for mode, entry in modes.items():
        assert entry["mode"] == mode
        env = _engine_context(entry)
        identity = _docker(env, ["info", "--format", "{{.ID}}"]).strip()
        assert identity and identity == (engine_id or identity), "deployment engine mismatch"
        engine_id = identity
        entry["engine_id"] = identity
        name = entry["configuration_container"]
        (state,) = json.loads(_docker(env, ["inspect", name]))
        labels = state["Config"]["Labels"]
        assert labels["org.opencontainers.image.revision"] == sha
        assert labels["com.docker.compose.project"] == entry["configuration_project"]
        assert state["State"]["Running"] and state["Image"] == (image or state["Image"])
        image = state["Image"]
        assert re.fullmatch(r"sha256:[a-f0-9]{64}", image)
        cfg = entry["configuration"]
        ports = state["NetworkSettings"]["Ports"]["50051/tcp"]
        assert any(
            p["HostIp"] == "127.0.0.1" and cfg["endpoint"] == "127.0.0.1:" + p["HostPort"]
            for p in ports
        )
        schema, digest = _configuration_identity(cfg)
        assert schema == "wind-hub" and cfg.get("expected_config_hash", digest) == digest
        assert digest and digest == (configuration_hash or digest)
        configuration_hash = digest
        cfg["expected_config_hash"] = digest
        assert (
            entry["generator"]["endpoint"]
            == entry["business_services"]["data-generator"]["endpoint"]
        )
        assert all(
            item["endpoint"].startswith("127.0.0.1:")
            for item in entry["business_services"].values()
        )
        vendor = entry["endpoints"]["dcems"]
        for role in ("server_container", "db_container"):
            (obj,) = json.loads(_docker(env, ["inspect", vendor[role]]))
            assert (
                obj["Config"]["Labels"]["com.docker.compose.project"] == vendor["compose_project"]
            )
            assert obj["State"]["Running"]
            if role == "server_container":
                entry["vendor_image_id"] = obj["Image"]
    return dict(plan, source_sha=sha, first_party_image_id=image)


def _owner(env: dict[str, str], container: str, project: str, image_id: str) -> str:
    payload = json.loads(
        _docker(
            env,
            ["inspect", "--format", "{{json .}}", container],
        )
    )
    assert payload["Config"]["Labels"]["com.docker.compose.project"] == project
    assert payload["Image"] == image_id
    assert payload["State"]["Running"], container
    assert re.fullmatch("[0-9a-f]{64}", payload["Id"])
    return str(payload["Id"])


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
                "--no-recreate",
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
        return _outlets(settings, start, end, _RedisWindow(start))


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


@pytest.mark.parametrize("mode", ["manual", "cli", "web"])
def test_each_mode_deploys_full_stack_and_prove_three_exits(
    live_e2e: dict[str, Any],
    evidence_dir: Path,
    mode: str,
) -> None:
    deployment = live_e2e["deployment_modes"]
    assert set(deployment) == {"manual", "cli", "web"}
    with (evidence_dir / ".deployment.lock").open("a") as gate:
        fcntl.flock(gate, fcntl.LOCK_EX)
        _run_mode(live_e2e, evidence_dir, mode)


def _run_mode(live_e2e: dict[str, Any], evidence_dir: Path, mode: str) -> None:
    deployment = live_e2e["deployment_modes"]
    entry = deployment[mode]
    assert entry["mode"] == mode
    env = _engine_context(entry)
    assert _docker(env, ["info", "--format", "{{.ID}}"]).strip() == entry["engine_id"]
    project = entry["business_project"]
    _check_projects(live_e2e["run_id"], deployment)
    _preflight(entry, env, live_e2e["first_party_image_id"])
    _owner(
        env,
        entry["configuration_container"],
        entry["configuration_project"],
        live_e2e["first_party_image_id"],
    )
    source = entry["generator"]
    settings = {**live_e2e, **entry["endpoints"], "generator": source}
    metadata = (("authorization", f"Bearer {require_token(source['token_env'])}"),)
    for service in BUSINESS_SERVICES:
        assert not _docker(
            env,
            [
                "ps",
                "-q",
                "--filter",
                "label=com.docker.compose.project=" + project,
                "--filter",
                "label=com.docker.compose.service=" + service,
            ],
        ).strip()
    started_services: dict[str, str] = {}
    operations = {}
    try:
        with (
            web_session(entry, env, BUSINESS_SERVICES) if mode == "web" else nullcontext()
        ) as client:
            for service in BUSINESS_SERVICES:
                if mode == "web":
                    operations[service] = start_web(client, entry, service)
                else:
                    _start(mode, entry, service, env)
                started_services[service] = _owner(
                    env, entry["containers"][service], project, live_e2e["first_party_image_id"]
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
                            "web_operations": operations,
                            "engine_id": entry["engine_id"],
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
        # 只销毁本轮创建并验明归属的业务容器。保留全部卷和共享依赖。
        for service in reversed(started_services):
            name = started_services[service]
            (state,) = json.loads(_docker(env, ["inspect", name]))
            labels = state["Config"]["Labels"]
            assert labels["com.docker.compose.project"] == project
            assert labels["com.docker.compose.service"] == service
            assert state["Image"] == live_e2e["first_party_image_id"]
            ident = state["Id"]
            assert ident == name
            _docker(env, ["stop", ident])
            _docker(env, ["rm", ident])
