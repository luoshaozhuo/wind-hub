"""EnergyManager 控制目标与有界分配设计语义测试。"""

from __future__ import annotations

import math

import pytest

from energy_manager.domain.services.control_law import (
    ControllerError,
    ControllerParameters,
    ControllerSample,
    Law,
    StatefulController,
)
from energy_manager.domain.services.control_target import (
    ControlEvent,
    ControlLaw,
    EventBaselines,
    TargetError,
    TargetKind,
    agc_target,
    avc_target,
    inr_target,
    pfr_target,
    pvr_target,
)
from energy_manager.domain.services.power_allocation import (
    AllocationError,
    AllocationStrategy,
    AllocationUnit,
    WeightBasis,
    allocate_power,
)

pytestmark = [pytest.mark.module, pytest.mark.functional]


def _unit(name: str, low: float, high: float, measured: float) -> AllocationUnit:
    return AllocationUnit(
        name,
        measured,
        low,
        high,
        low,
        high,
        rated=high,
        available=high,
    )


def test_pfr_compatibility_modes_distinct() -> None:
    event = ControlEvent("event-1", p_0=100, p_agc_0=110)
    args = {
        "event": event,
        "p_filt": 100,
        "p_agc": 130,
        "agc_valid": True,
        "p_pfr": 115,
        "delta_p_pfr": None,
        "target_kind": TargetKind.ABSOLUTE,
    }
    assert pfr_target(**args, pfr_target_mode=0) == 115
    assert pfr_target(**args, pfr_target_mode=1) == 135
    assert pfr_target(**args, pfr_target_mode=2) == 120
    assert pfr_target(**{**args, "p_agc": 90}, pfr_target_mode=1) == 115
    assert pfr_target(**{**args, "p_agc": 90}, pfr_target_mode=2) == 115


def test_pfr_increment_exactly_once_and_absolute_restriction() -> None:
    event = ControlEvent("e", 100, 110)
    assert (
        pfr_target(
            event=event,
            p_filt=100,
            p_agc=130,
            agc_valid=True,
            p_pfr=None,
            delta_p_pfr=15,
            target_kind=TargetKind.INCREMENT,
            pfr_target_mode=1,
        )
        == 135
    )
    with pytest.raises(TargetError):
        pfr_target(
            event=event,
            p_filt=100,
            p_agc=130,
            agc_valid=True,
            p_pfr=None,
            delta_p_pfr=15,
            target_kind=TargetKind.INCREMENT,
            pfr_target_mode=2,
        )


def test_event_baseline_does_not_change_on_repeated_event() -> None:
    events = EventBaselines()
    first = events.enter("inr", "e1", p_0=100)
    second = events.enter("inr", "e1", p_0=999)
    assert first is second
    assert inr_target(event=second, kind=TargetKind.INCREMENT, delta_p_inr=10) == 110
    events.exit("inr", "e1")
    with pytest.raises(TargetError):
        events.get("inr", "e1")


def test_direct_proportional_and_reactive_modes() -> None:
    assert agc_target(p_agc=100, p_filt=80, law=ControlLaw.P, kp_p=0.5) == 90
    assert agc_target(p_agc=100, p_filt=80, law=ControlLaw.DIRECT) == 100
    assert inr_target(event=ControlEvent("e", 100, 0), kind=None, df_dt_filt=-0.5, k_j=20) == 110
    assert avc_target(avc_mode="reactive", q_avc=30) == 30
    assert avc_target(avc_mode="voltage", q_0=20, u_ref=220, u_filt=210, k_u=2) == 40
    assert avc_target(avc_mode="power_factor", p_filt=100, power_factor_ref=1, q_direction=1) == 0
    assert pvr_target(q_pvr=50) == 50
    with pytest.raises(TargetError):
        avc_target(avc_mode="power_factor", p_filt=100, power_factor_ref=0, q_direction=1)


