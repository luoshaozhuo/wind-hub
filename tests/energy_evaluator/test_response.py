"""按 TC-02 的反向阶跃、缺测和入选边界验证响应。"""

from dataclasses import replace

import pytest

from energy_evaluator.domain.services.response import (
    Sample,
    StepRule,
    evaluate_step,
    wind_statistics,
)

pytestmark = pytest.mark.module
RULE = StepRule(1000, 21000, 20000, 20000, 500, 500, 100, 100, 1, 1, 2, 5, 15, 0.1, 0.1)


@pytest.mark.parametrize("sign", [1, -1])
def test_symmetric_step(sign: int) -> None:
    initial = 1000 if sign == 1 else 1200
    target = initial + 200 * sign
    rows = []
    for t in range(-1000, 21001, 100):
        value = 0 if t < 2000 else 20 if t < 6000 else 180 if t < 7000 else 210 if t < 8000 else 200
        rows.append(Sample(t, initial if t < 0 else target, initial + value * sign, 10))
    result = evaluate_step(rows, 0, RULE)
    assert result.selected
    assert result.metrics["rise_time_s"] == 4
    assert result.metrics["overshoot"] == 0.05
    assert result.metrics["settling_time_s"] == 8
    assert result.metrics["direction"] == sign
    for at, selected in ((20100, False), (20200, True)):
        changed = [replace(s, target=initial) if s.at >= at else s for s in rows]
        truncated = evaluate_step(changed, 0, RULE)
        assert truncated.selected is selected
        assert truncated.status == "TRUNCATED"
        assert truncated.metrics["steady_error"] is None


def test_timeout_and_missing() -> None:
    rows = [Sample(t, 1000 if t < 0 else 1200, 1000, 10) for t in range(-1000, 21001, 100)]
    assert "delay_s" in evaluate_step(rows, 0, RULE).failures
    del rows[32]
    result = evaluate_step(rows, 0, RULE)
    assert result.status == "INCOMPLETE" and not result.failures
    assert wind_statistics([Sample(t * 1000, 0, 0, 9 + t) for t in range(3)]) == pytest.approx(
        (10, 0.1, 1)
    )


def test_independent_selection_clocks() -> None:
    """分别让保持和风稳成为较长约束，末个有效样本严格超过阈值才入选。"""
    for hold, stable in ((20000, 19000), (19000, 20000), (20000, 20000)):
        rule = replace(RULE, hold_ms=hold, stable_ms=stable)
        for last in (19900, 20000, 20100):
            rows = [
                Sample(t, 1200 if 0 <= t <= last else 1000, 1000, 10)
                for t in range(-1000, 21001, 100)
            ]
            assert evaluate_step(rows, 0, rule).selected is (last == 20100)
