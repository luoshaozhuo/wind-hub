"""场站控制步和故障采集槽的正反例。"""

import asyncio
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock

import pytest

from data_generator.application import runtime as dg
from data_generator.application.simulation import SimulationCoordinator
from data_generator.domain.model import DeviceFrame, OutputMapping, OutputTarget
from data_generator.domain.scenario import Scenario
from tests.e2e.reconcile import execution_windows, poll_acceptance, reconcile_fault_slots

pytestmark = [pytest.mark.cross_module, pytest.mark.functional]
_START = datetime(2026, 12, 26, tzinfo=UTC)


def _row(ms: int, value: int) -> dict[str, Any]:
    return {
        "device_id": "WTG01",
        "point_id": "P",
        "time": _START + timedelta(milliseconds=ms),
        "value": value,
        "quality": "GOOD",
    }


@pytest.mark.asyncio
async def test_catch_up_preserves_each_step_without_replaying_outputs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """调度器补算两个中间步，只允许末步进入每设备发送槽。"""
    scene = Scenario(
        "wind",
        "test",
        "",
        {"interval_seconds": 0.05},
        ("WTG01",),
        {("WTG01", "P"): {}},
        (OutputMapping("WTG01", "P", OutputTarget("g", "P")),),
        {},
    )
    coordinator = SimulationCoordinator(scene)
    engine = Mock()
    engine.advance.side_effect = lambda dt, i: {("WTG01", "P"): i}
    coordinator.physical = engine
    runtime = dg.Runtime(Mock(), Mock(), history_reader=Mock())
    generation = dg.GenerationState("gen", scene, Mock())
    clock = SimpleNamespace(monotonic=lambda: 0.0, time_ns=lambda: 0)
    monkeypatch.setattr(dg, "time", clock)
    monkeypatch.setattr(dg, "first_tick_delay", lambda *a, **kw: 0.0)
    monkeypatch.setattr(dg, "SimulationCoordinator", lambda scenario: coordinator)
    installed: list[int] = []
    delivered: list[DeviceFrame] = []

    async def wait(deadline: float, failed: asyncio.Event) -> None:
        if installed:
            await asyncio.sleep(0)
            generation.desired_state = "STOPPED"
        else:
            clock.monotonic = lambda: 0.16

    async def deliver(state: dg.GenerationState, batch: DeviceFrame, *args: Any) -> str:
        delivered.append(batch)
        return "SUCCESS"

    monkeypatch.setattr(runtime, "_wait_step", wait)
    monkeypatch.setattr(runtime, "_install_inputs", lambda state, step: installed.append(step))
    monkeypatch.setattr(runtime, "_deliver", deliver)
    await runtime._simulate(generation)
    assert installed == [1, 2, 3]
    assert [call.args[1] for call in engine.advance_state.call_args_list] == [1, 2]
    engine.advance.assert_called_once_with(0.05, 3)
    assert generation.completed_step == 3 and runtime.counters["skipped_steps"] == 2
    assert [(f.sequence, f.names, f.values) for f in delivered] == [(3, ("P",), (3,))]


def test_left_closed_windows_preserve_empty_and_multiple_steps() -> None:
    samples = [dict(_row(t, 1), sequence=i) for i, t in enumerate([0, 99, 100, 301])]
    assert execution_windows(samples, _START) == [[0, 1], [2], [], [3]]
    for invalid in [
        samples[::2],
        samples + samples,
        [dict(samples[2], sequence=0), dict(samples[0], sequence=1)],
    ]:
        with pytest.raises(ValueError):
            execution_windows(invalid, _START)


@pytest.mark.parametrize(
    "fault",
    [
        "none",
        "missing",
        "duplicate",
        "off_grid",
        "jitter",
        "same_slot",
        "source_too_far",
        "wrong_value",
        "wrong_point",
        "bad_quality",
        "empty",
    ],
)
def test_fault_slots(fault: str) -> None:
    source = [_row(t, t) for t in range(0, 300, 50)]
    rows = [_row(t + 15, t) for t in range(0, 300, 100)]
    if fault == "missing":
        rows.pop(1)
    elif fault == "duplicate":
        rows.append(rows[0])
    elif fault == "off_grid":
        rows[0] = _row(36, 0)
    elif fault == "jitter":
        rows[0] = _row(16, 0)
    elif fault == "same_slot":
        rows.append(_row(16, 0))
    elif fault == "source_too_far":
        rows[0] = _row(21, 0)
    elif fault == "wrong_value":
        rows[0]["value"] = 99
    elif fault == "wrong_point":
        rows[1]["point_id"] = "Q"
    elif fault == "bad_quality":
        rows[1]["quality"] = "BAD"
    elif fault == "empty":
        rows.clear()
    result = reconcile_fault_slots(
        source,
        rows,
        anchor=_START - timedelta(milliseconds=85),
        start=_START,
        end=_START + timedelta(milliseconds=300),
        max_time_error_seconds=0.05,
        relative_value_error=0,
    )
    assert result["expected_slots"] == 3
    assert (result["coverage_fraction"] == 1) == (fault in {"none", "jitter"})
    assert result["duplicate_persisted"] == int(fault in {"duplicate", "same_slot"})
    assert result["off_grid"] == int(fault == "off_grid")


def test_catch_up_never_counts_as_industrial_delivery(tmp_path: Path) -> None:
    from tests.e2e.test_three_exit import _truth

    config = {"recording_dir": str(tmp_path), "device_id": "WTG01", "point_id": "P"}
    records = [
        {
            "generation_id": "test",
            "sequence": step,
            "execution_only": step < 3,
            "produced_at": _START.isoformat(),
            "points": [{"device_id": "WTG01", "point_id": "P", "value": step}],
        }
        for step in (1, 2, 3)
    ]
    (tmp_path / "test.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records))
    assert [r["sequence"] for r in _truth(config, "test", _START, with_sequence=True)] == [3]
    assert [
        r["sequence"] for r in _truth(config, "test", _START, with_sequence=True, execution=True)
    ] == [1, 2, 3]


@pytest.mark.parametrize(("hz", "slots"), [(5, 3000), (10, 6000)])
def test_poll_timing_gate(hz: int, slots: int) -> None:
    period = 1_000_000_000 // hz
    evidence: list[int | str] = [period - 1] * slots
    evidence[:3] = ["skipped", "failed", period]
    for i in range(3, slots // 1000):
        evidence[i] = period
    result = poll_acceptance(hz, slots, evidence)
    assert result["passed"] and result["timely"] == slots - slots // 1000
    assert result["at_least_100_ms"] == (slots - 2 if hz == 5 else slots // 1000 - 2)
    evidence[-1] = period
    assert not poll_acceptance(hz, slots, evidence)["passed"]
    with pytest.raises(ValueError):
        poll_acceptance(hz, slots, evidence[:-1])
    evidence[-1] = "unknown"
    with pytest.raises(ValueError):
        poll_acceptance(hz, slots, evidence)
