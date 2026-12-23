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


def test_farm_and_device_quality_windows() -> None:
    """总表与单机独立取证，失效风速与缺样均不得生成无响应超时。"""
    from energy_evaluator.infrastructure.adapters.inbound.plans import prepare_tracking
    from energy_evaluator.infrastructure.adapters.outbound.ledger import Snapshot
    from tests.energy_evaluator.test_ingest import setup_config

    config = setup_config()
    task = config.tasks[0]
    for p in config.rules[0].options.parameters:
        if p.name in {"hold_ms", "stable_ms"}:
            p.number = 20000
        if p.name == "observe_ms":
            p.number = 21000
    snapshot = Snapshot(config.bases[0], config.rules[0], task, "tracking-v1")
    device = prepare_tracking(snapshot, "wtg_001")
    task.options.target_ids[:] = ["farm"]
    task.options.target_scope = "farm"
    for signal in task.options.signal_bindings:
        signal.device_id = "total_meter"
    farm = prepare_tracking(snapshot, "farm")
    assert device.source_device == "wtg_001" and farm.source_device == "total_meter"
    rows = [Sample(t * 1000, 1000 if t < 0 else 1200, 1000, 10) for t in range(-200, 21001, 100)]
    for plan in (device, farm):
        for last, expected in ((20000, False), (20100, True)):
            held = [replace(r, target=1000) if r.at > last * 1000 else r for r in rows]
            assert evaluate_step(held, 0, plan.limits, ticks_per_ms=1000).selected is expected
        timeout = plan.fact(rows, 0, ["complete"])
        assert timeout and timeout.detail.original_verdict == "FAIL"
        assert timeout.detail.conditions[0].reason == "TIMEOUT"
    for field in ("actual", "wind"):
        broken = [
            (replace(r, wind=None) if field == "wind" else replace(r, actual=None))
            if r.at == 300000
            else r
            for r in rows
        ]
        for plan in (device, farm):
            affected = plan.fact(broken, 0, ["bad"])
            assert affected and affected.detail.original_verdict == "INCOMPLETE"
            assert affected.detail.gaps and all(
                m.reason != "TIMEOUT" for m in affected.detail.conditions
            )
            restored = [replace(r, at=r.at + 30000000, actual=r.target) for r in rows]
            good = plan.fact(restored, 30000000, ["new"])
            assert good and good.detail.original_verdict == "PASS"
            assert good.detail.evidence_refs == ["new"] and not good.detail.gaps


def test_submillisecond_samples_keep_real_delay() -> None:
    """同一毫秒内先后到达的观测仍能区分实际响应时刻。"""
    rows = [
        Sample(t * 1000, 1000 if t < 0 else 1200, 1000 if t < 100 else 1200, 10)
        for t in range(-1000, 21001, 100)
    ]
    rows.insert(11, Sample(479, 1200, 1000, 10))
    rows.insert(12, Sample(940, 1200, 1200, 10))
    result = evaluate_step(rows, 0, RULE, ticks_per_ms=1000)
    assert result.metrics["delay_s"] == pytest.approx(0.00094)
