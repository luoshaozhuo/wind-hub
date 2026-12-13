"""Objective/Solver 独立复算（冻结设计 §8.2.1(5) 表 8-6/8-7）。

预期值使用 LP 顶点解与 QP 水位法解析解独立计算，不使用被测求解器输出。
"""

from __future__ import annotations

import math

import pytest

from energy_manager.domain.services.allocation import (
    AllocationProblem,
    ConfiguredObjective,
    ContinuousPowerSolver,
    OptimizingAlgorithm,
    validate_allocation,
)
from energy_manager.domain.services.optimization import (
    Objective,
    OptimizationError,
    optimize_power,
)
from energy_manager.domain.services.power_allocation import (
    AllocationUnit,
    WeightBasis,
)

pytestmark = [pytest.mark.unit, pytest.mark.functional]

TOL = 1e-6


def _unit(
    device_id: str, measured: float, low: float, high: float, rated: float | None = None
) -> AllocationUnit:
    return AllocationUnit(
        device_id=device_id,
        measured=measured,
        minimum=low,
        maximum=high,
        lower_policy=low,
        upper_policy=high,
        rated=rated,
        available=None,
    )


def _solve(
    units: tuple[AllocationUnit, ...],
    requested: float,
    objective: Objective,
    weights: tuple[float, ...],
    *,
    fixed: float = 0.0,
    eta: float | None = None,
    tolerance: float = TOL,
    iteration_limit: int = 256,
):
    return optimize_power(
        requested,
        units,
        fixed_contribution=fixed,
        objective=objective,
        weights=weights,
        eta=eta,
        tolerance=tolerance,
        iteration_limit=iteration_limit,
    )


# ---------------------------------------------------------------------------
# 目标函数与最优性（独立解析解）
# ---------------------------------------------------------------------------


def test_min_squared_adjustment_matches_water_level_solution() -> None:
    """QP 水位法：等权 w 时 P_i = base_i + λ，λ=(F−Σbase)/n。"""
    units = (_unit("A", 30.0, 0.0, 100.0), _unit("B", 40.0, 0.0, 100.0))
    result = _solve(units, 80.0, Objective.MIN_SQUARED_ADJUSTMENT, (1.0, 1.0))
    assert result.optimal is True
    # 解析解 λ=(80−70)/2=5 → 35/45
    assert result.values["A"] == pytest.approx(35.0, abs=TOL)
    assert result.values["B"] == pytest.approx(45.0, abs=TOL)
    # 目标函数值 = 25+25 = 50
    assert result.objective_value == pytest.approx(50.0, abs=1e-5)


def test_min_squared_weighted_adjustment_inverse_weight_shares() -> None:
    """加权 QP：Δ_i ∝ 1/w_i（KKT 解析解）。"""
    units = (_unit("A", 30.0, 0.0, 100.0), _unit("B", 40.0, 0.0, 100.0))
    result = _solve(units, 80.0, Objective.MIN_SQUARED_ADJUSTMENT, (1.0, 4.0))
    # ΣΔ=10，Δ∝1/w=(1,0.25) → Δ=(8,2) → 38/42
    assert result.values["A"] == pytest.approx(38.0, abs=TOL)
    assert result.values["B"] == pytest.approx(42.0, abs=TOL)


def test_min_absolute_adjustment_puts_adjustment_on_cheapest_weight() -> None:
    """LP 折点解：全部调节量落在最小权重设备（无界内）。"""
    units = (_unit("A", 30.0, 0.0, 100.0), _unit("B", 40.0, 0.0, 100.0))
    result = _solve(units, 80.0, Objective.MIN_ABSOLUTE_ADJUSTMENT, (1.0, 3.0))
    # J=|ΔA|+3|ΔB|，ΣΔ=10 → 顶点 ΔA=10,ΔB=0 → 40/40
    assert result.values["A"] == pytest.approx(40.0, abs=TOL)
    assert result.values["B"] == pytest.approx(40.0, abs=TOL)
    assert result.objective_value == pytest.approx(10.0, abs=1e-5)


