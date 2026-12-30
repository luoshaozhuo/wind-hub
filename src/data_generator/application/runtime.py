"""Concurrent target-isolated Generations with safe I/O ownership."""

from __future__ import annotations

import asyncio
import base64
import contextlib
import logging
import math
import time
import uuid
from asyncio import Event
from collections import defaultdict, deque
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from core.application.cadence import first_tick_delay
from data_generator.application.input_archive import Entry, Identity, InputArchive, Record
from data_generator.application.physical_engine import PhysicalEngine
from data_generator.application.ports.history import HistoryReaderPort
from data_generator.application.ports.output import OutputPort
from data_generator.application.ports.recording import RecordingPort
from data_generator.application.replay import decode_value, replay_deadline
from data_generator.application.settings import CurrentGeneratorSettings
from data_generator.application.simulation import SimulationCoordinator
from data_generator.domain.model import (
    DataBatch,
    DataPoint,
    DeliveryResult,
    GeneratorError,
    OutputTarget,
    Scalar,
)
from data_generator.domain.scenario import Scenario
from data_generator.domain.services.inputs import (
    WEATHER_INPUTS,
    validate_input,
    validate_weather_input,
    writable_inputs,
)

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class GenerationState:
    generation_id: str
    scenario: Scenario
    bound_settings: CurrentGeneratorSettings
    actual_state: str = "STARTING"
    desired_state: str = "RUNNING"
    last_error: str = ""
    started_at: datetime | None = None
    terminal_state: str | None = None
    physical_engine: PhysicalEngine | None = None
    current_step: int = 0
    completed_step: int = 0
    overwritten: dict[tuple[str, str], set[str]] = field(default_factory=dict)
    partially_applied: set[tuple[str, str]] = field(default_factory=set)
    expired_inputs: set[tuple[str, str]] = field(default_factory=set)
    pending_inputs: list[
        tuple[int, str, dict[str, float | int], tuple[str, str], int, int | None]
    ] = field(default_factory=list)
    request_history: dict[tuple[str, str], tuple[bytes, int]] = field(default_factory=dict)
    archive: InputArchive = field(default_factory=InputArchive)
    installed_devices: set[str] = field(default_factory=set)

    def _status(self, key: Identity, step: int) -> str:
        if key in self.expired_inputs:
            return "EXPIRED"
        if key in self.overwritten:
            if key not in self.partially_applied:
                return "OVERWRITTEN"
            if self.completed_step >= step:
                return "PARTIAL"
        if self.completed_step >= step:
            return "APPLIED"
        if self.actual_state == "RUNNING" and self.desired_state == "RUNNING":
            return "PENDING"
        return "UNKNOWN"

    async def input_record(self, key: Identity) -> Record | None:
        """按调用方及请求身份查找本代唯一结果。"""
        item = self.request_history.get(key)
        if item is None:
            return await self.archive.lookup(key)
        return item[0], item[1], self._status(key, item[1])

    async def reserve_history_space(self) -> None:
        """保留原内存上限，只有不可变终态可以移出热表。"""
        if len(self.request_history) < 10000:
            return
        rows: list[Entry] = []
        for key, (digest, step) in self.request_history.items():
            status = self._status(key, step)
            if status in {"PENDING", "UNKNOWN"}:
                continue
            replaced = ",".join(sorted(self.overwritten.get(key, ())))
            rows.append((*key, digest, step, status, replaced))
            if len(rows) == 256:
                break
        if not rows:
            raise GeneratorError("generation pending input capacity exceeded")
        directory = self.bound_settings.service.get("recording", {}).get(
            "directory", self.bound_settings.root
        )
        await self.archive.store(rows, Path(directory))
        for caller, request_id, *_ in rows:
            identity = (caller, request_id)
            del self.request_history[identity]
            self.overwritten.pop(identity, None)
            self.partially_applied.discard(identity)
            self.expired_inputs.discard(identity)


@dataclass(frozen=True, slots=True)
class RuntimeEvent:
    event_id: str
    timestamp: datetime
    severity: str
    source: str
    error_code: str
    message: str


