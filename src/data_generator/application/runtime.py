"""Concurrent target-isolated Generations with safe I/O ownership."""

from __future__ import annotations

import asyncio
import contextlib
import gc
import logging
import math
import time
import uuid
from collections import defaultdict, deque
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime

from core.application import records
from core.application.cadence import first_tick_delay
from data_generator.application.physical_engine import PhysicalEngine
from data_generator.application.ports.history import HistoryReaderPort
from data_generator.application.ports.output import OutputPort
from data_generator.application.replay import decode_value, replay_deadline
from data_generator.application.settings import CurrentGeneratorSettings
from data_generator.application.simulation import SimulationCoordinator
from data_generator.domain.model import (
    DataBatch,
    DataPoint,
    DeliveryResult,
    DeviceFrame,
    GeneratorError,
    OutputMapping,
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
    pending_inputs: list[tuple[int, str, dict[str, float | int], tuple[str, str], int | None]] = (
        field(default_factory=list)
    )
    request_history: dict[tuple[str, str], tuple[bytes, int]] = field(default_factory=dict)
    retire_at: dict[tuple[str, str], int] = field(default_factory=dict)
    installed_devices: set[str] = field(default_factory=set)

    def _status(self, key: tuple[str, str], step: int) -> str:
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

    def input_record(self, key: tuple[str, str]) -> tuple[bytes, int, str] | None:
        """按调用方及请求身份查找本代唯一结果。"""
        item = self.request_history.get(key)
        if item is None:
            return None
        return item[0], item[1], self._status(key, item[1])

    def reserve_identity(self, key: tuple[str, str], expiry: int | None, now: int) -> None:
        """只淘汰期限已过的终态，防止重试重复安装。内部无时标请求不提前淘汰。"""
        if len(self.request_history) >= 10_000:
            for old in tuple(self.retire_at):
                if now < self.retire_at[old]:
                    continue
                if self._status(old, self.request_history[old][1]) in {"UNKNOWN", "PENDING"}:
                    continue
                del self.request_history[old], self.retire_at[old]
                self.overwritten.pop(old, None)
                self.partially_applied.discard(old)
                self.expired_inputs.discard(old)
                if len(self.request_history) <= 9500:
                    break
            if len(self.request_history) >= 10_000:
                raise GeneratorError("generation input capacity exceeded")
        self.retire_at[key] = max(now + 60_000_000_000, expiry if expiry is not None else 2**63 - 1)


@dataclass(frozen=True, slots=True)
class RuntimeEvent:
    event_id: str
    timestamp: datetime
    severity: str
    source: str
    error_code: str
    message: str


@dataclass(slots=True)
class _SuccessRun:
    """固定目标集合的一段连续全成功投递。"""

    results: list[DeliveryResult]
    counts: tuple[dict[str, int], ...]
    pending: int = 0

    def flush(self) -> None:
        if self.pending:
            for totals in self.counts:
                totals["SUCCESS"] += self.pending
            self.pending = 0


class Runtime:
    """State transitions and ownership changes share one serialized control lock."""

    def __init__(
        self,
        settings: CurrentGeneratorSettings,
        writer: OutputPort,
        *,
        history_reader: HistoryReaderPort,
    ) -> None:
        self.settings = settings
        self.writer = writer
        self._history_reader = history_reader
        self.generations: dict[str, GenerationState] = {}
        self.events: deque[RuntimeEvent] = deque(maxlen=1000)
        self._tasks: dict[str, asyncio.Task[None]] = {}
        self._target_owners: dict[OutputTarget, str] = {}
        self._device_owners: dict[str, str] = {}
        self._lock = asyncio.Lock()
        self._settlement_lock = asyncio.Lock()
        self.last_targets: dict[OutputTarget, DeliveryResult] = {}
        self._target_counts: dict[OutputTarget, dict[str, int]] = {}
        self.gateway_counts: dict[str, dict[str, int]] = defaultdict(
            lambda: {"SUCCESS": 0, "FAILED": 0, "UNKNOWN": 0}
        )
        self._success_counts: dict[str, _SuccessRun] = {}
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
            "overwritten_snapshots": 0,
        }

    @property
    def target_counts(self) -> dict[OutputTarget, dict[str, int]]:
        """读取前结清同一映射连续成功的逐点计数。"""
        for cached in self._success_counts.values():
            cached.flush()
        return self._target_counts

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
                    "write_timeout_seconds",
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
            record = generation.input_record((caller, request_id))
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
        async with self._lock:
            state = self.generations.get(generation_id)
            if state is None:
                raise GeneratorError("generation not found")
            history_key = (caller, request_id)
            # A previously accepted identity must remain queryable after STOP
            # or configuration revision changes; replay never adds model input.
            record = state.input_record(history_key)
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
            state.reserve_identity(history_key, expires_ns, time.time_ns())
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
                for step, device, prior, identity, _ in state.pending_inputs:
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
                (effective_step, device_id, verified, history_key, expires_ns)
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
        for _, device, values, identity, expires_ns in due:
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
        generation.current_step = step

    def _prune_terminal_generations(self) -> None:
        """Bound retained read-only generation evidence without retiring ownership."""
        maximum = 16
        if len(self.generations) <= maximum:
            return
        for generation_id, generation in tuple(self.generations.items()):
            if len(self.generations) <= maximum:
                break
            if generation_id in self._tasks or generation.actual_state not in {
                "COMPLETED",
                "FAILED",
                "STOPPED",
            }:
                continue
            if self._blocked(generation):
                continue
            self.generations.pop(generation_id)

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
            self._prune_terminal_generations()
            return state

    async def _finish_when_settled(self, generation: GenerationState) -> None:
        """Reap completed source ownership when native I/O becomes trustworthy."""
        timeout = (
            float(
                generation.bound_settings.service.get(
                    "output",
                    {},
                ).get("write_timeout_seconds", 3.0)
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
                "write_timeout_seconds",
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
        async with self._lock:
            self._reconcile_locked()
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

    async def _wait_step(self, deadline: float, failed: asyncio.Event) -> None:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            await asyncio.sleep(0)
        else:
            with contextlib.suppress(TimeoutError):
                async with asyncio.timeout(remaining):
                    await failed.wait()

    async def _simulate(self, generation: GenerationState) -> None:
        scenario = generation.scenario
        interval = float(scenario.source["interval_seconds"])
        seed = int(scenario.source.get("seed", 0))
        sequence = 0
        models = SimulationCoordinator(scenario)
        generation.physical_engine = models.physical
        by_device: dict[str, list[OutputMapping]] = defaultdict(list)
        for mapping in scenario.mappings:
            by_device[mapping.device_id].append(mapping)
        routes = {
            name: replace(scenario, mappings=tuple(mappings))
            for name, mappings in by_device.items()
        }
        latest: dict[str, DeviceFrame] = {}
        names = models.names
        changed = {device: frozenset((device,)) for device in routes}
        unchanged: frozenset[str] = frozenset()
        # 先获取发送槽再取最新快照，避免等待期间积压旧帧。
        slots = asyncio.Semaphore(max(1, 32_000 // max(map(len, names.values()))))
        ready = {device: asyncio.Event() for device in routes}
        failed = asyncio.Event()
        error: Exception | None = None

        async def drain(device: str) -> None:
            nonlocal error
            try:
                while generation.desired_state == "RUNNING" and not failed.is_set():
                    # 发送在途时合并多次唤醒，恢复后只取最新完整快照。
                    await ready[device].wait()
                    async with slots:
                        ready[device].clear()
                        if generation.desired_state != "RUNNING" or failed.is_set():
                            return
                        batch = latest.pop(device)
                        if time.monotonic() >= epoch + (batch.sequence + 1) * interval:
                            self.counters["missed_output_periods"] += 1
                            continue
                        await self._deliver(
                            generation,
                            batch,
                            None,
                            routes[device],
                        )
            except Exception as exc:
                error = exc
                failed.set()

        sending = [asyncio.create_task(drain(device)) for device in routes]
        try:
            # 先让常驻发送任务进入等待，避免把任务创建和首次挂起算入第一个输出周期。
            await asyncio.sleep(0)
            # 大机群已建好模型、路由、事件和任务。仅在独占启动阶段回收，
            # 运行中不冻结对象，也不改变进程 GC 阈值。
            if len(routes) >= 30 and len(self._tasks) == 1 and gc.isenabled():
                gc.collect(2)
            delay = first_tick_delay(time.time_ns(), interval, sampling=False)
            epoch = time.monotonic() + (delay - interval if delay else 0.0)
            while generation.desired_state == "RUNNING":
                planned = epoch + (sequence + 1) * interval
                await self._wait_step(planned, failed)
                if error is not None:
                    raise error
                if generation.desired_state != "RUNNING":
                    break
                began = time.monotonic()
                next_step = max(sequence + 1, math.floor((began - epoch) / interval))
                skipped = next_step - sequence - 1
                self.counters["skipped_steps"] += skipped
                sequence = next_step
                # 长时间停顿后只推进必要状态，分段让出事件循环给管理和租约请求。
                if models.physical is not None and skipped:
                    for index in range(sequence - skipped, sequence):
                        self._install_inputs(generation, index)
                        models.physical.advance_state(interval, index)
                        generation.completed_step = index
                        if (sequence - index) % 4 == 0:
                            await asyncio.sleep(0)
                            if generation.desired_state != "RUNNING" or failed.is_set():
                                break
                    if error is not None:
                        raise error
                    if generation.desired_state != "RUNNING":
                        break
                if models.physical is not None:
                    self._install_inputs(generation, sequence)
                frames = models.advance(sequence, interval, seed)
                if models.physical is not None:
                    generation.completed_step = sequence
                # 每台设备独占一个待发槽，慢设备只覆盖自己的整份快照。
                produced_at = datetime.now(UTC)
                updated = generation.installed_devices
                overwritten = 0
                for device in routes:
                    if device in latest:
                        overwritten += 1
                    latest[device] = DeviceFrame(
                        generation.generation_id,
                        sequence,
                        produced_at,
                        device,
                        names[device],
                        frames[device],
                        changed[device] if device in updated else unchanged,
                    )
                    ready[device].set()
                self.counters["overwritten_snapshots"] += overwritten
                if records.enabled():
                    self._record_batch(
                        sequence,
                        produced_at,
                        len(frames),
                        frozenset(updated),
                        overwritten,
                        int((time.monotonic() - began) * 1e6),
                    )
                updated.clear()
                self.observations.append(
                    (time.monotonic(), "simulation_duration_seconds", time.monotonic() - began)
                )
                self.observations.append(
                    (
                        time.monotonic(),
                        "schedule_lag_seconds",
                        max(0.0, began - epoch - sequence * interval),
                    )
                )
        except Exception:
            self.counters["failed_periods"] = self.counters.get("failed_periods", 0) + 1
            raise
        finally:
            for task in sending:
                task.cancel()
            await asyncio.gather(*sending, return_exceptions=True)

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

    async def _emit(
        self,
        generation: GenerationState,
        sequence: int,
        timestamp: datetime,
        values: dict[tuple[str, str], Scalar],
    ) -> str:
        batch = self._snapshot(generation, sequence, timestamp, values)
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

    @staticmethod
    def _record_batch(
        sequence: int,
        produced_at: datetime,
        count: int,
        updated: frozenset[str],
        overwritten: int,
        elapsed: int,
    ) -> None:
        """记录整步摘要，不扫描所有测量点。"""

        def submit(receiver: records.Receiver) -> None:
            start = round(produced_at.timestamp() * 1e6) - elapsed
            installed = tuple(i for i, d in enumerate(receiver.devices) if d in updated)
            receiver.submit(start, (sequence, start, count, installed, overwritten, elapsed))

        records.capture(submit)

    async def _deliver(
        self,
        generation: GenerationState,
        batch: DataBatch | DeviceFrame,
        values: dict[tuple[str, str], Scalar] | None,
        route: Scenario | None = None,
    ) -> str:
        self.counters["generated"] += (
            len(batch.values) if isinstance(batch, DeviceFrame) else len(batch.points)
        )
        self.counters["batches"] += 1
        route = route or generation.scenario
        results = await self.writer.send(route, batch)
        expected = (
            len(route.mappings)
            if values is None
            else sum((mapping.device_id, mapping.point_id) in values for mapping in route.mappings)
        )
        if len(results) != expected or expected == 0:
            raise GeneratorError("Gateway delivery results incomplete")
        gateway = route.direct_gateway
        if gateway:
            cached = self._success_counts.get(gateway)
            if (
                cached is not None
                and cached.results == results
                and not logger.isEnabledFor(logging.DEBUG)
            ):
                cached.pending += 1
                self.gateway_counts[gateway]["SUCCESS"] += expected
                self.counters["attempted"] += expected
                self.counters["confirmed"] += expected
                self.last_batch_status = "SUCCESS"
                return "SUCCESS"
            if cached is not None:
                cached.flush()
                del self._success_counts[gateway]
        elif self._success_counts:
            for result in results:
                cached = self._success_counts.pop(result.target.gateway_id, None)
                if cached is not None:
                    cached.flush()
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
            totals = self._target_counts.get(result.target)
            if totals is None:
                totals = {"SUCCESS": 0, "FAILED": 0, "UNKNOWN": 0}
                self._target_counts[result.target] = totals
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
                    f"{result.target.gateway_id}:{result.target.variable_id} {result.error_code}",
                )
        self.counters["attempted"] += attempted
        self.counters["confirmed"] += confirmed
        self.counters["failed"] += failed
        self.counters["unknown"] += unknown
        # Redis 明确拒绝当前代写权时停止输出。
        if lease_lost:
            raise GeneratorError("Redis ownership lost; refusing further output")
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
        if (
            gateway
            and status == "SUCCESS"
            and all(
                r.target.gateway_id == gateway and not r.error_code and not r.message
                for r in results
            )
        ):
            self._success_counts[gateway] = _SuccessRun(
                results.copy(),
                tuple(self._target_counts[r.target] for r in results),
            )
        self.last_batch_status = status
        # 正常批次已逐项计数，避免默认日志管道背压阻塞同一循环的输入处理。
        level = logging.DEBUG if status == "SUCCESS" else logging.INFO
        if logger.isEnabledFor(level):
            logger.log(
                level,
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
