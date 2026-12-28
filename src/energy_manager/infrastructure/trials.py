"""Serialize finite trial rounds with the normal dispatch and query loop."""

from __future__ import annotations

import json
import sqlite3
import time
from dataclasses import replace
from uuid import uuid4

from google.protobuf.json_format import MessageToJson

from contracts import commander_pb2 as cmd
from contracts import energy_manager_config_pb2 as cfg
from contracts import energy_manager_pb2 as em
from energy_manager.application.dto.control_input import Mode
from energy_manager.application.services.control_engine import ControlEngine
from energy_manager.application.services.joint_candidate import JointCandidate
from energy_manager.application.use_cases.control_input import ControlInputManager
from energy_manager.domain.entities.device import DeviceState
from energy_manager.domain.services.optimization import Objective
from energy_manager.domain.services.trial import Criterion, EntryWindow, trial_allocation
from energy_manager.infrastructure.adapters.outbound.manual import ObserveOperation
from energy_manager.infrastructure.business_units import business_number
from energy_manager.infrastructure.config.runtime_config import PreparedRuntime
from energy_manager.infrastructure.trial_store import TrialStore

_WIND = {"wind_mean": "m/s", "wind_trend": "m/s²", "turbulence": "1"}


def windows(plan: cfg.TrialPlan, prepared: PreparedRuntime) -> list[EntryWindow]:
    channel = "p" if plan.channel == em.CONTROL_CHANNEL_P else "q"
    unit = "kW" if channel == "p" else "kvar"
    units = prepared.device_units()
    signals = {"wind_speed": "m/s", "pitch_angle": "deg", "p_meas": "kW", "q_meas": "kvar"}
    if any(units.get((d, key)) != u for d in plan.device_ids for key, u in signals.items()):
        raise ValueError("trial requires calibrated wind, pitch and power telemetry")
    result = []
    for case in plan.cases:
        bounds = {r.signal: r.unit for r in case.entry_ranges}
        if (
            bounds != {**_WIND, "pitch_angle": "deg", "p_meas": "kW", "margin": unit}
            or any(r.window_ms >= plan.max_wait_ms for r in case.entry_ranges)
            or any(
                x.parameter_id != "eta" or x.unit != "1" or not 0 <= x.value <= 1
                for x in case.settings
            )
        ):
            raise ValueError("invalid trial entry signals, units or parameter registry")
        result.append(
            EntryWindow(
                tuple(
                    Criterion(r.signal, r.lower, r.upper, r.window_ms / 1000)
                    for r in case.entry_ranges
                )
            )
        )
    return result


