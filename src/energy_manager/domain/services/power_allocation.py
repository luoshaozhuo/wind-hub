"""有功及无功连续区间分配；不负责设备授权或 Commander 下发。"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum


class AllocationError(ValueError):
    """输入非法、能力区间冲突或不支持的分配配置。"""


class AllocationStrategy(str, Enum):
    """冻结设计第 8.2 节支持的非优化分配方式。"""

    EQUAL_POWER = "equal_power"
    EQUAL_INCREMENT = "equal_increment"
    PROPORTIONAL_POWER = "proportional_power"
    PROPORTIONAL_INCREMENT = "proportional_increment"
    PRIORITY = "priority"


class WeightBasis(str, Enum):
    """比例权重来源；余量随本轮调节方向变化。"""

    EQUAL = "equal"
    RATED = "rated"
    AVAILABLE = "available"
    HEADROOM = "headroom"
    MIXED = "mixed"


@dataclass(frozen=True, slots=True)
class AllocationUnit:
    """同一 P 或 Q 通道的可信、连续可行设备快照。"""

    device_id: str
    measured: float
    minimum: float
    maximum: float
    lower_policy: float
    upper_policy: float
    rated: float | None
    available: float | None
    priority_up: int = 0
    priority_down: int = 0

    def bounds(self) -> tuple[float, float]:
        values = (
            self.measured,
            self.minimum,
            self.maximum,
            self.lower_policy,
            self.upper_policy,
        )
        if not self.device_id or not all(math.isfinite(v) for v in values):
            raise AllocationError("device identity and all allocation inputs must be valid")
        if self.minimum > self.maximum or self.lower_policy > self.upper_policy:
            raise AllocationError(f"{self.device_id}: invalid physical or policy bounds")
        if any(
            value is not None and (not math.isfinite(value) or value < 0)
            for value in (self.rated, self.available)
        ):
            raise AllocationError(f"{self.device_id}: invalid optional capacity")
        low = max(self.minimum, self.lower_policy)
        high = min(self.maximum, self.upper_policy)
        if low > high:
            raise AllocationError(f"{self.device_id}: empty feasible interval")
        return low, high


@dataclass(frozen=True, slots=True)
class AllocationResult:
    """分配结果、原始需求缺额及运行时诊断；不宣称设备实际到达目标。"""

    setpoints: dict[str, float]
    requested: float
    feasible: float
    unmet: float
    weight_fallback: bool


def _finite(value: float, field: str) -> None:
    if not math.isfinite(value):
        raise AllocationError(f"{field} must be finite")


def _project(value: float, lower: float, upper: float) -> float:
    return min(upper, max(lower, value))


def _weights(
    units: tuple[AllocationUnit, ...],
    bases: list[float],
    bounds: list[tuple[float, float]],
    basis: WeightBasis,
    direction: int,
    mixed_weights: Mapping[WeightBasis, float] | None,
) -> list[float]:
    if basis is WeightBasis.MIXED:
        if not mixed_weights or not math.isclose(
            math.fsum(mixed_weights.values()), 1.0, abs_tol=1e-9
        ):
            raise AllocationError("mixed weights must sum to one")
        if any(
            key is WeightBasis.MIXED or not math.isfinite(alpha) or alpha < 0
            for key, alpha in mixed_weights.items()
        ):
            raise AllocationError("invalid mixed weight coefficient")
        result = [0.0] * len(units)
        for key, alpha in mixed_weights.items():
            if alpha == 0:
                continue
            component = _weights(units, bases, bounds, key, direction, None)
            total = math.fsum(component)
            if total <= 0:
                raise AllocationError("mixed weight component has zero denominator")
            for i, value in enumerate(component):
                result[i] += alpha * value / total
        return result
    if basis is WeightBasis.EQUAL:
        return [1.0] * len(units)
    if basis is WeightBasis.RATED:
        rated: list[float] = []
        for unit in units:
            if unit.rated is None:
                raise AllocationError("rated weighting requires verified rated capacity")
            rated.append(unit.rated)
        return rated
    if basis is WeightBasis.AVAILABLE:
        available: list[float] = []
        for unit in units:
            if unit.available is None:
                raise AllocationError("available weighting requires verified available capacity")
            available.append(unit.available)
        return available
    if basis is WeightBasis.HEADROOM:
        return [
            max(0.0, upper - base if direction >= 0 else base - lower)
            for base, (lower, upper) in zip(bases, bounds, strict=True)
        ]
    raise AllocationError("unsupported weight basis")


def _bounded_preference(
    target: float,
    offsets: list[float],
    weights: list[float],
    bounds: list[tuple[float, float]],
    tolerance: float,
) -> list[float]:
    """用单调二分求有界等权/比例解，优先保持设计中的分配偏好。"""
    if not any(weight > 0 for weight in weights):
        raise AllocationError("positive allocation weights required")

    # 仅一个参与者时，可行目标本身就是唯一解，二分容差会产生虚假缺额。
    if len(bounds) == 1:
        return [_project(target, *bounds[0])]

    def evaluate(multiplier: float) -> list[float]:
        return [
            _project(offset + multiplier * weight, low, high)
            for offset, weight, (low, high) in zip(offsets, weights, bounds, strict=True)
        ]

    active = [
        (low - offset) / weight
        for offset, weight, (low, _) in zip(offsets, weights, bounds, strict=True)
        if weight > 0
    ]
    upper = [
        (high - offset) / weight
        for offset, weight, (_, high) in zip(offsets, weights, bounds, strict=True)
        if weight > 0
    ]
    left, right = min(active), max(upper)
    answer = evaluate((left + right) / 2)
    for _ in range(100):
        multiplier = left + (right - left) / 2
        answer = evaluate(multiplier)
        total = math.fsum(answer)
        if abs(total - target) <= tolerance:
            break
        if total < target:
            left = multiplier
        else:
            right = multiplier
    return answer


def allocate_power(
    requested: float,
    units: tuple[AllocationUnit, ...],
    *,
    fixed_contribution: float,
    strategy: AllocationStrategy,
    weight_basis: WeightBasis = WeightBasis.EQUAL,
    tolerance: float = 1e-7,
    redistribute_enabled: bool = False,
    mixed_weights: Mapping[WeightBasis, float] | None = None,
) -> AllocationResult:
    """分配单通道绝对功率目标；固定/只读设备贡献由调用方验证后提供。

    Args:
        requested: 电厂目标功率，已统一到单机计量位置。
        units: 本轮具备控制权、有效状态及联合可行区间的参与设备。
        fixed_contribution: 非参与设备的可信预计功率之和。
        strategy: 已明确启用的非优化分配算法。
        weight_basis: 比例模式的权重定义。
        tolerance: 数值收敛判据，不放松设备物理边界。

    Raises:
        AllocationError: 输入无效、设备重复或区间不可行。
    """
    _finite(requested, "requested")
    _finite(fixed_contribution, "fixed_contribution")
    _finite(tolerance, "tolerance")
    if tolerance <= 0:
        raise AllocationError("tolerance must be positive")
    if not isinstance(strategy, AllocationStrategy):
        raise AllocationError("unsupported strategy")
    if not isinstance(weight_basis, WeightBasis):
        raise AllocationError("unsupported weight basis")
    if len({unit.device_id for unit in units}) != len(units):
        raise AllocationError("duplicate device identity")
    if not units:
        return AllocationResult(
            {}, requested, fixed_contribution, requested - fixed_contribution, False
        )

    bounds = [unit.bounds() for unit in units]
    bases = [
        _project(unit.measured, low, high) for unit, (low, high) in zip(units, bounds, strict=True)
    ]
    to_allocate = requested - fixed_contribution
    feasible = _project(
        to_allocate,
        math.fsum(low for low, _ in bounds),
        math.fsum(high for _, high in bounds),
    )
    delta = feasible - math.fsum(bases)
    direction = 1 if delta >= 0 else -1
    fallback = False
    if strategy is AllocationStrategy.PROPORTIONAL_POWER and (
        weight_basis is WeightBasis.HEADROOM
        or (
            weight_basis is WeightBasis.MIXED
            and mixed_weights is not None
            and mixed_weights.get(WeightBasis.HEADROOM, 0) > 0
        )
    ):
        raise AllocationError("headroom weight only supports incremental allocation")
    if abs(delta) <= tolerance and not redistribute_enabled:
        return AllocationResult(
            dict(zip((u.device_id for u in units), bases, strict=True)),
            requested,
            fixed_contribution + math.fsum(bases),
            requested - fixed_contribution - math.fsum(bases),
            False,
        )

    if strategy is AllocationStrategy.PRIORITY:
        values = bases.copy()
        order = sorted(
            range(len(units)),
            key=lambda i: (
                units[i].priority_up if direction >= 0 else units[i].priority_down,
                units[i].device_id,
            ),
        )
        remaining = delta
        for i in order:
            low, high = bounds[i]
            change = (
                min(remaining, high - values[i])
                if remaining > 0
                else (-min(-remaining, values[i] - low))
            )
            values[i] += change
            remaining -= change
            if abs(remaining) <= tolerance:
                break
    else:
        incremental = strategy in {
            AllocationStrategy.EQUAL_INCREMENT,
            AllocationStrategy.PROPORTIONAL_INCREMENT,
        }
        proportional = strategy in {
            AllocationStrategy.PROPORTIONAL_POWER,
            AllocationStrategy.PROPORTIONAL_INCREMENT,
        }
        offsets = bases if incremental else [0.0] * len(units)
        weights = _weights(
            units,
            bases,
            bounds,
            weight_basis if proportional else WeightBasis.EQUAL,
            direction,
            mixed_weights,
        )
        if proportional:
            # 零权重设备按偏好保持在可行偏移值；若其余设备无法承载目标，
            # 才以当前方向余量降级，不能留下虚假的未分配容量。
            fixed = math.fsum(
                _project(offset, low, high)
                for offset, weight, (low, high) in zip(offsets, weights, bounds, strict=True)
                if weight == 0
            )
            accessible_min = fixed + math.fsum(
                low for weight, (low, _) in zip(weights, bounds, strict=True) if weight > 0
            )
            accessible_max = fixed + math.fsum(
                high for weight, (_, high) in zip(weights, bounds, strict=True) if weight > 0
            )
            if not any(w > 0 for w in weights) or not (
                accessible_min - tolerance <= feasible <= accessible_max + tolerance
            ):
                weights = _weights(units, bases, bounds, WeightBasis.HEADROOM, direction, None)
                fallback = True
        if fallback and not any(weight > 0 for weight in weights):
            # 无剩余调节量意味着当前基准即为可行目标，不执行零权重除法。
            if abs(feasible - math.fsum(bases)) > tolerance:
                raise AllocationError("no weighted capacity to reach target")
            values = bases.copy()
        else:
            values = _bounded_preference(feasible, offsets, weights, bounds, tolerance)

    residual = feasible - math.fsum(values)
    if abs(residual) > tolerance:
        # 只修复数值求解残差；不能扩大边界或编造不足的设备能力。
        for i, (low, high) in enumerate(bounds):
            capacity = high - values[i] if residual > 0 else values[i] - low
            shift = math.copysign(min(abs(residual), capacity), residual)
            values[i] += shift
            residual -= shift
            if abs(residual) <= tolerance:
                break
    if abs(residual) > tolerance:
        raise AllocationError("allocation algorithm did not converge")
    # At a saturated feasible extreme the exact interval endpoints are the
    # unique feasible answer; do not leak bisection roundoff as a false limit.
    if feasible == math.fsum(high for _, high in bounds):
        values = [high for _, high in bounds]
    elif feasible == math.fsum(low for low, _ in bounds):
        values = [low for low, _ in bounds]
    return AllocationResult(
        setpoints={unit.device_id: value for unit, value in zip(units, values, strict=True)},
        requested=requested,
        feasible=fixed_contribution + feasible,
        unmet=requested - fixed_contribution - math.fsum(values),
        weight_fallback=fallback,
    )
