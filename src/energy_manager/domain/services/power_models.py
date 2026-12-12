"""仅接受经标定且有明确输入适用域的风机/光伏功率估算模型。

实际设备报告可用功率具有更高优先级；理论功率与可用功率的
物理语义独立，模型缺失时不得以铭牌额定值替代。
"""

from __future__ import annotations

import bisect
import math
from dataclasses import dataclass


class PowerModelError(ValueError):
    """模型配置、有效区间或输入条件不合法。"""


@dataclass(frozen=True, slots=True)
class WindPowerCurve:
    """可校验的离散标定功率曲线；仅在采样范围内插值。"""

    knots: tuple[tuple[float, float], ...]
    contains_internal_derating: bool = False

    def __post_init__(self) -> None:
        if len(self.knots) < 2:
            raise PowerModelError("wind model requires calibrated knots")
        speeds = [speed for speed, _ in self.knots]
        if (
            not all(math.isfinite(s) and s >= 0 for s in speeds)
            or speeds != sorted(set(speeds))
            or not all(math.isfinite(p) and p >= 0 for _, p in self.knots)
        ):
            raise PowerModelError("invalid calibrated wind power curve")

    def theoretical(self, wind_speed: float) -> float:
        if not math.isfinite(wind_speed):
            raise PowerModelError("invalid wind speed")
        speeds = [k[0] for k in self.knots]
        if wind_speed < speeds[0] or wind_speed > speeds[-1]:
            raise PowerModelError("wind condition outside calibrated model domain")
        index = bisect.bisect_left(speeds, wind_speed)
        if index == 0:
            return self.knots[0][1]
        if index == len(speeds):
            return self.knots[-1][1]
        left, right = self.knots[index - 1], self.knots[index]
        if wind_speed == right[0]:
            return right[1]
        fraction = (wind_speed - left[0]) / (right[0] - left[0])
        return left[1] + fraction * (right[1] - left[1])


@dataclass(frozen=True, slots=True)
class PhotovoltaicPowerModel:
    """已标定辐照及温度模型；外部需保证一致计量位置。"""

    p_reference: float
    irradiance_reference: float
    temperature_reference: float
    temperature_coefficient: float
    p_ac_limit: float
    temperature_min: float
    temperature_max: float

    def __post_init__(self) -> None:
        values = (
            self.p_reference,
            self.irradiance_reference,
            self.temperature_reference,
            self.temperature_coefficient,
            self.p_ac_limit,
            self.temperature_min,
            self.temperature_max,
        )
        if (
            not all(math.isfinite(value) for value in values)
            or self.p_reference <= 0
            or self.irradiance_reference <= 0
            or self.p_ac_limit <= 0
            or self.temperature_min >= self.temperature_max
            or not self.temperature_min <= self.temperature_reference <= self.temperature_max
        ):
            raise PowerModelError("invalid photovoltaic calibration")

    def theoretical(self, irradiance: float, module_temperature: float) -> float:
        if (
            not math.isfinite(irradiance)
            or irradiance < 0
            or not math.isfinite(module_temperature)
            or not self.temperature_min <= module_temperature <= self.temperature_max
        ):
            raise PowerModelError("PV input outside validated domain")
        factor = 1 + self.temperature_coefficient * (
            module_temperature - self.temperature_reference
        )
        if factor < 0:
            raise PowerModelError("unphysical negative temperature correction")
        return min(
            self.p_ac_limit,
            max(0.0, self.p_reference * irradiance / self.irradiance_reference * factor),
        )
