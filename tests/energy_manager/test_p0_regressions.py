"""P0 生产缺陷独立复测：权重投影、Optional 容量安全、优化数值边界。

全部预期值由冻结设计公式独立推导（§8.2/§8.8.3），经完整
`AllocationPlanner.plan()` 链路验证，不以被测代码输出为预期。
"""

from __future__ import annotations

import math
from dataclasses import replace

import pytest

from energy_manager.application.services.control_cycle import AllocationCandidate
from energy_manager.application.services.joint_candidate import JointSafetyError, OutputPipeline
from energy_manager.application.use_cases.control_input import ControlInputManager
from energy_manager.domain.entities.device import (
    DeviceDefinition,
    DeviceState,
)
from energy_manager.domain.services.allocation import (
    validate_allocation,
)
from energy_manager.domain.services.allocation_planner import (
    AllocationPlanner,
    AllocationSettings,
    ChannelPlan,
    PlannedDevice,
    PlanningError,
)
from energy_manager.domain.services.optimization import (
    Objective,
    OptimizationError,
    optimize_power,
)
from energy_manager.domain.services.power_allocation import (
    AllocationError,
    AllocationStrategy,
    AllocationUnit,
    WeightBasis,
    allocate_power,
)
from energy_manager.domain.value_objects.device import (
    CapabilityKind,
    CapabilityPolicy,
    DeviceCapability,
    DispatchPolicy,
    Interval,
    Sample,
)

pytestmark = [pytest.mark.unit, pytest.mark.functional]

NOW = 10.0
TOL = 1e-6


# ---------------------------------------------------------------------------
# 夹具：符合冻结语义的真实 DeviceState（权威 device_type、GOOD 新鲜样本）
# ---------------------------------------------------------------------------


def _definition(
    device_id: str,
    *,
    p_lo: float = 0.0,
    p_hi: float = 50.0,
    policy: str = "participate",
    rated: float | None = None,
    is_sample: bool = False,
    p_fixed: float | None = None,
    device_type: str = "TURBINE",
    priority_up: int = 0,
) -> DeviceDefinition:
    return DeviceDefinition(
        device_id=device_id,
        device_type=device_type,
        model_id="m1",
        capability=DeviceCapability(
            kind=CapabilityKind.GUARANTEED_RECTANGLE,
            p_physical=Interval(p_lo, p_hi),
            q_physical=Interval(-10.0, 10.0),
        ),
        capability_policy=CapabilityPolicy.GUARANTEED_RECTANGLE,
        dispatch_p=DispatchPolicy(policy),
        dispatch_q=DispatchPolicy.READ_ONLY,
        p_lo=p_lo,
        p_hi=p_hi,
        q_lo=-10.0,
        q_hi=10.0,
        is_sample=is_sample,
        p_rated=rated,
        p_fixed_set=p_fixed,
        priority_p_up=priority_up,
    )


def _state(
    definition: DeviceDefinition,
    *,
    measured: float = 20.0,
    owner: str = "ENERGY_MANAGER",
    with_measurement: bool = True,
    p_avail: float | None = None,
    bounds: Interval | None = None,
) -> DeviceState:
    signals = {
        "is_fault": Sample(False, NOW - 1.0, "GOOD", 30.0),
        "is_maintenance": Sample(False, NOW - 1.0, "GOOD", 30.0),
        "is_grid_connected": Sample(True, NOW - 1.0, "GOOD", 30.0),
        "is_test": Sample(False, NOW - 1.0, "GOOD", 30.0),
        "local_state_rep": Sample("REMOTE", NOW - 1.0, "GOOD", 30.0),
        "p_enabled": Sample(True, NOW - 1.0, "GOOD", 30.0),
        "p_external": Sample(False, NOW - 1.0, "GOOD", 30.0),
    }
    if with_measurement:
        signals["p_meas"] = Sample(measured, NOW - 1.0, "GOOD", 30.0)
    if p_avail is not None:
        signals["p_avail"] = Sample(p_avail, NOW - 1.0, "GOOD", 30.0)
    return DeviceState(
        definition=definition,
        signals=signals,
        state_revision=1,
        state_timestamp=NOW,
        p_bounds=bounds if bounds is not None else Interval(0.0, 50.0),
        q_bounds=None,
        owner_p=owner,
        owner_q="READ_ONLY",
    )


def _settings(
    *,
    strategy: AllocationStrategy | Objective = Objective.MIN_SQUARED_ADJUSTMENT,
    weights: dict[str, float] | None = None,
    weight_basis: WeightBasis = WeightBasis.EQUAL,
    eta: float | None = None,
    time_budget_s: float | None = 5.0,
) -> AllocationSettings:
    return AllocationSettings(
        strategy=strategy,
        tolerance=1e-7,
        weight_basis=weight_basis,
        optimizer_weights=weights,
        eta=eta,
        iteration_limit=128,
        time_budget_s=time_budget_s,
    )


# ---------------------------------------------------------------------------
# §5 P0-01：权重与参与设备一致性（完整 plan() 链路）
# ---------------------------------------------------------------------------


