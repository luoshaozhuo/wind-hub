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


async def test_full_generation_replays_terminal_results_after_stop(running):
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
        await runtime.update_inputs(*args, str(i), str(i).encode(), _P)
    assert len(state.request_history) == 10000
    batch = [runtime.update_inputs(*args, "fresh", b"fresh", _Q) for _ in range(12)]
    assert await asyncio.gather(*batch) == [2] * 12
    assert len(state.pending_inputs) == 2
    assert len(state.request_history) < 10000
    assert len(state.overwritten) < 10000
    assert not state.expired_inputs and not state.partially_applied
    assert await runtime.get_input_execution("g", "gateway", "fresh") == ("PENDING", 2)
    assert await runtime.get_input_execution("g", "other", "last") == ("UNKNOWN", 0)
    state.actual_state = "STOPPED"
    for key, status in (("old", "OVERWRITTEN"), ("pair", "PARTIAL"), ("last", "APPLIED")):
        assert await runtime.get_input_execution("g", "gateway", key) == (status, 1)
        assert await runtime.update_inputs(*args, key, key.encode(), _P) == 1
    assert await runtime.get_input_execution("g", "gateway", "late") == ("EXPIRED", 0)
    with pytest.raises(GeneratorError, match="expired"):
        await runtime.update_inputs(*args, "late", b"late", _Q)
    with pytest.raises(GeneratorError, match="different input"):
        await runtime.update_inputs(*args, "last", b"conflict", _Q)
    assert len(state.pending_inputs) == 2


async def test_archive_failure_preserves_old_evidence_and_allows_recovery(running, tmp_path):
    runtime, state = running
    state.request_history.update({("a", str(i)): (b"v", 1) for i in range(10000)})
    args = ("g", "wtg", "a", "new", b"p", _P)
    with pytest.raises(GeneratorError, match="pending"):
        await runtime.update_inputs(*args)
    state.current_step = state.completed_step = 1
    bad = tmp_path / "blocked"
    bad.touch()
    state.bound_settings.service["recording"] = {"directory": str(bad)}
    with pytest.raises(GeneratorError, match="archive write"):
        await runtime.update_inputs(*args)
    assert len(state.request_history) == 10000 and not state.pending_inputs
    assert await runtime.get_input_execution("g", "a", "0") == ("APPLIED", 1)
    bad.unlink()
    assert await runtime.update_inputs(*args) == 2
    assert await runtime.get_input_execution("g", "a", "0") == ("APPLIED", 1)


async def test_cancel_after_commit_preserves_retry_and_step(running, monkeypatch):
    """归档落盘后、热表释放前取消，下一次预约使用最新模型步。"""
    runtime, state = running
    state.request_history.update({("a", str(i)): (b"v", 1) for i in range(10000)})
    state.current_step = state.completed_step = 1
    saved = state.archive.store
    committed = asyncio.Event()

    async def pause(rows, directory):
        await saved(rows, directory)
        committed.set()
        await asyncio.Event().wait()

    args = ("g", "wtg", "a", "retry", b"retry", _P)
    with monkeypatch.context() as patch:
        patch.setattr(state.archive, "store", pause)
        pending = asyncio.create_task(runtime.update_inputs(*args))
        await asyncio.wait_for(committed.wait(), 5)
        pending.cancel()
        with pytest.raises(asyncio.CancelledError):
            await pending
    assert not state.pending_inputs and len(state.request_history) == 10000

    async def advance(rows, directory):
        await saved(rows, directory)
        state.current_step = state.completed_step = 2

    monkeypatch.setattr(state.archive, "store", advance)
    assert await runtime.update_inputs(*args) == 3
    assert await runtime.update_inputs("g", "wtg", "a", "0", b"v", _P) == 1
    assert len(state.pending_inputs) == 1


async def test_archive_read_error_cannot_reexecute_old_write(running, monkeypatch):
    import sqlite3

    runtime, state = running
    state.request_history.update({("a", str(i)): (b"v", 1) for i in range(10000)})
    state.current_step = state.completed_step = 1
    await state.reserve_history_space()

    def unavailable(key):
        raise sqlite3.OperationalError("unavailable")

    args = ("g", "wtg", "a", "0", b"v", _P)
    with monkeypatch.context() as patch:
        patch.setattr(state.archive, "_lookup", unavailable)
        with pytest.raises(GeneratorError, match="archive lookup"):
            await runtime.update_inputs(*args)
    assert await runtime.update_inputs(*args) == 1
    assert not state.pending_inputs
