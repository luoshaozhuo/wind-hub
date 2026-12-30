"""DG target-level concurrent Generation ownership regressions (FIND-Q)."""

from __future__ import annotations

import asyncio
from collections import deque
from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest

from data_generator.application.ports.history import HistoryReaderPort
from data_generator.application.ports.output import OutputPort
from data_generator.application.runtime import GenerationState, Runtime
from data_generator.application.settings import CurrentGeneratorSettings
from data_generator.domain.model import (
    DataBatch,
    DeliveryResult,
    GeneratorError,
    OutputMapping,
    OutputTarget,
)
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
            service={"output": {"grpc_timeout_seconds": 0.01}, "buffer": {"max_batches": 2}},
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
        assert all(generation.generation_id in runtime._tasks for generation in generations[1:])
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


@pytest.mark.parametrize("read_status", [True, False])
async def test_unsettled_generation_keeps_target_and_device_ownership(read_status: bool) -> None:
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
        if read_status:
            await runtime.get_generation(first.generation_id)
        second = await runtime.start("second", None, "revision")
        assert second.generation_id != first.generation_id
    finally:
        writer.allow_settle = True
        await runtime.shutdown()


class _FleetWriter(_Writer):
    async def drain(self) -> None:
        # 夹具仅同步入队，没有在途 RPC。
        return None

    def __init__(self) -> None:
        super().__init__()
        self.batches: asyncio.Queue[DataBatch] = asyncio.Queue()
        self.lose_lease = False

    async def send(self, scenario: Scenario, batch: DataBatch) -> list[DeliveryResult]:
        assert self.has_claims(batch.source_id)
        self.batches.put_nowait(batch)
        if self.lose_lease:
            return [DeliveryResult(m.target, "FAILED", "LEASE_LOST") for m in scenario.mappings]
        return [DeliveryResult(m.target, "SUCCESS") for m in scenario.mappings]


@pytest.mark.parametrize("count", [30, 100, 300])
async def test_fleet_runtime_stops_on_lost_lease_and_requires_explicit_restart(
    count: int,
    record_property,
) -> None:
    """真实调度到输出端口，独立核对每步原始数据，端口回执仅作为交付证据。"""
    devices = tuple(f"wtg-{i}" for i in range(count))
    scenario = Scenario(
        scenario_id="fleet",
        version="1",
        description="",
        source={"kind": "simulation", "interval_seconds": 0.05},
        devices=devices,
        points={
            (name, "p"): {
                "data_type": "float64",
                "model": {"kind": "random", "minimum": float(i), "maximum": float(i)},
            }
            for i, name in enumerate(devices)
        },
        mappings=tuple(OutputMapping(name, "p", OutputTarget("g1", name)) for name in devices),
        gateways={"g1": "test"},
    )
    writer = _FleetWriter()
    settings = _runtime(scenario)[0].settings
    runtime = Runtime(
        settings, cast(OutputPort, writer), history_reader=cast(HistoryReaderPort, None)
    )
    try:
        async with asyncio.timeout(15):
            began = asyncio.get_running_loop().time()
            generation = await runtime.start("fleet", None, "revision")
            previous = 0
            for _ in range(5):
                batch = await writer.batches.get()
                assert batch.source_id == generation.generation_id and batch.sequence > previous
                previous = batch.sequence
                assert len(batch.points) == count
                assert {(v.device_id, v.point_id): v.value for v in batch.points} == {
                    (name, "p"): float(i) for i, name in enumerate(devices)
                }
            elapsed = asyncio.get_running_loop().time() - began
            record_property("source_points_per_second", 5 * count / elapsed)
            assert runtime.counters["confirmed"] == 5 * count
            writer.lose_lease = True
            await writer.batches.get()
            while writer.has_claims(generation.generation_id):
                await asyncio.sleep(0.01)
            assert generation.terminal_state == "FAILED"
            assert "lease lost" in generation.last_error
            assert runtime.counters["failed"] == count
            writer.lose_lease = False
            restarted = await runtime.start("fleet", None, "revision")
            assert restarted.generation_id != generation.generation_id
            assert (await writer.batches.get()).source_id == restarted.generation_id
            await runtime.stop(restarted.generation_id, "revision")
            assert restarted.actual_state == "STOPPED" and not writer.claims
            await asyncio.sleep(0.15)
            assert writer.batches.empty() and not runtime._tasks
    finally:
        await runtime.shutdown()


