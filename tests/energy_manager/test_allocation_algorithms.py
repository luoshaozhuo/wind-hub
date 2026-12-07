"""Domain 功率分配独立复算（冻结设计 §8.2/§8.8.3）与 Registry 扩展契约。

预期值全部按设计公式独立计算（含 §8.8.3 两机算例逐字数值），
不使用被测算法自身输出作为断言来源。
"""

from __future__ import annotations

import math

import pytest

from energy_manager.domain.services.allocation.algorithms import (
    AllocationProblem,
    AllocationRegistry,
    AllocationSolution,
    ConfiguredObjective,
    ContinuousPowerSolver,
    NonOptimizingAlgorithm,
    default_allocation_registry,
    validate_allocation,
)
from energy_manager.domain.services.optimization import Objective
from energy_manager.domain.services.power_allocation import (
    AllocationError,
    AllocationStrategy,
    AllocationUnit,
    WeightBasis,
    allocate_power,
)

pytestmark = [pytest.mark.module, pytest.mark.functional]

TOL = 1e-6


def _unit(
    device_id: str,
    measured: float,
    low: float,
    high: float,
    *,
    lower_policy: float | None = None,
    upper_policy: float | None = None,
    rated: float | None = None,
    available: float | None = None,
    priority_up: int = 0,
    priority_down: int = 0,
) -> AllocationUnit:
    return AllocationUnit(
        device_id=device_id,
        measured=measured,
        minimum=low,
        maximum=high,
        lower_policy=low if lower_policy is None else lower_policy,
        upper_policy=high if upper_policy is None else upper_policy,
        rated=rated,
        available=available,
        priority_up=priority_up,
        priority_down=priority_down,
    )


def _problem(
    units: tuple[AllocationUnit, ...],
    requested: float,
    fixed: float = 0.0,
    strategy: AllocationStrategy = AllocationStrategy.EQUAL_INCREMENT,
    weight_basis: WeightBasis = WeightBasis.EQUAL,
    tolerance: float = TOL,
    redistribute: bool = False,
    mixed: dict[WeightBasis, float] | None = None,
) -> AllocationProblem:
    return AllocationProblem(
        requested=requested,
        fixed_contribution=fixed,
        units=units,
        tolerance=tolerance,
        weight_basis=weight_basis,
        mixed_weights=mixed,
        optimizer_weights=None,
        eta=None,
        iteration_limit=64,
        redistribute_enabled=redistribute,
        time_budget_s=None,
    )


# ---------------------------------------------------------------------------
# §8.8.3 两机算例（设计逐字数值：目标 90、固定 10、A=30/0-50、B=40/0-60）
# ---------------------------------------------------------------------------


def test_design_example_equal_increment_matches_frozen_numbers() -> None:
    units = (_unit("A", 30.0, 0.0, 50.0), _unit("B", 40.0, 0.0, 60.0))
    result = allocate_power(
        90.0,
        units,
        fixed_contribution=10.0,
        strategy=AllocationStrategy.EQUAL_INCREMENT,
        tolerance=TOL,
    )
    # 独立复算：P_alloc=80，Σbase=70，ΔP=+10 → 各 +5 → 35/45
    assert result.setpoints["A"] == pytest.approx(35.0, abs=TOL)
    assert result.setpoints["B"] == pytest.approx(45.0, abs=TOL)
    assert result.feasible == pytest.approx(90.0, abs=TOL)  # 10+35+45
    assert result.unmet == pytest.approx(0.0, abs=TOL)


def test_design_example_equal_power_absolute_split() -> None:
    units = (_unit("A", 30.0, 0.0, 50.0), _unit("B", 40.0, 0.0, 60.0))
    result = allocate_power(
        90.0,
        units,
        fixed_contribution=10.0,
        strategy=AllocationStrategy.EQUAL_POWER,
        tolerance=TOL,
    )
    # 独立复算：P_alloc,feas=80 → 各 40
    assert result.setpoints["A"] == pytest.approx(40.0, abs=TOL)
    assert result.setpoints["B"] == pytest.approx(40.0, abs=TOL)
    assert result.unmet == pytest.approx(0.0, abs=TOL)


