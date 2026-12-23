"""对已按事件时间排序、固定计量边界的阶跃观测计算方向对称的响应指标。"""

from dataclasses import dataclass, field
from math import isfinite
from statistics import fmean, linear_regression, stdev


@dataclass(frozen=True, slots=True)
class Sample:
    """有序整数时标。质量不满足的信号保留空值。"""

    at: int
    target: float | None
    actual: float | None
    wind: float | None


@dataclass(frozen=True, slots=True)
class StepRule:
    pre_ms: int
    observe_ms: int
    hold_ms: int
    stable_ms: int
    settling_ms: int
    tail_ms: int
    max_gap_ms: int
    step_min: float
    hold_band: float
    noise_band: float
    settling_band: float
    wind_min: float
    wind_max: float
    ti_max: float
    trend_max: float

    def __post_init__(self) -> None:
        times = (
            self.pre_ms,
            self.observe_ms,
            self.hold_ms,
            self.stable_ms,
            self.settling_ms,
            self.tail_ms,
            self.max_gap_ms,
        )
        limits = (
            self.step_min,
            self.hold_band,
            self.noise_band,
            self.settling_band,
            self.wind_min,
            self.wind_max,
            self.ti_max,
            self.trend_max,
        )
        if (
            any(type(t) is not int or t <= 0 for t in times)
            or self.observe_ms <= max(self.hold_ms, self.stable_ms)
            or self.observe_ms < max(self.settling_ms, self.tail_ms)
        ):
            raise ValueError("阶跃时间参数无效")
        if (
            not all(isfinite(v) and v >= 0 for v in limits)
            or not 0 < self.wind_min <= self.wind_max
        ):
            raise ValueError("阶跃阈值无效")


@dataclass(frozen=True, slots=True)
class Response:
    """工程筛选与技术判项分离，缺测时不推断超时。"""

    status: str
    selected: bool = False
    metrics: dict[str, float | None] = field(default_factory=dict)
    failures: frozenset[str] = frozenset()


def wind_statistics(
    samples: list[Sample], ticks_per_ms: int = 1
) -> tuple[float, float, float] | None:
    """风速均值、样本湍流强度及按秒计算的最小二乘斜率。"""
    winds = [s.wind for s in samples if s.wind is not None and isfinite(s.wind)]
    if len(winds) != len(samples) or len(winds) < 2:
        return None
    mean = fmean(winds)
    if mean <= 0:
        return None
    times = [(s.at - samples[0].at) / (1000 * ticks_per_ms) for s in samples]
    if times[1] <= 0 or any(s.at <= samples[i].at for i, s in enumerate(samples[1:])):
        return None
    return mean, stdev(winds) / mean, linear_regression(times, winds).slope


def evaluate_step(
    samples: list[Sample], start: int, rule: StepRule, *, ticks_per_ms: int = 1
) -> Response:
    """从原始触发点验证基线、入选段和观察段，不向后挑选更有利的窗口。"""
    if any(a.at >= b.at for a, b in zip(samples, samples[1:], strict=False)):
        raise ValueError("采样时标必须严格递增")
    left = start - rule.pre_ms * ticks_per_ms
    end = start + rule.observe_ms * ticks_per_ms
    rows = [s for s in samples if left <= s.at <= end]
    if (
        not rows
        or rows[0].at != left
        or rows[-1].at != end
        or any(
            b.at - a.at > rule.max_gap_ms * ticks_per_ms
            for a, b in zip(rows, rows[1:], strict=False)
        )
    ):
        return Response("INCOMPLETE")
    if any(x is None or not isfinite(x) for s in rows for x in (s.actual, s.target)):
        return Response("INCOMPLETE")
    pre = [s for s in rows if s.at < start]
    window = rows[len(pre) :]
    if not pre or not window or window[0].at != start:
        return Response("INCOMPLETE")
    old = fmean(s.target for s in pre if s.target is not None)
    baseline = fmean(s.actual for s in pre if s.actual is not None)
    target = window[0].target
    assert target is not None
    delta = target - baseline
    if abs(target - old) <= rule.step_min:
        return Response("NO_STEP")
    if any(abs(s.target - old) > rule.hold_band for s in pre if s.target is not None):
        return Response("UNSTABLE_BASELINE")
    if (target - old) * delta <= 0:
        return Response("DIRECTION_CONFLICT")
    cutoff = next(
        (
            i
            for i, s in enumerate(window)
            if s.target is not None and abs(s.target - target) > rule.hold_band
        ),
        len(window),
    )
    observed = window[:cutoff]
    complete = cutoff == len(window)
    joint = next(
        (
            i
            for i, s in enumerate(observed)
            if s.at - start > max(rule.stable_ms, rule.hold_ms) * ticks_per_ms
        ),
        None,
    )
    wind = wind_statistics(observed[: joint + 1], ticks_per_ms) if joint is not None else None
    selected = (
        wind is not None
        and rule.wind_min <= wind[0] <= rule.wind_max
        and wind[1] <= rule.ti_max
        and abs(wind[2]) <= rule.trend_max
    )
    values = [((s.at - start) / ticks_per_ms, s.actual) for s in observed if s.actual is not None]
    direction = 1 if delta > 0 else -1
    progress = [(t, direction * (x - baseline)) for t, x in values]
    amp = abs(delta)
    delay = next((t for t, v in progress if v > rule.noise_band), None)
    t10 = next((t for t, v in progress if v >= amp * 0.1), None)
    t90 = next((t for t, v in progress if v >= amp * 0.9), None)
    rise = (t90 - t10) / 1000 if t10 is not None and t90 is not None else None
    entered = None
    settled = None
    previous = 0
    crossings = 0
    for t, x in values:
        if abs(x - target) <= rule.settling_band:
            if entered is None:
                entered = t
            if settled is None and t - entered >= rule.settling_ms:
                settled = entered / 1000
        else:
            entered = None
        if abs(x - target) > rule.noise_band:
            side = 1 if x > target else -1
            crossings += int(previous != 0 and side != previous)
            previous = side
    tail = [x for t, x in values if t >= rule.observe_ms - rule.tail_ms]
    metrics: dict[str, float | None] = {
        "direction": direction,
        "amplitude": amp,
        "delay_s": delay / 1000 if delay is not None else None,
        "rise_time_s": rise,
        "settling_time_s": settled,
        "rate": 0.8 * amp / rise if rise else None,
        "overshoot": max(0.0, max(v for _, v in progress) - amp) / amp if complete else None,
        "steady_error": fmean(tail) - target if complete and tail else None,
        "oscillations": crossings if complete else None,
        "resolution_limited": float(rise == 0),
    }
    if wind is not None:
        metrics.update(wind_mean=wind[0], turbulence=wind[1], wind_trend=wind[2])
    # 失效风速不是无响应证据。保留已测得的响应量，缺项不得按超时判罚。
    if any(s.wind is None or not isfinite(s.wind) for s in observed):
        return Response("INCOMPLETE", False, metrics)
    failures = frozenset(
        k for k in ("delay_s", "rise_time_s", "settling_time_s") if complete and metrics[k] is None
    )
    return Response("COMPLETE" if complete else "TRUNCATED", selected, metrics, failures)
