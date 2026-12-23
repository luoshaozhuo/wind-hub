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


def test_month_boundary_and_overlapping_clauses() -> None:
    """自然月交界前后各一小时，同表两条款重复命中只计一次。"""
    from dataclasses import replace
    from datetime import UTC, datetime

    from energy_evaluator.domain.services.continuous import Continuous, Meter
    from energy_evaluator.domain.services.statistics import Statistics

    edge = int(datetime(2026, 2, 1, tzinfo=UTC).timestamp()) * 1000
    hour = 3600000
    left, right = edge - hour, edge + hour
    january, march = edge - 31 * 24 * hour, edge + 28 * 24 * hour
    contract = Settlement(
        "month", (), "UTC", True, 1, "energy", None, None, "CNY", "actual", 1000, 1000, "export", ()
    )
    plan = Continuous(
        Timing(january, march, 0, hour),
        contract,
        "wt",
        "meter",
        {"active": "actual", "set": "target"},
        2 * hour,
        "HOLD",
        1,
        1,
        0.5,
        None,
        None,
        None,
        {(january * 1000, march * 1000): (Price(0, 1000000),)},
    )
    values: dict[str, float | None] = {"actual": 12.0, "target": 10.0}
    stats = Statistics(["duration_s", "violation_energy_kwh"], "ALL")
    for rule in ("clause1", "clause2"):
        meter = Meter()
        idle: dict[str, float | None] = {"actual": 0.0, "target": 0.0}
        periods = []
        for tick in range(january, march, hour):
            first = values if left <= tick < right else idle
            last = values if left <= tick + hour < right else idle
            periods.extend(
                meter.advance(
                    plan,
                    tick * 1000,
                    (tick + hour) * 1000,
                    first,
                    last,
                    str(tick),
                    str(tick + hour),
                )
            )
        assert [e.detail.end_us // 1000 for e in periods] == [edge, march]
        assert all(e.detail.original_verdict == "FAIL" for e in periods)
        assert [e.detail.estimated_amount_decimal for e in periods] == ["0.01", "0.01"]
        energy = [
            next(m.value for m in e.detail.metrics if m.name == "actual_energy_kwh")
            for e in periods
        ]
        assert energy == [12, 12]
        for event in periods:
            assert len(event.intervals) == 1
            a, b, origin, x, y, digest = event.intervals[0]
            assert b - a == hour * 1000 and origin == left * 1000 and y - x == 12
            stats.observe(
                "wt",
                event.detail.start_us,
                event.detail.end_us,
                "batch",
                event.detail.original_verdict,
                rule,
                "continuous",
                "meter",
                [(a, b, x, y, digest)],
                {},
            )
    stats.finish()
    assert stats.sums["ALL", "duration_s"] == 7200
    assert stats.sums["ALL", "violation_energy_kwh"] == 24

    single = replace(
        plan,
        timing=Timing(left, right, 0, hour),
        tariffs={(left * 1000, right * 1000): (Price(0, 1000000),)},
        settlement=replace(contract, cycle="contract", period_edges_ms=(left, right)),
    )

    def assess(policy: Continuous, value: float | None):
        row = {"actual": value, "target": 10.0}
        return Meter().advance(policy, left * 1000, right * 1000, row, row, "a", "b")[0].detail

    missing = assess(replace(single, tariffs={}), 12)
    assert missing.reason == "MISSING_PRICE" and not missing.estimated_amount_decimal
    incomplete = assess(single, None)
    assert incomplete.original_verdict == "INCOMPLETE" and not incomplete.estimated_amount_decimal
    assert next(m for m in incomplete.metrics if m.name == "actual_energy_kwh").value is None
    priced = assess(single, 12)
    assert priced.estimated_amount_decimal == "0.02"
    assert not missing.estimated_amount_decimal and not incomplete.estimated_amount_decimal


def test_same_meter_overlap_energy() -> None:
    """同一计量边界、恒定 12 MW，两条款分别覆盖 0–20 和 10–30 分钟。"""
    from energy_evaluator.domain.services.statistics import Statistics

    stats = Statistics(["duration_s", "violation_energy_kwh"], "ALL")
    for rule, start in (("a", 0), ("b", 600_000)):
        end = start + 1_200_000
        stats.observe(
            "wt",
            start,
            end,
            "batch",
            "FAIL",
            rule,
            "continuous",
            "meter",
            [(start * 1000, end * 1000, start / 300, end / 300, "common")],
            {},
        )
    stats.finish()
    assert stats.sums["ALL", "duration_s"] == 1800
    assert stats.sums["ALL", "violation_energy_kwh"] == 6000
