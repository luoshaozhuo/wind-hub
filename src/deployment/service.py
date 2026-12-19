"""Shared Deployment application: preflight, Compose ownership and lifecycle.

Not a daemon, HTTP server, RPC provider or independent configuration store.
Both CLI and future management adapters use this single implementation.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import re
import secrets
import subprocess
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

import grpc
import yaml

from core.infrastructure.service_endpoint import validate_service_endpoint
from deployment.infrastructure import configuration_client


class DeploymentError(ValueError):
    """Refused deployment request or failed safety precondition."""


class EngineUnavailableError(DeploymentError):
    """无法取得引擎响应，禁止据此推断容器状态。"""


class DeploymentExecutionError(RuntimeError):
    """Docker Compose terminated unsuccessfully with an exact exit code."""

    def __init__(self, code: int) -> None:
        super().__init__(f"Docker Compose exited with status {code}")
        self.code = code


_BUSINESS = frozenset(
    {
        "collector-realtime",
        "collector-reliable",
        "sink",
        "storage",
        "commander",
        "gateway-g1",
        "gateway-g2",
        "data-generator",
        "energy-manager",
        "energy-evaluator",
    }
)


def _fingerprints(paths: tuple[Path, ...]) -> tuple[tuple[int, int, str], ...]:
    """Capture immutable input identity and bytes; reject symlink or missing data."""
    result: list[tuple[int, int, str]] = []
    for path in paths:
        if path.is_symlink() or not path.is_file():
            raise DeploymentError("deployment input is not a regular file")
        stat = path.stat()
        result.append((stat.st_dev, stat.st_ino, hashlib.sha256(path.read_bytes()).hexdigest()))
    return tuple(result)


@dataclass(frozen=True, slots=True)
class DeploymentSettings:
    """Caller-owned configuration, independent of CLI files or framework."""

    configuration_endpoint: str
    compose_file: Path
    project: str
    input_files: tuple[Path, ...] = ()
    enable_evaluator: bool = False
    managed_infrastructure: tuple[tuple[str, str], ...] = ()
    resource_limits: tuple[tuple[str, int, int], ...] = ()
    docker_context: str = ""
    engine_id: str = ""
    _input_snapshot: tuple[tuple[int, int, str], ...] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        validate_service_endpoint(self.configuration_endpoint)
        if self.docker_context and (
            not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}", self.docker_context)
            or not self.engine_id
        ):
            raise DeploymentError("Docker context requires a pinned engine identity")
        if self.project != "windhub-business":
            raise DeploymentError("only windhub-business Compose project is managed")
        if len(dict(self.managed_infrastructure)) != len(self.managed_infrastructure):
            raise DeploymentError("duplicate infrastructure identity")
        for name, kind in self.managed_infrastructure:
            if (
                kind not in {"redis", "nats", "kafka", "tdengine"}
                or not re.fullmatch(r"[a-z][a-z0-9-]{0,62}", name)
                or name in _BUSINESS | {"configuration", "cli", "web-server"}
            ):
                raise DeploymentError("invalid infrastructure role")
        if len({n for n, _, _ in self.resource_limits}) != len(self.resource_limits) or any(
            type(cpu) is not int or type(memory) is not int or cpu < 1 or memory < 6 * 1024**2
            for _, cpu, memory in self.resource_limits
        ):
            raise DeploymentError("invalid CPU or memory budget")
        if not self.compose_file.is_absolute():
            raise DeploymentError("Compose file must be absolute")
        paths = (self.compose_file, self.compose_file.parent / ".env", *self.input_files)
        object.__setattr__(self, "_input_snapshot", _fingerprints(paths))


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
    selected_ids = set(selected.values())
    found: dict[str, int] = {}
    for raw in inspected.stdout.splitlines():
        item = json.loads(raw)
        if not isinstance(item, dict):
            raise ValueError("Docker returned invalid container ownership evidence")
        configuration = item.get("Config")
        state = item.get("State")
        if not isinstance(state, dict) or type(state.get("Running")) is not bool:
            raise ValueError("Docker container running state is unavailable")
        if not isinstance(configuration, dict):
            raise ValueError("Docker container configuration is missing")
        labels = configuration.get("Labels")
        environment = configuration.get("Env")
        if labels is None and "Labels" in configuration:
            labels = {}
        if environment is None and "Env" in configuration:
            environment = []
        if not isinstance(labels, dict) or not isinstance(environment, list):
            raise ValueError("Docker container labels or environment are missing")
        if any(not isinstance(entry, str) or "=" not in entry for entry in environment):
            raise ValueError("Docker container environment is invalid")
        env = dict(entry.split("=", 1) for entry in environment)
        project = labels.get("com.docker.compose.project")
        service = labels.get("com.docker.compose.service")
        actual_id = env.get("SERVICE_ID", "")
        if sum(entry.startswith("SERVICE_ID=") for entry in environment) > 1:
            raise ValueError("ambiguous Docker service identity")
        if project is None and service is None:
            if actual_id in selected_ids or (remote and actual_id in remote.values()):
                raise DeploymentError("unmanaged container owns a selected Service ID")
            continue
        if not isinstance(project, str) or not isinstance(service, str):
            raise ValueError("Docker container Compose identity is missing")
        if remote and (
            (project == "windhub-business" and service in remote) or actual_id in remote.values()
        ):
            raise DeploymentError("a different host owns the selected service or identity")
        if project == "windhub-business" and service in selected:
            if actual_id != selected[service]:
                raise ValueError("existing local container uses a stale Service ID")
            found[service] = found.get(service, 0) + 1
            if found[service] > 1:
                raise ValueError("multiple local containers own the same business service")
        elif actual_id in selected_ids:
            raise ValueError("another local Docker deployment owns a selected Service ID")


def verify_domain_owners(
    settings: DeploymentSettings, local: dict[str, str], remote: dict[str, str]
) -> None:
    """逐引擎核对已安装的业务实例，包含已停止容器，不能据离线状态推断迁移。"""
    command, _ = _business_compose_command(settings, require_business=False)
    docker = _engine(command)
    if (
        not settings.engine_id
        or _docker([*docker, "info", "--format", "{{.ID}}"]) != settings.engine_id
    ):
        raise DeploymentError("unexpected domain engine")
    try:
        _check_local_business_owners(
            {k: v for k, v in local.items() if k in _BUSINESS},
            docker,
            remote={k: v for k, v in remote.items() if k in _BUSINESS},
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise EngineUnavailableError("domain ownership preflight failed") from exc


def _configuration_ready(settings: DeploymentSettings, selected: list[str]) -> str:
    """Check the resolved Compose identities against authoritative Configuration DTOs."""
    command, _ = _business_compose_command(settings)
    try:
        resolved = subprocess.run(
            [*command, "config", "--format", "json"],
            check=True,
            capture_output=True,
            text=True,
            timeout=30,
        )
        services_config = json.loads(resolved.stdout)["services"]
        if not isinstance(services_config, dict):
            raise ValueError("resolved Compose services are invalid")
        gateway_networks = {
            "gateway-g1": "plant_control",
            "gateway-g2": "device_field",
        }
        if all(name in services_config for name in gateway_networks):
            gateway_ids = [
                services_config[name]["environment"]["SERVICE_ID"] for name in gateway_networks
            ]
            if not all(isinstance(value, str) and value.strip() for value in gateway_ids):
                raise ValueError("Gateway Service ID is missing")
            if len(set(gateway_ids)) != len(gateway_ids):
                raise ValueError("G1 and G2 must use distinct Service IDs")
        all_service_ids = [
            services_config[name]["environment"]["SERVICE_ID"]
            for name in sorted(set(services_config) & _BUSINESS)
        ]
        if any(not isinstance(value, str) or not value.strip() for value in all_service_ids):
            raise ValueError("business Compose contains a missing Service ID")
        if len(all_service_ids) != len(set(all_service_ids)):
            raise ValueError("business Compose has duplicate Service IDs")
        identities: list[tuple[str, str]] = []
        for name in selected:
            environment = services_config[name]["environment"]
            service_id = environment["SERVICE_ID"]
            if not isinstance(service_id, str) or not service_id.strip():
                raise ValueError(f"business Service ID is missing for {name}")
            if environment["CONFIGURATION_ENDPOINT"] != settings.configuration_endpoint:
                raise ValueError(f"Configuration endpoint mismatch for {name}")
            identities.append((service_id, name))
        if len({item[0] for item in identities}) != len(identities):
            raise ValueError("multiple business services use the same Service ID")
        _check_local_business_owners(
            {name: service_id for service_id, name in identities}, _engine(command)
        )
        return configuration_client.verify_runtime_configuration(
            settings.configuration_endpoint, identities, services_config, gateway_networks
        )
    except (
        grpc.RpcError,
        OSError,
        ValueError,
        KeyError,
        TypeError,
        subprocess.SubprocessError,
        json.JSONDecodeError,
    ) as exc:
        raise DeploymentError(f"business deployment preflight failed: {exc}") from exc


def _business_compose_command(
    settings: DeploymentSettings, *, require_business: bool = True
) -> tuple[list[str], set[str]]:
    """Resolve the single authorized project and only currently defined business services."""
    compose_file = settings.compose_file
    document = yaml.safe_load(compose_file.read_text(encoding="utf-8"))
    if not isinstance(document, dict) or not isinstance(document.get("services"), dict):
        raise DeploymentError("Compose must define a services mapping")
    env_file = compose_file.parent / ".env"
    if not env_file.is_file() or env_file.is_symlink():
        raise DeploymentError("business Compose requires a regular .env beside compose.yaml")
    defined = set(document["services"])
    available = defined & _BUSINESS
    profiles = []
    if "energy-evaluator" in available and document["services"]["energy-evaluator"].get("profiles"):
        if settings.enable_evaluator:
            profiles = ["--profile", "evaluation"]
        else:
            available.remove("energy-evaluator")
    if require_business and not available:
        raise DeploymentError("Compose has no managed business services")
    return [
        "docker",
        *([f"--context={settings.docker_context}"] if settings.docker_context else []),
        "compose",
        "-p",
        settings.project,
        "-f",
        str(compose_file),
        "--env-file",
        str(env_file),
        *profiles,
    ], available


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


def _guarded_business_up(
    command: list[str],
    selected: list[str],
    settings: DeploymentSettings,
    *,
    action: str = "up",
) -> None:
    """Serialize cooperating local CLI deploys and reject changed input files.

    This guards one local Compose project, not ownership across remote Docker
    hosts or independent Configuration domains.
    """
    compose_file = Path(command[command.index("-f") + 1])
    env_file = Path(command[command.index("--env-file") + 1])
    paths = (compose_file, env_file, *settings.input_files)

    with compose_file.open("rb") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        baseline = _fingerprints(paths)
        if baseline != settings._input_snapshot:
            raise DeploymentError("deployment inputs changed after caller configuration")
        _execute_compose([*command, "config", "--quiet"])
        expected_hash = _configuration_ready(settings, selected)
        if _fingerprints(paths) != baseline:
            raise DeploymentError("deployment inputs changed during preflight")
        try:
            configuration_client.check_hash(settings.configuration_endpoint, expected_hash)
        except (grpc.RpcError, ValueError, OSError) as exc:
            raise DeploymentError(f"deployment Hash recheck failed: {exc}") from exc
        if action == "start":
            _execute_compose([*command, "start", *selected])
        else:
            _execute_compose([*command, "up", "-d", "--no-deps", "--no-recreate", *selected])


def plan(settings: DeploymentSettings) -> dict[str, Any]:
    """Return only deployable business services from the declared Compose."""
    _, available = _business_compose_command(settings)
    return {"project": "windhub-business", "services": sorted(available)}


def validate(settings: DeploymentSettings) -> str:
    """Check both Compose grammar and the authoritative service DTO/Hash."""
    command, available = _business_compose_command(settings)
    _execute_compose([*command, "config", "--quiet"])
    return _configuration_ready(settings, sorted(available))


def up(names: list[str], *, all_services: bool = False, settings: DeploymentSettings) -> None:
    """Deploy selected services with the local lock and TOCTOU checks."""
    command, available = _business_compose_command(settings)
    selected = list(names)
    if all_services and selected:
        raise DeploymentError("--all cannot be combined with named services")
    if all_services:
        selected = sorted(available)
    if not selected:
        raise DeploymentError("name at least one service or use --all")
    if len(selected) != len(set(selected)) or set(selected) - available:
        raise DeploymentError("unknown, duplicate or disabled Compose business service")
    _guarded_business_up(command, selected, settings)


def validate_service_selection(action: str, service: str) -> None:
    """Reject unsafe service operations before any caller configuration is loaded."""
    if action not in {"up", "stop", "start", "ps", "logs"}:
        raise DeploymentError("only up/stop/start/ps/logs are allowed")
    if service not in _BUSINESS:
        raise DeploymentError("Configuration and infrastructure are not managed")


def operate_service(action: str, service: str, settings: DeploymentSettings) -> None:
    """Operate an authorized single business service only."""
    validate_service_selection(action, service)
    command, available = _business_compose_command(settings)
    if service not in available:
        raise DeploymentError("business service is not present in Compose")
    if action in {"up", "start"}:
        _guarded_business_up(command, [service], settings, action=action)
    elif action == "logs":
        _execute_compose([*command, "logs", "--tail", "100", "--", service])
    else:
        _execute_compose([*command, action, service])


def status(settings: DeploymentSettings) -> None:
    """Inspect only the authorized business Compose project."""
    command, _ = _business_compose_command(settings)
    _execute_compose([*command, "ps"])


def down(*, confirm: bool, settings: DeploymentSettings) -> None:
    """Remove business containers, retaining volumes and Configuration."""
    if not confirm:
        raise DeploymentError("deploy down requires explicit --yes")
    command, _ = _business_compose_command(settings)
    _execute_compose([*command, "down"])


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


def _managed_command(names: list[str], settings: DeploymentSettings) -> list[str]:
    """每次确认只授权一个独立项目，外部实例不属于可选集合。"""
    command, available = _business_compose_command(settings, require_business=False)
    if not names or len(names) != len(set(names)):
        raise DeploymentError("empty or duplicate selection")
    if set(names) <= available:
        return command
    if "--profile" in command:
        del command[command.index("--profile") :]
    if names == ["configuration"]:
        project, profile = "windhub-config", "configuration"
    elif set(names) <= dict(settings.managed_infrastructure).keys():
        project, profile = "windhub-infra", "infrastructure"
    else:
        raise DeploymentError("disabled, external or cross-project selection")
    command[command.index("-p") + 1] = project
    return [*command, "--profile", profile]


def deployment_order(
    names: list[str], services: dict[str, Any], hosts: dict[str, str] | None = None
) -> list[str]:
    dependencies = {
        "energy-manager": {"commander", "sink"},
        "commander": {"gateway-g1", "gateway-g2"},
        "storage": {"sink"},
        "energy-evaluator": {"sink"},
        "collector-realtime": {"gateway-g2"},
        "collector-reliable": {"gateway-g2"},
    }
    requires = {
        n: set(names).intersection(
            dependencies.get(n, set()) | set(services[n].get("depends_on", {}))
        )
        for n in names
    }

    def order(graph: dict[str, set[str]]) -> list[str]:
        remaining = set(graph)
        result = []
        while remaining:
            ready = sorted(n for n in remaining if not remaining.intersection(graph[n]))
            if not ready:
                raise DeploymentError("cyclic deployment dependency")
            result.extend(ready)
            remaining.difference_update(ready)
        return result

    ordered = order(requires)
    if hosts is not None:
        # 一台主机对应一次已核准的批量动作，跨机依赖循环需要拆分计划。
        groups: dict[str, set[str]] = {host: set() for host in hosts.values()}
        for name, deps in requires.items():
            groups[hosts[name]].update(hosts[d] for d in deps if hosts[d] != hosts[name])
        return [n for host in order(groups) for n in ordered if hosts[n] == host]
    return ordered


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


def _bind_identity(
    settings: DeploymentSettings, path: Path, read_only: bool
) -> tuple[int, int, str]:
    """仅对本机套接字使用本机路径。SSH 上下文在目标机只读验证，不创建缺失路径。"""
    import os
    from urllib.parse import urlsplit

    if not path.is_absolute() or ".." in path.parts or any(ord(ch) < 32 for ch in str(path)):
        raise DeploymentError("invalid bind source")
    context = settings.docker_context or os.environ.get("DOCKER_CONTEXT", "")
    if context:
        endpoint = _docker(
            ["docker", "context", "inspect", context, "--format", "{{.Endpoints.docker.Host}}"]
        )
    elif os.environ.get("DOCKER_HOST"):
        endpoint = os.environ["DOCKER_HOST"]
    else:
        endpoint = _docker(
            ["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"]
        )
    if endpoint.startswith("unix://"):
        if path.resolve() != path or not (path.is_file() or path.is_dir()):
            raise DeploymentError("unverified host mount")
        if read_only and path.is_file():
            return _fingerprints((path,))[0]
        stat = path.stat()
        return (stat.st_dev, stat.st_ino, "directory" if path.is_dir() else "file")
    url = urlsplit(endpoint)
    if (
        not settings.docker_context
        or not settings.engine_id
        or url.scheme != "ssh"
        or url.password is not None
        or url.path not in ("", "/")
        or url.query
        or url.fragment
        or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.:-]*", url.hostname or "")
        or (
            url.username is not None
            and not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]*", url.username)
        )
    ):
        raise DeploymentError("bind source requires a verified Docker SSH context")
    # 固定命令，目录名只作为标准输入。禁止交互、转发和未登记的主机密钥。
    args = [
        "ssh",
        "-T",
        "-oBatchMode=yes",
        "-oStrictHostKeyChecking=yes",
        "-oClearAllForwardings=yes",
        "-oForwardAgent=no",
        "-oConnectTimeout=5",
    ]
    if url.port is not None:
        args.extend(["-p", str(url.port)])
    if url.username:
        args.extend(["-l", url.username])
    probe = """set -eu