def test_p0_w02_w03_partial_participation_filters_weights_and_keeps_contribution() -> None:
    """主算例：A(20,w1)、B(30,w2) 参与，C(10,w3) 只读——独立解 P_A=P_B=40。"""
    states = (
        _state(_definition("A", p_hi=50.0), measured=20.0, p_avail=40.0),
        _state(_definition("B", p_hi=60.0), measured=30.0, p_avail=50.0),
        _state(_definition("C", policy="read_only"), measured=10.0),
    )
    plan = AllocationPlanner().plan(
        channel="p",
        requested=90.0,
        states=states,
        now=NOW,
        settings=_settings(weights={"A": 1.0, "B": 2.0, "C": 3.0}),
    )
    # 独立复算：min (P_A−20)²+2(P_B−30)² s.t. P_A+P_B=80 → P_A=P_B=40
    assert plan.setpoints() == pytest.approx({"A": 40.0, "B": 40.0}, abs=1e-5)
    assert plan.feasible == pytest.approx(90.0, abs=1e-5)  # 10(固定)+40+40
    assert plan.unmet == pytest.approx(0.0, abs=1e-5)
    by_id = {item.device_id: item for item in plan.devices}
    assert by_id["C"].participating is False
    assert by_id["C"].expected_contribution == pytest.approx(10.0, abs=TOL)  # 只读贴实测


def test_p0_w01_all_devices_participate() -> None:
    states = (
        _state(_definition("A"), measured=20.0, p_avail=40.0),
        _state(_definition("B", p_hi=60.0), measured=30.0, p_avail=50.0),
    )
    plan = AllocationPlanner().plan(
        channel="p",
        requested=80.0,
        states=states,
        now=NOW,
        settings=_settings(weights={"A": 1.0, "B": 1.0}),
    )
    assert [item.allocation_bounds for item in plan.devices] == [(0.0, 50.0), (0.0, 50.0)]
    # 等权水位法：Σbase=50，λ=(80−50)/2=15 → 35/45
    assert plan.setpoints() == pytest.approx({"A": 35.0, "B": 45.0}, abs=1e-5)


def test_p0_w04_fault_device_excluded_but_contribution_preserved() -> None:
    """故障设备（失去控制权）不参与远程分配，但可信实测贡献不得清零。"""
    states = (
        _state(_definition("A"), measured=20.0, p_avail=40.0),
        _state(_definition("B", p_hi=60.0), measured=30.0, p_avail=50.0),
        _state(_definition("F"), measured=12.0, owner="MAINTENANCE"),
    )
    plan = AllocationPlanner().plan(
        channel="p",
        requested=90.0,
        states=states,
        now=NOW,
        settings=_settings(weights={"A": 1.0, "B": 1.0, "F": 1.0}),
    )
    by_id = {item.device_id: item for item in plan.devices}
    assert by_id["F"].participating is False
    assert by_id["F"].expected_contribution == pytest.approx(12.0, abs=TOL)
    assert sum(plan.setpoints().values()) + 12.0 == pytest.approx(plan.feasible, abs=1e-5)


def test_p0_w04b_untrusted_fault_contribution_is_rejected_not_zeroed() -> None:
    states = (
        _state(_definition("A"), measured=20.0, p_avail=40.0),
        _state(_definition("F"), measured=12.0, owner="MAINTENANCE", with_measurement=False),
    )
    with pytest.raises(PlanningError, match="untrusted"):
        AllocationPlanner().plan(
            channel="p",
            requested=60.0,
            states=states,
            now=NOW,
            settings=_settings(weights={"A": 1.0, "F": 1.0}),
        )  # 无可信贡献不得默认为零


def test_p0_w05_local_control_device_gets_no_remote_dispatch() -> None:
    states = (
        _state(_definition("A"), measured=20.0, p_avail=40.0),
        _state(_definition("L", p_hi=60.0), measured=30.0, owner="LOCAL"),
    )
    plan = AllocationPlanner().plan(
        channel="p",
        requested=60.0,
        states=states,
        now=NOW,
        settings=_settings(weights={"A": 1.0, "L": 1.0}),
    )
    by_id = {item.device_id: item for item in plan.devices}
    assert by_id["L"].setpoint is None  # 就地设备不允许远程下发
    assert by_id["L"].reason == "NO_CONTROL_AUTHORIZATION"
    assert by_id["L"].expected_contribution == pytest.approx(30.0, abs=TOL)


def test_p0_w06_zero_participants_reports_fixed_contribution_and_unmet() -> None:
    states = (
        _state(_definition("R1", policy="read_only"), measured=15.0),
        _state(_definition("R2", policy="read_only"), measured=5.0),
    )
    plan = AllocationPlanner().plan(
        channel="p",
        requested=90.0,
        states=states,
        now=NOW,
        settings=_settings(weights={"R1": 1.0, "R2": 1.0}),
    )
    assert plan.setpoints() == {}
    assert plan.feasible == pytest.approx(20.0, abs=TOL)
    assert plan.unmet == pytest.approx(70.0, abs=TOL)  # 90−20，不得伪报达标