class Runtime:
    """State transitions and ownership changes share one serialized control lock."""

    def __init__(
        self,
        settings: CurrentGeneratorSettings,
        writer: OutputPort,
        recorder: RecordingPort | None = None,
        *,
        history_reader: HistoryReaderPort,
        observe_input: Callable[[str, str, str, int, int, int], None] | None = None,
    ) -> None:
        self._observe_input = observe_input
        self.settings = settings
        self.writer = writer
        self._recorder = recorder
        self._history_reader = history_reader
        self.generations: dict[str, GenerationState] = {}
        self.events: deque[RuntimeEvent] = deque(maxlen=1000)
        self._tasks: dict[str, asyncio.Task[None]] = {}
        self._target_owners: dict[OutputTarget, str] = {}
        self._device_owners: dict[str, str] = {}
        self._lock = asyncio.Lock()
        self._settlement_lock = asyncio.Lock()
        self.last_targets: dict[OutputTarget, DeliveryResult] = {}
        self.target_counts: dict[OutputTarget, dict[str, int]] = {}
        self.gateway_counts: dict[str, dict[str, int]] = defaultdict(
            lambda: {"SUCCESS": 0, "FAILED": 0, "UNKNOWN": 0}
        )
        self.last_batch_status = "NONE"
        self.observations: deque[tuple[float, str, float]] = deque(maxlen=4096)
        self.latest_replay_timestamp: datetime | None = None
        self.replay_speed: float | None = None
        self.counters: dict[str, int] = {
            "generated": 0,
            "batches": 0,
            "replay_read": 0,
            "attempted": 0,
            "confirmed": 0,
            "failed": 0,
            "unknown": 0,
            "partial_batches": 0,
            "unknown_batches": 0,
            "skipped_steps": 0,
            "missed_output_periods": 0,
            "output_backpressure": 0,
        }

    def record(self, severity: str, source: str, error_code: str, message: str) -> None:
        self.events.append(
            RuntimeEvent(
                str(uuid.uuid4()),
                datetime.now(UTC),
                severity,
                source,
                error_code,
                message,
            )
        )
        logger.log(
            logging.ERROR
            if severity == "ERROR"
            else logging.WARNING
            if severity == "WARNING"
            else logging.INFO,
            "%s: %s",
            error_code,
            message,
            extra={"source_id": source, "stage": error_code},
        )

    @staticmethod
    def _gateway_keys(generation: GenerationState) -> frozenset[str]:
        return frozenset(mapping.target.gateway_id for mapping in generation.scenario.mappings)

    def _blocked(self, generation: GenerationState) -> bool:
        keys = self._gateway_keys(generation)
        return self.writer.has_claims(generation.generation_id) or bool(
            keys & (self.writer.unsafe_gateways | self.writer.unsettled_gateways)
        )

    def _reconcile_locked(self) -> None:
        """Release only settled Generation reservations, retaining unsafe I/O ownership."""
        for generation_id, task in tuple(self._tasks.items()):
            if not task.done():
                continue
            generation = self.generations[generation_id]
            if self._blocked(generation):
                generation.actual_state = (
                    "FAILED" if generation.terminal_state == "FAILED" else "STOPPING"
                )
                if not generation.last_error:
                    generation.last_error = "UNSETTLED_GATEWAY_OUTPUT"
                continue
            if generation.desired_state == "STOPPED":
                generation.actual_state = "STOPPED"
            elif generation.terminal_state is not None:
                generation.actual_state = generation.terminal_state
            for mapping in generation.scenario.mappings:
                if self._target_owners.get(mapping.target) == generation_id:
                    self._target_owners.pop(mapping.target)
            for device_id in generation.scenario.devices:
                if self._device_owners.get(device_id) == generation_id:
                    self._device_owners.pop(device_id)
            self._tasks.pop(generation_id)

    async def get_generation(self, generation_id: str) -> GenerationState | None:
        """Reconcile or safely re-probe completed ownership before reporting state."""
        async with self._lock:
            self._reconcile_locked()
            generation = self.generations.get(generation_id)
            retry = (
                generation is not None
                and generation_id in self._tasks
                and self._tasks[generation_id].done()
                and self._blocked(generation)
            )
        if retry and generation is not None:
            timeout = float(
                generation.bound_settings.service.get("output", {}).get(
                    "grpc_timeout_seconds",
                    3.0,
                )
            )
            try:
                await self._settle_finished(generation, timeout)
            except (OSError, RuntimeError, ValueError) as exc:
                self.record("WARNING", generation_id, "SETTLEMENT_ERROR", str(exc))
            async with self._lock:
                self._reconcile_locked()
        return generation

    async def get_input_execution(
        self, generation_id: str, caller: str, request_id: str
    ) -> tuple[str, int]:
        """Report only request-specific evidence after a physical step completed."""
        async with self._lock:
            generation = self.generations.get(generation_id)
            if generation is None:
                return "UNKNOWN", 0
            record = await generation.input_record((caller, request_id))
            return ("UNKNOWN", 0) if record is None else (record[2], record[1])

    async def update_inputs(
        self,
        generation_id: str,
        device_id: str,
        caller: str,
        request_id: str,
        fingerprint: bytes,
        values: dict[str, Scalar],
        *,
        expires_ns: int | None = None,
    ) -> int:
        """Validate the entire batch and reserve exactly one future step."""
        received_ns = time.time_ns()
        async with self._lock:
            state = self.generations.get(generation_id)
            if state is None:
                raise GeneratorError("generation not found")
            history_key = (caller, request_id)
            # A previously accepted identity must remain queryable after STOP
            # or configuration revision changes; replay never adds model input.
            record = await state.input_record(history_key)
            if record is not None:
                previous, step, status = record
                if previous != fingerprint:
                    raise GeneratorError("request_id already used with different input")
                if status == "EXPIRED":
                    raise GeneratorError("execution expired")
                return step
            if (
                generation_id not in self._tasks
                or state.desired_state != "RUNNING"
                or state.actual_state != "RUNNING"
                or state.physical_engine is None
            ):
                raise GeneratorError("generation is not active for physical input control")
            engine = state.physical_engine
            if device_id not in state.scenario.devices or device_id not in engine.models:
                raise GeneratorError("physical device not found in Generation")
            kind = engine.kinds[device_id]
            specs = writable_inputs(kind)
            weather_id = engine.weather_refs.get(device_id)
            verified: dict[str, float | int] = {}
            for point_id, value in values.items():
                # 点名与物理模型输入键的桥接（与输出侧一致）：显式 variable_id
                # 绑定优先，未绑定时点名即模型键。
                variable_id = str(
                    state.scenario.points.get((device_id, point_id), {}).get(
                        "variable_id", point_id
                    )
                )
                if variable_id in {
                    "start_pulse",
                    "stop_pulse",
                    "inertia_target",
                    "inertia_mode",
                    "reactive_blocked",
                } and (
                    device_id not in engine.auxiliary
                    or engine.inputs[device_id].get("remote_control_enabled") != 1
                    or (device_id, point_id) not in state.scenario.points
                ):
                    raise GeneratorError("station input requires a bound remote simulator")
                if variable_id in specs:
                    if engine.controller_modes[device_id] == "ppc" and variable_id in {
                        "active_power_setpoint",
                        "reactive_power_setpoint",
                    }:
                        raise GeneratorError("PPC owns this device setpoint")
                    verified[variable_id] = validate_input(value, specs[variable_id])
                elif (
                    variable_id in WEATHER_INPUTS
                    and variable_id != "turbulence_intensity"
                    and weather_id is not None
                ):
                    verified[variable_id] = validate_weather_input(
                        value, WEATHER_INPUTS[variable_id]
                    )
                else:
                    raise GeneratorError(f"unknown or non-writable model input: {point_id}")
            if not verified:
                raise GeneratorError("input batch must not be empty")
            await state.reserve_history_space()
            # 归档期间模型仍能推进，必须按最新步骤和剩余期限预约。
            if state.actual_state != "RUNNING" or state.desired_state != "RUNNING":
                raise GeneratorError("generation is not active for physical input control")
            effective_step = state.current_step + 1
            if expires_ns is not None and time.time_ns() >= expires_ns:
                state.request_history[history_key] = (fingerprint, 0)
                state.expired_inputs.add(history_key)
                raise GeneratorError("execution expired")
            # 同一模型步内按物理输入键覆盖。后继过期也不能复活已替代的旧值。
            continuous = verified.keys() & {
                "active_power_setpoint",
                "reactive_power_setpoint",
                "power_limit_setpoint",
                "soc_target",
                "inertia_target",
                "agc_power_setpoint",
                "avc_voltage_setpoint",
                "avc_reactive_setpoint",
            }
            if continuous:
                for step, device, prior, identity, _, _ in state.pending_inputs:
                    if step != effective_step or device != device_id:
                        continue
                    replaced = continuous.intersection(prior)
                    if not replaced:
                        continue
                    state.overwritten.setdefault(identity, set()).update(replaced)
                    for name in replaced:
                        del prior[name]
                    if prior:
                        state.partially_applied.add(identity)
                    else:
                        state.partially_applied.discard(identity)
                state.pending_inputs[:] = [entry for entry in state.pending_inputs if entry[2]]
            state.pending_inputs.append(
                (effective_step, device_id, verified, history_key, received_ns, expires_ns)
            )
            state.request_history[history_key] = (fingerprint, effective_step)
            return effective_step

    def _install_inputs(self, generation: GenerationState, step: int) -> None:
        """Called on the event loop before advancing each discrete physical step."""
        engine = generation.physical_engine
        if engine is None:
            return
        due = [item for item in generation.pending_inputs if item[0] <= step]
        generation.pending_inputs = [item for item in generation.pending_inputs if item[0] > step]
        for _, device, values, identity, received_ns, expires_ns in due:
            request_id = identity[1]
            weather_id = engine.weather_refs.get(device)
            external = {key: float(value) for key, value in values.items() if key in WEATHER_INPUTS}
            model = {
                key: float(value) for key, value in values.items() if key not in WEATHER_INPUTS
            }
            # 在同一事件循环内整批安装，最后一次检查之后不再让出执行权。
            if expires_ns is not None and time.time_ns() >= expires_ns:
                generation.expired_inputs.add(identity)
                continue
            previous = engine.inputs[device].copy() if model and expires_ns is not None else None
            weather = engine.weather[weather_id] if external and weather_id is not None else None
            prior_weather = (
                (weather.mean, weather.turbulence, weather.direction) if weather else None
            )
            if external:
                if weather_id is None:
                    raise GeneratorError("weather input has no bound weather reference")
                engine.set_weather_inputs(weather_id, external)
            if model:
                engine.set_inputs(device, model)
            installed_ns = time.time_ns()
            if expires_ns is not None and installed_ns >= expires_ns:
                # 若临界段内发生抢占，在模型推进或发布之前撤销本次整批变更。
                if previous is not None:
                    engine.inputs[device] = previous
                if prior_weather is not None and weather is not None:
                    weather.mean, weather.turbulence, weather.direction = prior_weather
                generation.expired_inputs.add(identity)
                continue
            # 过期回滚不能改变交付顺序。补算步累积到下一次真实输出。
            generation.installed_devices.add(device)
            if self._observe_input:
                try:
                    self._observe_input(
                        generation.generation_id,
                        device,
                        request_id,
                        step,
                        received_ns,
                        installed_ns,
                    )
                except Exception:
                    logging.getLogger(__name__).exception("Input timing observation failed")
        generation.current_step = step

    def _prune_terminal_generations(self) -> None:
        """Bound retained read-only generation evidence without retiring ownership."""
        maximum = 1024
        if len(self.generations) < maximum:
            return
        for generation_id, generation in tuple(self.generations.items()):
            if len(self.generations) < maximum:
                break
            if generation_id in self._tasks or generation.actual_state not in {
                "COMPLETED",
                "FAILED",
                "STOPPED",
            }:
                continue
            if self._blocked(generation):
                continue
            self.generations.pop(generation_id, None)

    def _start_scenario(self, scenario_id: str, version: str | None, revision: str) -> Scenario:
        if revision and revision != self.settings.revision:
            raise GeneratorError("expected_revision mismatch")
        scenario = self.settings.scenarios.get(scenario_id)
        if scenario is None:
            raise GeneratorError("scenario not found")
        if version is not None and version != scenario.version:
            raise GeneratorError("scenario version unavailable")
        if (
            not scenario.devices
            or not scenario.mappings
            or len({m.target for m in scenario.mappings}) != len(scenario.mappings)
        ):
            raise GeneratorError("invalid or conflicting source target set")
        return scenario

    async def start(self, scenario_id: str, version: str | None, revision: str) -> GenerationState:
        """仅复查已结束且与本次启动冲突的旧代，等待期间不占运行锁。"""
        async with self._lock:
            scenario = self._start_scenario(scenario_id, version, revision)
            owners = {self._device_owners[d] for d in scenario.devices if d in self._device_owners}
            owners.update(
                self._target_owners[m.target]
                for m in scenario.mappings
                if m.target in self._target_owners
            )
            unsafe = set(scenario.gateways) & (
                self.writer.unsafe_gateways | self.writer.unsettled_gateways
            )
            finished = [
                key
                for key, task in self._tasks.items()
                if task.done()
                and (
                    key in owners or unsafe.intersection(self._gateway_keys(self.generations[key]))
                )
            ]
        for key in finished:
            await self.get_generation(key)
        async with self._lock:
            scenario = self._start_scenario(scenario_id, version, revision)
            self._reconcile_locked()
            self._prune_terminal_generations()
            devices = set(scenario.devices)
            targets = [item.target for item in scenario.mappings]
            conflicting_targets = sorted(
                (target for target in targets if target in self._target_owners),
                key=lambda target: (target.gateway_id, target.variable_id),
            )
            if conflicting_targets:
                raise GeneratorError(
                    f"target ownership retained: "
                    f"{[(t.gateway_id, t.variable_id) for t in conflicting_targets]}"
                )
            conflicting_devices = sorted(devices & self._device_owners.keys())
            if conflicting_devices:
                raise GeneratorError(f"device ownership retained: {conflicting_devices}")
            unsafe = set(scenario.gateways) & (
                self.writer.unsafe_gateways | self.writer.unsettled_gateways
            )
            if unsafe:
                raise GeneratorError(f"unsettled Gateway targets: {sorted(unsafe)}")
            await self.writer.validate(scenario)
            state = GenerationState(
                str(uuid.uuid4()),
                scenario,
                self.settings,
                started_at=datetime.now(UTC),
            )
            await self.writer.claim(scenario, state.generation_id)
            self.generations[state.generation_id] = state
            for target in targets:
                self._target_owners[target] = state.generation_id
            for device_id in devices:
                self._device_owners[device_id] = state.generation_id
            task = asyncio.create_task(self._run(state))
            self._tasks[state.generation_id] = task
            task.add_done_callback(lambda _: asyncio.create_task(self._finish_when_settled(state)))
            self.record("INFO", state.generation_id, "STARTED", scenario_id)
            return state

    async def _finish_when_settled(self, generation: GenerationState) -> None:
        """Reap completed source ownership when native I/O becomes trustworthy."""
        timeout = (
            float(
                generation.bound_settings.service.get(
                    "output",
                    {},
                ).get("grpc_timeout_seconds", 3.0)
            )
            * 2
        )
        try:
            await self._settle_finished(generation, timeout)
        except (OSError, RuntimeError, ValueError) as exc:
            self.record(
                "WARNING",
                generation.generation_id,
                "SETTLEMENT_ERROR",
                str(exc),
            )
        async with self._lock:
            self._reconcile_locked()

    async def _settle_finished(self, generation: GenerationState, timeout: float) -> bool:
        """Serialize fenced release retries after the source task has completed."""
        async with self._settlement_lock:
            safe = await self.writer.wait_settled(self._gateway_keys(generation), timeout)
            if not safe:
                return False
            return await self.writer.release(generation.scenario, generation.generation_id)

    async def stop(self, generation_id: str, revision: str) -> GenerationState:
        async with self._lock:
            if revision and revision != self.settings.revision:
                raise GeneratorError("expected_revision mismatch")
            generation = self.generations.get(generation_id)
            if generation is None:
                raise GeneratorError("generation not found")
            self._reconcile_locked()
            task = self._tasks.get(generation_id)
            if task is None:
                return generation
            generation.desired_state = "STOPPED"
            generation.actual_state = "STOPPING"

            task.cancel()

        timeout = float(
            generation.bound_settings.service.get("output", {}).get(
                "grpc_timeout_seconds",
                3.0,
            )
        )
        # The caller's cancellation cannot prove that its native output settled.
        with contextlib.suppress(TimeoutError, asyncio.CancelledError):
            await asyncio.wait_for(asyncio.shield(task), timeout=timeout)
        settled = task.done() and await self._settle_finished(generation, timeout)
        async with self._lock:
            if settled:
                self._reconcile_locked()
            else:
                generation.actual_state = "STOPPING"
                if not generation.last_error:
                    generation.last_error = "UNSETTLED_GATEWAY_OUTPUT"
                self.record(
                    "WARNING",
                    generation_id,
                    "STOP_PENDING_IO",
                    "Gateway I/O did not safely settle before stop deadline",
                )
        return generation

    async def shutdown(self) -> None:
        for generation_id in tuple(self._tasks):
            await self.stop(generation_id, "")
        # The adapter must retain native ownership until its own transport settles.
        settled = await self.writer.close()
        if not settled:
            self.record(
                "WARNING",
                "runtime",
                "UNSETTLED_IO_ON_SHUTDOWN",
                "native Gateway updates unresolved at shutdown deadline",
            )

    async def _run(self, generation: GenerationState) -> None:
        generation.actual_state = "RUNNING"
        try:
            if generation.scenario.source["kind"] == "simulation":
                await self._simulate(generation)
            else:
                await self._replay(generation)
            generation.actual_state = "COMPLETED"
            generation.terminal_state = "COMPLETED"
            self.record("INFO", generation.generation_id, "COMPLETED", "source exhausted")
        except asyncio.CancelledError:
            generation.actual_state = "STOPPING"
            raise
        except Exception as exc:
            # Top-level source-task boundary: never leave a failed task in RUNNING.
            generation.actual_state = "FAILED"
            generation.terminal_state = "FAILED"
            generation.last_error = str(exc)
            self.record("ERROR", generation.generation_id, "FAILED", str(exc))
        finally:
            async with self._lock:
                # The current task is not yet done while executing finally;
                # its done-callback will make the reservation reapable later.
                if self._blocked(generation):
                    # Keep failure visible without releasing an unsettled target claim.
                    generation.actual_state = (
                        "FAILED" if generation.terminal_state == "FAILED" else "STOPPING"
                    )
                    if not generation.last_error:
                        generation.last_error = "UNSETTLED_GATEWAY_OUTPUT"
                elif generation.desired_state == "STOPPED":
                    generation.actual_state = "STOPPED"

    async def _simulate(self, generation: GenerationState) -> None:
        scenario = generation.scenario
        interval = float(scenario.source["interval_seconds"])
        seed = int(scenario.source.get("seed", 0))
        sequence = 0
        models = SimulationCoordinator(scenario)
        generation.physical_engine = models.physical
        intermediate: list[DataBatch] = []

        def capture(index: int, outputs: dict[tuple[str, str], Scalar]) -> None:
            # 只保存已执行步的不可变快照。补算步不进入 Gateway 发送队列。
            stamp = datetime.now(UTC)
            intermediate.append(
                DataBatch(
                    generation.generation_id,
                    index,
                    stamp,
                    tuple(DataPoint(d, p, v, stamp) for (d, p), v in outputs.items()),
                )
            )

        recording = generation.bound_settings.service.get("recording", {})
        # 真实等待到公共周期边界。采样记录仍使用实际执行时刻。
        delay = first_tick_delay(time.time_ns(), interval, sampling=False)
        epoch = time.monotonic() + (delay - interval if delay else 0.0)
        service = generation.bound_settings.service
        capacity = int(service.get("buffer", {}).get("max_batches", 2))
        timeout = float(service.get("output", {}).get("grpc_timeout_seconds", 3.0))
        pending: deque[tuple[DataBatch, dict[tuple[str, str], Scalar]]] = deque()
        space = Event()
        delivery: asyncio.Task[None] | None = None

        async def drain() -> None:
            # 在途批仍占用容量。仅交付完成后释放，租约丢失时禁止启动后批。
            try:
                while pending and generation.desired_state == "RUNNING":
                    # 模型推进与此任务同循环，计算中不挂起。新步可能仍在写记录，
                    # 此时队列长度尚未变化，按已推进的步号识别关闭周期。
                    # 保留模型和记录证据，不向网关补发，也不计作成功交付。
                    batch, outputs = pending[0]
                    if (
                        batch.sequence < sequence
                        and time.monotonic() >= epoch + (batch.sequence + 1) * interval
                    ):
                        self.counters["missed_output_periods"] += 1
                        self.record(
                            "WARNING",
                            generation.generation_id,
                            "OUTPUT_PERIOD_MISSED",
                            str(batch.sequence),
                        )
                    else:
                        await self._deliver(generation, batch, outputs)
                    pending.popleft()
                    space.set()
            finally:
                space.set()

        try:
            while generation.desired_state == "RUNNING":
                planned = epoch + (sequence + 1) * interval
                if delivery is not None:
                    await asyncio.wait((delivery,), timeout=max(0.0, planned - time.monotonic()))
                    if delivery.done():
                        finished, delivery = delivery, None
                        await finished
                        if generation.desired_state != "RUNNING":
                            return
                await asyncio.sleep(max(0.0, planned - time.monotonic()))
                if generation.desired_state != "RUNNING":
                    return
                if len(pending) >= capacity and delivery is not None and not delivery.done():
                    self.counters["output_backpressure"] += 1
                    space.clear()
                    try:
                        async with asyncio.timeout(timeout):
                            await space.wait()
                    except TimeoutError as exc:
                        raise GeneratorError("simulation output buffer timeout") from exc
                if delivery is not None and delivery.done():
                    finished, delivery = delivery, None
                    await finished
                if generation.desired_state != "RUNNING":
                    return
                began = time.monotonic()
                # 按实际唤醒时刻选取仍开放的周期。仅已结束的周期计入跳期，
                # 上一批交付跨过本周期起点时，不再额外等待一整步。
                next_step = max(sequence + 1, math.floor((began - epoch) / interval))
                skipped = next_step - sequence - 1
                if skipped:
                    self.counters["skipped_steps"] += skipped
                    self.record(
                        "WARNING",
                        generation.generation_id,
                        "SKIPPED_PERIOD",
                        str(skipped),
                    )
                sequence = next_step
                planned = epoch + sequence * interval
                lag = max(0.0, began - planned)
                try:
                    intermediate.clear()
                    values, last_step = models.advance(
                        record_intermediate=capture
                        if skipped and recording.get("enabled")
                        else None,
                        step=sequence,
                        skipped=skipped,
                        interval=interval,
                        seed=seed,
                        install_inputs=lambda index: self._install_inputs(generation, index),
                    )
                    if last_step is not None:
                        generation.completed_step = last_step
                    for snapshot in intermediate:
                        await self._record(generation, snapshot, execution_only=True)
                    batch = self._snapshot(generation, sequence, datetime.now(UTC), values)
                    await self._record(generation, batch)
                    if delivery is not None and delivery.done():
                        finished, delivery = delivery, None
                        await finished
                    if generation.desired_state != "RUNNING":
                        return
                    pending.append((batch, values))
                    if delivery is None:
                        delivery = asyncio.create_task(drain())
                finally:
                    self.observations.append(
                        (time.monotonic(), "simulation_duration_seconds", time.monotonic() - began)
                    )
                    self.observations.append((time.monotonic(), "schedule_lag_seconds", lag))
        except Exception:
            self.counters["failed_periods"] = self.counters.get("failed_periods", 0) + 1
            raise
        finally:
            if delivery is not None:
                if not delivery.done():
                    delivery.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await delivery

    async def _replay(self, generation: GenerationState) -> None:
        scenario = generation.scenario
        source = scenario.source
        bound = generation.bound_settings
        start = datetime.fromisoformat(source["start_time"].replace("Z", "+00:00"))
        end = datetime.fromisoformat(source["end_time"].replace("Z", "+00:00"))
        speed = float(source["speed"])
        self.replay_speed = speed
        limits = bound.service.get("replay", {})
        sequence = 0
        first_time: datetime | None = None
        epoch = 0.0
        async for record in self._history_reader.iter_records(
            bound.root,
            source["file"],
            start,
            end,
            read_batch_size=int(limits.get("read_batch_size", 1000)),
            max_file_bytes=int(limits.get("max_file_bytes", 268435456)),
            max_records=int(limits.get("max_records", 1000000)),
            point_types={key: str(point["data_type"]) for key, point in scenario.points.items()},
        ):
            if generation.desired_state != "RUNNING":
                return
            self.counters["replay_read"] += 1
            self.latest_replay_timestamp = record.source_time
            if first_time is None:
                first_time = record.source_time
                epoch = time.monotonic()
            deadline = replay_deadline(first_time, record.source_time, epoch, speed)
            await asyncio.sleep(max(0.0, deadline - time.monotonic()))
            self.observations.append(
                (time.monotonic(), "replay_lag_seconds", max(0.0, time.monotonic() - deadline))
            )
            if generation.desired_state != "RUNNING":
                return
            key = (record.device_id, record.point_id)
            if key not in scenario.points:
                raise GeneratorError(f"CSV line {record.line_number}: unknown point {key}")
            kind = str(scenario.points[key]["data_type"])
            checked = decode_value(record.value, kind)
            sequence += 1
            status = await self._emit(
                generation,
                sequence,
                record.source_time,
                {key: checked},
            )
            self.counters.setdefault("replay_submitted", 0)
            self.counters["replay_submitted"] += 1
            if status != "SUCCESS":
                raise GeneratorError(
                    f"CSV line {record.line_number}: output {status}; replay halted"
                )
        if sequence == 0:
            raise GeneratorError("EMPTY_REPLAY_WINDOW: no source records in time range")

    async def _record(
        self, generation: GenerationState, batch: DataBatch, *, execution_only: bool = False
    ) -> None:
        """Capture generated source values before delivery; never use Gateway ACK as truth."""
        options = generation.bound_settings.service.get("recording", {})
        if not options.get("enabled", False):
            return
        if self._recorder is None:
            raise GeneratorError("recording adapter is not configured")

        def encode(value: Scalar) -> Scalar | dict[str, str]:
            if isinstance(value, bytes):
                return {
                    "encoding": "base64",
                    "value": base64.b64encode(value).decode("ascii"),
                }
            return value

        # 同一模型步共享时标，回放批次仍保留各点的原始时标。
        first = batch.points[0].source_time
        encoded_time = first.isoformat()
        payload: dict[str, object] = {
            "generation_id": batch.source_id,
            "sequence": batch.sequence,
            "produced_at": batch.produced_at.isoformat(),
            "points": [
                {
                    "device_id": point.device_id,
                    "point_id": point.point_id,
                    "source_time": encoded_time
                    if point.source_time is first
                    else point.source_time.isoformat(),
                    "value": encode(point.value),
                }
                for point in batch.points
            ],
        }
        # to_thread-based Recording can outlive cancellation of its awaiting task.
        # Retain ownership until the actual append has settled. A concurrent STOP
        # may report STOPPING, but must never release Generation ownership early.
        if execution_only:
            payload["execution_only"] = True
        append_task = asyncio.create_task(
            self._recorder.append(generation.bound_settings, generation.generation_id, payload)
        )
        try:
            await asyncio.shield(append_task)
        except asyncio.CancelledError:
            try:
                await asyncio.shield(append_task)
            except Exception as exc:
                self.record(
                    "ERROR", generation.generation_id, "RECORDING_SETTLEMENT_FAILED", str(exc)
                )
                raise
            raise

    async def _emit(
        self,
        generation: GenerationState,
        sequence: int,
        timestamp: datetime,
        values: dict[tuple[str, str], Scalar],
    ) -> str:
        batch = self._snapshot(generation, sequence, timestamp, values)
        await self._record(generation, batch)
        return await self._deliver(generation, batch, values)

    def _snapshot(
        self,
        generation: GenerationState,
        sequence: int,
        timestamp: datetime,
        values: dict[tuple[str, str], Scalar],
    ) -> DataBatch:
        batch = DataBatch(
            generation.generation_id,
            sequence,
            datetime.now(UTC),
            tuple(
                DataPoint(device, point, value, timestamp)
                for (device, point), value in values.items()
            ),
            updated_devices=frozenset(generation.installed_devices),
        )
        generation.installed_devices.clear()
        return batch

    async def _deliver(
        self, generation: GenerationState, batch: DataBatch, values: dict[tuple[str, str], Scalar]
    ) -> str:
        self.counters["generated"] += len(batch.points)
        self.counters["batches"] += 1
        results = await self.writer.send(generation.scenario, batch)
        expected = sum(
            (mapping.device_id, mapping.point_id) in values
            for mapping in generation.scenario.mappings
        )
        if len(results) != expected or expected == 0:
            raise GeneratorError("Gateway delivery results incomplete")
        not_sent = {"TARGET_QUARANTINED", "TARGET_BUSY", "BACKPRESSURE_TIMEOUT"}
        attempted = 0
        lease_lost = False
        confirmed = 0
        failed = 0
        unknown = 0
        for result in results:
            self.last_targets[result.target] = result
            if result.error_code not in not_sent:
                attempted += 1
            if result.error_code in {"LEASE_LOST", "LEASE_NOT_HELD"}:
                lease_lost = True
            totals = self.target_counts.get(result.target)
            if totals is None:
                totals = {"SUCCESS": 0, "FAILED": 0, "UNKNOWN": 0}
                self.target_counts[result.target] = totals
            classification = result.state if result.state in ("SUCCESS", "FAILED") else "UNKNOWN"
            totals[classification] += 1
            self.gateway_counts[result.target.gateway_id][classification] += 1
            if result.state == "SUCCESS":
                confirmed += 1
            elif result.state == "FAILED":
                failed += 1
            else:
                unknown += 1
                self.record(
                    "WARNING",
                    generation.generation_id,
                    "UNKNOWN_OUTPUT",
                    f"{result.target.gateway_id}:{result.target.variable_id}"
                    f" {result.error_code}",
                )
        self.counters["attempted"] += attempted
        self.counters["confirmed"] += confirmed
        self.counters["failed"] += failed
        self.counters["unknown"] += unknown
        # 仅服务端权威围栏（FAILED_PRECONDITION→LEASE_LOST）或本地无租约可致命；
        # TARGET_QUARANTINED 是"结果未知"的本地安全态，按 §9.3.2 由受控 RENEW 探测定生死。
        if lease_lost:
            raise GeneratorError("Gateway target lease lost; refusing further output")
        if unknown:
            status = "UNKNOWN"
            self.counters["unknown_batches"] += 1
        elif confirmed == expected:
            status = "SUCCESS"
        elif confirmed and failed:
            status = "PARTIAL"
            self.counters["partial_batches"] += 1
        else:
            status = "FAILED"
        self.last_batch_status = status
        logger.info(
            "delivery batch %s confirmed=%d failed=%d unknown=%d",
            status,
            confirmed,
            failed,
            unknown,
            extra={
                "source_id": generation.generation_id,
                "batch_sequence": batch.sequence,
                "stage": "gateway_delivery",
            },
        )
        if status != "SUCCESS":
            self.record(
                "WARNING",
                generation.generation_id,
                "BATCH_" + status,
                str(batch.sequence),
            )
        return status
