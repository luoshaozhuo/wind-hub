"""PFR 目标层兼容处理：可选偏置与一/十分钟变化量约束。

这些是目标形成过程的可选算法，不代替设备 P-Q 可行域及变化率约束。
无模型参数、无可信事件基准或时间回退时不得偷偷启用。
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass
from enum import Enum


class PfrTargetError(ValueError):
    """PFR 目标偏置或变化量模型输入不合法。"""


class BiasKind(str, Enum):
    NONE = "none"
    ADD = "add"
    MULTIPLY = "multiply"


@dataclass(frozen=True, slots=True)
class PfrBias:
    kind: BiasKind
    value: float = 0.0

    def apply(self, target: float) -> float:
        if not math.isfinite(target) or not math.isfinite(self.value):
            raise PfrTargetError("invalid PFR bias input")
        if self.kind is BiasKind.NONE:
            if self.value != 0:
                raise PfrTargetError("disabled PFR bias must have zero value")
            return target
        if self.kind is BiasKind.ADD:
            result = target + self.value
        elif self.kind is BiasKind.MULTIPLY:
            result = target * self.value
        else:
            raise PfrTargetError("unknown PFR bias kind")
        if not math.isfinite(result):
            raise PfrTargetError("PFR bias overflow")
        return result


@dataclass(frozen=True, slots=True)
class PfrRateLimits:
    up_1m: float
    down_1m: float
    up_10m: float
    down_10m: float
    min_sample_interval_s: float

    def __post_init__(self) -> None:
        if not all(
            math.isfinite(v) and v >= 0
            for v in (self.up_1m, self.down_1m, self.up_10m, self.down_10m)
        ):
            raise PfrTargetError("invalid PFR target variation limits")
        if not math.isfinite(self.min_sample_interval_s) or self.min_sample_interval_s <= 0:
            raise PfrTargetError("invalid PFR target sample interval")


class PfrRateLimiter:
    """以 UTC 源时标比较已接受目标，不因轮询重复累计同一变化量。"""

    def __init__(self, limits: PfrRateLimits) -> None:
        self._limits = limits
        self._history: deque[tuple[float, float]] = deque()
        self._last_input: float | None = None

    def initialize(self, *, baseline: float, source_timestamp: float) -> None:
        if not math.isfinite(baseline) or not math.isfinite(source_timestamp):
            raise PfrTargetError("PFR rate limiter requires trusted event baseline")
        self._history.clear()
        self._history.append((source_timestamp, baseline))
        self._last_input = baseline

    def apply(self, *, target: float, source_timestamp: float) -> float:
        if (
            not self._history
            or not math.isfinite(target)
            or not math.isfinite(source_timestamp)
        ):
            raise PfrTargetError("invalid PFR rate-limit state or target")
        last_time, last_target = self._history[-1]
        # 同一源样本以原始目标判重，限幅后的输出只用于后续变化量计算。
        if source_timestamp == last_time and target == self._last_input:
            return last_target
        if source_timestamp - last_time < self._limits.min_sample_interval_s:
            raise PfrTargetError("duplicate, backward or too-frequent PFR target")
        while len(self._history) > 1 and source_timestamp - self._history[1][0] > 600:
            self._history.popleft()
        lower, upper = -math.inf, math.inf
        for timestamp, value in self._history:
            elapsed = source_timestamp - timestamp
            if 0 <= elapsed <= 600:
                lower = max(lower, value - self._limits.down_10m)
                upper = min(upper, value + self._limits.up_10m)
            if 0 <= elapsed <= 60:
                lower = max(lower, value - self._limits.down_1m)
                upper = min(upper, value + self._limits.up_1m)
        if lower > upper:
            raise PfrTargetError("conflicting PFR target variation limits")
        result = min(upper, max(lower, target))
        if not math.isfinite(result):
            raise PfrTargetError("PFR rate limiter overflow")
        self._last_input = target
        self._history.append((source_timestamp, result))
        return result
