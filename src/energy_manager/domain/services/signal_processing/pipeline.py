"""基于有序算子的信号处理管道。

安全有效性门禁及最终 P/Q 联合校核不属于可选算子。
状态隔离和 Reload 状态生命周期由 Application 持有管道实例。
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Protocol

from energy_manager.domain.services.filters import FirstOrderFilter, SignalError


@dataclass(frozen=True, slots=True)
class SignalValue:
    """单一通道同单位的有效标量；保留真实源时标。"""

    value: float
    source_timestamp: float
    unit: str


class SignalOperator(Protocol):
    """不改变时间戳与信号单位的领域算子契约。"""

    def apply(self, sample: SignalValue) -> SignalValue:
        """处理一个有效信号。"""
        ...

    def reset(self) -> None:
        """清空当前实例的历史状态。"""
        ...


class SignalPipeline:
    """按固定顺序执行同维度算子，拒绝非法结果。"""

    def __init__(self, operators: tuple[SignalOperator, ...]) -> None:
        self._operators = operators

    def apply(self, sample: SignalValue) -> SignalValue:
        if (
            not math.isfinite(sample.value)
            or not math.isfinite(sample.source_timestamp)
            or not sample.unit
        ):
            raise SignalError("invalid signal or unit")
        result = sample
        for operator in self._operators:
            next_result = operator.apply(result)
            if (
                next_result.unit != sample.unit
                or next_result.source_timestamp != sample.source_timestamp
                or not math.isfinite(next_result.value)
            ):
                raise SignalError("operator violated signal contract")
            result = next_result
        return result

    def reset(self) -> None:
        for operator in self._operators:
            operator.reset()


class LowPassOperator:
    """一阶低通，重复时标幂等，倒退时标拒绝。"""

    def __init__(self, time_constant_s: float) -> None:
        self._filter = FirstOrderFilter(time_constant_s)
        self._raw: SignalValue | None = None

    def apply(self, sample: SignalValue) -> SignalValue:
        previous = self._filter.state
        if previous is not None and sample.source_timestamp == previous.source_timestamp:
            if (
                self._raw is None
                or sample.value != self._raw.value
                or sample.unit != self._raw.unit
            ):
                raise SignalError("conflicting sample at duplicate timestamp")
            return SignalValue(previous.value, sample.source_timestamp, sample.unit)
        if self._raw is not None and sample.unit != self._raw.unit:
            raise SignalError("low-pass input unit changed")
        result = self._filter.update(sample.value, sample.source_timestamp)
        self._raw = sample
        return SignalValue(result.value, result.source_timestamp, sample.unit)

    def reset(self) -> None:
        self._filter.reset()
        self._raw = None


@dataclass(frozen=True, slots=True)
class SaturationOperator:
    """目标或输出限幅；不负责全场功率平衡证明。"""

    lower: float
    upper: float

    def __post_init__(self) -> None:
        if (
            not all(math.isfinite(v) for v in (self.lower, self.upper))
            or self.lower > self.upper
        ):
            raise SignalError("invalid saturation bounds")

    def apply(self, sample: SignalValue) -> SignalValue:
        return SignalValue(
            min(self.upper, max(self.lower, sample.value)),
            sample.source_timestamp,
            sample.unit,
        )

    def reset(self) -> None:
        return None


class RateLimitOperator:
    """基于有效递增源时标的变化率限制。"""

    def __init__(self, max_rate_per_s: float) -> None:
        if not math.isfinite(max_rate_per_s) or max_rate_per_s <= 0:
            raise SignalError("invalid rate bound")
        self._rate = max_rate_per_s
        self._previous: SignalValue | None = None
        self._last_input: SignalValue | None = None

    def apply(self, sample: SignalValue) -> SignalValue:
        previous = self._previous
        if previous is None:
            self._previous = sample
            self._last_input = sample
            return sample
        elapsed = sample.source_timestamp - previous.source_timestamp
        if elapsed < 0 or sample.unit != previous.unit:
            raise SignalError("backward signal time or unit change")
        if elapsed == 0:
            if (
                self._last_input is None
                or sample.value != self._last_input.value
            ):
                raise SignalError("duplicate timestamp with conflicting value")
            return previous
        allowed = self._rate * elapsed
        if not math.isfinite(allowed):
            raise SignalError("rate calculation overflow")
        value = min(
            previous.value + allowed,
            max(previous.value - allowed, sample.value),
        )
        result = SignalValue(value, sample.source_timestamp, sample.unit)
        self._previous = result
        self._last_input = sample
        return result

    def reset(self) -> None:
        self._previous = None
        self._last_input = None


@dataclass(frozen=True, slots=True)
class DeadbandOperator:
    """相对已校验反馈的死区处理，输出明确的反馈值。"""

    feedback: float
    threshold: float

    def __post_init__(self) -> None:
        if (
            not all(math.isfinite(v) for v in (self.feedback, self.threshold))
            or self.threshold < 0
        ):
            raise SignalError("invalid deadband")

    def apply(self, sample: SignalValue) -> SignalValue:
        output = (
            self.feedback
            if abs(sample.value - self.feedback) <= self.threshold
            else sample.value
        )
        return SignalValue(output, sample.source_timestamp, sample.unit)

    def reset(self) -> None:
        return None

