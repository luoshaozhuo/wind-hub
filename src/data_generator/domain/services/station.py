"""独立场站上位机。时序与物理场景共用仿真时钟，不参与单机分配。"""

from __future__ import annotations

import math
from dataclasses import dataclass

from data_generator.domain.model import GeneratorError

_MODES = ("agc", "avc", "pfr", "inr", "pvr")
_TARGETS = {
    "agc_target",
    "avc_reactive_target",
    "central_active_target",
    "central_reactive_target",
    "pfr_target",
    "pfr_increment",
    "inr_target",
    "pvr_reactive_target",
    "avc_voltage_target",
    "avc_power_factor_target",
    "grid_frequency_input",
    "grid_voltage_source",
}
_FLAGS = {m + "_permit" for m in _MODES} | {"storage_single_enabled"}


@dataclass(frozen=True, slots=True)
class DispatchStep:
    """同一时刻的值变更一起生效，结束时刻不属于动作窗。"""

    at: float
    values: dict[str, float | int]


class StationDispatch:
    """使用明确动作序号，保证重复读取时同一事件具有相同身份。"""

    def __init__(self, rows: object) -> None:
        if not isinstance(rows, list) or not rows:
            raise GeneratorError("empty station schedule")
        self.steps: list[DispatchStep] = []
        state: dict[str, float | int] = {}
        for row in rows:
            if (
                not isinstance(row, dict)
                or set(row) != {"at_s", "values"}
                or not isinstance(row["values"], dict)
            ):
                raise GeneratorError("invalid station step")
            at = row["at_s"]
            if (
                type(at) not in (int, float)
                or not math.isfinite(at)
                or (at <= self.steps[-1].at if self.steps else at != 0)
            ):
                raise GeneratorError("station times must increase from zero")
            updates = row["values"]
            for key, value in updates.items():
                if key in _FLAGS or key in ("inr_active", "pfr_active", "pvr_active"):
                    if type(value) is not bool:
                        raise GeneratorError("boolean station flag required")
                    if key.endswith("_active") and value and not state.get(key):
                        seq = key.removesuffix("_active") + "_event_id"
                        state[seq] = state.get(seq, 0) + 1
                elif (
                    key not in _TARGETS
                    or type(value) not in (int, float)
                    or not math.isfinite(value)
                ):
                    raise GeneratorError("invalid station target")
                elif key == "avc_power_factor_target" and not 0 < abs(value) <= 1:
                    raise GeneratorError("invalid power factor")
                elif (
                    key in ("grid_frequency_input", "grid_voltage_source", "avc_voltage_target")
                    and value <= 0
                ):
                    raise GeneratorError("invalid station measurement")
                state[key] = value
            for m in ("pfr", "inr", "pvr"):
                state.setdefault(m + "_event_id", 0)
                state.setdefault(m + "_active", False)
                if state[m + "_active"] and not state.get(m + "_permit"):
                    raise GeneratorError("action without permission")
            if not state.keys() >= (_TARGETS | _FLAGS):
                raise GeneratorError("incomplete initial station state")
            self.steps.append(DispatchStep(at, state.copy()))

    def values(self, seconds: float) -> dict[str, float | int]:
        """按绝对场景时刻回放，重读同一步不产生新事件。"""
        if not math.isfinite(seconds) or seconds < 0:
            raise GeneratorError("invalid simulation time")
        return next(row.values.copy() for row in reversed(self.steps) if row.at <= seconds)