def test_p0_w07_missing_participant_weight_rejected() -> None:
    states = (
        _state(_definition("A"), measured=20.0, p_avail=40.0),
        _state(_definition("B", p_hi=60.0), measured=30.0, p_avail=50.0),
    )
    with pytest.raises(PlanningError, match="missing participating devices"):
        AllocationPlanner().plan(
            channel="p",
            requested=80.0,
            states=states,
            now=NOW,
            settings=_settings(weights={"A": 1.0}),  # 缺 B
        )


def test_p0_w08_unknown_device_weight_rejected() -> None:
    states = (_state(_definition("A"), measured=20.0, p_avail=40.0),)
    with pytest.raises(PlanningError, match="unknown devices"):
        AllocationPlanner().plan(
            channel="p",
            requested=40.0,
            states=states,
            now=NOW,
            settings=_settings(weights={"A": 1.0, "GHOST": 2.0}),
        )


def test_p0_w09_weight_order_does_not_change_result() -> None:
    states = (
        _state(_definition("A"), measured=20.0, p_avail=40.0),
        _state(_definition("B", p_hi=60.0), measured=30.0, p_avail=50.0),
    )
    first = AllocationPlanner().plan(
        channel="p",
        requested=80.0,
        states=states,
        now=NOW,
        settings=_settings(weights={"A": 1.0, "B": 2.0}),
    )
    second = AllocationPlanner().plan(
        channel="p",
        requested=80.0,
        states=states,
        now=NOW,
        settings=_settings(weights={"B": 2.0, "A": 1.0}),
    )
    assert first.setpoints() == second.setpoints()


def test_p0_w10_zero_weight_follows_objective_semantics() -> None:
    states = (
        _state(_definition("A"), measured=20.0, p_avail=40.0),
        _state(_definition("B", p_hi=60.0), measured=30.0, p_avail=50.0),
    )
    plan = AllocationPlanner().plan(
        channel="p",
        requested=80.0,
        states=states,
        now=NOW,
        settings=_settings(weights={"A": 0.0, "B": 1.0}),
    )
    # min 0·(P_A−20)²+1·(P_B−30)² s.t. 和为 80 → 调节量全部进零成本 A：40/40？
    # KKT：Δ_A=λ/0… 零权重变量无惩罚 → 解在使 B 不动的顶点：P_A=50（上限）,P_B=30
    values = plan.setpoints()
    assert values["B"] == pytest.approx(30.0, abs=1e-5)  # 有代价设备保持基准
    assert values["A"] == pytest.approx(50.0, abs=1e-5)  # 零成本吸收调节
    assert sum(values.values()) == pytest.approx(80.0, abs=1e-5)


@pytest.mark.parametrize("bad", [-1.0, math.nan, math.inf])
def test_p0_w11_w12_invalid_weights_rejected(bad: float) -> None:
    states = (_state(_definition("A"), measured=20.0, p_avail=40.0),)
    with pytest.raises(ValueError):
        AllocationPlanner().plan(
            channel="p",
            requested=40.0,
            states=states,
            now=NOW,
            settings=_settings(weights={"A": bad}),
        )


def test_p0_w13_duplicate_device_identity_rejected() -> None:
    dup = _state(_definition("A"), measured=20.0, p_avail=40.0)
    with pytest.raises(PlanningError, match="duplicate"):
        AllocationPlanner().plan(
            channel="p",
            requested=40.0,
            states=(dup, dup),
            now=NOW,
            settings=_settings(weights={"A": 1.0}),
        )


def test_p0_w14_optimizer_timeout_yields_no_valid_candidate() -> None:
    states = (_state(_definition("A"), measured=20.0, p_avail=40.0),)
    with pytest.raises(ValueError, match="verification failed") as caught:
        AllocationPlanner().plan(
            channel="p",
            requested=40.0,
            states=states,
            now=NOW,
            settings=_settings(weights={"A": 1.0}, time_budget_s=1e-9),
        )
    # 通用包装必须保留原因链：超时语义不得被静默吞没
    assert caught.value.__cause__ is not None
    assert "time budget" in str(caught.value.__cause__)


def test_p0_w15_unconserved_candidate_rejected_by_unified_validation() -> None:
    states = (_state(_definition("A"), measured=20.0, p_avail=40.0),)
    plan = AllocationPlanner().plan(
        channel="p",
        requested=40.0,
        states=states,
        now=NOW,
        settings=_settings(weights={"A": 1.0}),
    )
    problem_unit = AllocationUnit(
        device_id="A",
        measured=20.0,
        minimum=0.0,
        maximum=50.0,
        lower_policy=0.0,
        upper_policy=50.0,
        rated=None,
        available=None,
    )
    from energy_manager.domain.services.allocation import AllocationProblem, AllocationSolution

    problem = AllocationProblem(
        requested=40.0,
        fixed_contribution=0.0,
        units=(problem_unit,),
        tolerance=1e-7,
        weight_basis=WeightBasis.EQUAL,
        mixed_weights=None,
        optimizer_weights={"A": 1.0},
        eta=None,
        iteration_limit=16,
        redistribute_enabled=False,
        time_budget_s=5.0,
    )
    with pytest.raises(ValueError):
        validate_allocation(
            problem,
            AllocationSolution({"A": plan.setpoints()["A"] + 5.0}, 45.0, -5.0, ()),
        )  # 篡改总量不守恒必须被统一校核拒绝


