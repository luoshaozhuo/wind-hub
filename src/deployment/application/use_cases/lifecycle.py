"""按依赖顺序执行、回读并核实结果，只回收本次已确认归属的实例。"""

import secrets
from collections.abc import Callable
from typing import Any

from deployment.domain.services.policy import DeploymentError


def execute(
    action: str,
    approved: dict[str, Any],
    change: Callable[[str, str, dict[str, Any], str], None],
    inspect: Callable[[str], dict[str, Any] | None],
    remove_created: Callable[[str], None],
) -> dict[str, dict[str, Any]]:
    expected = approved["instances"]
    result = {}
    order = approved["order"]
    install_id = secrets.token_hex(16)
    created: list[str] = []
    try:
        for name in reversed(order) if action == "stop" else order:
            change(action, name, expected[name], install_id)
            current = inspect(name)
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
                remove_created(ident)
            except DeploymentError as exc:
                raise DeploymentError(
                    "installation interrupted, inspect stopped resources"
                ) from exc
        raise
    return result


class HostExecutionError(RuntimeError):
    """执行中的主机需要重新核实，尚未轮到的主机保持阻塞。"""

    def __init__(self, host: str, completed: tuple[str, ...]) -> None:
        self.host = host
        self.completed = completed
        super().__init__(host)


def execute_hosts(
    groups: dict[str, list[str]],
    install: Callable[[str, list[str]], dict[str, dict[str, Any]]],
    record: Callable[[str, list[str], str, dict[str, dict[str, Any]] | None], None],
) -> dict[str, tuple[str, str]]:
    """动作前持久化未知状态，只有核实回执后才能继续下一台。"""
    for host, names in groups.items():
        record(host, names, "blocked", None)
    completed: list[str] = []
    result = {}
    for host, names in groups.items():
        record(host, names, "unknown", None)
        try:
            receipts = install(host, names)
            for name in names:
                result[name] = (host, receipts[name]["state"])
        except Exception as exc:
            raise HostExecutionError(host, tuple(completed)) from exc
        record(host, names, "completed", receipts)
        completed.append(host)
    return result
