"""Fault/recovery acceptance operates exclusively on test-owned containers.

A fault test must restore infrastructure in a finally block, then prove the
actual Configuration gRPC and business health return to the expected state.
"""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path
from typing import Any

import grpc
import pytest

from contracts import common_pb2 as common
from contracts import common_pb2_grpc as common_rpc
from contracts import configuration_pb2_grpc as configuration_rpc
from tests.e2e.conftest import docker_inspect, require_token

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.reliability,
    pytest.mark.real_service,
    pytest.mark.docker,
    pytest.mark.slow,
]


def _service_status(config: dict[str, Any]) -> common.GetServiceStatusResponse:
    endpoint = config["endpoint"]
    metadata = None
    if config.get("token_env"):
        token = require_token(config["token_env"])
        metadata = (("authorization", f"Bearer {token}"),)
    with grpc.insecure_channel(endpoint) as channel:
        return common_rpc.CommonServiceStub(channel).GetServiceStatus(
            common.Empty(), timeout=10, metadata=metadata
        )


def _docker(action: str, container: str) -> None:
    assert action in {"pause", "unpause", "stop", "start"}
    subprocess.run(["docker", action, container], check=True, timeout=60)


def _recover(container: str, project: str) -> None:
    # Inspect never mutates resources and prevents every injection into
    # a production or another concurrently running test's container.
    payload = docker_inspect(container, project)
    state = payload["State"]
    if state["Paused"]:
        _docker("unpause", container)
    elif not state["Running"]:
        _docker("start", container)


def _healthy(config: dict[str, Any], *, seconds: float) -> None:
    deadline = time.monotonic() + seconds
    last: str = ""
    while time.monotonic() < deadline:
        try:
            status = _service_status(config)
            if status.runtime_state == common.RUNTIME_READY:
                return
            last = f"{status.health}/{status.runtime_state}"
        except grpc.RpcError as exc:
            last = f"{exc.code().name}"
        time.sleep(1)
    raise AssertionError(f"service did not recover to runtime READY: {last}")


def test_configuration_disconnect_and_recovery_is_independent(
    live_e2e: dict[str, Any], evidence_dir: Path
) -> None:
    configuration = live_e2e["configuration"]
    container = configuration["container"]
    project = live_e2e["configuration_project"]
    docker_inspect(container, project)
    initial = _service_status(configuration)
    assert initial.runtime_state == common.RUNTIME_READY
    beginning = time.monotonic()
    try:
        _docker("pause", container)
        with grpc.insecure_channel(configuration["endpoint"]) as channel:
            stub = configuration_rpc.ConfigurationServiceStub(channel)
            with pytest.raises(grpc.RpcError):
                stub.GetDatabaseInfo(common.Empty(), timeout=3)
    finally:
        _recover(container, project)

    _healthy(configuration, seconds=60)
    for key in ("collector-realtime", "storage"):
        # Business identity/address must be selected from the exact isolated stack.
        business = live_e2e["services"][key]
        docker_inspect(business["container"], live_e2e["business_project"])
        _healthy(business, seconds=60)
    (evidence_dir / "configuration-recovery.json").write_text(
        json.dumps(
            {
                "fault": "docker pause configuration",
                "elapsed_s": time.monotonic() - beginning,
                "configuration_recovered": True,
                "business_status_recovered": True,
            },
            indent=2,
        ),
        encoding="utf-8",
    )


@pytest.mark.parametrize("service", ["nats", "kafka", "redis", "tdengine"])
def test_infrastructure_fault_is_confined_and_recoverable(
    live_e2e: dict[str, Any], evidence_dir: Path, service: str
) -> None:
    config = live_e2e[service]
    container = config["container"]
    project = live_e2e["infrastructure_project"]
    docker_inspect(container, project)
    beginning = time.monotonic()
    try:
        _docker("pause", container)
        inspected = docker_inspect(container, project)
        assert inspected["State"]["Paused"], f"{service}: pause did not take effect"
    finally:
        _recover(container, project)
    recovered = docker_inspect(container, project)
    assert recovered["State"]["Running"] and not recovered["State"]["Paused"]
    (evidence_dir / f"recovery-{service}.json").write_text(
        json.dumps(
            {
                "fault": "docker pause",
                "service": service,
                "container": container,
                "isolated_project": project,
                "elapsed_s": time.monotonic() - beginning,
                "running": True,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