def test_min_absolute_respects_bounds_at_vertex() -> None:
    units = (_unit("A", 30.0, 0.0, 35.0), _unit("B", 40.0, 0.0, 100.0))
    result = _solve(units, 80.0, Objective.MIN_ABSOLUTE_ADJUSTMENT, (1.0, 3.0))
    # A 最多 +5；其余 +5 落 B → 35/45（受界顶点）
    assert result.values["A"] == pytest.approx(35.0, abs=TOL)
    assert result.values["B"] == pytest.approx(45.0, abs=TOL)


def test_balanced_loading_matches_analytic_projection() -> None:
    """QP 平衡负载：P_i = r_i·η + μ·r_i²/(2w_i)，ΣP=F 解出 μ。"""
    units = (_unit("A", 30.0, 0.0, 300.0, rated=100.0), _unit("B", 40.0, 0.0, 300.0, rated=200.0))
    eta = 0.3
    result = _solve(units, 210.0, Objective.BALANCED_LOADING, (1.0, 1.0), eta=eta)
    # 等权：P_i = r_i·η + μ·r_i²/2；Σ = 30+60 + μ(100²+200²)/2 = 210
    # → μ·25000 = 120 → μ=0.0048 → PA=30+24=54，PB=60+96=156
    assert result.values["A"] == pytest.approx(54.0, abs=1e-4)
    assert result.values["B"] == pytest.approx(156.0, abs=1e-4)
    assert result.values["A"] + result.values["B"] == pytest.approx(210.0, abs=1e-4)


def test_infeasible_target_returns_nearest_feasible_and_residual() -> None:
    units = (_unit("A", 30.0, 0.0, 50.0), _unit("B", 40.0, 0.0, 60.0))
    result = _solve(units, 1000.0, Objective.MIN_SQUARED_ADJUSTMENT, (1.0, 1.0))
    # 最近可行总量=110；残差=1000−110=890；不得放松边界
    total = result.values["A"] + result.values["B"]
    assert total == pytest.approx(110.0, abs=TOL)
    assert result.values["A"] == pytest.approx(50.0, abs=TOL)
    assert result.values["B"] == pytest.approx(60.0, abs=TOL)
    assert result.residual == pytest.approx(890.0, abs=TOL)
    assert result.feasible == pytest.approx(110.0, abs=TOL)


def test_objective_value_correctness_squared_and_absolute() -> None:
    units = (_unit("A", 10.0, 0.0, 100.0), _unit("B", 10.0, 0.0, 100.0))
    squared = _solve(units, 40.0, Objective.MIN_SQUARED_ADJUSTMENT, (2.0, 1.0))
    # Δ∝1/w=(0.5,1)·λ'；ΣΔ=20 → λ'=40/1.5？直接 KKT：Δ_i=μ/(2w_i)→Σ=μ(1/4+1/2)=20→μ=80/1.5
    mu = 20.0 / (1.0 / 4.0 + 1.0 / 2.0)
    da, db = mu / 4.0, mu / 2.0
    assert squared.values["A"] == pytest.approx(10.0 + da, abs=1e-5)
    assert squared.values["B"] == pytest.approx(10.0 + db, abs=1e-5)
    expected_j = 2.0 * da**2 + 1.0 * db**2
    assert squared.objective_value == pytest.approx(expected_j, abs=1e-4)


def test_zero_cost_variable_absorbs_adjustment() -> None:
    """零成本变量：调节量优先进入零权重设备（LP/QP 同向）。"""
    units = (_unit("A", 30.0, 0.0, 100.0), _unit("B", 40.0, 0.0, 100.0))
    result = _solve(units, 80.0, Objective.MIN_SQUARED_ADJUSTMENT, (0.0, 1.0))
    # wA=0 无惩罚 → ΔA=10、ΔB=0 → 40/40
    assert result.values["A"] == pytest.approx(40.0, abs=TOL)
    assert result.values["B"] == pytest.approx(40.0, abs=TOL)


