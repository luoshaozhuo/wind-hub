"""Direct/P/PI/PID 控制律：状态按控制模式及通道独立持有。"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum


class ControllerError(ValueError):
    """控制器参数、时标或输入不符合生效契约。"""


class Law(str, Enum):
    DIRECT = "direct"
    P = "p"
    PI = "pi"
    PID = "pid"


@dataclass(frozen=True, slots=True)
class ControllerParameters:
    kp: float
    ki: float = 0.0
    kd: float = 0.0
    output_lower: float | None = None
    output_upper: float | None = None
    derivative_filter_time_s: float = 0.0
    anti_windup_policy: str = "clamp"

    def __post_init__(self) -> None:
        values = (self.kp, self.ki, self.kd, self.derivative_filter_time_s)
        if not all(math.isfinite(v) and v >= 0 for v in values):
            raise ControllerError("controller coefficients must be finite and nonnegative")
        if self.anti_windup_policy not in {"clamp", "conditional"}:
            raise ControllerError("unsupported anti-windup policy")
        for value in (self.output_lower, self.output_upper):
            if value is not None and not math.isfinite(value):
                raise ControllerError("controller output bound must be finite")
        if (
            self.output_lower is not None
            and self.output_upper is not None
            and self.output_lower > self.output_upper
        ):
            raise ControllerError("controller output range is empty")


@dataclass(frozen=True, slots=True)
class ControllerSample:
    target: float
    feedback: float
    sampled_at_s: float


@dataclass(frozen=True, slots=True)
class ControllerOutput:
    value: float
    error: float
    integral: float
    derivative: float
    saturated: bool


class StatefulController:
    """绝对目标控制律；在模式切换或样本失效时显式 reset。

    状态仅属于一个模式与一个通道；禁止在无有效新采样时推进积分。
    """

    def __init__(self, law: Law, parameters: ControllerParameters) -> None:
        self._law = law
        self._params = parameters
        self.reset()

    def reset(self) -> None:
        self._integral = 0.0
        self._derivative = 0.0
        self._last_feedback: float | None = None
        self._last_sample_at: float | None = None

    def update(self, sample: ControllerSample) -> ControllerOutput:
        if not isinstance(self._law, Law) or not all(
            math.isfinite(v) for v in (sample.target, sample.feedback, sample.sampled_at_s)
        ):
            raise ControllerError("invalid controller sample or law")
        last = self._last_sample_at
        # 同一测量允许重算新目标，但不推进积分、微分或抗饱和状态。
        repeated = last is not None and sample.sampled_at_s == last
        if last is not None and (
            sample.sampled_at_s < last or (repeated and sample.feedback != self._last_feedback)
        ):
            raise ControllerError("controller sampling timestamp is not increasing")
        delta = sample.sampled_at_s - last if last is not None and not repeated else None
        error = sample.target - sample.feedback
        if not math.isfinite(error):
            raise ControllerError("nonfinite controller tracking error")
        p = self._params
        derivative = self._derivative
        integral = self._integral
        was_saturated = False
        if self._law is Law.DIRECT:
            raw = sample.target
        elif self._law is Law.P:
            raw = sample.feedback + p.kp * error
        else:
            if delta is not None and self._last_feedback is not None:
                measured_slope = -(sample.feedback - self._last_feedback) / delta
                if p.derivative_filter_time_s:
                    alpha = delta / (p.derivative_filter_time_s + delta)
                    derivative += alpha * (measured_slope - derivative)
                else:
                    derivative = measured_slope
                proposed_integral = integral + error * delta
            else:
                proposed_integral = integral
            d_term = p.kd * derivative if self._law is Law.PID else 0.0
            raw = sample.feedback + p.kp * error + p.ki * proposed_integral + d_term
            if not math.isfinite(raw) or not math.isfinite(proposed_integral):
                raise ControllerError("controller numerical overflow")
            bounded = _clamp(raw, p.output_lower, p.output_upper)
            was_saturated = bounded != raw
            if not repeated and p.ki > 0 and bounded != raw:
                if p.anti_windup_policy == "clamp":
                    # 输出反算，积分修正到本轮真正可达到的控制边界。
                    proposed_integral = (bounded - sample.feedback - p.kp * error - d_term) / p.ki
                    raw = bounded
                else:
                    # 条件积分：误差继续把输出推向饱和边界时冻结。
                    upper_block = p.output_upper is not None and raw > p.output_upper and error > 0
                    lower_block = p.output_lower is not None and raw < p.output_lower and error < 0
                    if upper_block or lower_block:
                        proposed_integral = integral
                        raw = sample.feedback + p.kp * error + p.ki * integral + d_term
            integral = proposed_integral
        if not math.isfinite(raw) or not math.isfinite(integral) or not math.isfinite(derivative):
            raise ControllerError("controller numerical overflow")
        value = _clamp(raw, p.output_lower, p.output_upper)
        # 先计算完整候选，确认合法后才更新状态。
        self._integral = integral
        self._derivative = derivative
        self._last_feedback = sample.feedback
        self._last_sample_at = sample.sampled_at_s
        return ControllerOutput(value, error, integral, derivative, was_saturated or value != raw)


def _clamp(value: float, lower: float | None, upper: float | None) -> float:
    if lower is not None:
        value = max(lower, value)
    if upper is not None:
        value = min(upper, value)
    return value
