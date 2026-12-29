"""场站功率选源。升压站角色仅绑定与并网点同口径、同正方向的测量。"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

from energy_manager.domain.entities.device import DeviceState
from energy_manager.domain.value_objects.device import Sample


class PowerSource(StrEnum):
    GRADIENT = "GRADIENT"
    MEASUREMENT = "MEASUREMENT"
    SUM = "SUM"


@dataclass(frozen=True, slots=True)
class FarmPower:
    source: str
    sample: Sample | None
    incomplete: bool


def select_power(
    policy: PowerSource,
    axis: str,
    farm: Mapping[str, Sample],
    states: tuple[DeviceState, ...],
    now: float,
) -> FarmPower:
    """独立选择一轴功率。合计值在最早到期的成员失效时同步失效。"""
    role = axis + "_meas"
    members = [
        state.signals[role]
        for state in states
        if state.online(now) and state.numeric(role, now) is not None
    ]
    incomplete = not states or len(members) != len(states)
    if policy != PowerSource.SUM:
        for source, key in (("grid", role), ("substation", axis + "_substation_meas")):
            sample = farm.get(key)
            if sample and sample.valid_at(now) and type(sample.value) in (int, float):
                return FarmPower(source, sample, incomplete)
    if policy == PowerSource.MEASUREMENT or incomplete:
        return FarmPower("unavailable", None, incomplete)
    stamp = max(item.source_timestamp for item in members)
    expiry = min(item.source_timestamp + item.valid_for_s for item in members)
    total = math.fsum(float(item.value) for item in members)
    return FarmPower("sum", Sample(total, stamp, "GOOD", expiry - stamp), False)