@pytest.mark.parametrize(("elapsed", "expected"), [(1.01, 2), (2.01, 3), (4.9, 5)])
async def test_delivery_overrun_keeps_open_step_without_replaying_closed_steps(
    elapsed: float, expected: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    """交付越过周期边界时只发送当前步，关闭的周期只计跳期。"""
    from data_generator.application import runtime as runtime_module

    scenario = _scenario("plant", "d", OutputTarget("g", "p"))
    scenario.points["d", "p"]["model"] = {"kind": "random"}
    runtime, writer = _runtime(scenario)
    generation = GenerationState("run", scenario, runtime.settings)
    clock = 0.0
    sequences: list[int] = []

    async def sleep(delay: float) -> None:
        nonlocal clock
        clock += delay

    async def send(source: Scenario, batch: DataBatch) -> list[DeliveryResult]:
        nonlocal clock
        sequences.append(batch.sequence)
        if len(sequences) == 1:
            clock += elapsed
        else:
            generation.desired_state = "STOPPED"
        return [DeliveryResult(source.mappings[0].target, "SUCCESS")]

    monkeypatch.setattr(
        runtime_module, "time", SimpleNamespace(monotonic=lambda: clock, time_ns=lambda: 0)
    )
    monkeypatch.setattr(
        runtime_module,
        "asyncio",
        SimpleNamespace(
            sleep=sleep,
            create_task=asyncio.create_task,
            wait=asyncio.wait,
            current_task=asyncio.current_task,
        ),
    )
    monkeypatch.setattr(writer, "send", send, raising=False)
    await runtime._simulate(generation)
    assert sequences == [1, expected]
    assert runtime.counters["skipped_steps"] == expected - 2
    assert clock == pytest.approx(1.0 + elapsed)


@pytest.mark.parametrize("cancel", [True, False])
async def test_model_advances_once_while_delivery_is_blocked(
    cancel: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    scenario = _scenario("plant", "d", OutputTarget("g", "p"))
    scenario.points["d", "p"]["model"] = {"kind": "random"}
    scenario.source["interval_seconds"] = 0.02
    runtime, writer = _runtime(scenario)
    generation = GenerationState("run", scenario, runtime.settings)
    runtime.settings.service["output"]["grpc_timeout_seconds"] = 2.0
    recorded: list[int] = []
    sent: list[int] = []
    ready = asyncio.Event()
    release = asyncio.Event()
    settled = asyncio.Event()

    async def record(
        state: GenerationState, batch: DataBatch, *, execution_only: bool = False
    ) -> None:
        if not execution_only:
            recorded.append(batch.sequence)
            if len(recorded) == 2:
                ready.set()

    async def send(source: Scenario, batch: DataBatch) -> list[DeliveryResult]:
        sent.append(batch.sequence)
        try:
            await release.wait()
            raise GeneratorError("lost lease")
        finally:
            settled.set()

    monkeypatch.setattr(runtime, "_record", record)
    monkeypatch.setattr(writer, "send", send, raising=False)
    task = asyncio.create_task(runtime._simulate(generation))
    try:
        await asyncio.wait_for(ready.wait(), 2)
        await asyncio.sleep(0.06)
        assert len(recorded) == 2 and sent == recorded[:1]
        if cancel:
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        else:
            release.set()
            with pytest.raises(GeneratorError, match="lost lease"):
                await task
        assert runtime.counters.get("failed_periods", 0) == int(not cancel)
        assert settled.is_set() and sent == recorded[:1]
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


async def test_batch_accounting_preserves_unsent_and_failure_evidence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from dataclasses import replace
    from datetime import UTC, datetime

    targets = tuple(OutputTarget("gw", point) for point in ("p", "q", "r"))
    scenario = replace(
        _scenario("plant", "d", targets[0]),
        mappings=tuple(OutputMapping("d", "p", t) for t in targets),
    )
    runtime, writer = _runtime(scenario)
    generation = GenerationState("gen", scenario, runtime.settings)
    replies = [
        DeliveryResult(targets[0], "SUCCESS"),
        DeliveryResult(targets[1], "FAILED", "BACKPRESSURE_TIMEOUT"),
        DeliveryResult(targets[2], "UNKNOWN", "RPC_TIMEOUT"),
    ]

    async def send(source: Scenario, batch: DataBatch) -> list[DeliveryResult]:
        return replies

    monkeypatch.setattr(writer, "send", send, raising=False)
    assert await runtime._emit(generation, 1, datetime.now(UTC), {("d", "p"): 1.0}) == "UNKNOWN"
    replies[1] = DeliveryResult(targets[1], "FAILED", "LEASE_LOST")
    replies[2] = DeliveryResult(targets[2], "SUCCESS")
    with pytest.raises(GeneratorError, match="lease lost"):
        await runtime._emit(generation, 2, datetime.now(UTC), {("d", "p"): 2.0})
    assert runtime.counters["attempted"] == 5
    assert runtime.counters["confirmed"] == 3
    assert runtime.counters["unknown"] == 1
    assert runtime.counters["failed"] == 2
    assert runtime.gateway_counts["gw"] == {"SUCCESS": 3, "FAILED": 2, "UNKNOWN": 1}
    assert runtime.target_counts[targets[1]]["FAILED"] == 2
    assert runtime.last_targets[targets[1]].error_code == "LEASE_LOST"


@pytest.mark.parametrize("record_in_progress", [False, True])
async def test_slow_output_does_not_stop_model_or_republish_closed_periods(
    monkeypatch: pytest.MonkeyPatch,
    record_in_progress: bool,
) -> None:
    scenario = _scenario("plant", "d", OutputTarget("g", "p"))
    scenario.points["d", "p"]["model"] = {"kind": "random"}
    scenario.source["interval_seconds"] = 0.02
    runtime, writer = _runtime(scenario)
    runtime.settings.service["buffer"]["max_batches"] = 8
    runtime.settings.service["output"]["grpc_timeout_seconds"] = 2.0
    generation = GenerationState("run", scenario, runtime.settings)
    recorded: list[int] = []
    sent: list[int] = []
    release = asyncio.Event()

    async def record(
        state: GenerationState, batch: DataBatch, *, execution_only: bool = False
    ) -> None:
        if not execution_only:
            recorded.append(batch.sequence)
            if len(recorded) == 6:
                assert sent == recorded[:1]
                release.set()
                if record_in_progress:
                    # 第六步已算完，记录尚未返回；在这一间隙让上一批完成交付。
                    await asyncio.sleep(0)
                    assert sent == recorded[:1]

    async def send(source: Scenario, batch: DataBatch) -> list[DeliveryResult]:
        sent.append(batch.sequence)
        if len(sent) == 1:
            await release.wait()
        else:
            generation.desired_state = "STOPPED"
        return [DeliveryResult(source.mappings[0].target, "SUCCESS")]

    monkeypatch.setattr(runtime, "_record", record)
    monkeypatch.setattr(writer, "send", send, raising=False)
    await asyncio.wait_for(runtime._simulate(generation), 3)
    assert sent == [recorded[0], recorded[5]]
    assert runtime.counters["missed_output_periods"] == 4
    assert runtime.counters["confirmed"] == 2


async def test_full_output_buffer_times_out_and_settles_sender(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    scenario = _scenario("plant", "d", OutputTarget("g", "p"))
    scenario.points["d", "p"]["model"] = {"kind": "random"}
    scenario.source["interval_seconds"] = 0.02
    runtime, writer = _runtime(scenario)
    runtime.settings.service["buffer"]["max_batches"] = 1
    generation = GenerationState("run", scenario, runtime.settings)
    settled = asyncio.Event()

    async def send(source: Scenario, batch: DataBatch) -> list[DeliveryResult]:
        try:
            await asyncio.Event().wait()
        finally:
            settled.set()
        raise AssertionError

    monkeypatch.setattr(writer, "send", send, raising=False)
    with pytest.raises(GeneratorError, match="output buffer timeout"):
        await asyncio.wait_for(runtime._simulate(generation), 2)
    assert settled.is_set()
    assert runtime.counters["output_backpressure"] == 1
    assert runtime.counters["failed_periods"] == 1