@pytest.mark.parametrize(
    "strategy",
    [
        AllocationStrategy.EQUAL_POWER,
        AllocationStrategy.EQUAL_INCREMENT,
        AllocationStrategy.PROPORTIONAL_POWER,
        AllocationStrategy.PROPORTIONAL_INCREMENT,
        AllocationStrategy.PRIORITY,
    ],
)
def test_distribution_reaches_feasible_power(strategy: AllocationStrategy) -> None:
    units = (_unit("a", 0, 60, 10), _unit("b", 0, 100, 20))
    result = allocate_power(
        110, units, fixed_contribution=10, strategy=strategy, weight_basis=WeightBasis.RATED
    )
    assert math.isclose(math.fsum(result.setpoints.values()), 100, abs_tol=1e-6)
    assert 0 <= result.setpoints["a"] <= 60
    assert 0 <= result.setpoints["b"] <= 100
    assert abs(result.unmet) <= 1e-6


def test_capacity_shortfall_reported_not_as_success() -> None:
    result = allocate_power(
        200,
        (_unit("a", 0, 60, 10),),
        fixed_contribution=10,
        strategy=AllocationStrategy.EQUAL_INCREMENT,
    )
    assert result.setpoints == {"a": 60}
    assert result.feasible == 70
    assert result.unmet == 130


def test_empty_interval_or_invalid_data_rejected() -> None:
    invalid = _unit("a", 10, 5, 7)
    with pytest.raises(AllocationError):
        allocate_power(0, (invalid,), fixed_contribution=0, strategy=AllocationStrategy.PRIORITY)
    with pytest.raises(AllocationError):
        allocate_power(float("nan"), (), fixed_contribution=0, strategy=AllocationStrategy.PRIORITY)


def test_no_controllable_devices_retains_known_fixed_contribution() -> None:
    result = allocate_power(20, (), fixed_contribution=5, strategy=AllocationStrategy.PRIORITY)
    assert result.setpoints == {}
    assert result.unmet == 15


def test_zero_deviation_keeps_feasible_baseline_without_redistribution() -> None:
    units = (_unit("a", 0, 10, 10), _unit("b", 0, 20, 20))
    result = allocate_power(
        30,
        units,
        fixed_contribution=0,
        strategy=AllocationStrategy.PROPORTIONAL_INCREMENT,
        weight_basis=WeightBasis.HEADROOM,
    )
    assert result.setpoints == {"a": 10, "b": 20}
    assert not result.weight_fallback


def test_zero_weight_with_available_capacity_falls_back() -> None:
    first = _unit("a", 0, 50, 0)
    second = AllocationUnit("b", 0, 0, 50, 0, 50, rated=0, available=0)
    result = allocate_power(
        70,
        (first, second),
        fixed_contribution=0,
        strategy=AllocationStrategy.PROPORTIONAL_INCREMENT,
        weight_basis=WeightBasis.RATED,
    )
    assert math.isclose(math.fsum(result.setpoints.values()), 70, abs_tol=1e-6)
    assert result.weight_fallback


def test_pfr_does_not_mix_disabled_agc() -> None:
    result = pfr_target(
        event=ControlEvent("e", p_0=100, p_agc_0=90),
        p_filt=100,
        p_agc=130,
        agc_valid=False,
        p_pfr=115,
        delta_p_pfr=None,
        target_kind=TargetKind.ABSOLUTE,
        pfr_target_mode=1,
    )
    assert result == 115