# ---------------------------------------------------------------------------
# §6 P0-02：Optional 数值安全（None/0/负/NaN/Inf/极大）
# ---------------------------------------------------------------------------


def _unit(
    dev: str, *, rated: float | None = None, available: float | None = None
) -> AllocationUnit:
    return AllocationUnit(
        device_id=dev,
        measured=10.0,
        minimum=0.0,
        maximum=50.0,
        lower_policy=0.0,
        upper_policy=50.0,
        rated=rated,
        available=available,
    )


def test_p0_rated_basis_requires_verified_rated_capacity() -> None:
    units = (_unit("A", rated=100.0), _unit("B"))  # B 缺额定
    with pytest.raises(AllocationError, match="rated"):
        allocate_power(
            80.0,
            units,
            fixed_contribution=0.0,
            strategy=AllocationStrategy.PROPORTIONAL_POWER,
            weight_basis=WeightBasis.RATED,
        )  # 不得把 None 转零参与归一化


def test_p0_available_basis_requires_verified_available_capacity() -> None:
    units = (_unit("A", available=100.0), _unit("B"))
    with pytest.raises(AllocationError, match="available"):
        allocate_power(
            80.0,
            units,
            fixed_contribution=0.0,
            strategy=AllocationStrategy.PROPORTIONAL_POWER,
            weight_basis=WeightBasis.AVAILABLE,
        )


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
def test_p0_nonfinite_capacity_rejected_at_boundary(bad: float) -> None:
    with pytest.raises(AllocationError):
        _unit("A", rated=bad).bounds()
    with pytest.raises(AllocationError):
        _unit("B", available=bad).bounds()


def test_p0_balanced_loading_rejects_unverified_ratings_without_cast() -> None:
    units = (_unit("A", rated=None),)
    with pytest.raises(OptimizationError, match="ratings"):
        optimize_power(
            20.0,
            units,
            fixed_contribution=0.0,
            objective=Objective.BALANCED_LOADING,
            weights=(1.0,),
            eta=0.5,
        )
    units_nan = (
        AllocationUnit(
            device_id="A",
            measured=10.0,
            minimum=0.0,
            maximum=50.0,
            lower_policy=0.0,
            upper_policy=50.0,
            rated=math.nan,
            available=None,
        ),
    )
    with pytest.raises((OptimizationError, ValueError)):
        optimize_power(
            20.0,
            units_nan,
            fixed_contribution=0.0,
            objective=Objective.BALANCED_LOADING,
            weights=(1.0,),
            eta=0.5,
        )


@pytest.mark.parametrize("eta", [None, math.nan, math.inf, -math.inf])
def test_p0_balanced_loading_rejects_invalid_eta(eta: float | None) -> None:
    units = (_unit("A", rated=100.0),)
    with pytest.raises(OptimizationError, match="eta"):
        optimize_power(
            20.0,
            units,
            fixed_contribution=0.0,
            objective=Objective.BALANCED_LOADING,
            weights=(1.0,),
            eta=eta,
        )


def test_p0_balanced_loading_rejects_nonpositive_rating() -> None:
    units = (
        AllocationUnit(
            device_id="A",
            measured=10.0,
            minimum=0.0,
            maximum=50.0,
            lower_policy=0.0,
            upper_policy=50.0,
            rated=0.0,
            available=None,
        ),
    )
    with pytest.raises(OptimizationError, match="ratings"):
        optimize_power(
            20.0,
            units,
            fixed_contribution=0.0,
            objective=Objective.BALANCED_LOADING,
            weights=(1.0,),
            eta=0.5,
        )


def test_p0_no_unexpected_type_error_from_optional_inputs() -> None:
    """非法容量不得逃逸为 TypeError/产生 NaN 结果。"""
    units = (_unit("A", rated=1e308, available=1e308), _unit("B", rated=1e-300, available=1e-300))
    result = allocate_power(
        50.0,
        units,
        fixed_contribution=0.0,
        strategy=AllocationStrategy.PROPORTIONAL_POWER,
        weight_basis=WeightBasis.RATED,
    )
    assert all(math.isfinite(v) for v in result.setpoints.values())


# ---------------------------------------------------------------------------
# §7 P0-03：优化数值边界（零参与/饱和/极端比例/迭代上限/平衡校核）
# ---------------------------------------------------------------------------


def test_p0_optimize_zero_participants_returns_fixed_contribution() -> None:
    result = optimize_power(
        90.0,
        (),
        fixed_contribution=10.0,
        objective=Objective.MIN_SQUARED_ADJUSTMENT,
        weights=(),
    )
    assert result.values == {}
    assert result.feasible == pytest.approx(10.0, abs=TOL)
    assert result.residual == pytest.approx(80.0, abs=TOL)
    assert result.optimal is True