IFS= read -r src
IFS= read -r mode
test "$(realpath -e -- "$src")" = "$src"
docker info --format '{{.ID}}'
stat -c '%d %i' -- "$src"
if test -d "$src"; then echo directory
elif test -f "$src"; then
    if test "$mode" = ro; then sha256sum < "$src"; else echo file; fi
else exit 1; fi"""
    try:
        result = subprocess.run(
            [*args, "--", str(url.hostname), probe],
            input=str(path) + "\n" + ("ro" if read_only else "rw") + "\n",
            text=True,
            capture_output=True,
            check=True,
            timeout=20,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise DeploymentError("target bind verification failed") from exc
    lines = result.stdout.splitlines()
    if (
        len(lines) != 3
        or lines[0] != settings.engine_id
        or not re.fullmatch(r"[0-9]+ [0-9]+", lines[1])
    ):
        raise DeploymentError("unexpected bind mount authority")
    value = lines[2]
    if value != "directory" and not (
        re.fullmatch(r"[0-9a-f]{64}  -", value) if read_only else value == "file"
    ):
        raise DeploymentError("invalid target mount evidence")
    device, inode = lines[1].split()
    return int(device), int(inode), value.split()[0]


def managed_plan(names: list[str], settings: DeploymentSettings) -> dict[str, Any]:
    """Bind confirmation to exact images, resolved resources, instances and host."""
    command = _managed_command(names, settings)
    paths = (settings.compose_file, settings.compose_file.parent / ".env", *settings.input_files)
    if _fingerprints(paths) != settings._input_snapshot:
        raise DeploymentError("deployment inputs changed")
    rendered = _docker([*command, "config", "--format", "json"])
    manifest = json.loads(rendered)
    services = manifest["services"]
    host = _docker([*_engine(command), "info", "--format", "{{.ID}}"])
    if not host or (settings.engine_id and settings.engine_id != host):
        raise DeploymentError("unidentified Docker daemon")
    if set(names) - services.keys():
        raise DeploymentError("selected service not declared")
    limits = {n: (cpu, memory) for n, cpu, memory in settings.resource_limits}
    if limits.keys() - set(names):
        raise DeploymentError("resource budget outside selection")
    capacity = json.loads(_docker([*_engine(command), "info", "--format", "{{json .}}"]))
    if capacity.get("ID") != host:
        raise DeploymentError("Docker host changed")
    order = deployment_order(names, services)
    inputs = list(settings._input_snapshot)
    networks = {}
    for alias in sorted({k for n in names for k in services[n].get("networks", {})}):
        definition = manifest.get("networks", {}).get(alias)
        if not definition or not definition.get("external"):
            raise DeploymentError("managed install requires an existing network")
        network = json.loads(
            _docker([*_engine(command), "network", "inspect", definition["name"]])
        )[0]
        networks[alias] = (network["Id"], network["Driver"])
    if set(names) & _BUSINESS:
        for role, expected, forbidden in (
            ("gateway-g1", "plant_control", "device_field"),
            ("gateway-g2", "device_field", "plant_control"),
        ):
            if role in names:
                attached = services[role].get("networks", {})
                if expected not in attached or forbidden in attached:
                    raise DeploymentError("incorrect Gateway network isolation")
    instances = {}
    mounts: dict[str, str] = {}
    ports: set[tuple[str, str]] = set()
    for name in names:
        spec = services[name]
        if name in dict(settings.managed_infrastructure):
            if "infrastructure" not in spec.get("profiles", ()):
                raise DeploymentError("unmanaged infrastructure profile")
            if dict(settings.managed_infrastructure)[name] == "kafka" and (
                spec.get("environment", {}).get("CLUSTER_ID")
                in (None, "", "REPLACE_KAFKA_CLUSTER_ID")
            ):
                raise DeploymentError("unconfigured Kafka cluster")
        if not re.fullmatch(r"[^\s]+@sha256:[a-f0-9]{64}", spec["image"]):
            raise DeploymentError("managed image must use immutable digest")
        if spec.get("privileged") or spec.get("network_mode") == "host":
            raise DeploymentError("unmanaged host privileges")
        bind_inputs = []
        for mount in spec.get("volumes", []):
            if not mount.get("source") or mount.get("type") not in {"bind", "volume"}:
                raise DeploymentError("anonymous or unsupported volume")
            if mount.get("type") == "bind":
                path = Path(mount["source"])
                bind_inputs.append(_bind_identity(settings, path, bool(mount.get("read_only"))))
            if mount.get("read_only"):
                continue
            source = mount["source"]
            if mount["type"] == "volume":
                declared = manifest.get("volumes", {}).get(source)
                if not declared or not declared.get("name"):
                    raise DeploymentError("unresolved volume identity")
                source = declared["name"]
            if mounts.setdefault(source, name) != name:
                raise DeploymentError("shared writable volume")
        for port in spec.get("ports", []):
            if port.get("published"):
                key = (str(port["published"]), port.get("protocol", "tcp"))
                if key in ports:
                    raise DeploymentError("conflicting port")
                ports.add(key)
        image = _docker(
            [*_engine(command), "image", "inspect", "--format", "{{.Id}}", spec["image"]]
        )
        if not image.startswith("sha256:"):
            raise DeploymentError("unverified image")
        if name not in limits:
            memory = spec.get("mem_limit")
            cpu = spec.get("cpus")
            if not memory or not cpu:
                raise DeploymentError("explicit CPU and memory limits required")
            limits[name] = (int(Decimal(str(cpu)) * 1000), int(memory))
        millicpu, memory = limits[name]
        if millicpu <= 0 or memory < 6 * 1024**2:
            raise DeploymentError("invalid resource limit")
        if name in _BUSINESS and not spec.get("environment", {}).get("SERVICE_ID"):
            raise DeploymentError("missing business service identity")
        instances[name] = {
            "image": image,
            "bind_inputs": bind_inputs,
            "current": _container(command, name),
            "service_id": spec.get("environment", {}).get("SERVICE_ID", ""),
            "millicpu": millicpu,
            "memory_bytes": memory,
            "networks": sorted(spec.get("networks", {})),
            "ports": spec.get("ports", []),
            "volumes": [
                (m["source"], m["target"], bool(m.get("read_only")))
                for m in spec.get("volumes", [])
            ],
        }
    if sum(cpu for cpu, _ in limits.values()) > int(capacity["NCPU"]) * 1000 or (
        sum(memory for _, memory in limits.values()) > int(capacity["MemTotal"])
    ):
        raise DeploymentError("selected limits exceed host capacity")
    _check_occupied(command, names, ports, set(mounts))
    for name, entry in instances.items():
        entry["manifest"] = hashlib.sha256(
            json.dumps(
                [
                    host,
                    command,
                    services[name],
                    entry["image"],
                    *entry["bind_inputs"],
                    entry["millicpu"],
                    entry["memory_bytes"],
                    settings.configuration_endpoint,
                    {k: networks[k] for k in entry["networks"]},
                ],
                sort_keys=True,
            ).encode()
        ).hexdigest()
    digest = hashlib.sha256(
        json.dumps(
            [
                host,
                command,
                rendered,
                order,
                instances,
                inputs,
                networks,
                settings.managed_infrastructure,
                settings.configuration_endpoint,
            ]
        ).encode()
    ).hexdigest()
    return {
        "host": host,
        "order": order,
        "instances": instances,
        "networks": networks,
        "plan_digest": digest,
    }


def _managed(
    action: str, names: list[str], plan_digest: str, settings: DeploymentSettings
) -> dict[str, dict[str, Any]]:
    command = _managed_command(names, settings)
    with settings.compose_file.open("rb") as gate:
        fcntl.flock(gate.fileno(), fcntl.LOCK_EX)
        approved = managed_plan(names, settings)
        if approved["plan_digest"] != plan_digest:
            raise DeploymentError("stale deployment plan")
        expected = approved["instances"]
        for name in names:
            old = expected[name]["current"]
            if action == "create" and old:
                raise DeploymentError("refusing to recreate an installed instance")
            if action != "create":
                if not old:
                    raise DeploymentError("missing managed instance")
                if action == "start" and (
                    old["state"] not in {"created", "exited"}
                    or old["manifest"] != expected[name]["manifest"]
                    or old["image"] != expected[name]["image"]
                    or old["memory_bytes"] != expected[name]["memory_bytes"]
                    or old["nano_cpus"] != expected[name]["millicpu"] * 1_000_000
                ):
                    raise DeploymentError("stale or active managed instance")
        if action == "create" and set(names) <= _BUSINESS:
            services = json.loads(_docker([*command, "config", "--format", "json"]))["services"]
            selected = {n: services[n]["environment"]["SERVICE_ID"] for n in names}
            if not all(selected.values()) or len(set(selected.values())) != len(selected):
                raise DeploymentError("missing or duplicate service identity")
            _check_local_business_owners(selected, _engine(command))
        if action == "start" and set(names) <= _BUSINESS:
            revision = _configuration_ready(settings, names)
            try:
                configuration_client.check_hash(settings.configuration_endpoint, revision)
            except grpc.RpcError as exc:
                raise DeploymentError("unable to confirm configuration revision") from exc
        if managed_plan(names, settings)["plan_digest"] != plan_digest:
            raise DeploymentError("deployment changed during preflight")
        result = {}
        order = approved["order"]
        install_id = secrets.token_hex(16)
        created: list[str] = []
        try:
            for name in reversed(order) if action == "stop" else order:
                if action == "create":
                    override = {
                        "services": {
                            name: {
                                "restart": "no",
                                "cpus": expected[name]["millicpu"] / 1000,
                                "mem_limit": expected[name]["memory_bytes"],
                                "labels": {
                                    "windhub.manifest": expected[name]["manifest"],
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
                    ident = expected[name]["current"]["id"]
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
                current = _container(command, name)
                if not current or (
                    action != "create" and current["id"] != expected[name]["current"]["id"]
                ):
                    raise DeploymentError("managed instance identity changed")
                if action == "create":
                    if current["install_id"] != install_id:
                        raise DeploymentError("concurrent container installation")
                    created.append(current["id"])
                if action != "stop" and (
                    current["manifest"] != expected[name]["manifest"]
                    or current["image"] != expected[name]["image"]
                    or current["memory_bytes"] != expected[name]["memory_bytes"]
                    or current["nano_cpus"] != expected[name]["millicpu"] * 1_000_000
                ):
                    raise DeploymentError("installed image mismatch")
                if action == "start":
                    if current["state"] != "running" or current["restart"] != "always":
                        raise DeploymentError("start verification failed")
                elif current["state"] not in {"created", "exited"} or current["restart"] != "no":
                    raise DeploymentError("stopped state verification failed")
                result[name] = current
        except (DeploymentError, ValueError, KeyError):
            for ident in reversed(created):
                try:
                    state = _docker(
                        [*_engine(command), "inspect", "--format", "{{.State.Status}}", ident]
                    )
                    if state == "created":
                        _docker([*_engine(command), "rm", ident])
                except DeploymentError as exc:
                    raise DeploymentError(
                        "installation interrupted, inspect stopped resources"
                    ) from exc
            raise
        return result


def create_stopped(
    names: list[str], plan_digest: str, settings: DeploymentSettings
) -> dict[str, dict[str, Any]]:
    """Install new containers without starting or recreating existing ones."""
    return _managed("create", names, plan_digest, settings)


def start_managed(
    names: list[str], plan_digest: str, settings: DeploymentSettings
) -> dict[str, dict[str, Any]]:
    """Explicitly start installed instances after Configuration preflight."""
    return _managed("start", names, plan_digest, settings)


def stop_managed(
    names: list[str], plan_digest: str, settings: DeploymentSettings
) -> dict[str, dict[str, Any]]:
    """Disable automatic restart before a persistent stop."""
    return _managed("stop", names, plan_digest, settings)
