"""DG target-level concurrent Generation ownership regressions (FIND-Q)."""

from __future__ import annotations

import asyncio
from collections import deque
from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest

from data_generator.application.runtime import GenerationState, Runtime
from data_generator.application.settings import CurrentGeneratorSettings
from data_generator.application.ports.history import HistoryReaderPort
from data_generator.application.ports.output import OutputPort
from data_generator.domain.model import GeneratorError, OutputMapping, OutputTarget
from data_generator.domain.scenario import Scenario

pytestmark = [pytest.mark.module, pytest.mark.functional]


class _Writer:
    def __init__(self) -> None:
        self.claims: dict[str, set[OutputTarget]] = {}
        self.unsafe_gateways: frozenset[str] = frozenset()
        self.unsettled_gateways: frozenset[str] = frozenset()
        self.allow_settle = True
        self.rpc_durations: deque[tuple[float, str, float]] = deque()
        self.native_started: dict[str, int] = {}

    def has_claims(self, owner_id: str) -> bool:
        return bool(self.claims.get(owner_id))

    async def validate(self, scenario: Scenario) -> None:
        del scenario

    async def claim(self, scenario: Scenario, owner_id: str) -> None:
        self.claims[owner_id] = {mapping.target for mapping in scenario.mappings}

    async def release(self, scenario: Scenario, owner_id: str) -> bool:
        del scenario
        if not self.allow_settle:
            return False
        self.claims.pop(owner_id, None)
        return True

    async def wait_settled(self, gateway_ids: frozenset[str], timeout: float) -> bool:
        del gateway_ids, timeout
        return self.allow_settle

    async def close(self) -> bool:
        return self.allow_settle


class _ControlledRuntime(Runtime):
    async def _run(self, generation: GenerationState) -> None:
        generation.actual_state = "RUNNING"
        await asyncio.Event().wait()


def _scenario(name: str, device: str, target: OutputTarget) -> Scenario:
    return Scenario(
        scenario_id=name,
        version="1",
        description="",
        source={"kind": "simulation", "interval_seconds": 1.0},
        devices=(device,),
        points={(device, "p"): {"data_type": "float32"}},
        mappings=(OutputMapping(device, "p", target),),
        gateways={target.gateway_id: "test"},
    )


def _runtime(*scenarios: Scenario) -> tuple[_ControlledRuntime, _Writer]:
    writer = _Writer()
    settings = cast(
        CurrentGeneratorSettings,
        SimpleNamespace(
            revision="revision",
            scenarios={scenario.scenario_id: scenario for scenario in scenarios},
            root=Path("."),
            service={"output": {"grpc_timeout_seconds": 0.01}},
        ),
    )
    runtime = _ControlledRuntime(
        settings,
        cast(OutputPort, writer),
        history_reader=cast(HistoryReaderPort, None),
    )
    return runtime, writer


async def test_disjoint_targets_and_devices_run_and_stop_independently() -> None:
    scenarios = [
        _scenario("modbus", "d1", OutputTarget("g1", "a")),
        _scenario("ads", "d2", OutputTarget("g2", "b")),
        _scenario("iec104", "d3", OutputTarget("g3", "c")),
    ]
    runtime, writer = _runtime(*scenarios)
    try:
        generations = await asyncio.gather(
            *(runtime.start(scenario.scenario_id, None, "revision") for scenario in scenarios)
        )
        assert len({generation.generation_id for generation in generations}) == 3
        assert len(runtime._tasks) == 3
        first = await runtime.stop(generations[0].generation_id, "revision")
        assert first.actual_state == "STOPPED"
        assert len(runtime._tasks) == 2
        assert all(
            generation.generation_id in runtime._tasks for generation in generations[1:]
        )
        restarted = await runtime.start("modbus", None, "revision")
        assert restarted.generation_id != first.generation_id
        assert writer.has_claims(restarted.generation_id)
    finally:
        await runtime.shutdown()


async def test_conflicting_target_rejected_atomically() -> None:
    shared = OutputTarget("gateway", "same")
    runtime, _ = _runtime(
        _scenario("first", "d1", shared),
        _scenario("second", "d2", shared),
    )
    try:
        first = await runtime.start("first", None, "revision")
        with pytest.raises(GeneratorError, match="target ownership retained"):
            await runtime.start("second", None, "revision")
        assert len(runtime._tasks) == 1
        assert runtime._target_owners[shared] == first.generation_id
    finally:
        await runtime.shutdown()


async def test_same_device_with_distinct_targets_is_exclusive() -> None:
    runtime, _ = _runtime(
        _scenario("first", "same-device", OutputTarget("g1", "a")),
        _scenario("second", "same-device", OutputTarget("g2", "b")),
    )
    try:
        await runtime.start("first", None, "revision")
        with pytest.raises(GeneratorError, match="device ownership retained"):
            await runtime.start("second", None, "revision")
    finally:
        await runtime.shutdown()


async def test_unsettled_generation_keeps_target_and_device_ownership() -> None:
    target = OutputTarget("g1", "a")
    runtime, writer = _runtime(
        _scenario("first", "d1", target),
        _scenario("second", "d2", target),
    )
    try:
        first = await runtime.start("first", None, "revision")
        writer.allow_settle = False
        stopped = await runtime.stop(first.generation_id, "revision")
        assert stopped.actual_state == "STOPPING"
        with pytest.raises(GeneratorError, match="target ownership retained"):
            await runtime.start("second", None, "revision")
        writer.allow_settle = True
        await runtime.get_generation(first.generation_id)
        second = await runtime.start("second", None, "revision")
        assert second.generation_id != first.generation_id
    finally:
        writer.allow_settle = True
        await runtime.shutdown()
