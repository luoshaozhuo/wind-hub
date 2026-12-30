"""验证同代长期运行、失效与覆盖终态的幂等性。"""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import Mock

import pytest
import pytest_asyncio

from data_generator.application.physical_engine import PhysicalEngine
from data_generator.application.runtime import GenerationState, Runtime
from data_generator.application.settings import CurrentGeneratorSettings
from data_generator.domain.model import GeneratorError
from tests.data_generator.models.test_iec104_physical_projection import _turbine_scenario

pytestmark = [pytest.mark.module, pytest.mark.reliability, pytest.mark.asyncio]
_P = {"active_power_setpoint": 12000.0}
_Q = {"reactive_power_setpoint": 500.0}


@pytest_asyncio.fixture
async def running(tmp_path: Path, make_params, make_weather_config):
    scene = _turbine_scenario(make_params, make_weather_config)
    settings = CurrentGeneratorSettings({}, {scene.scenario_id: scene}, "r", None, tmp_path)
    runtime = Runtime(settings, Mock(), history_reader=Mock())
    state = GenerationState(
        "g", scene, settings, actual_state="RUNNING", physical_engine=PhysicalEngine(scene)
    )
    runtime.generations["g"] = state

    async def wait_for_stop() -> None:
        await asyncio.Event().wait()

    task = asyncio.create_task(wait_for_stop())
    runtime._tasks["g"] = task
    try:
        yield runtime, state
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


async def test_full_generation_replays_terminal_results_after_stop(running, monkeypatch):
    clock = Mock()
    monkeypatch.setattr("data_generator.application.runtime.time", clock)
    clock.time_ns.return_value = 10**12
    expiry = 10**12 + 200_000_000
    runtime, state = running
    args = ("g", "wtg", "gateway")
    await runtime.update_inputs(*args, "pair", b"pair", _P | _Q)
    await runtime.update_inputs(*args, "old", b"old", _P)
    await runtime.update_inputs(*args, "last", b"last", _P)
    with pytest.raises(GeneratorError, match="expired"):
        await runtime.update_inputs(*args, "late", b"late", _Q, expires_ns=1)
    runtime._install_inputs(state, 1)
    state.physical_engine.advance(0.05, 1)
    state.completed_step = 1
    for i in range(9996):
        await runtime.update_inputs(
            *args, str(i), str(i).encode(), _P, expires_ns=expiry if i == 0 else None
        )
    with pytest.raises(GeneratorError, match="capacity"):
        await runtime.update_inputs(*args, "fresh", b"fresh", _Q)
    assert len(state.request_history) == 10000
    assert await runtime.get_input_execution("g", "gateway", "late") == ("EXPIRED", 0)
    clock.time_ns.return_value += 61_000_000_000
    batch = [runtime.update_inputs(*args, "fresh", b"fresh", _Q) for _ in range(12)]
    assert await asyncio.gather(*batch) == [2] * 12
    assert len(state.pending_inputs) == 2
    assert len(state.request_history) == 9999
    assert ("gateway", "late") not in state.request_history
    assert ("gateway", "0") not in state.request_history
    with pytest.raises(GeneratorError, match="expired"):
        await runtime.update_inputs(*args, "0", b"0", _P, expires_ns=expiry)
    assert len(state.pending_inputs) == 2
    assert await runtime.get_input_execution("g", "gateway", "fresh") == ("PENDING", 2)
    assert await runtime.get_input_execution("g", "other", "last") == ("UNKNOWN", 0)
    state.actual_state = "STOPPED"
    for key, status in (("old", "OVERWRITTEN"), ("pair", "PARTIAL"), ("last", "APPLIED")):
        assert await runtime.get_input_execution("g", "gateway", key) == (status, 1)
        assert await runtime.update_inputs(*args, key, key.encode(), _P) == 1
    assert len(state.request_history) == 10000
    assert await runtime.get_input_execution("g", "gateway", "0") == ("EXPIRED", 0)
    with pytest.raises(GeneratorError, match="expired"):
        await runtime.update_inputs(*args, "0", b"0", _P, expires_ns=expiry)
    with pytest.raises(GeneratorError, match="different input"):
        await runtime.update_inputs(*args, "last", b"conflict", _Q)
    assert len(state.pending_inputs) == 2
