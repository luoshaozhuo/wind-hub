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
    storage: dict[str, Any] = {}
    if name == "kafka" or any(
        e.startswith("KAFKA_LOG_DIRS=") for e in obj["Config"].get("Env") or []
    ):
        storage["kafka_env"] = {
            k: v
            for entry in obj["Config"].get("Env") or []
            for k, _, v in [entry.partition("=")]
            if k in {"KAFKA_LOG_DIRS", "KAFKA_METADATA_LOG_DIR", "CLUSTER_ID"}
        }
        storage["kafka_mounts"] = [
            (m["Destination"], m.get("Name"), m.get("Type"), m.get("RW"))
            for m in obj.get("Mounts", [])
            if m["Destination"].rstrip("/") == "/var/lib/kafka/data"
            or m["Destination"].startswith("/var/lib/kafka/data/")
        ]
    return {
        **storage,
        "id": obj["Id"],
        "image": obj["Image"],
        "state": obj["State"]["Status"],
        "restart": obj["HostConfig"]["RestartPolicy"]["Name"],
        "install_id": labels.get("windhub.install_id"),
        "manifest": labels.get("windhub.manifest"),
        "nano_cpus": obj["HostConfig"]["NanoCpus"],
        "memory_bytes": obj["HostConfig"]["Memory"],
    }


def occupied_resources(
    command: list[str], names: list[str]
) -> tuple[frozenset[tuple[str, str]], frozenset[str]]:
    """查询非本批实例占用的可写卷和端口。"""
    writable: set[str] = set()
    ports: set[tuple[str, str]] = set()
    project = command[command.index("-p") + 1]
    engine = _engine(command)
    inventory = [*engine, "ps", "--all", "--no-trunc", "--quiet"]
    ids = _docker(inventory).split()
    if len(set(ids)) != len(ids):
        raise DeploymentError("duplicate container identity")
    for index in range(0, len(ids), 32):
        batch = ids[index : index + 32]
        containers = json.loads(_docker([*engine, "inspect", *batch]))
        if (
            not isinstance(containers, list)
            or len(containers) != len(batch)
            or any(not isinstance(item, dict) for item in containers)
            or {item.get("Id") for item in containers} != set(batch)
        ):
            raise DeploymentError("incomplete Docker resource inspection")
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
                if source:
                    writable.add(source)
            for target, bindings in (obj["HostConfig"].get("PortBindings") or {}).items():
                protocol = target.rsplit("/", 1)[-1]
                ports.update((str(b["HostPort"]), protocol) for b in bindings or ())
    # 清单可能在分批读取期间变化，禁止用不完整的观察结果放行。
    if set(_docker(inventory).split()) != set(ids):
        raise DeploymentError("container inventory changed during preflight")
    return frozenset(ports), frozenset(writable)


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
    selected: dict[str, str],
    docker: list[str],
    *,
    remote: dict[str, str] | None = None,
    managed_project: str = "windhub-business",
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
    verify_owners(selected, remote, inspected.stdout.splitlines(), managed_project=managed_project)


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
