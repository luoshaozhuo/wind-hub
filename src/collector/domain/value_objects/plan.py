"""采集计划只描述设备与采样约束，不持有驱动或任务句柄。"""

from collections.abc import Mapping
from dataclasses import dataclass, field

from core.domain import Device, PointTable


@dataclass(frozen=True, slots=True)
class DevicePlan:
    device: Device
    point_table: PointTable
    interval: float
    desired_state: str
    mode: str
    device_type: str
    point_table_id: str
    task_id: str
    device_config_id: str
    data_types: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class AcquisitionPlan:
    site_id: str
    devices: tuple[DevicePlan, ...]
    read_timeout: float
    connect_timeout: float
    watchdog_interval: float
    shutdown_timeout: float = 10.0
    health_timeout: float = 1.0

    def initial_intents(self) -> dict[str, str]:
        """同任务任一设备要求运行时初始意图为运行，已有人工意图由调用方保留。"""
        intents: dict[str, str] = {}
        for item in self.devices:
            intents.setdefault(item.task_id, "STOP")
            if item.desired_state == "START":
                intents[item.task_id] = "START"
        return intents
