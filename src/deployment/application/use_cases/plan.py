"""将已冻结的部署输入与主机观测绑定成可复核的安装计划。"""

import hashlib
import json
import re
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

from deployment.domain.services.policy import _BUSINESS, DeploymentError


@dataclass(frozen=True, slots=True)
class HostSnapshot:
    host: str
    rendered: str
    capacity: dict[str, Any]
    networks: dict[str, tuple[str, str]]
    images: dict[str, str]
    containers: dict[str, dict[str, Any] | None]
    binds: dict[tuple[Path, bool], tuple[int, int, str]]
    ports: frozenset[tuple[str, str]]
    writable: frozenset[str]


def build_plan(
    *,
    names: list[str],
    manifest: dict[str, Any],
    snapshot: HostSnapshot,
    limits: dict[str, tuple[int, int]],
    order: list[str],
    inputs: list[tuple[int, int, str]],
    command: list[str],
    managed_infrastructure: tuple[tuple[str, str], ...],
    endpoint: str,
) -> dict[str, Any]:
    host, rendered = snapshot.host, snapshot.rendered
    networks, capacity = snapshot.networks, snapshot.capacity
    limits = dict(limits)
    services = manifest["services"]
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
        if name in dict(managed_infrastructure):
            if "infrastructure" not in spec.get("profiles", ()):
                raise DeploymentError("unmanaged infrastructure profile")
            if dict(managed_infrastructure)[name] == "kafka" and (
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
                bind_inputs.append(snapshot.binds[path, bool(mount.get("read_only"))])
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
        image = snapshot.images[spec["image"]]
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
            "current": snapshot.containers[name],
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
    if snapshot.writable.intersection(mounts):
        raise DeploymentError("writable volume already assigned to another container")
    if snapshot.ports.intersection(ports):
        raise DeploymentError("published port assigned to another container")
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
                    endpoint,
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
                managed_infrastructure,
                endpoint,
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
