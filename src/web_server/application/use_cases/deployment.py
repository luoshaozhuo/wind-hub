"""依据受管登记与各引擎观测结果交叉核对主机、服务和身份。"""

from collections.abc import Callable
from typing import Any

from web_server.domain.exceptions import Reason, require
from web_server.domain.services.deployment import registered


class HostUnavailableError(RuntimeError):
    def __init__(self, host: str) -> None:
        self.host = host
        super().__init__("registered engine unavailable")


def inspect_hosts(
    farm: str,
    config: dict[str, Any],
    plan: dict[str, Any],
    basis: str,
    candidate: dict[str, Any] | None,
    *,
    observe: Callable[[dict[str, Any], str], dict[str, Any]],
    verify: Callable[[dict[str, Any], dict[str, str], dict[str, str]], None],
    timestamp: Callable[[], str],
    fingerprint: Callable[[list[Any]], str],
) -> tuple[dict[str, Any], dict[str, Any]]:
    registry = registered(config)
    if candidate is not None:
        plan = candidate
        basis = fingerprint([farm, plan, registry])
    require(isinstance(plan["nodes"], list) and plan["nodes"])
    units = []
    managed = {}
    checks = {}
    hosts = []
    identities: set[str] = set()
    assignments: dict[str, dict[str, str]] = {key: {} for key in registry}
    engines: set[str] = set()
    for node in plan["nodes"]:
        require(isinstance(node, dict) and set(node) == {"hostname", "address", "services"})
        host, address = node["hostname"], node["address"]
        require(
            isinstance(host, str) and host in registry and host not in checks, Reason.PRECONDITION
        )
        entry = registry[host]
        require(entry["address"] == address, Reason.PRECONDITION)
        names = node["services"]
        require(isinstance(names, list) and names)
        networks_by_name = {}
        engine: str | None = None
        for name in names:
            require(
                isinstance(name, str) and name in entry["limits"] and name not in managed,
                Reason.PRECONDITION,
            )
            require(name in plan["doc"]["services"], Reason.PRECONDITION)
            observed = observe(entry, name)
            if engine is None:
                engine = str(observed["host"])
                require(engine not in engines, Reason.CONFLICT, "重复的容器引擎")
                engines.add(engine)
            require(engine == observed["host"], Reason.CONFLICT, "部署检查期间容器引擎发生变化")
            managed[name] = observed["plan_digest"]
            instance = observed["instances"][name]
            identity = instance["service_id"]
            assignments[host][name] = identity
            if identity:
                require(identity not in identities, Reason.CONFLICT, "跨主机服务标识重复")
                identities.add(identity)
            current = instance["current"]
            runtime = (
                "not-installed"
                if current is None
                else {"running": "running", "created": "stopped", "exited": "stopped"}.get(
                    current["state"], "unknown"
                )
            )
            networks = [
                {"name": k, "driver": observed["networks"][k][1]} for k in instance["networks"]
            ]
            networks_by_name.update({network["name"]: network for network in networks})
            units.append(
                {
                    "id": name,
                    "title": name,
                    "hostId": host,
                    "hostname": name,
                    "networks": networks,
                    "runtime": runtime,
                    "manageable": True,
                    "deleteSupported": False,
                    "telemetry": None,
                    "info": [{"label": "镜像摘要", "value": instance["image"]}],
                    "health": None,
                }
            )
        checks[host] = {"ping": None, "ssh": None, "engine": "ready", "status": "ready"}
        hosts.append(
            {
                "id": host,
                "address": address,
                "sampledAt": timestamp(),
                "docker": "running",
                "managementReachability": "reachable",
                "observationReachability": "not-checked",
                "firewall": {"backend": "未检查", "rules": "未检查"},
                "usage": None,
                "listening": None,
                "published": None,
                "networks": list(networks_by_name.values()),
            }
        )
    if len(registry) > 1:
        for host, local in assignments.items():
            remote = {
                name: identity
                for other, group in assignments.items()
                if other != host
                for name, identity in group.items()
            }
            verify(registry[host], local, remote)
    return {
        "farm_id": farm,
        "plan_digest": fingerprint([basis, managed]),
        "compose": plan,
        "units": units,
        "hosts": hosts,
        "checks": checks,
        "servers": config.get("servers", []),
        "images": config["images"],
        "plan": config["topology"],
        "endpoints": config.get("endpoints", []),
        "edges": config.get("edges", []),
    }, managed


def prepare_modules(
    action: str,
    bindings: list[dict[str, Any]],
    managed: dict[str, Any],
    view: dict[str, Any],
    current: dict[str, Any],
    body: dict[str, Any],
    stage: dict[str, Any],
    plan: Callable[[list[str]], dict[str, str]],
    install: Callable[[dict[str, str]], dict[str, tuple[str, str]]],
) -> dict[str, Any]:
    require(view["plan_digest"] == current["plan_digest"], Reason.CONFLICT)
    selected = [
        b["compose_name"]
        for b in bindings
        if b["service"] != "configuration" and b.get("compose_name") in managed
    ]
    require(selected and len(selected) == len(set(selected)), Reason.PRECONDITION)
    checks = [
        {"id": name, "label": name, "status": "ready", "detail": managed[name]} for name in selected
    ]
    phase = {"plan": "plan", "validate": "validated", "deploy": "applied"}[action]
    batch = plan(selected)
    if action == "deploy":
        require(
            current["deployment"]["phase"] == "validated"
            and current["plan_digest"] == body["plan_digest"]
            and stage.get("batch") == batch,
            Reason.CONFLICT,
            "部署计划发生变化，请重新校验",
        )
        results = install(batch)
        for check in checks:
            host, status = results[check["id"]]
            check["detail"] = f"{host} · {status}"
    return {
        "phase": phase,
        "checks": checks,
        "digest": view["plan_digest"],
        "config": current["desiredConfigHash"],
        "batch": batch,
    }
