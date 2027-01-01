"""Single-cycle EnergyManager business orchestration.

The Application orders state, event, target, allocation, dispatch and query
operations. The external runner only schedules cycles and serializes observations.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Generic, TypeVar

from energy_manager.application.dto.commander import (
    CommandBinding,
    SubmissionTrace,
    TrackedRequest,
    submission_trace,
)
from energy_manager.application.dto.control_input import Mode, ModeAuthorization, SelectedInput
from energy_manager.application.ports.commander import CommanderPort
from energy_manager.application.services.control_cycle import (
    AllocationCandidate,
    Calculation,
    ControlCalculator,
)
from energy_manager.application.services.control_engine import (
    CandidateSupersededError,
    ControlEngine,
    EngineSettings,
)
from energy_manager.application.services.farm_power import PowerSource, select_power
from energy_manager.application.services.mode_signals import ModeSignalBank
from energy_manager.application.use_cases.command_dispatch import (
    CommandDispatchUseCase,
    DispatchReceipt,
)
from energy_manager.application.use_cases.control_input import ControlInputManager
from energy_manager.application.use_cases.control_targets import ControlTargetsUseCase, TargetRoute
from energy_manager.application.use_cases.internal_targets import (
    InternalModeOptions,
    InternalTargetUseCase,
)
from energy_manager.domain.entities.device import DeviceState
from energy_manager.domain.value_objects.device import Sample

ResultT = TypeVar("ResultT")


@dataclass(frozen=True, slots=True)
class ChannelCycle:
    channel: str
    selected: SelectedInput
    calculation: Calculation | None
    allocation: AllocationCandidate | None
    filtered_inputs: Mapping[str, Sample]
    raw_inputs: Mapping[str, Sample]
    states: tuple[DeviceState, ...]
    marks: tuple[int, ...] = ()


@dataclass(frozen=True, slots=True)
class SlotDecision:
    at_ns: int
    reason: str
    slot: Mapping[str, int | float | str]
    request: str = ""
    failure: Mapping[str, object] | None = None


@dataclass(frozen=True, slots=True)
class ControlCycleResult(Generic[ResultT]):
    publish_farm: bool
    farm_samples: Mapping[str, Sample]
    channels: tuple[ChannelCycle, ...]
    dispatched: DispatchReceipt | None
    queried: tuple[tuple[TrackedRequest, ResultT], ...]
    errors: tuple[tuple[str, Exception], ...]
    decisions: tuple[SlotDecision, ...] = ()
    state_ns: int = 0
    late_receipts: tuple[DispatchReceipt, ...] = ()
    captured_at: float = 0.0
    current_request: str = ""


class ControlCycleUseCase(Generic[ResultT]):
    """Serialize control decisions without dependencies on Redis, gRPC or Proto."""

    def __init__(
        self,
        *,
        engine: ControlEngine,
        inputs: ControlInputManager,
        mode_signals: ModeSignalBank,
        commander: CommanderPort[ResultT],
        commands: tuple[CommandBinding, ...],
        internal_modes: tuple[InternalModeOptions, ...],
        targets: ControlTargetsUseCase,
        wake: asyncio.Event | None = None,
        record: Callable[[str, str], None] | None = None,
    ) -> None:
        self._engine = engine
        self._inputs = inputs
        self._targets = targets
        self._snapshot: Mapping[tuple[str, str], Sample] = {}
        self._signals = mode_signals
        self._internal = InternalTargetUseCase(internal_modes, inputs, mode_signals)
        self._commander = commander
        self._dispatcher = CommandDispatchUseCase(engine, commander, commands, wake)
        self._late: dict[
            asyncio.Future[TrackedRequest], tuple[Mapping[str, int | float | str], str]
        ] = {}
        self._pending: tuple[SubmissionTrace, Mapping[str, int | float | str]] | None = None
        self._record = record
        self._model_missing: tuple[str, ...] = ()
        self._raw_farm: dict[str, Sample] = {}
        self._sources: dict[str, tuple[str, bool]] = {}
        self._measurements: dict[str, Sample] = {}

    @property
    def busy(self) -> bool:
        return bool(self._late) or self._dispatcher.busy

    async def drain_late(self) -> tuple[DispatchReceipt | Exception, ...]:
        if not self._late:
            return ()
        tasks = tuple(self._late)
        await asyncio.wait(tasks)
        self._late.clear()
        completed: list[DispatchReceipt | Exception] = []
        for task in tasks:
            try:
                request = task.result()
                completed.append(DispatchReceipt(request, request.dispatch_config_hash))
            except Exception as exc:
                completed.append(exc)
        return tuple(completed)

    async def drain(
        self,
    ) -> tuple[DispatchReceipt | None, tuple[tuple[TrackedRequest, ResultT], ...]]:
        """返回停机收束的接纳与查询结果，供运行器按原身份发布。"""
        return await self._dispatcher.drain()

    def replace_snapshot(self, readings: Mapping[tuple[str, str], Sample]) -> None:
        """只保留本槽存在的点。采样不变时保留滤波状态。"""
        for device, role in self._snapshot:
            if (device, role) in readings:
                continue
            if device:
                self._engine.discard_input(device, role)
            else:
                self._raw_farm.pop(role, None)
        self._snapshot = readings
        self.ingest(readings)

    def ingest(self, readings: Mapping[tuple[str, str], Sample]) -> None:
        for (device_id, role), sample in readings.items():
            if device_id:
                self._engine.ingest(device_id, role, sample)
            else:
                previous = self._raw_farm.get(role)
                if previous is None or sample.source_timestamp > previous.source_timestamp:
                    self._raw_farm[role] = sample

    def apply_runtime(
        self,
        *,
        settings: EngineSettings,
        calculator: ControlCalculator,
        monotonic_anchor: float,
        mode_signals: ModeSignalBank,
        internal_modes: tuple[InternalModeOptions, ...],
        commands: tuple[CommandBinding, ...],
        authorizations: tuple[ModeAuthorization, ...],
        service_allowed: bool,
        routes: tuple[TargetRoute, ...],
        device_ids: frozenset[str],
    ) -> None:
        if self.busy or self._dispatcher.unresolved:
            raise RuntimeError("unresolved Commander requests block configuration replacement")
        self._engine.apply_runtime(
            settings,
            monotonic_anchor=monotonic_anchor,
            calculator=calculator,
            control_settings_changed=True,
            timing_changed=True,
            device_inputs_changed=True,
        )
        self._dispatcher.replace_bindings(commands)
        # The new generation must not inherit targets interpreted under the
        # old target kind, source or controller. Do this before releasing the
        # runner's serialized cycle boundary.
        self._targets.apply_generation(
            routes,
            device_ids,
            authorizations,
            service_allowed=service_allowed,
        )
        self._signals = mode_signals
        self._internal = InternalTargetUseCase(internal_modes, self._inputs, mode_signals)
        self._raw_farm.clear()
        self._sources.clear()
        self._model_missing = ()
        self._measurements.clear()
        self._snapshot = {}

    def apply_global_hash(self, new_hash: str, *, applied_at: float) -> None:
        self._engine.apply_global_hash(new_hash, applied_at=applied_at)

    async def verify(self) -> None:
        await self._dispatcher.verify()

    def next_due(self, now_monotonic: float) -> float:
        return self._engine.next_due(now_monotonic=now_monotonic)

    def metrics(self) -> dict[str, float]:
        return {
            "runner_missed_slots": float(sum(self._engine.missed_slots().values())),
            "runner_submitted_candidates": float(self._dispatcher.submitted_count),
        }

    def config_hash(self) -> str:
        return self._engine.config_hash()

    def _select_power(self, now: float) -> None:
        self._measurements = dict(self._raw_farm)
        states = self._engine.current_states()
        missing = tuple(
            state.definition.device_id
            for state in states
            if state.definition.power_model is not None
            and (not state.online(now) or state.numeric("p_th", now) is None)
        )
        if missing != self._model_missing:
            self._model_missing = missing
            if self._record:
                self._record(
                    "THEORETICAL_POWER_INCOMPLETE" if missing else "THEORETICAL_POWER_RESTORED",
                    ",".join(missing),
                )
        policy = self._engine.power_source
        for axis in ("p", "q"):
            choice = select_power(policy, axis, self._raw_farm, states, now)
            key = axis + "_meas"
            if choice.sample is None:
                self._measurements.pop(key, None)
            else:
                self._measurements[key] = choice.sample
            previous = self._sources.get(axis)
            status = (choice.source, choice.incomplete)
            if previous == status:
                continue
            if previous and previous[0] != choice.source:
                self._signals.reset_power(axis)
                self._engine.deactivate(axis, switching=choice.sample is not None)
            self._sources[axis] = status
            degraded = (
                choice.incomplete
                or choice.source in ("unavailable", "substation")
                or (choice.source == "sum" and policy != PowerSource.SUM)
            )
            detail = (
                f"axis={axis} policy={policy} source={choice.source} incomplete={choice.incomplete}"
            )
            if self._record and (previous or degraded):
                self._record("FARM_POWER_DEGRADED" if degraded else "FARM_POWER_RESTORED", detail)
            logging.getLogger(__name__).log(
                logging.WARNING if degraded else logging.INFO, "FARM_POWER %s", detail
            )

    def _farm_feedback(
        self, mode: Mode, *, now: float
    ) -> tuple[Mapping[str, float], Mapping[str, Sample]]:
        snapshot = self._signals.prepare(mode, self._measurements, now=now)
        values = snapshot.values_at(now)
        for role in ("p_meas", "q_0"):
            sample = self._measurements.get(role)
            if sample is not None and sample.valid_at(now) and type(sample.value) in (int, float):
                values[role] = float(sample.value)
        if mode is Mode.PVR and self._internal.q_baseline is not None:
            values["q_0"] = self._internal.q_baseline
        return values, dict(snapshot.signals)

    def _run_channel(
        self, channel: str, now_utc: float, now_mono: float, stages: dict[str, int | float | str]
    ) -> ChannelCycle | None:
        stages[channel] = "SELECT_INPUT"
        selected = self._inputs.selected(channel, now=now_utc)
        if selected is None:
            self._engine.deactivate(channel)
            stages[channel] = "NO_INPUT"
            return None
        # 旧写完成隔离后必须等新状态槽。空快照不能消耗新目标的计算槽。
        if not self._engine.current_states():
            stages[channel] = "NO_STATE"
            return None
        stages[channel] = "FEEDBACK"
        t13 = time.time_ns()
        feedback, filtered = self._farm_feedback(selected.mode, now=now_utc)
        power = channel + "_filt"
        if power not in feedback:
            self._engine.deactivate(channel)
            stages[channel] = "NO_FEEDBACK"
            return None
        t14 = time.time_ns()
        mono = time.monotonic_ns()
        stages[channel] = "CALCULATE"
        calculation = self._engine.tick_target(
            channel,
            now_monotonic=now_mono,
            now_utc=now_utc,
            sampled_at_s=max(
                sample.source_timestamp
                for sample in self._measurements.values()
                if sample.valid_at(now_utc)
            ),
            feedback_at=filtered[power].source_timestamp,
            measured=feedback,
        )
        t15 = time.time_ns()
        compute_ns = time.monotonic_ns() - mono
        t16 = time.time_ns()
        mono = time.monotonic_ns()
        stages[channel] = "ALLOCATE"
        allocation = self._engine.tick_allocation(
            channel,
            farm_power=self._measurements[channel + "_meas"],
            now_monotonic=now_mono,
            now_utc=now_utc,
        )
        t17 = time.time_ns()
        alloc_ns = time.monotonic_ns() - mono
        stages[channel] = (
            "ALLOCATED"
            if allocation is not None
            else "NO_ALLOCATION"
            if calculation is not None
            else "NO_CALCULATION"
        )
        if calculation is None and allocation is None:
            return None
        return ChannelCycle(
            channel=channel,
            selected=selected,
            calculation=calculation,
            allocation=allocation,
            filtered_inputs=filtered,
            raw_inputs=dict(self._measurements),
            states=self._engine.current_states(),
            marks=(t13, t14, t15, t16, t17, compute_ns, alloc_ns),
        )

    async def execute(
        self,
        *,
        now_utc: float,
        now_monotonic: float,
        inhibit_dispatch: bool = False,
        control_due: bool = True,
        read_deadline: float | None = None,
    ) -> ControlCycleResult[ResultT]:
        errors: list[tuple[str, Exception]] = []
        channels: list[ChannelCycle] = []
        publish_farm = False
        dispatched: DispatchReceipt | None = None
        queried: tuple[tuple[TrackedRequest, ResultT], ...] = ()
        before = time.monotonic()
        try:
            queried = await self._dispatcher.query_due(now_monotonic=now_monotonic)
        except Exception as exc:
            errors.append(("query", exc))
        waited = time.monotonic() - before
        now_monotonic += waited
        now_utc += waited
        try:
            publish_farm = (
                control_due
                and (read_deadline is None or now_monotonic < read_deadline)
                and (
                    self._engine.tick_state(
                        now_monotonic=now_monotonic,
                        now_utc=now_utc,
                        pending=self._commander.pending_setpoints,
                    )
                    is not None
                )
            )
        except Exception as exc:
            errors.append(("state", exc))
        try:
            state_ns = time.time_ns()
            if publish_farm:
                self._select_power(now_utc)
                self._internal.update(self._measurements, now=now_utc)
        except Exception as exc:
            errors.append(("internal_input", exc))
        slot: dict[str, int | float | str] = {}
        if publish_farm:
            for axis, (source, incomplete) in self._sources.items():
                slot[axis + "_source"] = source
                slot[axis + "_incomplete"] = int(incomplete)
            slot.update(self._engine.control_evidence(now_monotonic))
        for channel in ("p", "q") if publish_farm else ():
            try:
                output = self._run_channel(channel, now_utc, now_monotonic, slot)
                if output is not None:
                    channels.append(output)
            except Exception as exc:
                errors.append((channel, exc))
        # A failed state/target/allocation phase must never dispatch an old
        # candidate. Invalidate old candidates even if the next cycle recovers;
        # query still resolves earlier UNKNOWN requests.
        decisions: list[SlotDecision] = []
        late = []
        for task in tuple(self._late):
            if not task.done():
                continue
            previous_slot, identity = self._late.pop(task)
            try:
                previous = task.result()
                late.append(DispatchReceipt(previous, previous.dispatch_config_hash))
                decisions.append(
                    SlotDecision(
                        time.time_ns(),
                        "SUBMITTED" if previous.accepted else "REJECTED",
                        previous_slot,
                        previous.request_id,
                    )
                )
            except Exception as exc:
                errors.append(("late_send", exc))
                decisions.append(
                    SlotDecision(time.time_ns(), "SEND_ERROR", previous_slot, identity)
                )

        blocked = (
            any(scope not in {"query", "late_send"} for scope, _ in errors) or inhibit_dispatch
        )
        if blocked:
            self._engine.invalidate_candidates()
        # 先收取旧提交。它与本次控制决策是两个事实，不共享槽号或请求号。
        for scope, error in errors:
            if scope in {"p", "q", "state", "internal_input"}:
                slot[scope + "_error"] = type(error).__name__
        for collecting in (True, False):
            if collecting:
                if self._pending is None:
                    continue
                trace, origin = self._pending
            elif not publish_farm:
                continue
            elif blocked or self._pending is not None:
                if self._engine.send_due(now_monotonic):
                    self._engine.tick_send(now_monotonic=now_monotonic, now_utc=now_utc, busy=True)
                reason = "SAFETY_BLOCKED" if blocked else "IN_FLIGHT"
                decisions.append(SlotDecision(time.time_ns(), reason, slot))
                continue
            else:
                trace, origin = SubmissionTrace(), slot
            token = submission_trace.set(trace)
            try:
                if collecting:
                    if self._dispatcher.discard_expired(trace, now_monotonic):
                        self._pending = None
                        decisions.append(
                            SlotDecision(
                                time.time_ns(), "DROPPED_EXPIRED", origin, trace.request_id
                            )
                        )
                        continue
                    receipt = self._dispatcher.collect_submission()
                    if receipt is None:
                        if (
                            publish_farm
                            and trace.rpc_started
                            and trace.request_id.startswith("cycle-")
                        ):
                            self._late[self._dispatcher.detach_cycle()] = (origin, trace.request_id)
                            self._pending = None
                        continue
                    self._pending = None
                else:
                    receipt = await self._dispatcher.submit_due(
                        now_utc=now_utc,
                        now_monotonic=now_monotonic,
                        defer_collection=dispatched is not None,
                    )
                    if self._dispatcher.reason == "SUBMISSION_UNCONFIRMED":
                        self._pending = (trace, origin)
                if receipt is not None:
                    dispatched = receipt
                reason = "SUBMITTING" if self._pending else self._dispatcher.reason
                request = receipt.request.request_id if receipt else trace.request_id
                decisions.append(
                    SlotDecision(time.time_ns(), reason or "NO_VALID_CANDIDATE", origin, request)
                )
            except Exception as exc:
                self._pending = None
                reason = (
                    "CANDIDATE_SUPERSEDED"
                    if isinstance(exc, CandidateSupersededError) and not trace.rpc_started
                    else "SEND_ERROR"
                )
                errors.append(("send", exc))
                failure = {
                    "failure_stage": trace.stage,
                    "exception_type": type(exc).__name__,
                    "failed_ns": str(time.time_ns()),
                    "rpc_started": trace.rpc_started,
                    "attempt_id": trace.request_id,
                    "boundaries": dict(trace.marks),
                }
                decisions.append(
                    SlotDecision(time.time_ns(), reason, origin, trace.request_id, failure)
                )
            finally:
                submission_trace.reset(token)
        return ControlCycleResult(
            publish_farm=publish_farm,
            farm_samples=dict(self._measurements),
            channels=tuple(channels),
            dispatched=dispatched,
            late_receipts=tuple(late),
            queried=queried,
            errors=tuple(errors),
            decisions=tuple(decisions),
            current_request=next((d.request for d in reversed(decisions) if d.slot is slot), ""),
            state_ns=state_ns if publish_farm else 0,
            captured_at=now_utc,
        )
