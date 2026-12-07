"""Bind independently scheduled EnergyManager control cycles to real I/O adapters.

A runner may start only after all physical models and Commander mappings are
validated. No cycle can initiate another cycle; stream publication is read-only.
"""

from __future__ import annotations

import asyncio
import time
import uuid
from collections.abc import Mapping
from datetime import UTC, datetime

import grpc
from google.protobuf.message import Message

from contracts import commander_pb2 as cmd

from contracts import energy_manager_pb2 as em
from contracts import energy_manager_config_pb2 as cfg
from energy_manager.application.services.control_engine import ControlEngine, EngineSettings
from energy_manager.application.dto.control_input import (
    ControlInput,
    Mode,
    Source,
)
from energy_manager.application.use_cases.control_input import ControlInputManager
from energy_manager.application.services.mode_signals import ModeSignalBank
from energy_manager.application.dto.commander import CommandBinding
from energy_manager.application.ports.commander import CommanderPort
from energy_manager.application.ports.control_stream import ControlStreamPort
from energy_manager.infrastructure.config.runtime_config import PreparedRuntime
from energy_manager.infrastructure.adapters.inbound.observations import device_state_record, fill_sample
from energy_manager.domain.value_objects.device import Sample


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


class EnergyCycleRunner:
    """Cycle orchestrator and dispatcher; one process owns exactly one runner."""

    def __init__(
        self, *, engine: ControlEngine, inputs: ControlInputManager,
        mode_signals: ModeSignalBank, watch: ControlStreamPort[Message],
        commander: CommanderPort[cmd.GetRequestResultResponse], commands: tuple[CommandBinding, ...],
        farm_id: str,
        farm_units: Mapping[str, str] | None = None,
        internal_modes: tuple[cfg.EnergyControlModeOptions, ...] = (),
        device_units: Mapping[tuple[str, str], str] | None = None,
    ) -> None:
        if not farm_id:
            raise RunnerError("farm ID is required")
        self._engine = engine
        self._inputs = inputs
        self._signals = mode_signals
        self._watch = watch
        self._commander = commander
        self._commands = commands
        self._farm = farm_id
        self._farm_units = dict(farm_units or {})
        self._device_units = dict(device_units or {})
        self._internal_modes = {
            Mode.INR: item for item in internal_modes
            if item.mode == em.CONTROL_MODE_INR
            and item.target_source == cfg.ENERGY_TARGET_SOURCE_INTERNAL
        }
        self._internal_modes.update({
            Mode.PVR: item for item in internal_modes
            if item.mode == em.CONTROL_MODE_PVR
            and item.target_source == cfg.ENERGY_TARGET_SOURCE_INTERNAL
        })
        self._internal_events: dict[Mode, str] = {}
        self._internal_timestamps: dict[Mode, float] = {}
        self._internal_q_baseline: float | None = None
        self._measurements: dict[str, Sample] = {}
        self._mode_samples: dict[Mode, dict[str, Sample]] = {}
        self._query_lock = asyncio.Lock()
        self._send_lock = asyncio.Lock()
        self._iteration_lock = asyncio.Lock()
        self._stop = asyncio.Event()
        self._task: asyncio.Task[None] | None = None
        self._errors: list[str] = []
        self._submitted_candidates: dict[
            tuple[str, str | None, str | None], float
        ] = {}

    def ingest(
        self, readings: Mapping[tuple[str, str], Sample]
    ) -> None:
        """Only samples with a distinct configured scope are adopted."""
        for (device_id, role), sample in readings.items():
            if device_id:
                self._engine.ingest(device_id, role, sample)
            else:
                previous = self._measurements.get(role)
                if previous is None or sample.source_timestamp > previous.source_timestamp:
                    self._measurements[role] = sample

    async def replace_generation(self, prepared: PreparedRuntime) -> None:
        """Atomically replace a validated generation at the control-loop boundary."""
        async with self._iteration_lock:
            if self._commander.unresolved:
                raise RunnerError("cannot reload with unresolved Commander requests")
            anchor = time.monotonic()
            settings = EngineSettings(
                active_config=prepared.active(time.time()),
                schedule=prepared.schedule,
                devices=prepared.device_config.definitions,
                allocation=prepared.allocation,
                special_commands=prepared.device_config.special_commands,
            )
            self._engine.apply_runtime(
                settings,
                monotonic_anchor=anchor,
                calculator=prepared.new_calculator(),
                control_settings_changed=True,
                timing_changed=True,
                device_inputs_changed=True,
            )
            self._commands = prepared.device_config.commands
            self._signals = prepared.new_signals()
            self._farm_units = prepared.farm_units()
            self._device_units = prepared.device_units()
            self._internal_modes = {
                mode: item
                for item in prepared.dto.control_modes
                for mode, number in (
                    (Mode.INR, em.CONTROL_MODE_INR),
                    (Mode.PVR, em.CONTROL_MODE_PVR),
                )
                if item.enabled and item.mode == number
                and item.target_source == cfg.ENERGY_TARGET_SOURCE_INTERNAL
            }
            self._internal_events.clear()
            self._internal_timestamps.clear()
            self._internal_q_baseline = None
            self._measurements.clear()
            self._mode_samples.clear()
            self._submitted_candidates.clear()

    async def apply_global_hash(self, new_hash: str) -> None:
        """Repin unrelated global View changes without rebuilding control resources."""
        async with self._iteration_lock:
            self._engine.apply_global_hash(new_hash, applied_at=time.time())

    async def start(self) -> None:
        if self._task is not None:
            raise RunnerError("control runner is already active")
        await self._commander.verify(self._commands)
        self._task = asyncio.create_task(self._loop(), name="energy-control-cycles")

    async def stop(self) -> None:
        self._stop.set()
        if self._task is not None:
            await self._task
            self._task = None

    def _farm_values(self, mode: Mode, now: float) -> dict[str, float]:
        snapshot = self._signals.prepare(mode, self._measurements, now=now)
        self._mode_samples[mode] = dict(snapshot.signals)
        values = snapshot.values_at(now)
        # Control engine requires the unfiltered P measurement for the INR
        # realtime baseline; ensure it is not replaced by filtered feedback.
        p_meas = self._measurements.get("p_meas")
        if p_meas is not None and p_meas.valid_at(now) and type(p_meas.value) in (int, float):
            values["p_meas"] = float(p_meas.value)
        q_0 = self._measurements.get("q_0")
        if q_0 is not None and q_0.valid_at(now) and type(q_0.value) in (int, float):
            values["q_0"] = float(q_0.value)
        if mode is Mode.PVR and self._internal_q_baseline is not None:
            values["q_0"] = self._internal_q_baseline
        return values

    def _update_internal_inputs(self, now: float) -> None:
        """Generate fast-action inputs only from fresh, mode-filtered farm samples."""
        for mode, options in self._internal_modes.items():
            role = "f_meas" if mode is Mode.INR else "u_meas"
            source = self._measurements.get(role)
            if source is None or not source.valid_at(now):
                continue
            if source.source_timestamp <= self._internal_timestamps.get(mode, -float("inf")):
                continue
            signals = self._signals.prepare(mode, self._measurements, now=now)
            values = signals.values_at(now)
            measured = values.get("df_dt_filt" if mode is Mode.INR else "u_filt")
            if measured is None:
                continue
            delta = (
                measured if mode is Mode.INR
                else options.internal_reference_voltage_v - measured
            )
            magnitude = abs(delta)
            active_id = self._internal_events.get(mode)
            active = bool(active_id)
            if not active and magnitude >= options.filter.activation_threshold:
                if mode is Mode.PVR:
                    q_sample = self._measurements.get("q_meas")
                    if (
                        q_sample is None or not q_sample.valid_at(now)
                        or type(q_sample.value) not in (int, float)
                    ):
                        continue
                    self._internal_q_baseline = float(q_sample.value)
                active_id = uuid.uuid4().hex
                active = True
            elif active and magnitude <= options.filter.release_threshold:
                active = False
            else:
                active = bool(active_id)
            expires = source.source_timestamp + min(
                options.input_validity_s, options.target_max_age_s
            )
            if expires <= now:
                continue
            self._inputs.accept(
                ControlInput(
                    mode=mode,
                    source=Source.INTERNAL,
                    target_kind="rocof" if mode is Mode.INR else "voltage",
                    value=measured if mode is Mode.INR else options.internal_reference_voltage_v,
                    timestamp=source.source_timestamp,
                    expires_at=expires,
                    event_id=active_id or "",
                    action_active=active,
                ),
                now=now,
            )
            self._internal_timestamps[mode] = source.source_timestamp
            if active and active_id is not None:
                self._internal_events[mode] = active_id
            else:
                self._internal_events.pop(mode, None)
                if mode is Mode.PVR:
                    self._internal_q_baseline = None

    async def _loop(self) -> None:
        while not self._stop.is_set():
            async with self._iteration_lock:
                now_utc = time.time()
                now_mono = time.monotonic()
                try:
                    state_revision = self._engine.tick_state(
                        now_monotonic=now_mono, now_utc=now_utc
                    )
                    if state_revision is not None:
                        await self._publish_farm(now_utc)
                except (RunnerError, ValueError, RuntimeError, OSError, grpc.RpcError) as exc:
                    self._record_error("state", exc)
                try:
                    self._update_internal_inputs(now_utc)
                except (ValueError, RuntimeError) as exc:
                    self._record_error("internal_input", exc)
                for channel in ("p", "q"):
                    try:
                        await self._run_channel(channel, now_utc, now_mono)
                    except (RunnerError, ValueError, RuntimeError, OSError, grpc.RpcError) as exc:
                        self._record_error(channel, exc)
                try:
                    await self._send(now_utc, now_mono)
                except (RunnerError, ValueError, RuntimeError, OSError, grpc.RpcError) as exc:
                    self._record_error("send", exc)
                try:
                    await self._query(now_mono)
                except (RunnerError, ValueError, RuntimeError, OSError, grpc.RpcError) as exc:
                    self._record_error("query", exc)
            due = self._engine.next_due(now_monotonic=time.monotonic())
            seconds = max(0.01, min(1.0, due - time.monotonic()))
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=seconds)
            except TimeoutError:
                continue

    async def _run_channel(self, channel: str, now_utc: float, now_mono: float) -> None:
        selected = self._inputs.selected(channel, now=now_utc)
        if selected is None:
            return
        feedback = self._farm_values(selected.mode, now_utc)
        calculation = self._engine.tick_target(
            channel, now_monotonic=now_mono,
            now_utc=now_utc,
            sampled_at_s=max(
                (sample.source_timestamp for sample in self._measurements.values()
                 if sample.valid_at(now_utc)),
                default=now_utc,
            ),
            measured=feedback,
        )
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
            packet.calculation.calculated_at.FromDatetime(datetime.now(UTC))
            source_roles = {
                "p_filt": "p_meas",
                "q_filt": "q_meas",
                "u_filt": "u_meas",
                "f_filt": "f_meas",
            }
            for role, sample in self._mode_samples.get(selected.mode, {}).items():
                input_unit = (
                    "Hz/s" if role == "df_dt_filt"
                    else self._farm_units.get(source_roles.get(role, role), "")
                )
                item = packet.calculation.inputs.add(name=role)
                fill_sample(item.sample, sample, unit=input_unit, now=now_utc)
            for role in ("p_meas", "q_0"):
                sample = self._measurements.get(role)
                if sample is not None and sample.valid_at(now_utc):
                    item = packet.calculation.inputs.add(name=role)
                    fill_sample(
                        item.sample, sample,
                        unit=self._farm_units.get(role, ""),
                        now=now_utc,
                    )
            target_unit = {
                "voltage": "V", "power_factor": "1", "rocof": "Hz/s",
            }.get(selected.input.target_kind, "kW" if channel == "p" else "kvar")
            source_input = packet.calculation.inputs.add(name="selected_target")
            fill_sample(
                source_input.sample,
                Sample(
                    selected.input.value, selected.input.timestamp, "GOOD",
                    selected.input.expires_at - selected.input.timestamp,
                ),
                unit=target_unit,
                now=now_utc,
            )
            if channel == "p":
                packet.calculation.p_ctrl_kw = calculation.target
            else:
                packet.calculation.q_ctrl_kvar = calculation.target
            await self._watch.publish(
                "energy_manager.device_control", packet,
                calculation.config_hash,
            )
        candidate = self._engine.tick_allocation(
            channel, now_monotonic=now_mono, now_utc=now_utc,
        )
        if candidate is not None:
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
            observation.allocation.snapshot_at.FromDatetime(datetime.now(UTC))
            for state in self._engine.current_states():
                observation.allocation.device_states.add().CopyFrom(
                    device_state_record(
                        state, now=now_utc, units=self._device_units,
                    )
                )
            for device in candidate.plan.devices:
                item = observation.allocation.allocations.add(
                    device_id=device.device_id, reason=device.reason
                )
                if device.setpoint is not None:
                    if channel == "p":
                        item.p_set_kw = device.setpoint
                    else:
                        item.q_set_kvar = device.setpoint
            await self._watch.publish(
                "energy_manager.device_control", observation,
                candidate.config_hash,
            )

    def metrics(self) -> dict[str, float]:
        missed = self._engine.missed_slots()
        return {
            "runner_missed_slots": float(sum(missed.values())),
            "runner_recent_errors": float(len(self._errors)),
            "runner_submitted_candidates": float(len(self._submitted_candidates)),
        }

    def _record_error(self, scope: str, exc: Exception) -> None:
        self._errors.append(f"{scope}: {type(exc).__name__}: {exc}")
        if len(self._errors) > 256:
            del self._errors[:len(self._errors) - 256]

    async def _publish_farm(self, now_utc: float) -> None:
        """Publish only actual configured farm samples, preserving source quality."""
        if not self._farm_units:
            return
        packet = em.FarmStatistics(
            farm_id=self._farm,
            config_hash=self._engine.config_hash(),
        )
        packet.sampled_at.FromDatetime(datetime.fromtimestamp(now_utc, UTC))
        qualities = {
            "GOOD": em.DATA_QUALITY_GOOD,
            "BAD": em.DATA_QUALITY_BAD,
            "UNCERTAIN": em.DATA_QUALITY_UNCERTAIN,
            "NOT_COLLECTED": em.DATA_QUALITY_NOT_COLLECTED,
        }
        for role, sample in self._measurements.items():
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
            packet, packet.config_hash,
        )

    async def _send(self, now_utc: float, now_mono: float) -> None:
        if self._send_lock.locked() or self._commander.unresolved:
            return
        async with self._send_lock:
            decision = self._engine.tick_send(
                now_monotonic=now_mono, now_utc=now_utc,
            )
            if decision is None or decision.joint is None or not decision.joint.setpoints:
                return
            key = (
                decision.joint.config_hash,
                decision.joint.p_cycle_id,
                decision.joint.q_cycle_id,
            )
            self._submitted_candidates = {
                recorded: deadline
                for recorded, deadline in self._submitted_candidates.items()
                if deadline > now_utc
            }
            if key in self._submitted_candidates:
                return
            # Record before sending; timeout is UNKNOWN, never a reason to resubmit.
            self._submitted_candidates[key] = decision.joint.expires_at
            receipt = await self._commander.submit(
                decision.joint, self._commands,
                now_utc=now_utc,
            )
            update = em.CommandExecutionUpdate(
                request_id=receipt.request_id,
                progress=em.COMMAND_PROGRESS_ACCEPTED if receipt.accepted
                else em.COMMAND_PROGRESS_FAILED,
                dispatch_config_hash=decision.joint.config_hash,
            )
            update.observed_at.FromDatetime(datetime.now(UTC))
            await self._watch.publish(
                "energy_manager.control_execution", update,
                decision.joint.config_hash,
            )

    async def _query(self, now_mono: float) -> None:
        if self._query_lock.locked():
            return
        async with self._query_lock:
            if self._engine.tick_query(now_monotonic=now_mono) is None:
                return
            for tracked, result in await self._commander.poll_unresolved():
                update = em.CommandExecutionUpdate(
                    request_id=tracked.request_id,
                    progress=(
                        em.COMMAND_PROGRESS_APPLIED
                        if tracked.io_settled and result.commands and all(
                            item.state == "SUCCEEDED"
                            and item.outcome == "CONFIRMED_SUCCESS"
                            for item in result.commands
                        )
                        else em.COMMAND_PROGRESS_FAILED
                        if tracked.io_settled and result.commands
                        else em.COMMAND_PROGRESS_UNKNOWN
                    ),
                )
                for item in result.commands:
                    matching = [
                        binding for binding in self._commands
                        if binding.device_id == item.device_id
                        and binding.point_id == item.point_id
                    ]
                    if len(matching) != 1:
                        raise RunnerError(
                            "Commander result point cannot be mapped to a unique P/Q channel"
                        )
                    child = update.items.add(
                        command_id=item.command_id,
                        device_id=item.device_id,
                        channel=_CHANNELS[matching[0].channel],
                        io_settled=item.io_settled,
                        outcome=item.outcome,
                        error_code=item.error_code,
                        message=item.message,
                        progress=(
                            em.COMMAND_PROGRESS_APPLIED
                            if item.io_settled and item.state == "SUCCEEDED"
                            and item.outcome == "CONFIRMED_SUCCESS"
                            else em.COMMAND_PROGRESS_FAILED
                            if item.io_settled and item.state == "FAILED"
                            and item.outcome == "CONFIRMED_FAILURE"
                            else em.COMMAND_PROGRESS_FAILED
                            if item.io_settled and item.outcome in {
                                "CONFIRMED_FAILURE", "NOT_SENT"
                            }
                            else em.COMMAND_PROGRESS_PENDING
                            if item.state in {"ACCEPTED", "CONNECTING", "EXECUTING"}
                            else em.COMMAND_PROGRESS_UNKNOWN
                        ),
                    )
                    if item.HasField("updated_at"):
                        child.observed_at.CopyFrom(item.updated_at)
                update.observed_at.FromDatetime(datetime.now(UTC))
                await self._watch.publish(
                    "energy_manager.control_execution", update,
                    self._engine.config_hash(),
                )

