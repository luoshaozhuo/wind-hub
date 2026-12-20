"""按请求类型选择配置分支并约束同一快照的装配顺序。"""

from collections.abc import Callable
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
    if version != "2.3.0":
        raise ValueError("unsupported Configuration SQLite schema version")
    validate()
    if kind == "SERVICE_SINK":
        sink_check()
    return assemble(*_SERVICE_TABLES[kind])
