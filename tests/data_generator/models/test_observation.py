"""单机闭环的模型计算与投递记录必须独立。"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock, patch

import pytest

from data_generator.application import runtime as dg
from data_generator.application.runtime import GenerationState, Runtime
from data_generator.domain.model import DeviceFrame, OutputMapping, OutputTarget
from tests.data_generator.models.test_iec104_physical_projection import _turbine_scenario
from tests.e2e.test_three_exit import _truth
from tests.support import observe_runtime as observer

pytestmark = [pytest.mark.module, pytest.mark.functional]


@pytest.mark.asyncio
@pytest.mark.parametrize("steps", [1, 3])
async def test_single_control_model_and_delivery(
    steps: int,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    make_params: Any,
    make_weather_config: Any,
) -> None:
    from dataclasses import replace

    scene = _turbine_scenario(make_params, make_weather_config)
    points = {
        ("wtg", "p_cmd"): {"variable_id": "active_power_setpoint", "data_type": "float64"},
        ("wtg", "p"): {"variable_id": "active_power", "data_type": "float64"},
    }
    scene = replace(
        scene,
        source={"interval_seconds": 0.1},
        points=points,
        mappings=tuple(OutputMapping(d, p, OutputTarget("g", p)) for d, p in points),
    )
    runtime = Runtime(Mock(), Mock(), history_reader=Mock())
    state = GenerationState("gen", scene, Mock(), actual_state="RUNNING")
    runtime.generations["gen"] = state
    running = asyncio.current_task()
    assert running is not None
    runtime._tasks["gen"] = running
    clock = SimpleNamespace(monotonic=lambda: 0.0, time_ns=lambda: 0)
    monkeypatch.setattr(dg, "first_tick_delay", lambda *a, **kw: 0.0)
    monkeypatch.setattr(dg, "time", clock)
    sent = asyncio.Event()

    async def delivery(self: Runtime, gen: GenerationState, batch: DeviceFrame, *args: Any) -> str:
        sent.set()
        return "SUCCESS"

    async def wait(deadline: float, failed: asyncio.Event) -> None:
        if state.completed_step:
            await asyncio.wait_for(sent.wait(), 1)
            state.desired_state = "STOPPED"
        else:
            clock.monotonic = lambda: steps * 0.1 + 0.01
            await runtime.update_inputs("gen", "wtg", "gateway", "old", b"x", {"p_cmd": 300000.0})
            await runtime.update_inputs("gen", "wtg", "gateway", "new", b"y", {"p_cmd": 450000.0})

    monkeypatch.setattr(observer, "ROOT", tmp_path)
    monkeypatch.setattr(Runtime, "_deliver", delivery)
    monkeypatch.setattr(runtime, "_wait_step", wait)
    since = datetime.now(UTC)
    try:
        recorder = observer.observe_generator()
        await runtime._simulate(state)
    finally:
        recorder.close()
        patch.stopall()
    assert await runtime.get_input_execution("gen", "gateway", "old") == ("OVERWRITTEN", 1)
    assert await runtime.get_input_execution("gen", "gateway", "new") == ("APPLIED", 1)
    config = {"recording_dir": str(tmp_path), "device_id": "wtg", "point_id": "p_cmd"}

    def read(model: bool) -> list[tuple[int, float]]:
        return [
            (r["sequence"], r["value"])
            for r in _truth(config, "gen", since, with_sequence=True, execution=model)
        ]

    assert read(False) == [(steps, 450000.0)]
    assert read(True) == [(i, 450000.0) for i in range(1, steps + 1)]
    (delivery_file,) = tmp_path.glob("gen-frame-*.jsonl")
    delivery_file.unlink()
    assert not read(False) and read(True) == [(i, 450000.0) for i in range(1, steps + 1)]
