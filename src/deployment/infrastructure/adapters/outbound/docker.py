"""只在选定的引擎上下文中运行命令，核对受管实例归属。"""

import json
import subprocess
from typing import Any

from deployment.domain.services.policy import (
    DeploymentError,
    DeploymentExecutionError,
    EngineUnavailableError,
    verify_owners,
)


def _execute_compose(command: list[str]) -> None:
    """Run only an approved Compose operation and propagate its exit code."""
    try:
        result = subprocess.run(
            command,
            check=False,
            timeout=120,
            stdin=subprocess.DEVNULL,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise DeploymentError(str(exc)) from exc
    if result.returncode:
        raise DeploymentExecutionError(result.returncode)


def _engine(command: list[str]) -> list[str]:
    """确保查询、执行和失败清理均使用生成计划时选定的 Docker 上下文。"""
    return command[: command.index("compose")]


def _docker(args: list[str], *, data: str | None = None) -> str:
    """Never expose resolved Compose credentials or Docker stderr to the caller."""
    try:
        return subprocess.run(
            args, input=data, check=True, capture_output=True, text=True, timeout=90
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError) as exc:
        if "info" in args or isinstance(exc, OSError | subprocess.TimeoutExpired):
            raise EngineUnavailableError("Docker engine unavailable") from exc
        raise DeploymentError("managed Docker operation failed") from exc


def _container(command: list[str], name: str) -> dict[str, Any] | None:
    ids = _docker([*command, "ps", "--all", "--quiet", name]).split()
    if not ids:
        return None
    if len(ids) != 1:
        raise DeploymentError("ambiguous managed instance")
    obj = json.loads(_docker([*_engine(command), "inspect", ids[0]]))[0]
    labels = obj["Config"]["Labels"]
    if (
        labels.get("com.docker.compose.project") != command[command.index("-p") + 1]
        or labels.get("com.docker.compose.service") != name
        or not obj["Id"].startswith(ids[0])
    ):
        raise DeploymentError("container ownership mismatch")
    return {
        "id": obj["Id"],
        "image": obj["Image"],
        "state": obj["State"]["Status"],
        "restart": obj["HostConfig"]["RestartPolicy"]["Name"],
        "install_id": labels.get("windhub.install_id"),
        "manifest": labels.get("windhub.manifest"),
        "nano_cpus": obj["HostConfig"]["NanoCpus"],
        "memory_bytes": obj["HostConfig"]["Memory"],
    }


def _check_occupied(
    command: list[str], names: list[str], ports: set[tuple[str, str]], writable: set[str]
) -> None:
    """只读核对同一引擎中未选容器持有的端口和数据卷。"""
    project = command[command.index("-p") + 1]
    ids = _docker([*_engine(command), "ps", "--all", "--no-trunc", "--quiet"]).split()
    for index in range(0, len(ids), 32):
        containers = json.loads(_docker([*_engine(command), "inspect", *ids[index : index + 32]]))
        for obj in containers:
            labels = obj["Config"].get("Labels") or {}
            if (
                labels.get("com.docker.compose.project") == project
                and labels.get("com.docker.compose.service") in names
            ):
                continue
            for mount in obj["Mounts"]:
                if not mount.get("RW"):
                    continue
                source = mount.get("Name") or mount.get("Source")
                if source in writable:
                    raise DeploymentError("writable volume already assigned to another container")
            for target, bindings in (obj["HostConfig"].get("PortBindings") or {}).items():
                protocol = target.rsplit("/", 1)[-1]
                if any((str(b["HostPort"]), protocol) in ports for b in bindings or ()):
                    raise DeploymentError("published port assigned to another container")


def change(
    command: list[str], action: str, name: str, spec: dict[str, Any], install_id: str
) -> None:
    if action == "create":
        override = {
            "services": {
                name: {
                    "restart": "no",
                    "cpus": spec["millicpu"] / 1000,
                    "mem_limit": spec["memory_bytes"],
                    "labels": {
                        "windhub.manifest": spec["manifest"],
                        "windhub.install_id": install_id,
                    },
                }
            }
        }
        _docker(
            [
                *command,
                "-f",
                "-",
                "up",
                "--no-start",
                "--no-recreate",
                "--no-build",
                "--pull",
                "never",
                "--no-deps",
                name,
            ],
            data=json.dumps(override),
        )
    else:
        ident = spec["current"]["id"]
        if action == "start":
            _docker([*_engine(command), "update", "--restart=always", ident])
            try:
                _docker([*_engine(command), "start", ident])
            except DeploymentError:
                _docker([*_engine(command), "update", "--restart=no", ident])
                raise
        else:
            _docker([*_engine(command), "update", "--restart=no", ident])
            _docker([*_engine(command), "stop", ident])


def remove_created(command: list[str], ident: str) -> None:
    state = _docker([*_engine(command), "inspect", "--format", "{{.State.Status}}", ident])
    if state == "created":
        _docker([*_engine(command), "rm", ident])


def _check_local_business_owners(
    selected: dict[str, str], docker: list[str], *, remote: dict[str, str] | None = None
) -> None:
    """Reject competing or stale local Compose owners for selected Service IDs.

    This is a same-Docker-daemon preflight only. It does not prove isolation
    from an independent host, nor authorize cross-host failover.
    """
    if not selected and not remote:
        return
    listed = subprocess.run(
        [*docker, "ps", "--all", "--quiet"],
        check=True,
        capture_output=True,
        text=True,
        timeout=15,
    )
    ids = listed.stdout.split()
    if not ids:
        return
    inspected = subprocess.run(
        [*docker, "inspect", "--format", "{{json .}}", *ids],
        check=True,
        capture_output=True,
        text=True,
        timeout=20,
    )
    if len(inspected.stdout.splitlines()) != len(ids):
        raise ValueError("Docker returned incomplete local business ownership evidence")
    verify_owners(selected, remote, inspected.stdout.splitlines())


def resolved_services(command: list[str]) -> dict[str, Any]:
    resolved = subprocess.run(
        [*command, "config", "--format", "json"],
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    services = json.loads(resolved.stdout)["services"]
    if not isinstance(services, dict):
        raise ValueError("resolved Compose services are invalid")
    return services
