"""采集计划只描述设备与采样约束，不持有驱动或任务句柄。"""

from collections.abc import Mapping
from dataclasses import dataclass, field, replace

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
    point_ids: tuple[str, ...] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "point_ids", tuple(self.point_table.points))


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

    def changes(
        self, previous: Mapping[tuple[str, str], DevicePlan]
    ) -> tuple[dict[tuple[str, str], DevicePlan], set[tuple[str, str]]]:
        candidate = {(str(item.device.device_id), item.task_id): item for item in self.devices}
        if len(candidate) != len(self.devices):
            raise ValueError("duplicate Collector acquisition identity")
        identities = [key[0] for key in candidate]
        if len(identities) != len(set(identities)):
            raise ValueError("one device cannot have two Collector acquisition owners")

        stable = set()
        for key, desired in candidate.items():
            old = previous.get(key)
            if old is not None:
                base = replace(old, desired_state=desired.desired_state)
                if old.mode == "poll" and desired.mode == "poll":
                    base = replace(base, interval=desired.interval)
                if base == desired:
                    stable.add(key)
        return candidate, stable


def apply_intent(desired: DevicePlan, intents: Mapping[str, str]) -> DevicePlan:
    allowed = desired.desired_state == "START" and intents.get(desired.task_id) == "START"
    return replace(desired, desired_state="START" if allowed else "STOP")
