"""独立信号一阶滤波与频率变化率计算；仅源时标推进状态。"""

from __future__ import annotations

import math
from dataclasses import dataclass


class SignalError(ValueError):
    """信号质量、时标或滤波器配置不满足条件。"""


@dataclass(frozen=True, slots=True)
class FilterResult:
    value: float
    source_timestamp: float


class FirstOrderFilter:
    """一阶低通滤波；重复/回退的时间戳不得重复积分。"""

    def __init__(self, time_constant_s: float) -> None:
        if not math.isfinite(time_constant_s) or time_constant_s < 0:
            raise SignalError("invalid filter time constant")
        self._tau = time_constant_s
        self._state: FilterResult | None = None

    @property
    def state(self) -> FilterResult | None:
        return self._state

    def reset(self) -> None:
        self._state = None

    def update(self, value: float, source_timestamp: float) -> FilterResult:
        if not math.isfinite(value) or not math.isfinite(source_timestamp):
            raise SignalError("invalid filter input")
        previous = self._state
        if previous is not None and source_timestamp <= previous.source_timestamp:
            raise SignalError("non-increasing signal timestamp")
        if previous is None or self._tau == 0:
            result = value
        else:
            elapsed = source_timestamp - previous.source_timestamp
            alpha = elapsed / (self._tau + elapsed)
            result = alpha * value + (1 - alpha) * previous.value
        if not math.isfinite(result):
            raise SignalError("filter numerical overflow")
        self._state = FilterResult(result, source_timestamp)
        return self._state


class FrequencyDerivative:
    """从新鲜频率样本求导，可选对导数独立低通。"""

    def __init__(self, time_constant_s: float) -> None:
        self._filter = FirstOrderFilter(time_constant_s)
        self._last_frequency: FilterResult | None = None

    @property
    def state(self) -> FilterResult | None:
        return self._filter.state

    def reset(self) -> None:
        self._last_frequency = None
        self._filter.reset()

    def update(self, frequency: float, source_timestamp: float) -> FilterResult | None:
        if not math.isfinite(frequency) or not math.isfinite(source_timestamp):
            raise SignalError("invalid frequency sample")
        previous = self._last_frequency
        if previous is not None and source_timestamp <= previous.source_timestamp:
            raise SignalError("non-increasing frequency timestamp")
        self._last_frequency = FilterResult(frequency, source_timestamp)
        if previous is None:
            return None
        elapsed = source_timestamp - previous.source_timestamp
        return self._filter.update(
            (frequency - previous.value) / elapsed, source_timestamp
        )


def within_deadband(target: float, feedback: float, deadband: float) -> bool:
    """死区只影响当前目标计算，不伪造输入样本或改变有效性。"""
    if not all(math.isfinite(x) for x in (target, feedback, deadband)) or deadband < 0:
        raise SignalError("invalid deadband input")
    return abs(target - feedback) <= deadband