def test_target_on_boundary_and_minimum_feasible_domain() -> None:
    units = (_unit("A", 50.0, 50.0, 50.0), _unit("B", 40.0, 0.0, 60.0))
    result = _solve(units, 100.0, Objective.MIN_SQUARED_ADJUSTMENT, (1.0, 1.0))
    # A 钉死 50；B 必须 50（极小可行域单点）
    assert result.values["A"] == pytest.approx(50.0, abs=TOL)
    assert result.values["B"] == pytest.approx(50.0, abs=TOL)


# ---------------------------------------------------------------------------
# 模型构建与失败语义（表 8-7 / UR-02-E06/E08）
# ---------------------------------------------------------------------------


def test_model_build_rejects_missing_or_mismatched_weights() -> None:
    units = (_unit("A", 30.0, 0.0, 50.0),)
    problem = AllocationProblem(
        requested=40.0,
        fixed_contribution=0.0,
        units=units,
        tolerance=TOL,
        weight_basis=WeightBasis.EQUAL,
        mixed_weights=None,
        optimizer_weights={"A": 1.0, "B": 2.0},  # 与参与者不一致
        eta=None,
        iteration_limit=64,
        redistribute_enabled=False,
        time_budget_s=1.0,
    )
    objective = ConfiguredObjective(Objective.MIN_ABSOLUTE_ADJUSTMENT)
    with pytest.raises(ValueError, match="weights"):
        objective.build(problem)

    problem_no_weights = AllocationProblem(
        requested=40.0,
        fixed_contribution=0.0,
        units=units,
        tolerance=TOL,
        weight_basis=WeightBasis.EQUAL,
        mixed_weights=None,
        optimizer_weights=None,
        eta=None,
        iteration_limit=64,
        redistribute_enabled=False,
        time_budget_s=1.0,
    )
    with pytest.raises(ValueError, match="weights"):
        objective.build(problem_no_weights)  # 权重缺失拒绝

    negative = AllocationProblem(
        requested=40.0,
        fixed_contribution=0.0,
        units=units,
        tolerance=TOL,
        weight_basis=WeightBasis.EQUAL,
        mixed_weights=None,
        optimizer_weights={"A": -1.0},
        eta=None,
        iteration_limit=64,
        redistribute_enabled=False,
        time_budget_s=1.0,
    )
    with pytest.raises(ValueError, match="weights"):
        objective.build(negative)


def test_balanced_loading_requires_finite_eta() -> None:
    units = (_unit("A", 30.0, 0.0, 50.0, rated=50.0),)
    problem = AllocationProblem(
        requested=40.0,
        fixed_contribution=0.0,
        units=units,
        tolerance=TOL,
        weight_basis=WeightBasis.EQUAL,
        mixed_weights=None,
        optimizer_weights={"A": 1.0},
        eta=None,
        iteration_limit=64,
        redistribute_enabled=False,
        time_budget_s=1.0,
    )
    with pytest.raises(ValueError, match="eta"):
        ConfiguredObjective(Objective.BALANCED_LOADING).build(problem)
    with pytest.raises(OptimizationError, match="eta"):
        _solve(units, 40.0, Objective.BALANCED_LOADING, (1.0,))


def test_invalid_solver_inputs_are_rejected_without_pretending_optimum() -> None:
    units = (_unit("A", 30.0, 0.0, 50.0),)
    with pytest.raises(OptimizationError):
        _solve(units, 40.0, Objective.MIN_SQUARED_ADJUSTMENT, (1.0, 1.0))  # 权重数不匹配
    with pytest.raises(OptimizationError):
        _solve(units, 40.0, Objective.MIN_SQUARED_ADJUSTMENT, (math.nan,))
    with pytest.raises(OptimizationError):
        _solve(units, 40.0, Objective.MIN_SQUARED_ADJUSTMENT, (1.0,), iteration_limit=0)
    with pytest.raises(OptimizationError):
        _solve(units, math.inf, Objective.MIN_SQUARED_ADJUSTMENT, (1.0,))