def test_p0_optimize_saturation_and_shortfall_stay_within_bounds() -> None:
    units = (
        AllocationUnit("A", 45.0, 0.0, 50.0, 0.0, 50.0, 50.0, None),
        AllocationUnit("B", 40.0, 0.0, 60.0, 0.0, 60.0, 60.0, None),
    )
    result = optimize_power(
        200.0,
        units,
        fixed_contribution=0.0,
        objective=Objective.MIN_ABSOLUTE_ADJUSTMENT,
        weights=(1.0, 1.0),
    )
    assert result.values["A"] == pytest.approx(50.0, abs=1e-5)  # 饱和封顶
    assert result.values["B"] == pytest.approx(60.0, abs=1e-5)
    assert result.residual == pytest.approx(90.0, abs=1e-5)  # 200−110


def test_p0_optimize_extreme_weight_ratio_remains_conserved() -> None:
    units = (
        AllocationUnit("A", 20.0, 0.0, 100.0, 0.0, 100.0, None, None),
        AllocationUnit("B", 20.0, 0.0, 100.0, 0.0, 100.0, None, None),
    )
    result = optimize_power(
        60.0,
        units,
        fixed_contribution=0.0,
        objective=Objective.MIN_SQUARED_ADJUSTMENT,
        weights=(1e-9, 1.0),
    )
    total = result.values["A"] + result.values["B"]
    assert total == pytest.approx(60.0, abs=1e-5)  # 极端比例仍守恒
    assert result.values["A"] >= 20.0  # 极小成本吸收调节


def test_p0_optimize_iteration_limit_one_still_conserved_or_rejected() -> None:
    units = (AllocationUnit("A", 20.0, 0.0, 100.0, 0.0, 100.0, None, None),)
    try:
        result = optimize_power(
            40.0,
            units,
            fixed_contribution=0.0,
            objective=Objective.MIN_SQUARED_ADJUSTMENT,
            weights=(1.0,),
            iteration_limit=1,
        )
    except OptimizationError:
        return  # 迭代上限不足必须显式失败，不得输出未验证候选
    assert result.optimal is True
    assert result.values["A"] == pytest.approx(40.0, abs=1e-5)


def test_p0_plan_result_passes_unified_validation_end_to_end() -> None:
    states = (
        _state(_definition("A"), measured=20.0, p_avail=40.0),
        _state(_definition("B", p_hi=60.0), measured=30.0, p_avail=50.0),
    )
    plan = AllocationPlanner().plan(
        channel="p",
        requested=80.0,
        states=states,
        now=NOW,
        settings=_settings(strategy=AllocationStrategy.EQUAL_INCREMENT),
    )
    # 全场功率平衡：参与设定值合计 == feasible
    assert sum(plan.setpoints().values()) == pytest.approx(plan.feasible, abs=1e-5)
    assert plan.feasible + plan.unmet == pytest.approx(80.0, abs=1e-5)


def test_joint_transition_checks_inflight_corners_and_candidate_identity() -> None:
    capability = DeviceCapability(
        CapabilityKind.APPARENT_CIRCLE, Interval(0, 10), Interval(-10, 10), 10
    )
    definition = replace(
        _definition("d", p_hi=10),
        capability=capability,
        capability_policy=CapabilityPolicy.ACTIVE_PRIORITY,
    )
    state = _state(definition, measured=3, bounds=Interval(0, 10))
    state = replace(
        state,
        q_bounds=Interval(-10, 10),
        signals={**state.signals, "q_meas": Sample(6, NOW, "GOOD", 30)},
    )
    inputs = ControlInputManager((), service_allowed=True)
    inputs.set_device_enabled("d", "p", True)
    item = PlannedDevice("d", "p", True, 8, 8, "allocated")
    plan = ChannelPlan("p", 8, 8, 0, (item,), ())
    candidate = AllocationCandidate("p1", "cycle", "a" * 64, 1, "p", 1, NOW, NOW + 1, plan)

    def process(p, device):
        return OutputPipeline().process(
            p_candidate=p,
            q_candidate=None,
            states=(device,),
            inputs=inputs,
            config_hash="a" * 64,
            state_revision=1,
            now=NOW,
        )

    joint = process(candidate, state)
    assert joint is not None and joint.setpoints[0].q_witness == 6
    with pytest.raises(JointSafetyError, match="unsafe joint"):
        process(candidate, replace(state, pending_q=Interval(6, 7)))
    with pytest.raises(JointSafetyError, match="duplicate"):
        process(replace(candidate, plan=replace(plan, devices=(item, item))), state)
    for bad in (math.nan, math.inf, NOW):
        with pytest.raises(JointSafetyError, match="expired"):
            process(replace(candidate, expires_at=bad), state)
    huge = DeviceCapability(
        CapabilityKind.APPARENT_CIRCLE, Interval(0, 1e300), Interval(0, 1e300), 1e300
    )
    assert not huge.contains(9e299, 9e299)


