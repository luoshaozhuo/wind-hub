"""评价规则与计量边界回归。"""

from decimal import Decimal

import pytest

from contracts.energy_evaluator_config_pb2 import Condition
from energy_evaluator.domain.services.energy import (
    Energy,
    Power,
    Price,
    integrate,
    price_windows,
    settle_period,
    tier_charges,
)
from energy_evaluator.domain.services.events import Settlement, Timing
from energy_evaluator.infrastructure.adapters.outbound.conditions import (
    Variable,
    compile_conditions,
)

pytestmark = pytest.mark.module


def test_positive_energy_and_gap() -> None:
    result = integrate(
        [Power(0, 12000), Power(1800000, 12000), Power(2400000, None), Power(5400000, 20000)],
        target_kw=10000,
        upper_kw=1000,
        lower_kw=1000,
        mode="HOLD",
        max_gap_ms=1800000,
    )
    assert result == Energy(6000, 1000, 0, 500, 0, ((1800000, 5400000),))


def test_linear_crossings() -> None:
    result = integrate(
        [Power(0, -2000), Power(3600000, 2000)],
        target_kw=0,
        upper_kw=1000,
        lower_kw=1000,
        mode="LINEAR",
        max_gap_ms=3600000,
    )
    assert result == Energy(0, 500, 500, 125, 125, ())


def test_prices() -> None:
    charges = tier_charges(1750, (Price(0, 1_000_000), Price(1000, 2_000_000)))
    assert charges == (Decimal(1), Decimal("1.5"))
    assert settle_period(charges, None) == 2
    assert settle_period(charges * 2, 4) == 4
    with pytest.raises(ValueError):
        tier_charges(1000, ())


def test_all_required_even_in_any() -> None:
    node = Condition()
    node.group.mode = "ANY"
    pred = node.group.terms.add().predicate
    pred.variable = "settling_time_s"
    pred.comparison = "LE"
    pred.threshold.number = 15
    pred.threshold.unit = "s"
    other = node.group.terms.add().predicate
    other.variable = "ready"
    other.comparison = "EQ"
    other.threshold.flag = True
    registry = {"ready": Variable("flag", ""), "settling_time_s": Variable("number", "s")}
    rule = compile_conditions(node, registry)
    leaves: list[tuple[str, bool | None]] = []
    assert rule.test({"settling_time_s": 15}, leaves) is None
    assert leaves == [("settling_time_s", True), ("ready", None)]
    assert rule.test({"settling_time_s": 15.001, "ready": False}, []) is False
    assert rule.test({"settling_time_s": True, "ready": True}, []) is None
    assert rule.test({"settling_time_s": 15, "ready": False}, []) is True
    other.comparison = "GE"
    with pytest.raises(ValueError):
        compile_conditions(node, registry)
    other.variable = "/ready"
    with pytest.raises(ValueError):
        compile_conditions(node, registry)


def test_violation_cancel_recovery_and_gap() -> None:
    from energy_evaluator.domain.services.intervals import Segment, ViolationWindow

    window = ViolationWindow(10, 5)
    assert window.append(0, 4, triggered=True, recovered=False) is None
    assert window.append(4, 5, triggered=False, recovered=False) == Segment(0, 4, False, False)
    assert window.append(5, 15, triggered=True, recovered=False) is None
    assert window.append(15, 17, triggered=False, recovered=True) is None
    assert window.append(17, 18, triggered=True, recovered=False) is None
    assert window.append(18, 23, triggered=False, recovered=True) == Segment(5, 18, True, False)
    assert window.append(23, 35, triggered=True, recovered=False) is None
    assert window.append(35, 50, triggered=False, recovered=False, valid=False) == Segment(
        23, 35, True, True
    )


def test_price_window_boundaries() -> None:
    clock = Timing(0, 20, 0, 1)
    contract = Settlement(
        "contract",
        (0, 20),
        "UTC",
        True,
        1,
        "energy",
        None,
        None,
        "CNY",
        "origin",
        0,
        0,
        "import",
        (),
    )
    assert price_windows(clock, contract, True, [(0, 10, 0, 1), (10, 20, 0, 2)]) == {
        (0, 10): (Price(0, 1),),
        (10, 20): (Price(0, 2),),
    }
    with pytest.raises(ValueError, match="价窗重叠"):
        price_windows(clock, contract, True, [(9, 20, 0, 2), (0, 10, 0, 1)])