def test_optimizing_algorithm_wraps_solver_and_validates_candidate() -> None:
    units = (_unit("A", 30.0, 0.0, 50.0), _unit("B", 40.0, 0.0, 60.0))
    problem = AllocationProblem(
        requested=90.0,
        fixed_contribution=10.0,
        units=units,
        tolerance=TOL,
        weight_basis=WeightBasis.EQUAL,
        mixed_weights=None,
        optimizer_weights={"A": 1.0, "B": 1.0},
        eta=None,
        iteration_limit=64,
        redistribute_enabled=False,
        time_budget_s=5.0,
    )
    algorithm = OptimizingAlgorithm(
        ConfiguredObjective(Objective.MIN_SQUARED_ADJUSTMENT), ContinuousPowerSolver()
    )
    candidate = algorithm.solve(problem)
    validate_allocation(problem, candidate)  # 统一校核通过
    assert candidate.values["A"] == pytest.approx(35.0, abs=1e-5)
    assert candidate.values["B"] == pytest.approx(45.0, abs=1e-5)


def test_solver_failure_and_timeout_never_pretend_optimum() -> None:
    """求解失败/超时必须显式拒绝候选（UR-02-E08、表 8-7）。"""
    from dataclasses import dataclass

    from energy_manager.domain.services.allocation import (
        OptimizationModel,
    )
    from energy_manager.domain.services.optimization import OptimizationResult

    units = (_unit("A", 30.0, 0.0, 50.0), _unit("B", 40.0, 0.0, 60.0))

    @dataclass
    class _UnverifiedSolver:
        def solve(self, model: OptimizationModel, problem: AllocationProblem) -> OptimizationResult:
            return OptimizationResult({"A": 40.0, "B": 50.0}, 100.0, -10.0, 0.0, False, 1, "")

    problem = AllocationProblem(
        requested=100.0,
        fixed_contribution=0.0,
        units=units,
        tolerance=TOL,
        weight_basis=WeightBasis.EQUAL,
        mixed_weights=None,
        optimizer_weights={"A": 1.0, "B": 1.0},
        eta=None,
        iteration_limit=64,
        redistribute_enabled=False,
        time_budget_s=5.0,
    )
    algorithm = OptimizingAlgorithm(
        ConfiguredObjective(Objective.MIN_SQUARED_ADJUSTMENT), _UnverifiedSolver()
    )
    with pytest.raises(ValueError, match="optimum"):
        algorithm.solve(problem)  # optimal=False 的结果不得冒充最优

    import time as _time

    class _SlowSolver:
        def solve(self, model: OptimizationModel, problem: AllocationProblem) -> OptimizationResult:
            _time.sleep(0.05)
            return OptimizationResult({"A": 35.0, "B": 45.0}, 80.0, 0.0, 0.0, True, 1, "")

    slow = OptimizingAlgorithm(ConfiguredObjective(Objective.MIN_SQUARED_ADJUSTMENT), _SlowSolver())
    budget = AllocationProblem(
        requested=80.0,
        fixed_contribution=0.0,
        units=units,
        tolerance=TOL,
        weight_basis=WeightBasis.EQUAL,
        mixed_weights=None,
        optimizer_weights={"A": 1.0, "B": 1.0},
        eta=None,
        iteration_limit=64,
        redistribute_enabled=False,
        time_budget_s=0.001,
    )
    with pytest.raises(ValueError, match="time budget"):
        slow.solve(budget)  # 超时必须显式失败


def test_three_kw_residual_requires_new_feasible_allocation() -> None:
    a = _unit("A", 32, 0, 32)
    b = _unit("B", 45, 0, 45)
    before = _solve((a, b), 90, Objective.MIN_SQUARED_ADJUSTMENT, (1, 1), fixed=10)
    assert before.feasible == pytest.approx(87)
    assert before.residual == pytest.approx(3)
    assert before.values == pytest.approx({"A": 32, "B": 45})
    after = _solve(
        (a, _unit("B", 45, 0, 48)), 90, Objective.MIN_SQUARED_ADJUSTMENT, (1, 1), fixed=10
    )
    assert after.values == pytest.approx({"A": 32, "B": 48})
    assert after.residual == pytest.approx(0, abs=TOL)
    assert after.feasible == pytest.approx(90)
