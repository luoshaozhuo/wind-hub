"""EnergyManager 控制目标与有界分配设计语义测试。"""

from __future__ import annotations

import math

import pytest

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