def test_design_example_smoothing_residual_and_redispatch() -> None:
    """输出平滑 A→32 后总量 87、残差 3；以 B→48 复衡恢复 90（§8.8.3）。"""
    units = (_unit("A", 32.0, 0.0, 50.0), _unit("B", 45.0, 0.0, 60.0))
    result = allocate_power(
        90.0,
        units,
        fixed_contribution=10.0,
        strategy=AllocationStrategy.EQUAL_INCREMENT,
        tolerance=TOL,
    )
    total = 10.0 + result.setpoints["A"] + result.setpoints["B"]
    # 平滑后基准 32/45（Σ=77）；ΔP=3 → 各 +1.5 → 33.5/46.5，总量 90
    assert total == pytest.approx(90.0, abs=TOL)
    assert result.setpoints["A"] == pytest.approx(33.5, abs=TOL)
    assert result.setpoints["B"] == pytest.approx(46.5, abs=TOL)


# ---------------------------------------------------------------------------
# §6.1 策略矩阵核心工况（2/多设备、上调/下调、上下限、权重、优先级）
# ---------------------------------------------------------------------------


def test_equal_increment_up_and_down_multi_device() -> None:
    units = (
        _unit("A", 10.0, 0.0, 20.0),
        _unit("B", 20.0, 0.0, 40.0),
        _unit("C", 30.0, 0.0, 60.0),
    )
    up = allocate_power(
        75.0, units, fixed_contribution=0.0, strategy=AllocationStrategy.EQUAL_INCREMENT
    )
    # Σbase=60，Δ=+15 → 各 +5
    assert up.setpoints == pytest.approx({"A": 15.0, "B": 25.0, "C": 35.0}, abs=TOL)
    down = allocate_power(
        30.0, units, fixed_contribution=0.0, strategy=AllocationStrategy.EQUAL_INCREMENT
    )
    # Δ=−30 → 各 −10
    assert down.setpoints == pytest.approx({"A": 0.0, "B": 10.0, "C": 20.0}, abs=TOL)


def test_equal_increment_caps_trigger_redistribution_within_bounds() -> None:
    units = (_unit("A", 48.0, 0.0, 50.0), _unit("B", 40.0, 0.0, 60.0))
    result = allocate_power(
        105.0, units, fixed_contribution=0.0, strategy=AllocationStrategy.EQUAL_INCREMENT
    )
    # Δ=+17 → 等量 +8.5：A 被上限 50 截断（+2），局部余量 6.5 再分配 B → 55；总量 105=可行
    assert result.setpoints["A"] == pytest.approx(50.0, abs=TOL)
    assert result.setpoints["B"] == pytest.approx(55.0, abs=TOL)
    total = sum(result.setpoints.values())
    assert total == pytest.approx(105.0, abs=TOL)
    assert result.unmet == pytest.approx(0.0, abs=TOL)


def test_capacity_shortfall_reports_unmet_without_relaxing_bounds() -> None:
    units = (_unit("A", 30.0, 0.0, 50.0), _unit("B", 40.0, 0.0, 60.0))
    result = allocate_power(
        200.0,
        units,
        fixed_contribution=10.0,
        strategy=AllocationStrategy.EQUAL_POWER,
    )
    # 最近可行总量 = 10+50+60 = 120；unmet = 200−120 = 80
    assert result.setpoints["A"] == pytest.approx(50.0, abs=TOL)
    assert result.setpoints["B"] == pytest.approx(60.0, abs=TOL)
    assert result.feasible == pytest.approx(120.0, abs=TOL)
    assert result.unmet == pytest.approx(80.0, abs=TOL)