def test_large_reservations_are_checked_before_interval_clipping() -> None:
    from energy_manager.domain.exceptions import DeviceStateError

    model = DeviceCapability(CapabilityKind.APPARENT_CIRCLE, Interval(0, 1), Interval(0, 1), 1e300)
    with pytest.raises(DeviceStateError, match="reservation"):
        model.rectangle(CapabilityPolicy.RESERVED_CAPACITY, p_reserve=9e299, q_reserve=9e299)


@pytest.mark.parametrize("isolate", [False, True, "disabled"])
def test_joint_cycle_preserves_pending_filter_and_integral_across_hash_change(
    isolate: bool | str,
) -> None:
    """同一设备完整 P/Q 双槽，配置仅换 Hash 时保留在途区间、积分和滤波状态。"""
    from energy_manager.application.dto.control_input import (
        ControlInput,
        Mode,
        ModeAuthorization,
        Source,
    )
    from energy_manager.application.services.control_cycle import (
        ActiveConfig,
        CalculationConfig,
        ControlCalculator,
    )
    from energy_manager.application.services.control_engine import ControlEngine, EngineSettings
    from energy_manager.application.services.runtime_slots import TaskSchedule
    from energy_manager.domain.services.control_law import ControllerParameters, Law

    modes = (Mode.AGC, Mode.AVC)
    inputs = ControlInputManager(
        tuple(ModeAuthorization(m, True, Source.GRPC, 30, 30) for m in modes),
        service_allowed=True,
        startup_service_enabled=True,
        startup_modes=dict.fromkeys(modes, True),
    )
    for mode, kind, value in ((Mode.AGC, "absolute", 25.0), (Mode.AVC, "reactive", -4.0)):
        inputs.set_device_enabled("wtg", mode.channel, True)
        inputs.accept(ControlInput(mode, Source.GRPC, kind, value, NOW, NOW + 20), now=NOW)
    schedule = TaskSchedule(1, 1)
    definition = replace(_definition("wtg"), dispatch_q=DispatchPolicy.PARTICIPATE, t_p_filt=1.0)
    policies = {
        (m, m.channel, direction): AllocationSettings(AllocationStrategy.EQUAL_POWER, 0.01)
        for m in modes
        for direction in ("up", "down")
    }
    engine = ControlEngine(
        settings=EngineSettings(ActiveConfig("a" * 64, NOW), schedule, (definition,), policies, {}),
        inputs=inputs,
        calculator=ControlCalculator(
            (
                CalculationConfig(Mode.AGC, Law.PI, ControllerParameters(kp=1.0, ki=0.2)),
                CalculationConfig(Mode.AVC, Law.DIRECT, ControllerParameters(kp=1.0)),
            )
        ),
        monotonic_anchor=0,
    )
    for role, sample in _state(definition).signals.items():
        engine.ingest("wtg", role, sample)
    for role, value in (
        ("p_avail_rep", 50.0),
        ("q_meas", 0.0),
        ("q_enabled", True),
        ("q_external", False),
    ):
        engine.ingest("wtg", role, Sample(value, NOW, "GOOD", 30))
    from energy_manager.application.services.joint_candidate import JointSetpoint

    pending = ((JointSetpoint("wtg", 19, -2, 19, -2),), (JointSetpoint("wtg", 23, 1, 23, 1),))
    for tick, digest in enumerate(("a" * 64, "b" * 64)):
        now = NOW + tick
        if tick:
            engine.apply_global_hash(digest, applied_at=now)
            assert not engine.current_states()
            assert engine.ingest("wtg", "p_meas", Sample(24.0, now, "GOOD", 30))
        assert engine.tick_state(now_monotonic=tick, now_utc=now, pending=pending)
        (state,) = engine.current_states()
        assert state.pending_p == Interval(19, 23) and state.pending_q == Interval(-2, 1)
        if tick:
            filtered = state.signals["p_filt"].value
            assert isinstance(filtered, float) and 20 < filtered < 24
        cycles = []
        for channel in ("p", "q"):
            calculated = engine.tick_target(
                channel,
                now_monotonic=tick,
                now_utc=now,
                sampled_at_s=now,
                measured={"p_filt": 20.0, "q_filt": 0.0},
            )
            assert calculated is not None and calculated.config_hash == digest
            expected = 25.0 + tick if channel == "p" else -4.0
            assert calculated.target == pytest.approx(expected)
            allocated = engine.tick_allocation(channel, now_monotonic=tick, now_utc=now)
            assert allocated is not None and allocated.control_cycle_id == calculated.cycle_id
            assert allocated.plan.unmet == pytest.approx(0)
            cycles.append(allocated.cycle_id)
        sent = engine.tick_send(now_monotonic=tick, now_utc=now)
        assert sent is not None and sent.joint is not None
        joint = sent.joint
        assert joint.config_hash == digest and [joint.p_cycle_id, joint.q_cycle_id] == cycles
        (setting,) = joint.setpoints
        assert (setting.p_set, setting.q_set) == pytest.approx((25 + tick, -4))
        assert setting.p_set is not None and setting.q_set is not None
        assert state.safe_pair(setting.p_set, setting.q_set, now)
        assert engine.tick_send(now_monotonic=tick, now_utc=now) is None
    # 元数据 RPC 期间同值续期也改变输入版本，旧 P/Q 联合候选不得下发。
    from energy_manager.application.services.control_engine import CandidateSupersededError

    engine.validate_submission(joint, NOW + 1.01)
    if isolate == "disabled":
        inputs.set_device_enabled("wtg", "p", False)
        assert engine.tick_state(now_monotonic=2, now_utc=NOW + 2)
        for ch in ("p", "q"):
            assert engine.tick_target(
                ch,
                now_monotonic=2,
                now_utc=NOW + 2,
                sampled_at_s=NOW + 2,
                measured={"p_filt": 20.0, "q_filt": 0.0},
            )
            allocation = engine.tick_allocation(ch, now_monotonic=2, now_utc=NOW + 2)
            assert allocation
            if ch == "p":
                assert not allocation.plan.setpoints()
                assert allocation.plan.devices[0].reason == "DEVICE_DISABLED"
            else:
                assert allocation.plan.setpoints() == {"wtg": pytest.approx(-4)}
        return
    if isolate:
        engine.isolate_devices(frozenset({"wtg"}))
        with pytest.raises(CandidateSupersededError):
            engine.validate_submission(joint, NOW + 1.01)
        assert engine.tick_state(now_monotonic=2, now_utc=NOW + 2)
        for ch in ("p", "q"):
            assert engine.tick_target(
                ch,
                now_monotonic=2,
                now_utc=NOW + 2,
                sampled_at_s=NOW + 2,
                measured={"p_filt": 20.0, "q_filt": 0.0},
            )
            allocation = engine.tick_allocation(ch, now_monotonic=2, now_utc=NOW + 2)
            assert allocation and not allocation.plan.setpoints()
            assert allocation.plan.devices[0].reason == "IO_UNSETTLED"
        engine.isolate_devices(frozenset())
        assert not engine.current_states()
        return
    inputs.accept(
        ControlInput(Mode.AGC, Source.GRPC, "absolute", 25.0, NOW + 1.02, NOW + 21), now=NOW + 1.02
    )
    engine.validate_submission(joint, NOW + 1.03)
    with pytest.raises(CandidateSupersededError):
        engine.validate_submission(joint, joint.expires_at)
    engine.tick_state(
        now_monotonic=2,
        now_utc=NOW + 2,
        pending=(*pending, (JointSetpoint("wtg", 51, None, 51, 0),)),
    )
    assert "UNSAFE_PQ_TRANSITION" in engine.current_states()[0].diagnostics
    denied = engine.tick_send(now_monotonic=2, now_utc=NOW + 2)
    assert denied is not None and denied.joint is None


