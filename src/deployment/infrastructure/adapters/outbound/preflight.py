"""按一次预检采集主机与资源事实。禁止计划计算回调引擎。"""

import json
import re
from pathlib import Path
from typing import Any

from deployment.application.use_cases.plan import HostSnapshot
from deployment.domain.services.policy import DeploymentError
from deployment.infrastructure.adapters.outbound.docker import (
    _container,
    _docker,
    _engine,
    occupied_resources,
)
from deployment.infrastructure.config.settings import (
    DeploymentSettings,
    _bind_identity,
    _fingerprints,
)


def observe(
    settings: DeploymentSettings, command: list[str], names: list[str]
) -> tuple[dict[str, Any], HostSnapshot]:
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
    networks = {}
    for alias in sorted({k for n in names for k in services[n].get("networks", {})}):
        definition = manifest.get("networks", {}).get(alias)
        if not definition or not definition.get("external"):
            raise DeploymentError("managed install requires an existing network")
        network = json.loads(
            _docker([*_engine(command), "network", "inspect", definition["name"]])
        )[0]
        networks[alias] = (network["Id"], network["Driver"])

    images = {}
    containers = {}
    binds = {}
    for name in names:
        spec = services[name]
        ref = spec["image"]
        if not re.fullmatch(r"[^\s]+@sha256:[a-f0-9]{64}", ref):
            raise DeploymentError("managed image must use immutable digest")
        if ref not in images:
            images[ref] = _docker(
                [*_engine(command), "image", "inspect", "--format", "{{.Id}}", ref]
            )
        containers[name] = _container(command, name)
        for mount in spec.get("volumes", []):
            if mount.get("type") == "bind" and mount.get("source"):
                path = Path(mount["source"])
                readonly = bool(mount.get("read_only"))
                binds[path, readonly] = _bind_identity(settings, path, readonly)
    ports, writable = occupied_resources(command, names)
    if _docker([*_engine(command), "info", "--format", "{{.ID}}"]) != host:
        raise DeploymentError("Docker host changed")
    if _fingerprints(paths) != settings._input_snapshot:
        raise DeploymentError("deployment inputs changed during preflight")
    return manifest, HostSnapshot(
        host, rendered, capacity, networks, images, containers, binds, ports, writable
    )
