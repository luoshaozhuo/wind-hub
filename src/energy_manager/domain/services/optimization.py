"""连续 P/Q 分配的三种基础 LP/QP 优化目标及确定性求解。

本模块只解线性总量等式和单设备连续区间约束。未定义的成本、
疲劳、多目标、NLP/MILP 或非矩形耦合约束必须由配置校验拒绝。
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum

from energy_manager.domain.services.power_allocation import AllocationUnit


class OptimizationError(ValueError):
    """求解模型、数值或约束无效。"""


class Objective(str, Enum):
    MIN_ABSOLUTE_ADJUSTMENT = "min_absolute_adjustment"
    MIN_SQUARED_ADJUSTMENT = "min_squared_adjustment"
    BALANCED_LOADING = "balanced_loading"


@dataclass(frozen=True, slots=True)
class OptimizationResult:
    values: dict[str, float]
    feasible: float
    residual: float
    objective_value: float
    optimal: bool
    iterations: int
    limitation: str


def _finite(*values: float) -> bool:
    return all(math.isfinite(value) for value in values)


def _weighted_quadratic(
    target: float,
    centers: list[float],
    weights: list[float],
    bounds: list[tuple[float, float]],
    tolerance: float,
    iteration_limit: int,
) -> tuple[list[float], int]:
    """水位法：活动坐标 x_i=clip(c_i+lambda/w_i)。"""
    zero_cost = [i for i, weight in enumerate(weights) if weight == 0]
    positive = [i for i, weight in enumerate(weights) if weight > 0]
    values = [
        min(high, max(low, center)) for center, (low, high) in zip(centers, bounds, strict=True)
    ]
    # 无目标惩罚的设备先吸收偏差，使正权重设备保持最优中心。
    residual = target - math.fsum(values)
    for i in zero_cost:
        low, high = bounds[i]
        change = (
            min(residual, high - values[i]) if residual > 0 else (-min(-residual, values[i] - low))
        )
        values[i] += change
        residual -= change
        if abs(residual) <= tolerance:
            return values, 0
    if not positive:
        if abs(residual) > tolerance:
            raise OptimizationError("zero-cost coordinates cannot satisfy total")
        return values, 0

    assigned = math.fsum(values[i] for i in zero_cost)
    target_pos = target - assigned
    left = min((bounds[i][0] - centers[i]) * weights[i] for i in positive)
    right = max((bounds[i][1] - centers[i]) * weights[i] for i in positive)
    for count in range(1, iteration_limit + 1):
        multiplier = left + (right - left) / 2
        for i in positive:
            low, high = bounds[i]
            values[i] = min(high, max(low, centers[i] + multiplier / weights[i]))
        difference = target_pos - math.fsum(values[i] for i in positive)
        if abs(difference) <= tolerance:
            return values, count
        if difference > 0:
            left = multiplier
        else:
            right = multiplier
    raise OptimizationError("QP did not converge within iteration budget")


def optimize_power(
    requested: float,
    units: tuple[AllocationUnit, ...],
    *,
    fixed_contribution: float,
    objective: Objective,
    weights: tuple[float, ...],
    eta: float | None = None,
    tolerance: float = 1e-6,
    iteration_limit: int = 128,
) -> OptimizationResult:
    """求连续可行分配；功率不可达时优先满足最近可行总量。

    优化权重与设备数严格一一对应。求解失败时不假装优化成功，
    不在此处实施设备级 P/Q 组合校验或 Commander 写入。
    """
    if (
        not _finite(requested, fixed_contribution, tolerance)
        or tolerance <= 0
        or iteration_limit <= 0
        or not isinstance(objective, Objective)
        or len(weights) != len(units)
        or not all(math.isfinite(w) and w >= 0 for w in weights)
        or len({unit.device_id for unit in units}) != len(units)
    ):
        raise OptimizationError("invalid optimization model or input")
    if objective is Objective.BALANCED_LOADING and (eta is None or not math.isfinite(eta)):
        raise OptimizationError("balanced loading requires finite eta")
    if not units:
        return OptimizationResult(
            {}, fixed_contribution, requested - fixed_contribution, 0, True, 0, "NO_UNITS"
        )

    try:
        bounds = [unit.bounds() for unit in units]
    except ValueError as exc:
        raise OptimizationError("invalid device bounds") from exc
    desired = requested - fixed_contribution
    feasible = min(
        math.fsum(high for _, high in bounds),
        max(math.fsum(low for low, _ in bounds), desired),
    )
    bases = [
        min(high, max(low, unit.measured)) for unit, (low, high) in zip(units, bounds, strict=True)
    ]
    if objective is Objective.MIN_ABSOLUTE_ADJUSTMENT:
        # LP 折点解：从基准仅沿要求方向调整，按边际线性成本升序填充。
        values = bases.copy()
        residual = feasible - math.fsum(values)
        for index in sorted(range(len(units)), key=lambda i: (weights[i], units[i].device_id)):
            low, high = bounds[index]
            shift = (
                min(residual, high - values[index])
                if residual > 0
                else (-min(-residual, values[index] - low))
            )
            values[index] += shift
            residual -= shift
            if abs(residual) <= tolerance:
                break
        iterations = 1
        cost = math.fsum(
            weight * abs(value - base)
            for weight, value, base in zip(weights, values, bases, strict=True)
        )
    else:
        if objective is Objective.MIN_SQUARED_ADJUSTMENT:
            centers = bases
            quadratic = list(weights)
        else:
            if eta is None or not math.isfinite(eta):
                raise OptimizationError("balanced loading requires finite eta")
            verified_rated: list[float] = []
            for unit in units:
                rated = unit.rated
                if rated is None or not math.isfinite(rated) or rated <= 0:
                    raise OptimizationError("balanced loading requires verified positive ratings")
                verified_rated.append(rated)
            centers = [eta * value for value in verified_rated]
            quadratic = [
                weight / (value * value)
                for weight, value in zip(weights, verified_rated, strict=True)
            ]
        values, iterations = _weighted_quadratic(
            feasible,
            centers,
            quadratic,
            bounds,
            tolerance,
            iteration_limit,
        )
        cost = math.fsum(
            w * (value - center) ** 2
            for w, value, center in zip(quadratic, values, centers, strict=True)
        )
    actual = math.fsum(values)
    if not all(math.isfinite(x) for x in values) or abs(actual - feasible) > tolerance:
        raise OptimizationError("optimizer returned infeasible values")
    if not _finite(cost):
        raise OptimizationError("optimizer objective overflow")
    if any(not low <= value <= high for value, (low, high) in zip(values, bounds, strict=True)):
        raise OptimizationError("optimizer violated hard device bounds")
    return OptimizationResult(
        values=dict(zip((unit.device_id for unit in units), values, strict=True)),
        feasible=fixed_contribution + feasible,
        residual=requested - fixed_contribution - actual,
        objective_value=cost,
        optimal=True,
        iterations=iterations,
        limitation="CAPACITY_SHORTFALL" if abs(desired - feasible) > tolerance else "",
    )