@pytest.mark.parametrize(("held", "remaining"), [(35.0, 45.0), (None, 60.0)])
def test_manual_or_isolated_unit_excluded_from_automatic_commands(held, remaining) -> None:
    from energy_manager.domain.services.allocation_planner import SpecialCommand

    states = (
        _state(_definition("A", p_hi=50.0), measured=20.0, p_avail=40.0),
        _state(_definition("B", p_hi=70.0), measured=30.0, p_avail=70.0, bounds=Interval(0, 70)),
    )
    plan = AllocationPlanner().plan(
        channel="p",
        requested=80.0,
        states=states,
        now=NOW,
        settings=_settings(weights={"A": 1.0, "B": 2.0}),
        specials={("A", "p"): SpecialCommand("A", "p", manual=True, confirmed_value=held)},
    )
    assert plan.setpoints() == pytest.approx({"B": remaining}, abs=1e-5)
    assert plan.feasible == pytest.approx(80.0, abs=1e-5)


def test_trial_window_requires_distinct_observations_and_full_group() -> None:
    from dataclasses import replace

    from energy_manager.domain.services.trial import Criterion, EntryWindow, trial_allocation

    a, b = (_state(_definition(d)) for d in ("a", "b"))
    window = EntryWindow((Criterion("wind_mean", 8, 10, 2), Criterion("wind_trend", 0, 1, 2)))

    def sample(t: float, v: float) -> DeviceState:
        return replace(a, signals={**a.signals, "wind_speed": Sample(v, NOW + t, "GOOD", 1.5)})

    assert window.observe((sample(0, 8),), NOW) is None
    assert window.observe((sample(0, 8),), NOW + 1) is None
    assert window.observe((sample(2, 8),), NOW + 2) is None
    assert window.observe((sample(3, 9),), NOW + 3) is None
    assert window.observe((sample(4, 10),), NOW + 4) == {"a": {"wind_mean": 9, "wind_trend": 1}}
    assert window.observe((sample(4, 11),), NOW + 4) is None
    settings = AllocationSettings(AllocationStrategy.EQUAL_POWER, 0.01)
    baseline = {"a": 20.0, "b": 20.0}
    assert trial_allocation((a, b), "p", baseline, 10, settings, {}, NOW) == {"a": 25, "b": 25}
    for step in (-50, 70, 0, float("nan")):
        with pytest.raises(ValueError):
            trial_allocation((a, b), "p", baseline, step, settings, {}, NOW)
    with pytest.raises(ValueError):
        trial_allocation((a, b), "p", baseline, 10, settings, {"eta": 1}, NOW)
    with pytest.raises(ValueError):
        trial_allocation((a,), "p", baseline, 10, settings, {}, NOW)