class TrialController:
    def __init__(self, book: TrialStore, inputs: ControlInputManager) -> None:
        self.observe: ObserveOperation | None = None
        self._checks: dict[str, tuple[str, float, float, float]] = {}
        self.book = book
        self.inputs = inputs
        self.instance = uuid4().hex
        self.status = em.TrialStatus()
        self.plan = cfg.TrialPlan()
        self.prepared: PreparedRuntime
        self.engine: ControlEngine
        self.request = ""
        self.request_phase = ""
        self.confirmed = 0.0
        self.deadline = 0.0
        self.budget = 0.0
        self.stopping = ""
        self.window: EntryWindow
        self.entry: dict[str, dict[str, float]] | None = None
        self.opened = False
        self._failed_stop: em.TrialAbort | None = None
        self._retry_at = 0.0

    async def open(self) -> None:
        await self.book.call(self.book.open)
        self.opened = True
        pending = await self.book.call(self.book.pending)
        if pending:
            self.status, self.plan = pending
            if not self.status.cycle_ids:
                await self.change("ABORTED", "RESTART_BEFORE_DISPATCH")
                return
            self.request, self.request_phase, saved = await self.book.call(
                self.book.last_dispatch, self.status
            )
            if self.request_phase in {"STOPPING", "RECOVERING"} and set(saved) == set(
                self.plan.device_ids
            ):
                evidence = {d: json.loads(raw) for d, raw in saved.items()}
                if all(
                    row.get("verified") is True
                    and row.get("device") == d
                    and row.get("request") == self.request
                    and row.get("revision") == self.status.config_hash
                    for d, row in evidence.items()
                ):
                    await self.change("ABORTED", "RECOVERY_FEEDBACK_VERIFIED")
                    self.request = ""

    @property
    def active(self) -> bool:
        return self.status.phase in {"WAITING", "APPLYING", "RECOVERING", "STOPPING", "UNRESOLVED"}

    @property
    def channel(self) -> str:
        return "p" if self.plan.channel == em.CONTROL_CHANNEL_P else "q"

    @property
    def blocked(self) -> bool:
        return self.active and bool(
            self.request
            or self.status.phase in {"APPLYING", "UNRESOLVED"}
            or self.stopping
            or self._failed_stop
        )

    @property
    def case(self) -> cfg.TrialCase:
        return self.plan.cases[self.status.round_index // self.plan.repeats]

    def wait(self) -> None:
        self.window = windows(self.plan, self.prepared)[
            self.status.round_index // self.plan.repeats
        ]
        self.entry = None
        self.deadline = time.monotonic() + self.plan.max_wait_ms / 1000
        self.confirmed = 0

    async def start(
        self, request: em.TrialStart, prepared: PreparedRuntime, ready: bool
    ) -> em.TrialStatus:
        plan = next((p for p in prepared.dto.trial_plans if p.plan_id == request.plan_id), None)
        if plan and ready:
            windows(plan, prepared)
        status = await self.book.call(
            self.book.start, "trial", request, plan, prepared.source.config_hash, ready
        )
        current = await self.book.call(self.book.pending)
        if (
            not self.active
            and current
            and current[0].trial_id == status.trial_id
            and current[0].phase == "WAITING"
        ):
            self.status, self.plan = current
            self._failed_stop = None
            self.prepared = prepared
            self.stopping = ""
            self.budget = time.monotonic() + self.plan.total_budget_ms / 1000
            self.wait()
        return status

    async def change(
        self, phase: str, reason: str = "", entry: bytes = b"", cycle: str = ""
    ) -> None:
        self.status = await self.book.call(
            self.book.transition, self.status.trial_id, phase, reason, entry, cycle
        )

    async def abort(self, request: em.TrialAbort) -> em.TrialStatus:
        try:
            status = await self.book.call(self.book.abort, "trial", request)
        except (sqlite3.Error, RuntimeError) as exc:
            if (
                self.active
                and request.trial_id == self.status.trial_id
                and request.farm_id == self.book.farm
                and request.request_id.strip()
                and request.reason.strip()
            ):
                self._failed_stop = em.TrialAbort()
                self._failed_stop.CopyFrom(request)
                self._retry_at = time.monotonic() + 1
                if hasattr(self, "engine"):
                    self.engine.invalidate_candidates()
            raise RuntimeError("trial journal unavailable, stop receipt not committed") from exc
        if self.status.trial_id == status.trial_id:
            self._failed_stop = None
        if (
            self.active
            and self.status.phase not in {"UNRESOLVED", "STOPPING"}
            and self.status.trial_id == status.trial_id
            and status.phase == "STOPPING"
        ):
            self.status = status
            await self.stop(status.reason)
        return status

    async def stop(self, reason: str, *, offline: bool = False) -> None:
        if not self.active or self.status.phase == "UNRESOLVED":
            return
        if self.status.phase != "STOPPING":
            await self.change("STOPPING", reason)
        self.stopping = ""
        if not self.status.round_index or not self.status.cycle_ids:
            await self.change("ABORTED", reason)
        elif offline:
            await self.change("UNRESOLVED", reason)
        else:
            self.engine.require_new_cycle()
            self.deadline = time.monotonic() + self.plan.recovery_ms / 1000

    def members(self, now: float) -> tuple[DeviceState, ...]:
        channel = self.channel
        selected = self.inputs.selected(channel, now=now)
        binding = self.prepared.redis_binding
        if (
            not binding
            or self.engine.config_hash() != self.status.config_hash
            or not selected
            or selected.mode != (Mode.AGC if channel == "p" else Mode.AVC)
        ):
            raise RuntimeError("trial lost configuration or mode")
        binding.check_active()
        states = tuple(
            s
            for s in self.engine.current_states()
            if s.definition.device_id in self.plan.device_ids
        )
        if len(states) != len(self.plan.device_ids) or any(
            not s.controllable(channel, now)
            or not self.inputs.device_enabled(s.definition.device_id, channel)
            or any(
                s.numeric(role, now) is None
                for role in ("wind_speed", "pitch_angle", "p_meas", "q_meas")
            )
            for s in states
        ):
            raise RuntimeError("trial member or telemetry unavailable")
        return states

    async def tick(self) -> None:
        if not self.active or self.status.phase == "UNRESOLVED":
            return
        now = time.monotonic()
        phase = self.status.phase
        if self._failed_stop:
            if now >= self._retry_at:
                try:
                    await self.abort(self._failed_stop)
                except (sqlite3.Error, RuntimeError):
                    self._retry_at = now + 1
                except FileExistsError:
                    self._failed_stop = None
                    await self.stop("ABORT_RECEIPT_CONFLICT", offline=True)
            return
        if phase == "STOPPING":
            if now >= self.deadline:
                await self.change("UNRESOLVED", "RECOVERY_TIMEOUT")
            return
        if self.stopping or now >= self.budget or now >= self.deadline:
            await self.stop(self.stopping or "TRIAL_TIMEOUT")
            return
        wall = time.time()
        try:
            states = self.members(wall)
            if phase == "WAITING":
                previous = self.entry
                self.entry = self.window.observe(states, wall, self.channel, self.case.step)
                if self.entry and not previous:
                    self.engine.require_new_cycle()
            elif (
                phase == "APPLYING"
                and self.confirmed
                and now - self.confirmed >= self.plan.hold_ms / 1000
            ):
                self.engine.require_new_cycle()
                await self.change("RECOVERING")
                self.deadline = now + self.plan.recovery_ms / 1000
        except (ValueError, RuntimeError):
            await self.stop("TRIAL_PRECONDITION_LOST")

    def operation(self, device: str, value: float) -> str:
        prepared = self.prepared
        channel = self.channel
        (binding,) = [
            b
            for b in prepared.device_config.commands
            if (b.device_id, b.channel) == (device, channel)
        ]
        (point,) = [
            p
            for p in prepared.dto.point_bindings
            if p.device_id == device and p.commander_point_id == binding.point_id
        ]
        policies = {p.id: p for p in prepared.source.config.policies}
        now = int(time.time() * 1000)
        matches = []
        for policy in policies.values():
            op = policy.operation_spec
            if (
                policy.enabled
                and policy.kind == "operation"
                and policy.object_id == device
                and policy.farm_id == prepared.dto.farm_id
                and op.action == "limit"
                and policy.from_ms <= now
                and (not policy.HasField("to_ms") or now < policy.to_ms)
            ):
                output = policies[op.output_role].signal_spec
                if output.device_id == device and output.point == point.business_point_id:
                    raw = business_number(value, binding.unit, output.unit)
                    if raw == op.value if op.HasField("value") else op.minimum <= raw <= op.maximum:
                        matches.append(policy.id)
        if len(matches) != 1:
            raise PermissionError("missing or ambiguous trial operation")
        return matches[0]

    async def prepare(
        self, joint: JointCandidate, key: str
    ) -> tuple[JointCandidate, dict[str, str]]:
        phase = self.status.phase
        if not self.active or (phase == "WAITING" and not self.entry):
            return joint, {}
        if self.blocked:
            raise RuntimeError("trial is fenced")
        now = time.time()
        states = self.members(now)
        channel = self.channel
        cycle = joint.p_cycle_id if channel == "p" else joint.q_cycle_id
        items = [x for x in joint.setpoints if x.device_id in self.plan.device_ids]
        baseline = {}
        for item in items:
            v = item.p_set if channel == "p" else item.q_set
            if v is not None:
                baseline[item.device_id] = v
        if (
            not cycle
            or set(baseline) != set(self.plan.device_ids)
            or joint.config_hash != self.status.config_hash
        ):
            raise ValueError("normal allocation does not cover trial")
        values = baseline
        if phase == "WAITING":
            self.entry = self.window.observe(states, now, channel, self.case.step)
            if not self.entry:
                return joint, {}
            mode = Mode.AGC if channel == "p" else Mode.AVC
            direction = "up" if self.case.step > 0 else "down"
            settings = self.prepared.allocation[mode, channel, direction]
            algorithm = (
                "OPTIMIZATION"
                if isinstance(settings.strategy, Objective)
                else settings.strategy.name.split("_")[0]
            )
            if algorithm != self.plan.algorithm_id:
                raise ValueError("trial algorithm mismatch")
            values = trial_allocation(
                states,
                channel,
                baseline,
                self.case.step,
                settings,
                {s.parameter_id: s.value for s in self.case.settings},
                now,
            )
        operations = {d: self.operation(d, v) for d, v in values.items()}
        points = []
        for state in states:
            d = state.definition.device_id
            item = next(x for x in items if x.device_id == d)
            p = values[d] if channel == "p" else state.numeric("p_meas", now)
            q = values[d] if channel == "q" else state.numeric("q_meas", now)
            if p is None or q is None or not state.safe_pair(p, q, now):
                raise ValueError("unsafe trial pair")
            points.append(
                replace(
                    item,
                    p_set=p if channel == "p" else None,
                    q_set=q if channel == "q" else None,
                    p_witness=p,
                    q_witness=q,
                )
            )
        if phase == "WAITING":
            evidence = json.dumps(
                {"entry": self.entry, "baseline": baseline, "request": key}, allow_nan=False
            ).encode()
            await self.change("APPLYING", "", evidence, cycle)
            self.deadline = self.budget
        await self.book.call(
            self.book.record_dispatch, self.status, self.instance, cycle, key, values
        )
        if cycle not in self.status.cycle_ids:
            self.status.cycle_ids.append(cycle)
        policies = {p.id: p.operation_spec for p in self.prepared.source.config.policies}
        self._checks = {}
        for device, operation in operations.items():
            op = policies[operation]
            binding = next(
                b
                for b in self.prepared.device_config.commands
                if b.device_id == device and b.channel == channel
            )
            unit = next(
                p.signal_spec.unit
                for p in self.prepared.source.config.policies
                if p.id == op.output_role
            )
            self._checks[device] = (
                operation,
                business_number(values[device], binding.unit, unit),
                op.tolerance,
                op.timeout_ms / 1000,
            )
        self.request = key
        self.request_phase = self.status.phase
        return replace(
            joint,
            setpoints=tuple(points),
            p_cycle_id=cycle if channel == "p" else None,
            q_cycle_id=cycle if channel == "q" else None,
        ), operations

    def fence(self, key: str, expires: float) -> None:
        if self.request != key:
            return
        if (
            self.stopping
            or time.time() >= expires
            or time.monotonic() >= self.deadline
            or (self.status.phase == "APPLYING" and time.monotonic() >= self.budget)
        ):
            raise RuntimeError("trial dispatch revoked")
        self.members(time.time())

    async def settle(self, key: str, result: cmd.GetRequestResultResponse) -> bool:
        if self.request != key:
            return True
        if len(result.commands) != len(self.plan.device_ids) or {
            c.device_id for c in result.commands
        } != set(self.plan.device_ids):
            raise RuntimeError("wrong trial result identity")
        rows = {}
        verified = result.state == "SUCCEEDED"
        waiting = False
        now = time.time()
        for c in result.commands:
            device = c.device_id
            check = self._checks.get(device)
            evidence = None
            ok = False
            if (
                check
                and c.io_settled
                and c.command_id
                and c.state == "SUCCEEDED"
                and c.outcome == "CONFIRMED_SUCCESS"
                and c.HasField("dispatched_at")
                and c.HasField("updated_at")
                and c.dispatched_at.ToNanoseconds() <= c.updated_at.ToNanoseconds()
            ):
                operation, expected, tolerance, timeout = check
                completed = c.updated_at.ToNanoseconds() / 1e9
                if self.observe:
                    evidence = self.observe(operation, device, self.status.config_hash)
                ok = bool(
                    evidence
                    and completed < evidence[0] <= now <= completed + timeout
                    and abs(evidence[1] - expected) <= tolerance
                )
                if not ok and now < completed + timeout and time.monotonic() < self.deadline:
                    waiting = True
            verified = verified and ok
            rows[device] = (
                c.command_id,
                json.dumps(
                    {
                        "verified": ok,
                        "device": device,
                        "revision": self.status.config_hash,
                        "request": key,
                        "protocol": MessageToJson(c),
                        "sample": evidence,
                        "check": check,
                    },
                    allow_nan=False,
                ),
            )
        if waiting:
            return False
        await self.book.call(self.book.record_result, key, rows)
        self.request = ""
        self._checks.clear()
        if self.status.phase == "UNRESOLVED":
            if verified and self.request_phase in {"STOPPING", "RECOVERING"}:
                await self.change("ABORTED", "RECOVERY_FEEDBACK_VERIFIED")
            return True
        if not verified:
            await self.stop("UNVERIFIED_EXECUTION", offline=True)
        elif self.status.phase == "APPLYING":
            self.confirmed = time.monotonic()
        elif self.status.phase == "STOPPING":
            if self.request_phase in {"RECOVERING", "STOPPING"}:
                await self.change("ABORTED")
            else:
                # 中止前的试验写入刚获确认，仍需通过新周期核实正常生产目标。
                self.engine.require_new_cycle()
        elif self.status.phase == "RECOVERING":
            if self.status.round_index == self.plan.repeats * len(self.plan.cases):
                await self.change("COMPLETED")
            else:
                await self.change("WAITING")
                self.wait()
        return True