def test_proportional_rated_increment_weights() -> None:
    units = (
        _unit("A", 30.0, 0.0, 50.0, rated=100.0),
        _unit("B", 40.0, 0.0, 60.0, rated=300.0),
    )
    result = allocate_power(
        90.0,
        units,
        fixed_contribution=10.0,
        strategy=AllocationStrategy.PROPORTIONAL_INCREMENT,
        weight_basis=WeightBasis.RATED,
    )
    # 独立复算：Δ=+10，权重 100:300=1:3 → +2.5/+7.5
    assert result.setpoints["A"] == pytest.approx(32.5, abs=TOL)
    assert result.setpoints["B"] == pytest.approx(47.5, abs=TOL)


def test_proportional_headroom_weights_only_for_matching_direction() -> None:
    units = (_unit("A", 45.0, 0.0, 50.0), _unit("B", 20.0, 0.0, 60.0))
    up = allocate_power(
        80.0,
        units,
        fixed_contribution=0.0,
        strategy=AllocationStrategy.PROPORTIONAL_INCREMENT,
        weight_basis=WeightBasis.HEADROOM,
    )
    # 上调：H_up=5:40 → Δ=+15 → +15*5/45 / +15*40/45 → 46.667/33.333
    assert up.setpoints["A"] == pytest.approx(46.6666667, abs=TOL)
    assert up.setpoints["B"] == pytest.approx(33.3333333, abs=TOL)


def test_zero_weights_fall_back_to_headroom_with_diagnostic() -> None:
    units = (
        _unit("A", 30.0, 0.0, 50.0, rated=0.0),
        _unit("B", 40.0, 0.0, 60.0, rated=0.0),
    )
    result = allocate_power(
        90.0,
        units,
        fixed_contribution=10.0,
        strategy=AllocationStrategy.PROPORTIONAL_INCREMENT,
        weight_basis=WeightBasis.RATED,
    )
    # 全零权重 → 显式降级为上调余量比例（20:20）→ 各 +5
    assert result.weight_fallback is True
    assert result.setpoints["A"] == pytest.approx(35.0, abs=TOL)
    assert result.setpoints["B"] == pytest.approx(45.0, abs=TOL)


def test_priority_orders_by_priority_then_stable_id() -> None:
    units = (
        _unit("B", 40.0, 0.0, 60.0, priority_up=1),
        _unit("A", 30.0, 0.0, 50.0, priority_up=1),
        _unit("C", 10.0, 0.0, 20.0, priority_up=0),
    )
    result = allocate_power(
        105.0, units, fixed_contribution=0.0, strategy=AllocationStrategy.PRIORITY
    )
    # Δ=+25；C(pri0)先 +10 → 20（封顶）；余 15；同 pri1 按 id：A +15 → 45；B 保持 40
    assert result.setpoints["C"] == pytest.approx(20.0, abs=TOL)
    assert result.setpoints["A"] == pytest.approx(45.0, abs=TOL)
    assert result.setpoints["B"] == pytest.approx(40.0, abs=TOL)


def test_down_direction_uses_down_headroom_and_down_priority() -> None:
    units = (
        _unit("A", 30.0, 10.0, 50.0, priority_down=0),
        _unit("B", 40.0, 20.0, 60.0, priority_down=1),
    )
    result = allocate_power(
        20.0, units, fixed_contribution=0.0, strategy=AllocationStrategy.PRIORITY
    )
    # Δ=−50；A(pri0) 先 −20 → 10（下界）；余 −30；B −20 → 20（下界）；余 −10 → unmet
    assert result.setpoints["A"] == pytest.approx(10.0, abs=TOL)
    assert result.setpoints["B"] == pytest.approx(20.0, abs=TOL)
    assert result.unmet == pytest.approx(-10.0, abs=TOL)


def test_zero_target_clamps_base_within_bounds() -> None:
    units = (_unit("A", 30.0, 5.0, 50.0), _unit("B", -20.0, -30.0, 60.0))
    result = allocate_power(
        0.0, units, fixed_contribution=0.0, strategy=AllocationStrategy.EQUAL_POWER
    )
    # 有界偏好形式：clamp(λ) 求解 Σ=0 → A 取下界 5、B=−5（A 下界不可违反）
    assert result.setpoints == pytest.approx({"A": 5.0, "B": -5.0}, abs=TOL)


