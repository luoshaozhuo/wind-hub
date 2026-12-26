"""按请求类型选择配置分支并约束同一快照的装配顺序。"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import TypeVar

T = TypeVar("T")

_SERVICE_TABLES = {
    "SERVICE_ENERGY_EVALUATOR": ("serv_energy_evaluator", "energy_evaluator"),
    "SERVICE_COLLECTOR": ("serv_collector", "collector"),
    "SERVICE_SINK": ("serv_sink", "sink"),
    "SERVICE_STORAGE": ("serv_storage", "storage"),
    "SERVICE_COMMANDER": ("serv_commander", "commander"),
    "SERVICE_GATEWAY": ("serv_gateway", "gateway"),
    "SERVICE_DATA_GENERATOR": ("serv_data_generator", "data_generator"),
    "SERVICE_ENERGY_MANAGER": ("serv_energy_manager", "energy_manager"),
}


def read_runtime(
    kind: str,
    service_id: str,
    version: str,
    validate: Callable[[], None],
    sink_check: Callable[[], None],
    assemble: Callable[[str, str], T],
) -> T:
    if kind not in _SERVICE_TABLES or not service_id.strip():
        raise ValueError("invalid service type or identity")
    if version not in {"2.3.0", "2.4.0", "2.5.0"}:
        raise ValueError("unsupported Configuration SQLite schema version")
    validate()
    if kind == "SERVICE_SINK":
        sink_check()
    return assemble(*_SERVICE_TABLES[kind])


@dataclass(frozen=True, slots=True)
class PolicyBinding:
    """运行选择需要的策略事实，不持有数据库连接或协议对象。"""

    kind: str
    farm: str
    enabled: bool
    dependencies: tuple[str, ...]
    consumer: str = ""
    access: str = ""
    task: str = ""
    action: str = ""
    device: str = ""
    output: str = ""
    point: str = ""
    role: str = ""
    quality_roles: tuple[str, ...] = ()


def select_policies(
    policies: dict[str, PolicyBinding],
    kind: str,
    service: str,
    farms: set[str],
    tasks: set[str],
    em_points: set[tuple[str, str]],
    roles: set[str],
) -> list[str]:
    """选取本实例有权使用的根策略，补齐质量规则和可达依赖。"""
    roots: set[str] = set()
    for ident, policy in policies.items():
        if not policy.enabled or policy.farm not in farms:
            continue
        if policy.kind == "binding" and policy.consumer == service:
            if kind != "SERVICE_COMMANDER" or policy.access == "read":
                roots.add(ident)
        elif policy.kind == "operation":
            if kind == "SERVICE_COMMANDER" and policy.task in tasks:
                roots.add(ident)
            if kind == "SERVICE_ENERGY_MANAGER" and policy.action in {"limit", "release"}:
                signal = policies[policy.output]
                if signal.device == policy.device and (policy.device, signal.point) in em_points:
                    roots.add(ident)
        elif (
            kind == "SERVICE_ENERGY_EVALUATOR"
            and policy.kind == "signal"
            and (ident in roles or policy.role in roles)
        ):
            roots.add(ident)
    if kind == "SERVICE_ENERGY_EVALUATOR":
        roots.update(
            ident
            for ident, policy in policies.items()
            if policy.enabled
            and policy.farm in farms
            and policy.kind == "quality"
            and not roots.isdisjoint(policy.quality_roles)
        )
    pending = list(roots)
    while pending:
        for dep in policies[pending.pop()].dependencies:
            if dep not in roots:
                roots.add(dep)
                pending.append(dep)
    return sorted(roots)
