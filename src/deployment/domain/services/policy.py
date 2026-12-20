"""部署依赖顺序、资源选择和拒绝原因。"""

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
