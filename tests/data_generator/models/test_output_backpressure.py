"""真实物理步在输出阻塞期间仍须独立安装新输入。"""

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest

from data_generator.application.runtime import GenerationState, Runtime
from data_generator.application.settings import CurrentGeneratorSettings
from data_generator.domain.model import DataBatch, Scalar
from tests.data_generator.models.test_iec104_physical_projection import _turbine_scenario

pytestmark = [pytest.mark.module, pytest.mark.reliability, pytest.mark.asyncio]


async def test_next_period_does_not_overwrite_input_waiting_for_slow_output(
    tmp_path: Path,
    make_params: Callable[[str], dict[str, Any]],
    make_weather_config: Callable[[], dict[str, Any]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    scene = _turbine_scenario(make_params, make_weather_config)
    from dataclasses import replace

    from data_generator.domain.model import OutputMapping, OutputTarget

    device, point = next(iter(scene.points))
    scene = replace(scene, mappings=(OutputMapping(device, point, OutputTarget("g", point)),))
    scene.source["interval_seconds"] = 0.05
    settings = CurrentGeneratorSettings(
        {"output": {"write_timeout_seconds": 3.0}},
        {scene.scenario_id: scene},
        "r",
        None,
        tmp_path,
    )
    runtime = Runtime(settings, Mock(), history_reader=Mock())
    state = GenerationState("g", scene, settings, actual_state="RUNNING")
    runtime.generations["g"] = state
    entered = asyncio.Event()
    release = asyncio.Event()

    async def slow_output(
        g: GenerationState, batch: DataBatch, values: dict[tuple[str, str], Scalar], route: object
    ) -> str:
        entered.set()
        await release.wait()
        return "SUCCESS"

    monkeypatch.setattr(runtime, "_deliver", slow_output)
    task = asyncio.create_task(runtime._simulate(state))
    runtime._tasks["g"] = task
    try:
        async with asyncio.timeout(3):
            await entered.wait()
            first = state.completed_step
            while state.completed_step == first:
                await asyncio.sleep(0.001)
            args = ("g", "wtg", "gateway")
            a = await runtime.update_inputs(*args, "a", b"a", {"active_power_setpoint": 12000.0})
            await asyncio.sleep(0.2)
            b = await runtime.update_inputs(*args, "b", b"b", {"active_power_setpoint": 13000.0})
            assert await runtime.get_input_execution("g", "gateway", "a") == ("APPLIED", a)
            assert b > a
            while state.completed_step < b:
                await asyncio.sleep(0.001)
            assert await runtime.get_input_execution("g", "gateway", "b") == ("APPLIED", b)
    finally:
        state.desired_state = "STOPPED"
        release.set()
        await asyncio.wait_for(task, 2)
