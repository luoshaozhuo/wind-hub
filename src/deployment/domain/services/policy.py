"""部署依赖顺序、资源选择和拒绝原因。"""

import json
from typing import Any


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


def validate_service_selection(action: str, service: str) -> None:
    """Reject unsafe service operations before any caller configuration is loaded."""
    if action not in {"up", "stop", "start", "ps", "logs"}:
        raise DeploymentError("only up/stop/start/ps/logs are allowed")
    if service not in _BUSINESS:
        raise DeploymentError("Configuration and infrastructure are not managed")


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


def validate_installation(
    action: str, names: list[str], plan_digest: str, approved: dict[str, Any]
) -> None:
    """按计划摘要及容器身份拒绝陈旧或不合法的变更。"""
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


def verify_owners(
    selected: dict[str, str], remote: dict[str, str] | None, observations: list[str]
) -> None:
    """拒绝重复、漂移、跨主机冲突及缺少身份的归属证据。"""
    selected_ids = set(selected.values())
    found: dict[str, int] = {}
    for raw in observations:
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


def business_identities(
    services_config: dict[str, Any], selected: list[str], endpoint: str
) -> tuple[list[tuple[str, str]], dict[str, str]]:
    """受管服务使用唯一标识，且归属于已批准的配置端点。"""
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
        if environment["CONFIGURATION_ENDPOINT"] != endpoint:
            raise ValueError(f"Configuration endpoint mismatch for {name}")
        identities.append((service_id, name))
    if len({item[0] for item in identities}) != len(identities):
        raise ValueError("multiple business services use the same Service ID")
    return identities, gateway_networks