def test_io_isolation_and_missing_permission_reasons() -> None:
    from dataclasses import replace

    from energy_manager.domain.services.allocation_planner import SpecialCommand

    a = _state(_definition("A"), measured=20.0, p_avail=40.0)
    b = _state(_definition("B", p_hi=70.0), measured=30.0, p_avail=70.0, bounds=Interval(0, 70))

    def plan(first: DeviceState, isolated: bool = False) -> ChannelPlan:
        return AllocationPlanner().plan(
            channel="p",
            requested=80.0,
            states=(first, b),
            now=NOW,
            settings=_settings(weights={"A": 1.0, "B": 2.0}),
            specials={("A", "p"): SpecialCommand("A", "p", io_isolated=True)} if isolated else {},
        )

    for first, isolated, reason in (
        (a, True, "IO_UNSETTLED"),
        (replace(a, p_bounds=None), False, "MISSING_BOUNDS"),
        (
            replace(a, signals={k: v for k, v in a.signals.items() if k != "p_enabled"}),
            False,
            "UNTRUSTED:p_enabled",
        ),
        (
            replace(a, signals={**a.signals, "p_enabled": Sample(False, NOW, "GOOD", 30.0)}),
            False,
            "INTERLOCK:p_enabled",
        ),
    ):
        result = plan(first, isolated)
        assert result.setpoints() == pytest.approx({"B": 60.0}, abs=1e-5)
        assert next(d.reason for d in result.devices if d.device_id == "A") == reason
    with pytest.raises(PlanningError, match="untrusted"):
        plan(_state(_definition("A"), with_measurement=False), True)


@pytest.mark.asyncio
async def test_slow_commander_does_not_block_control_ticks() -> None:
    import asyncio
    from unittest.mock import AsyncMock, Mock

    from energy_manager.application.use_cases.command_dispatch import CommandDispatchUseCase

    release = asyncio.Event()
    engine = Mock()
    remote = Mock(unresolved=frozenset())
    receipt = Mock(accepted=True)

    async def submit(*args, **kwargs):
        await release.wait()
        return receipt

    async def query():
        await release.wait()
        return ()

    remote.submit = AsyncMock(side_effect=submit)
    remote.poll_unresolved = AsyncMock(side_effect=query)
    engine.tick_send.return_value.joint.expires_at = 50
    dispatch = CommandDispatchUseCase(engine, remote, ())
    async with asyncio.timeout(1):
        assert await dispatch.submit_due(now_utc=1, now_monotonic=1) is None
        assert dispatch.busy
        assert await dispatch.submit_due(now_utc=2, now_monotonic=2) is None
        remote.submit.assert_awaited_once()
        release.set()
        await asyncio.sleep(0)
        assert dispatch.collect_submission().request is receipt
        release.clear()
        remote.unresolved = frozenset({"old"})
        assert await dispatch.query_due(now_monotonic=3) == ()
        assert await dispatch.query_due(now_monotonic=4) == ()
        remote.poll_unresolved.assert_awaited_once()
        release.set()
        await dispatch.drain()
        assert not dispatch.busy


@pytest.mark.asyncio
async def test_verified_isolation_keeps_coincident_send_slot_for_healthy_devices() -> None:
    import asyncio
    from unittest.mock import AsyncMock, Mock

    from energy_manager.application.use_cases.command_dispatch import CommandDispatchUseCase

    engine = Mock()
    remote = Mock(unresolved=frozenset({"old"}), isolated_devices=frozenset({"WT01"}))
    remote.poll_unresolved = AsyncMock(return_value=())
    remote.submit = AsyncMock(return_value=Mock(accepted=True))
    wake = asyncio.Event()
    dispatch = CommandDispatchUseCase(engine, remote, (), wake)
    assert not await dispatch.query_due(now_monotonic=5)
    remote.poll_unresolved.assert_awaited_once()
    assert await dispatch.submit_due(now_monotonic=5, now_utc=5) is not None
    remote.submit.assert_awaited_once()
    engine.tick_query.return_value = None
    assert not await dispatch.query_due(now_monotonic=5.01)
    remote.poll_unresolved.assert_awaited_once()


def test_online_report_does_not_extend_validity_or_hide_offline() -> None:
    state = _state(_definition("A", p_hi=50.0))
    assert not state.online(NOW)
    state = replace(state, signals={**state.signals, "q_meas": Sample(0.0, NOW, "GOOD", 30.0)})
    assert state.online(NOW)
    for value, quality, allowed in (
        (True, "GOOD", True),
        ("ONLINE", "GOOD", True),
        (False, "GOOD", False),
        ("UNKNOWN", "GOOD", False),
        ("ONLINE", "BAD", False),
    ):
        report = Sample(value, NOW, quality, 1.0)
        updated = replace(state, signals={**state.signals, "comm_state_rep": report})
        assert updated.controllable("p", NOW + 0.5) is allowed
        assert not updated.controllable("p", NOW + 1.1)