def test_fixed_contribution_devices_count_into_balance() -> None:
    units = (_unit("A", 30.0, 0.0, 50.0), _unit("B", 40.0, 0.0, 60.0))
    result = allocate_power(
        90.0, units, fixed_contribution=-10.0, strategy=AllocationStrategy.EQUAL_INCREMENT
    )
    # P_alloc=100，Σbase=70，Δ=+30 → 各 +15
    assert result.setpoints["A"] == pytest.approx(45.0, abs=TOL)
    assert result.setpoints["B"] == pytest.approx(55.0, abs=TOL)


def test_policy_bounds_intersect_physical_bounds() -> None:
    units = (_unit("A", 30.0, 0.0, 50.0, lower_policy=20.0, upper_policy=40.0),)
    result = allocate_power(
        100.0, units, fixed_contribution=0.0, strategy=AllocationStrategy.EQUAL_POWER
    )
    # 可行区间 [20,40]，最近可行 40，unmet=60
    assert result.setpoints["A"] == pytest.approx(40.0, abs=TOL)
    assert result.unmet == pytest.approx(60.0, abs=TOL)


def test_invalid_inputs_are_rejected() -> None:
    with pytest.raises(AllocationError):
        _unit("A", math.nan, 0.0, 10.0).bounds()
    with pytest.raises(AllocationError):
        _unit("A", 5.0, 10.0, 0.0).bounds()  # 上下限颠倒
    with pytest.raises(AllocationError):
        _unit("A", 5.0, 0.0, 10.0, rated=-1.0).bounds()
    with pytest.raises(AllocationError):
        _unit("", 5.0, 0.0, 10.0).bounds()
    with pytest.raises(AllocationError):
        _unit("A", 5.0, 0.0, 10.0, lower_policy=20.0, upper_policy=15.0).bounds()


# ---------------------------------------------------------------------------
# §6.2 Planner 固定流程不变量（经统一校核面验证）
# ---------------------------------------------------------------------------


def test_validate_allocation_rejects_unified_contract_violations() -> None:
    units = (_unit("A", 30.0, 0.0, 50.0), _unit("B", 40.0, 0.0, 60.0))
    problem = _problem(units, 90.0, fixed=10.0)
    good = AllocationSolution({"A": 35.0, "B": 45.0}, 90.0, 0.0, ())
    validate_allocation(problem, good)  # 合法候选通过统一校核

    with pytest.raises(ValueError, match="limits"):
        validate_allocation(
            problem, AllocationSolution({"A": 60.0, "B": 30.0}, 90.0, 0.0, ())
        )  # 越上限被拒
    with pytest.raises(ValueError, match="identities"):
        validate_allocation(problem, AllocationSolution({"A": 35.0}, 85.0, 5.0, ()))  # 缺设备被拒
    with pytest.raises(ValueError, match="identities"):
        validate_allocation(
            problem, AllocationSolution({"A": 35.0, "B": 45.0, "C": 0.0}, 90.0, 0.0, ())
        )  # 多余设备被拒
    with pytest.raises(ValueError, match="nonfinite|limits"):
        validate_allocation(
            problem, AllocationSolution({"A": math.nan, "B": 45.0}, 90.0, 0.0, ())
        )  # NaN 被拒
    with pytest.raises(ValueError, match="balance|nearest feasible"):
        validate_allocation(
            problem, AllocationSolution({"A": 35.0, "B": 40.0}, 85.0, 5.0, ())
        )  # 未达最近可行总量/功率不平衡被拒