def test_pi_pid_anti_windup() -> None:
    for sign in (1, -1):
        for policy, expected_integral in (("conditional", 0), ("clamp", 2)):
            pi = StatefulController(
                Law.PI,
                ControllerParameters(
                    kp=1, ki=1, output_lower=-5, output_upper=5, anti_windup_policy=policy
                ),
            )
            first = pi.update(ControllerSample(sign * 3, 0, 0))
            assert first.integral == 0 and first.value == sign * 3
            saturated = pi.update(ControllerSample(sign * 3, 0, 1))
            assert saturated.saturated and saturated.integral == sign * expected_integral
            assert saturated.value == sign * (3 + expected_integral)
            reverse = pi.update(ControllerSample(-sign, 0, 2))
            assert reverse.integral == sign * (expected_integral - 1)
            assert reverse.value == sign * (expected_integral - 2)
    pid = StatefulController(
        Law.PID, ControllerParameters(kp=1, ki=1, kd=2, derivative_filter_time_s=1)
    )
    pid.update(ControllerSample(10, 0, 0))
    second = pid.update(ControllerSample(10, 2, 1))
    assert (second.derivative, second.integral, second.value) == (-1, 8, 16)
    with pytest.raises(ControllerError, match="not increasing"):
        pid.update(ControllerSample(99, 99, 1))
    third = pid.update(ControllerSample(2, 2, 2))
    assert (third.derivative, third.integral, third.value) == (-0.5, 8, 9)
    pid.reset()
    assert pid.update(ControllerSample(2, 2, 0)).value == 2


def test_integral_overflow_cannot_be_hidden_by_output_limit() -> None:
    for policy in ("conditional", "clamp"):
        pi = StatefulController(
            Law.PI, ControllerParameters(kp=0, ki=1, output_upper=5, anti_windup_policy=policy)
        )
        pi.update(ControllerSample(0, 0, 0))
        with pytest.raises(ControllerError, match="overflow"):
            pi.update(ControllerSample(1e308, 0, 2))
        assert pi.update(ControllerSample(1, 0, 1)).integral == 1


def test_pfr_replay_uses_original_input_and_both_time_windows() -> None:
    from energy_manager.domain.services.pfr_target_constraints import (
        PfrRateLimiter,
        PfrRateLimits,
        PfrTargetError,
    )

    limiter = PfrRateLimiter(PfrRateLimits(10, 5, 15, 8, 0.1))
    limiter.initialize(baseline=100, source_timestamp=0)
    assert limiter.apply(target=140, source_timestamp=1) == 110
    assert limiter.apply(target=140, source_timestamp=1) == 110
    with pytest.raises(PfrTargetError):
        limiter.apply(target=110, source_timestamp=1)
    with pytest.raises(PfrTargetError):
        limiter.apply(target=140, source_timestamp=1.01)
    assert limiter.apply(target=140, source_timestamp=60) == 110
    assert limiter.apply(target=140, source_timestamp=61) == 115
    assert limiter.apply(target=0, source_timestamp=62) == 110
    limiter.initialize(baseline=200, source_timestamp=70)
    assert limiter.apply(target=0, source_timestamp=71) == 195
    assert limiter.apply(target=0, source_timestamp=132) == 192


@pytest.mark.parametrize("name", ["pfr", "inr"])
def test_fast_mode_first_step_and_calculation_latency(name, record_property) -> None:
    """阶跃在首个有效样本生效，单独记录目标计算耗时，不推断现场响应时间。"""
    from time import perf_counter_ns

    from energy_manager.application.dto.control_input import (
        ControlInput,
        Mode,
        SelectedInput,
        Source,
    )
    from energy_manager.application.services.control_cycle import (
        CalculationConfig,
        ControlCalculator,
    )

    mode = Mode(name)
    calculator = ControlCalculator(
        (CalculationConfig(mode, Law.DIRECT, ControllerParameters(1.0)),)
    )
    elapsed = []
    for tick in range(200):
        now = 100.0 + 0.01 * tick
        requested = 125.0 if tick % 2 == 0 else 75.0
        selected = SelectedInput(
            "p",
            mode,
            ControlInput(mode, Source.GRPC, "absolute", requested, now, now + 1, "evt", True),
        )
        start = perf_counter_ns()
        result = calculator.compute(selected, measured={"p_filt": 100.0}, sampled_at_s=now)
        elapsed.append(perf_counter_ns() - start)
        assert result.reference == result.deadband_target == result.output == requested
    elapsed.sort()
    for percentile in (50, 95, 99, 100):
        record_property(f"{name}_compute_p{percentile}_us", elapsed[2 * percentile - 1] / 1000)
