"""Bind independently scheduled EnergyManager control cycles to real I/O adapters.

A runner may start only after all physical models and Commander mappings are
validated. No cycle can initiate another cycle; stream publication is read-only.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable, Mapping
from datetime import UTC, datetime

from google.protobuf.message import Message

from contracts import commander_pb2 as cmd
from contracts import energy_manager_pb2 as em
from core.application import records
from core.configuration.run_records import identity
from core.infrastructure.control_archive import ControlArchive
from energy_manager.application.dto.commander import CommandBinding, TrackedRequest
from energy_manager.application.dto.control_input import (
    Mode,
)
from energy_manager.application.ports.commander import CommanderPort
from energy_manager.application.ports.control_stream import ControlStreamPort
from energy_manager.application.services.control_engine import ControlEngine, EngineSettings
from energy_manager.application.services.joint_candidate import JointCandidate
from energy_manager.application.services.mode_signals import ModeSignalBank
from energy_manager.application.use_cases.command_dispatch import DispatchReceipt
from energy_manager.application.use_cases.control_cycle import (
    ChannelCycle,
    ControlCycleResult,
    ControlCycleUseCase,
)
from energy_manager.application.use_cases.control_input import ControlInputManager
from energy_manager.application.use_cases.control_targets import ControlTargetsUseCase
from energy_manager.application.use_cases.internal_targets import InternalModeOptions
from energy_manager.domain.value_objects.device import Sample
from energy_manager.infrastructure.adapters.inbound.observations import (
    device_state_record,
    fill_sample,
)
from energy_manager.infrastructure.adapters.outbound.commander_client import CommanderClient
from energy_manager.infrastructure.adapters.outbound.manual import ManualJournal, ManualRequest
from energy_manager.infrastructure.config.runtime_config import PreparedRuntime
from energy_manager.infrastructure.control_timing import record_cycle
from energy_manager.infrastructure.cycle_history import Outcome, Summary
from energy_manager.infrastructure.trials import TrialController


def _capture_cycle(
    result: ControlCycleResult[cmd.GetRequestResultResponse], start: int, elapsed: int
) -> None:
    def snapshot(receiver: records.Receiver) -> None:
        offsets = []
        roles = []
        targets: dict[str, float] = {}
        allocations: dict[str, dict[str, float]] = {}
        mode = 0
        state = []
        signals = {s.definition.device_id: s.signals for ch in result.channels for s in ch.states}
        for signals_row in (
            result.farm_samples,
            *(signals.get(d, {}) for d in receiver.devices),
        ):
            keys = sorted(signals_row)
            roles.append(tuple(receiver.points.get(k) for k in keys))
            offsets.append(
                tuple(start - round(signals_row[k].source_timestamp * 1e6) for k in keys)
            )
        for ch in result.channels:
            mode |= 1 << _MODES[ch.selected.mode]
            targets[ch.channel] = ch.selected.input.value
            if ch.calculation:
                state.append(ch.calculation.target)
            if ch.allocation:
                allocations[ch.channel] = ch.allocation.plan.setpoints()
        # 同一轮可收取上一槽回执。只能将本槽请求与本轮计算关联。
        req = (
            result.dispatched.request
            if result.dispatched and result.dispatched.request.request_id == result.current_request
            else None
        )

        def axis(name: str) -> tuple[float | None, ...]:
            return tuple(allocations.get(name, {}).get(d) for d in receiver.devices)

        receiver.submit(
            start,
            (
                tuple(roles),
                tuple(offsets),
                targets.get("p"),
                targets.get("q"),
                mode,
                tuple(state),
                axis("p"),
                axis("q"),
                (req.submitted_ns // 1000 - start,) * len(req.command_devices)
                if req and req.submitted_ns
                else (),
                (int(req.accepted),) * len(req.command_devices) if req else (),
                elapsed,
            ),
            identity(result.current_request) if result.current_request else None,
        )

    records.capture(snapshot)


class RunnerError(ValueError):
    """Control runner cannot prove the complete configuration or sample input."""


_CHANNELS = {"p": em.CONTROL_CHANNEL_P, "q": em.CONTROL_CHANNEL_Q}
_MODES = {
    Mode.AGC: em.CONTROL_MODE_AGC,
    Mode.PFR: em.CONTROL_MODE_PFR,
    Mode.INR: em.CONTROL_MODE_INR,
    Mode.AVC: em.CONTROL_MODE_AVC,
    Mode.PVR: em.CONTROL_MODE_PVR,
}


def _execution_frames(
    tracked: TrackedRequest, update: em.CommandExecutionUpdate
) -> tuple[em.CommandExecutionUpdate, ...]:
    """按原分配周期分帧，保留请求级进度及实际子命令状态。"""
    if not update.items:
        # 拒绝时没有子命令，按原候选周期关联，不捏造设备身份。
        rejected = []
        for cycle in dict.fromkeys(tracked.cycle_ids or ("",)):
            packet = em.CommandExecutionUpdate()
            packet.CopyFrom(update)
            packet.cycle_id = cycle
            rejected.append(packet)
        return tuple(rejected)
    groups: dict[str, em.CommandExecutionUpdate] = {}
    for item in update.items:
        if item.channel not in (em.CONTROL_CHANNEL_P, em.CONTROL_CHANNEL_Q):
            raise RunnerError("execution item requires an explicit P/Q channel")
        channel = "p" if item.channel == em.CONTROL_CHANNEL_P else "q"
        cycle = tracked.cycle_for(channel)
        if cycle not in groups:
            packet = em.CommandExecutionUpdate()
            packet.CopyFrom(update)
            packet.ClearField("items")
            packet.cycle_id = cycle
            groups[cycle] = packet
        groups[cycle].items.add().CopyFrom(item)
    return tuple(groups.values())


class EnergyCycleRunner:
    """Cycle orchestrator and dispatcher; one process owns exactly one runner."""

    def __init__(
        self,
        *,
        engine: ControlEngine,
        inputs: ControlInputManager,
        mode_signals: ModeSignalBank,
        watch: ControlStreamPort[Message],
        commander: CommanderPort[cmd.GetRequestResultResponse],
        commands: tuple[CommandBinding, ...],
        farm_id: str,
        farm_units: Mapping[str, str] | None = None,
        internal_modes: tuple[InternalModeOptions, ...] = (),
        device_units: Mapping[tuple[str, str], str] | None = None,
        targets: ControlTargetsUseCase,
        manual: ManualJournal | None = None,
        trials: TrialController | None = None,
        archive: ControlArchive | None = None,
        record: Callable[[str, str], None] | None = None,
        read_snapshot: Callable[[float], Awaitable[Mapping[tuple[str, str], Sample] | None]]
        | None = None,
    ) -> None:
        if not farm_id:
            raise RunnerError("farm ID is required")
        self._archive = archive
        self._read_snapshot = read_snapshot
        self._state_ns = 0
        self._trials = trials
        if trials:
            trials.engine = engine
        self._engine = engine
        self._manual = manual
        self._wake = asyncio.Event()
        self._cycle = ControlCycleUseCase(
            wake=self._wake,
            record=record,
            engine=engine,
            inputs=inputs,
            mode_signals=mode_signals,
            commander=commander,
            commands=commands,
            internal_modes=internal_modes,
            targets=targets,
        )
        self._watch = watch
        self._commands = commands
        self._axes = {(b.device_id, b.point_id): b.channel for b in commands}
        self._state_records: tuple[em.DeviceCycleState, ...] | None = None
        self._farm = farm_id
        self._farm_units = dict(farm_units or {})
        self._device_units = dict(device_units or {})
        self._iteration_lock = asyncio.Lock()
        self._stop = asyncio.Event()
        self._task: asyncio.Task[None] | None = None
        self._errors: list[str] = []

    async def start_trial(
        self, request: em.TrialStart, prepared: PreparedRuntime, ready: bool
    ) -> em.TrialStatus:
        async with self._iteration_lock:
            if not self._trials or not self._manual:
                raise RuntimeError("trial service unavailable")
            return await self._trials.start(
                request,
                prepared,
                ready
                and self.running
                and not self._cycle.busy
                and not self._manual.holds(time.time(), prepared.source.config_hash),
            )

    async def abort_trial(self, request: em.TrialAbort) -> em.TrialStatus:
        trials = self._trials
        if not trials:
            raise RuntimeError("trial service unavailable")
        if (
            request.farm_id == trials.book.farm
            and request.trial_id == trials.status.trial_id
            and request.reason.strip()
            and request.request_id.strip()
            and trials.active
        ):
            trials.stopping = request.reason
        async with self._iteration_lock:
            try:
                return await trials.abort(request)
            finally:
                trials.stopping = ""

    async def manual_target(
        self, client: CommanderClient, mode: Mode, key: str, item: ManualRequest, revision: str
    ) -> None:
        async with self._iteration_lock:
            if (
                not self.running
                or self._cycle.busy
                or client.unresolved
                or self._engine.config_hash() != revision
                or (self._trials and self._trials.blocked)
            ):
                raise RuntimeError("unavailable or unresolved command channel")

            def prepare() -> JointCandidate:
                return self._engine.manual_candidate(
                    device=item.device,
                    mode=mode,
                    key=key,
                    value=item.value,
                    release=item.release,
                    source=item.source_time,
                    expires=item.expires,
                    now=time.time(),
                )

            joint = prepare()

            def recheck() -> None:
                if self._stop.is_set() or prepare() != joint:
                    raise PermissionError("manual target superseded")

            self._engine.invalidate_candidates()
            tracked = await client.submit(
                joint,
                tuple(
                    b
                    for b in self._commands
                    if (b.device_id, b.channel) == (item.device, item.channel)
                ),
                now_utc=time.time(),
                request_id=key,
                manual=item,
                recheck=recheck,
            )
            if not tracked.accepted:
                raise RuntimeError("Commander rejected device operation")
            await self._publish_dispatch(DispatchReceipt(request=tracked, config_hash=revision))

    def _ingest_snapshot(self, readings: Mapping[tuple[str, str], Sample]) -> None:
        self._cycle.replace_snapshot(readings)

    async def replace_generation(self, prepared: PreparedRuntime) -> None:
        """Atomically replace a validated generation at the control-loop boundary."""
        async with self._iteration_lock:
            settings = EngineSettings(
                active_config=prepared.active(time.time()),
                schedule=prepared.schedule,
                devices=prepared.device_config.definitions,
                allocation=prepared.allocation,
                power_source=prepared.power_source,
                special_commands=prepared.device_config.special_commands,
            )
            self._cycle.apply_runtime(
                settings=settings,
                monotonic_anchor=time.monotonic(),
                calculator=prepared.new_calculator(),
                mode_signals=prepared.new_signals(),
                internal_modes=prepared.internal_modes(),
                commands=prepared.device_config.commands,
                authorizations=prepared.authorizations,
                service_allowed=prepared.dto.enabled,
                routes=prepared.target_routes(),
                device_ids=frozenset(item.device_id for item in prepared.device_config.definitions),
            )
            self._commands = prepared.device_config.commands
            self._axes = {(b.device_id, b.point_id): b.channel for b in self._commands}
            self._farm_units = prepared.farm_units()
            self._device_units = prepared.device_units()

    async def apply_global_hash(self, new_hash: str) -> None:
        """Repin unrelated global View changes without rebuilding control resources."""
        async with self._iteration_lock:
            self._cycle.apply_global_hash(new_hash, applied_at=time.time())

    async def start(self) -> None:
        if self._task is not None:
            raise RunnerError("control runner is already active")
        await self._cycle.verify()
        self._task = asyncio.create_task(self._loop(), name="energy-control-cycles")

    @property
    def running(self) -> bool:
        return self._task is not None and not self._task.done()

    def wake(self) -> None:
        self._wake.set()

    async def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        if self._task is not None:
            try:
                await self._task
            except Exception as exc:
                self._record_error("cycle_task_failed", exc)
            finally:
                self._task = None
        for previous in await self._cycle.drain_late():
            if isinstance(previous, Exception):
                self._record_error("late_send", previous)
            else:
                await self._publish_dispatch(previous)
        receipt, queried = await self._cycle.drain()
        if receipt is not None:
            await self._publish_dispatch(receipt)
        for tracked, reply in queried:
            await self._publish_query(tracked, reply)

    async def _loop(self) -> None:
        while not self._stop.is_set():
            wake_ns = time.monotonic_ns()
            self._wake.clear()
            async with self._iteration_lock:
                if self._manual is not None:
                    self._engine.reserve_manual(
                        self._manual.holds(time.time(), self._engine.config_hash())
                    )
                trials = self._trials
                if trials:
                    await trials.tick()
                deadline = self._engine.control_deadline(time.monotonic())
                unavailable = False
                snapshot_start = snapshot_end = None
                if deadline is not None and self._read_snapshot is not None:
                    snapshot_start = time.monotonic_ns()
                    readings = await self._read_snapshot(deadline)
                    snapshot_end = time.monotonic_ns()
                    unavailable = readings is None
                    self._ingest_snapshot(readings if readings is not None else {})
                if self._stop.is_set():
                    break
                now_utc = time.time()
                began = time.monotonic_ns()
                result = await self._cycle.execute(
                    now_utc=now_utc,
                    now_monotonic=time.monotonic(),
                    control_due=deadline is not None,
                    read_deadline=deadline,
                    inhibit_dispatch=unavailable or bool(trials and trials.blocked),
                )
                execution_end = time.monotonic_ns()
                if trials:
                    try:
                        self._archive_decisions(trials, result)
                    except Exception as archive_error:
                        self._record_error("cycle_archive", archive_error)
                if deadline is not None and records.enabled():
                    elapsed = (execution_end - began) // 1000
                    start = round(now_utc * 1e6)

                    _capture_cycle(result, start, elapsed)
                now_utc = result.captured_at
                if result.state_ns:
                    self._state_ns = result.state_ns
                for decision in result.decisions:
                    if not self._archive:
                        break
                    self._archive.timing(
                        device=self._farm,
                        signal="decision",
                        at=decision.at_ns,
                        revision=self._engine.config_hash(),
                        request=decision.request,
                        detail={
                            "decision": decision.reason,
                            # 本轮调度区间，不将上一槽的异步回执当作本轮发帧。
                            "wake_ns": wake_ns,
                            "snapshot_start_ns": snapshot_start,
                            "snapshot_end_ns": snapshot_end,
                            "snapshot_unavailable": unavailable,
                            "execute_start_ns": began,
                            "execute_end_ns": execution_end,
                            **decision.slot,
                            **(decision.failure or {}),
                            "errors": [scope for scope, _ in result.errors],
                            "missed": dict(self._engine.missed_slots()),
                        },
                        abnormal=decision.reason
                        in {
                            "IN_FLIGHT",
                            "DROPPED_EXPIRED",
                            "SAFETY_BLOCKED",
                            "SEND_ERROR",
                            "CANDIDATE_SUPERSEDED",
                        },
                    )
                if (
                    trials
                    and trials.active
                    and (
                        result.errors
                        or (result.dispatched and not result.dispatched.request.accepted)
                    )
                ):
                    await trials.stop("CONTROL_CYCLE_FAILED", offline=True)
                for scope, exc in result.errors:
                    self._record_error(scope, exc)
                if result.publish_farm:
                    try:
                        await self._publish_farm(now_utc, result.farm_samples)
                    except Exception as exc:
                        self._record_error("publish_farm", exc)
                for out in result.channels:
                    try:
                        await self._publish_channel(out, now_utc)
                    except Exception as exc:
                        self._record_error(out.channel, exc)
                self._state_records = None
                for previous in result.late_receipts:
                    try:
                        await self._publish_dispatch(previous)
                    except Exception as exc:
                        self._record_error("publish_send", exc)
                if result.dispatched is not None:
                    try:
                        await self._publish_dispatch(result.dispatched)
                    except Exception as exc:
                        self._record_error("publish_send", exc)
                for tracked, reply in result.queried:
                    try:
                        await self._publish_query(tracked, reply)
                    except Exception as exc:
                        self._record_error("publish_query", exc)
            due = self._cycle.next_due(time.monotonic())
            seconds = max(0.0, min(1.0, due - time.monotonic()))
            try:
                await asyncio.wait_for(self._wake.wait(), timeout=seconds)
            except TimeoutError:
                continue

    def _archive_decisions(
        self, trials: TrialController, result: ControlCycleResult[cmd.GetRequestResultResponse]
    ) -> None:
        """保留实际输入源时标，未发设备不关联其他设备的请求。"""
        rows = []
        for channel in result.channels:
            candidate = channel.allocation
            if candidate is None:
                continue
            power = channel.raw_inputs.get(channel.channel + "_meas")
            if power is None:
                power = result.farm_samples[channel.channel + "_meas"]
            for item in candidate.plan.devices:
                rows.append(
                    Summary(
                        trials.instance,
                        candidate.cycle_id,
                        item.device_id,
                        int(power.source_timestamp * 1000),
                        candidate.config_hash,
                        result.current_request if item.setpoint is not None else "",
                        channel.channel,
                        item.setpoint,
                        item.reason,
                    )
                )
        trials.book.archive(tuple(rows), (), self._record_error)

    async def _publish_channel(self, out: ChannelCycle, now_utc: float) -> None:
        channel = out.channel
        selected = out.selected
        calculation = out.calculation
        candidate = out.allocation
        if self._archive and self._archive.timing_enabled and out.marks:
            record_cycle(self._archive, out, self._engine.observed_slots, self._state_ns)
        watching = self._watch.has_subscribers("energy_manager.device_control")
        if not watching:
            return
        if calculation is not None:
            packet = em.EnergyControlObservation(
                calculation=em.ControlCalculationRecord(
                    cycle_id=calculation.cycle_id,
                    channel=_CHANNELS[channel],
                    selected_mode=_MODES[calculation.mode],
                    config_hash=calculation.config_hash,
                    state_revision=calculation.state_revision,
                    valid=True,
                )
            )
            packet.calculation.calculated_at.FromNanoseconds(int(calculation.calculated_at * 1e9))
            source_roles = {
                "p_filt": "p_meas",
                "q_filt": "q_meas",
                "u_filt": "u_meas",
                "f_filt": "f_meas",
            }
            for role, sample in out.filtered_inputs.items():
                input_unit = (
                    "Hz/s"
                    if role == "df_dt_filt"
                    else self._farm_units.get(source_roles.get(role, role), "")
                )
                item = packet.calculation.inputs.add(name=role)
                fill_sample(item.sample, sample, unit=input_unit, now=now_utc)
            for role in ("p_meas", "q_0"):
                raw_sample = out.raw_inputs.get(role)
                if raw_sample is not None and raw_sample.valid_at(now_utc):
                    item = packet.calculation.inputs.add(name=role)
                    fill_sample(
                        item.sample,
                        raw_sample,
                        unit=self._farm_units.get(role, ""),
                        now=now_utc,
                    )
            target_unit = {
                "voltage": "V",
                "power_factor": "1",
                "rocof": "Hz/s",
            }.get(selected.input.target_kind, "kW" if channel == "p" else "kvar")
            source_input = packet.calculation.inputs.add(name="selected_target")
            fill_sample(
                source_input.sample,
                Sample(
                    selected.input.value,
                    selected.input.timestamp,
                    "GOOD",
                    selected.input.expires_at - selected.input.timestamp,
                ),
                unit=target_unit,
                now=now_utc,
            )
            for name, value in (
                ("reference", calculation.controller.reference),
                ("deadband_target", calculation.controller.deadband_target),
            ):
                intermediate = packet.calculation.intermediate_values.add(name=name)
                fill_sample(
                    intermediate.sample,
                    Sample(
                        value,
                        calculation.calculated_at,
                        "GOOD",
                        calculation.expires_at - calculation.calculated_at,
                    ),
                    unit="kW" if channel == "p" else "kvar",
                    now=now_utc,
                )
            if channel == "p":
                packet.calculation.p_ctrl_kw = calculation.target
            else:
                packet.calculation.q_ctrl_kvar = calculation.target
            if not watching:
                return
            await self._watch.publish(
                "energy_manager.device_control",
                packet,
                calculation.config_hash,
            )
        if candidate is not None and watching:
            observation = em.EnergyControlObservation(
                allocation=em.AllocationCycleRecord(
                    cycle_id=candidate.cycle_id,
                    channel=_CHANNELS[channel],
                    config_hash=candidate.config_hash,
                    state_revision=candidate.state_revision,
                    requested_total=candidate.plan.requested,
                    allocated_total=candidate.plan.feasible,
                    unallocated_total=candidate.plan.unmet,
                    total_unit="kW" if channel == "p" else "kvar",
                    feasible=abs(candidate.plan.unmet) <= 1e-6,
                )
            )
            observation.allocation.snapshot_at.FromNanoseconds(round(candidate.generated_at * 1e9))
            if self._state_records is None:
                self._state_records = tuple(
                    device_state_record(state, now=now_utc, units=self._device_units)
                    for state in out.states
                )
            observation.allocation.device_states.extend(self._state_records)
            for device in candidate.plan.devices:
                allocation_item = observation.allocation.allocations.add(
                    device_id=device.device_id, reason=device.reason
                )
                # 输出求解器实际使用的物理、策略和爬坡交集，不能用额定容量代替。
                if device.allocation_bounds is not None:
                    if channel == "p":
                        allocation_item.p_lower_kw, allocation_item.p_upper_kw = (
                            device.allocation_bounds
                        )
                    else:
                        allocation_item.q_lower_kvar, allocation_item.q_upper_kvar = (
                            device.allocation_bounds
                        )
                if device.setpoint is not None:
                    if channel == "p":
                        allocation_item.p_set_kw = device.setpoint
                    else:
                        allocation_item.q_set_kvar = device.setpoint
            await self._watch.publish(
                "energy_manager.device_control",
                observation,
                candidate.config_hash,
            )

    def metrics(self) -> dict[str, float]:
        return {
            **self._cycle.metrics(),
            "runner_recent_errors": float(len(self._errors)),
        }

    def _record_error(self, scope: str, exc: Exception) -> None:
        self._errors.append(f"{scope}: {type(exc).__name__}: {exc}")
        if len(self._errors) > 256:
            del self._errors[: len(self._errors) - 256]

    async def _publish_farm(self, now_utc: float, measurements: Mapping[str, Sample]) -> None:
        """Publish only actual configured farm samples, preserving source quality."""
        if not self._farm_units or not self._watch.has_subscribers(
            "energy_manager.farm_statistics"
        ):
            return
        packet = em.FarmStatistics(
            farm_id=self._farm,
            config_hash=self._cycle.config_hash(),
        )
        packet.sampled_at.FromDatetime(datetime.fromtimestamp(now_utc, UTC))
        qualities = {
            "GOOD": em.DATA_QUALITY_GOOD,
            "BAD": em.DATA_QUALITY_BAD,
            "UNCERTAIN": em.DATA_QUALITY_UNCERTAIN,
            "NOT_COLLECTED": em.DATA_QUALITY_NOT_COLLECTED,
        }
        for role, sample in measurements.items():
            unit = self._farm_units.get(role)
            if unit is None or sample.quality not in qualities:
                continue
            item = packet.statistics.add(name=role)
            item.sample.unit = unit
            item.sample.quality = qualities[sample.quality]
            item.sample.valid = sample.valid_at(now_utc)
            item.sample.source_timestamp.FromDatetime(
                datetime.fromtimestamp(sample.source_timestamp, UTC)
            )
            value = item.sample.value
            if type(sample.value) is bool:
                value.bool_value = sample.value
            elif type(sample.value) is int:
                if sample.value < 0:
                    value.sint64_value = sample.value
                else:
                    value.uint64_value = sample.value
            elif type(sample.value) is float:
                value.double_value = sample.value
            elif type(sample.value) is str:
                value.string_value = sample.value
        await self._watch.publish(
            "energy_manager.farm_statistics",
            packet,
            packet.config_hash,
        )

    async def _publish_dispatch(self, submitted: DispatchReceipt) -> None:
        receipt = submitted.request
        if self._trials and not receipt.accepted and receipt.io_settled and not receipt.trial_id:
            try:
                self._trials.book.archive(
                    (),
                    tuple(
                        Outcome(
                            receipt.cycle_for(self._command_channel(device, point)),
                            device,
                            receipt.request_id,
                            "",
                            "REJECTED",
                            "NOT_SENT",
                            True,
                        )
                        for device, point in zip(
                            receipt.command_devices, receipt.point_ids, strict=True
                        )
                    ),
                    self._record_error,
                )
            except Exception as exc:
                self._record_error("cycle_archive", exc)
        if not self._watch.has_subscribers("energy_manager.control_execution"):
            return
        update = em.CommandExecutionUpdate(
            request_id=receipt.request_id,
            progress=em.COMMAND_PROGRESS_ACCEPTED
            if receipt.accepted
            else em.COMMAND_PROGRESS_FAILED,
            dispatch_config_hash=submitted.config_hash,
        )
        update.observed_at.FromDatetime(datetime.now(UTC))
        if receipt.accepted:
            for device, point, command in zip(
                receipt.command_devices, receipt.point_ids, receipt.command_ids, strict=True
            ):
                update.items.add(
                    device_id=device,
                    command_id=command,
                    channel=_CHANNELS[self._command_channel(device, point)],
                    progress=update.progress,
                )
        await self._publish_execution(receipt, update, submitted.config_hash)

    def _command_channel(self, device: str, point: str) -> str:
        axis = self._axes.get((device, point))
        if axis is None:
            raise RunnerError("Commander result point cannot be mapped to a unique P/Q channel")
        return axis

    async def _publish_execution(
        self, tracked: TrackedRequest, update: em.CommandExecutionUpdate, frame_hash: str
    ) -> None:
        """一个执行帧只能引用一个分配周期，双通道共享原请求号。"""
        topic = "energy_manager.control_execution"
        for packet in _execution_frames(tracked, update):
            if tracked.submitted_ns:
                packet.submitted_at.FromNanoseconds(tracked.submitted_ns)
            if tracked.trial_id:
                packet.trial_id = tracked.trial_id
                packet.round_index = tracked.round_index
            await self._watch.publish(topic, packet, frame_hash)

    async def _publish_query(
        self, tracked: TrackedRequest, result: cmd.GetRequestResultResponse
    ) -> None:
        if self._trials and not tracked.trial_id and tracked.cycle_ids:
            try:
                outcomes = tuple(
                    Outcome(
                        tracked.cycle_for(self._command_channel(item.device_id, item.point_id)),
                        item.device_id,
                        tracked.request_id,
                        item.command_id,
                        item.state,
                        item.outcome,
                        tracked.io_settled and item.io_settled,
                    )
                    for item in result.commands
                )
                self._trials.book.archive((), outcomes, self._record_error)
            except Exception as exc:
                self._record_error("cycle_archive", exc)
        if not self._watch.has_subscribers("energy_manager.control_execution"):
            return
        update = em.CommandExecutionUpdate(
            request_id=tracked.request_id,
            dispatch_config_hash=tracked.dispatch_config_hash,
            progress=(
                em.COMMAND_PROGRESS_APPLIED
                if tracked.io_settled
                and result.commands
                and all(
                    item.state == "SUCCEEDED" and item.outcome == "CONFIRMED_SUCCESS"
                    for item in result.commands
                )
                else em.COMMAND_PROGRESS_FAILED
                if tracked.io_settled and result.commands and result.state != "UNKNOWN"
                else em.COMMAND_PROGRESS_UNKNOWN
            ),
        )
        for item in result.commands:
            child = update.items.add(
                command_id=item.command_id,
                device_id=item.device_id,
                channel=_CHANNELS[self._command_channel(item.device_id, item.point_id)],
                io_settled=item.io_settled,
                outcome=item.outcome,
                error_code=item.error_code,
                message=item.message,
                progress=(
                    em.COMMAND_PROGRESS_APPLIED
                    if item.io_settled
                    and item.state == "SUCCEEDED"
                    and item.outcome == "CONFIRMED_SUCCESS"
                    else em.COMMAND_PROGRESS_FAILED
                    if item.io_settled
                    and item.state == "FAILED"
                    and item.outcome == "CONFIRMED_FAILURE"
                    else em.COMMAND_PROGRESS_FAILED
                    if item.io_settled and item.outcome in {"CONFIRMED_FAILURE", "NOT_SENT"}
                    else em.COMMAND_PROGRESS_PENDING
                    if item.state in {"ACCEPTED", "CONNECTING", "EXECUTING"}
                    else em.COMMAND_PROGRESS_UNKNOWN
                ),
            )
            if item.HasField("dispatched_at"):
                child.dispatched_at.CopyFrom(item.dispatched_at)
            if item.HasField("updated_at"):
                child.observed_at.CopyFrom(item.updated_at)
        update.observed_at.FromDatetime(datetime.now(UTC))
        await self._publish_execution(tracked, update, self._cycle.config_hash())