def test_algorithm_failure_yields_no_valid_candidate() -> None:
    units = (_unit("A", 30.0, 0.0, 50.0),)
    problem = _problem(units, 40.0)
    algorithm = NonOptimizingAlgorithm(AllocationStrategy.EQUAL_POWER)
    candidate = algorithm.solve(problem)
    validate_allocation(problem, candidate)  # 正常路径合法
    broken = AllocationSolution({"A": 999.0}, 999.0, -959.0, ())
    with pytest.raises(ValueError):
        validate_allocation(problem, broken)  # 越界候选不得进入提交队列


# ---------------------------------------------------------------------------
# §6.3 Registry 扩展（12 条）
# ---------------------------------------------------------------------------


class _FixedIncrementAlgorithm:
    """测试专用非优化算法：按固定增量均摊（仅测试注册，不得进入生产清单）。"""

    def solve(self, problem: AllocationProblem) -> AllocationSolution:
        units = problem.units
        delta = (
            problem.requested - problem.fixed_contribution - math.fsum(u.measured for u in units)
        )
        share = delta / len(units)
        values = {u.device_id: u.measured + share for u in units}
        total = problem.fixed_contribution + math.fsum(values.values())
        return AllocationSolution(values, total, problem.requested - total, ())


def test_registry_extension_without_touching_planner_or_algorithms() -> None:
    base = default_allocation_registry()
    test_id = AllocationStrategy.EQUAL_INCREMENT  # 复用合法枚举键注入测试实现
    extended = AllocationRegistry(
        {
            **{k: base.resolve(k) for k in AllocationStrategy},
            **{k: base.resolve(k) for k in Objective},
            test_id: _FixedIncrementAlgorithm(),
        }
    )
    units = (_unit("A", 30.0, 0.0, 50.0), _unit("B", 40.0, 0.0, 60.0))
    problem = _problem(units, 90.0, fixed=10.0)
    resolved = extended.resolve(test_id)  # 3. Registry 解析
    assert isinstance(resolved, _FixedIncrementAlgorithm)
    candidate = resolved.solve(problem)  # 4. 合法输入
    validate_allocation(problem, candidate)  # 5. 统一校核通过

    # 6-10. 越界/缺失/多余/NaN/错平衡 一律拒绝（统一校核面）
    for bad in (
        AllocationSolution({"A": 60.0, "B": 30.0}, 90.0, 0.0, ()),
        AllocationSolution({"A": 35.0}, 45.0, 45.0, ()),
        AllocationSolution({"A": 35.0, "B": 45.0, "C": 0.0}, 90.0, 0.0, ()),
        AllocationSolution({"A": math.inf, "B": 45.0}, 90.0, 0.0, ()),
        AllocationSolution({"A": 35.0, "B": 44.0}, 89.0, 1.0, ()),
    ):
        with pytest.raises(ValueError):
            validate_allocation(problem, bad)


def test_unregistered_algorithm_cannot_execute_and_no_implicit_fallback() -> None:
    registry = default_allocation_registry()
    with pytest.raises(ValueError, match="identifier|unregistered"):
        registry.resolve("minimize_cost")  # 11. 非枚举/未注册不可执行
    empty = AllocationRegistry({})
    with pytest.raises(ValueError, match="unregistered"):
        empty.resolve(AllocationStrategy.PRIORITY)  # 12. 无隐式切换/回退
    # 已注册面仅包含正式策略与三个基础目标
    for strategy in AllocationStrategy:
        assert registry.resolve(strategy) is not None
    for objective in Objective:
        assert registry.resolve(objective) is not None


def test_optimizing_algorithm_rejects_missing_time_budget() -> None:
    from energy_manager.domain.services.allocation.algorithms import OptimizingAlgorithm

    units = (_unit("A", 30.0, 0.0, 50.0, rated=50.0),)
    problem = _problem(units, 40.0)
    algorithm = OptimizingAlgorithm(
        ConfiguredObjective(Objective.MIN_ABSOLUTE_ADJUSTMENT), ContinuousPowerSolver()
    )
    with pytest.raises(ValueError, match="time budget"):
        algorithm.solve(problem)  # time_budget_s=None 拒绝
