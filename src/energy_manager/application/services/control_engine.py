"""EnergyManager 纯应用控制核心：源采纳、统一控制周期及本槽联合校验。

这里不注册网络服务、不读取 SQLite/Redis、不直接发送 Commander 指令。
所有调用由运行器协调，且只按已认领的绝对时槽计算。
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, replace
from threading import RLock

from energy_manager.application.dto.commander import submission_trace
from energy_manager.application.dto.control_input import (
    Mode,
)
from energy_manager.application.services.control_cycle import (
    ActiveConfig,
    AllocationCandidate,
    Calculation,
    ControlCalculator,
    CycleCoordinator,
    CycleSnapshot,
)
from energy_manager.application.services.device_state_updater import DeviceStateUpdater
from energy_manager.application.services.farm_power import PowerSource
from energy_manager.application.services.joint_candidate import (
    JointCandidate,
    JointSetpoint,
    OutputPipeline,
)
from energy_manager.application.services.runtime_slots import (
    RuntimeSlots,
    TaskSchedule,
)
from energy_manager.application.use_cases.control_input import ControlInputManager
from energy_manager.domain.entities.device import (
    DeviceDefinition,
    DeviceState,
)
from energy_manager.domain.services.allocation_planner import (
    AllocationSettings,
    SpecialCommand,
)
from energy_manager.domain.services.fixed_slots import SlotClaim
from energy_manager.domain.value_objects.device import (
    Interval,
    Sample,
)


class CandidateSupersededError(PermissionError):
    """提交前候选已被更新或失效，必须重新计算。"""


class EngineError(ValueError):
    """周期前置条件、策略映射或源状态不满足控制安全要求。"""


_SAFETY_ROLES = frozenset(
    {
        "is_fault",
        "is_maintenance",
        "is_grid_connected",
        "local_state_rep",
        "is_test",
        "p_enabled",
        "q_enabled",
        "p_external",
        "q_external",
        "p_min_rep",
        "p_max_rep",
        "q_min_rep",
        "q_max_rep",
        "p_avail_rep",
        "p_avail",
        "p_ch_max",
        "p_dis_max",
        "comm_state_rep",
    }
)


@dataclass(frozen=True, slots=True)
class EngineSettings:
    """完整运行期策略只读对象；由第三阶段配置适配器强类型编译。"""

    active_config: ActiveConfig
    schedule: TaskSchedule
    devices: tuple[DeviceDefinition, ...]
    allocation: Mapping[tuple[Mode, str, str], AllocationSettings]
    special_commands: Mapping[tuple[str, str], SpecialCommand]
    power_source: PowerSource = PowerSource.GRADIENT


@dataclass(frozen=True, slots=True)
class EngineSendDecision:
    """一个控制槽只能产生一次候选审核决策，不能视为已提交指令。"""

    slot_index: int
    generation: int
    joint: JointCandidate | None
    deadline: float


class ControlEngine:
    """统一的 P/Q 控制调度和计算；提交前调用方必须再次校验权限。"""

    def __init__(
        self,
        *,
        settings: EngineSettings,
        inputs: ControlInputManager,
        calculator: ControlCalculator,
        monotonic_anchor: float,
    ) -> None:
        ids = [device.device_id for device in settings.devices]
        if len(ids) != len(set(ids)):
            raise EngineError("duplicate device definition")
        self._lock = RLock()
        self._settings = settings
        self._device_ids = frozenset(d.device_id for d in settings.devices)
        self._issued: JointCandidate | None = None
        self._inputs = inputs
        self._isolated: frozenset[str] = frozenset()
        self._manual: dict[tuple[str, str], float | None] = {}
        self._updater = DeviceStateUpdater()
        self._cycle = CycleCoordinator(
            inputs=inputs,
            calculator=calculator,
            active_config=settings.active_config,
        )
        self._capabilities: dict[tuple[str, str], Sample] = {}
        self._last_sample: dict[str, tuple[float, float | None]] = {}
        self._slot: SlotClaim | None = None
        self._snapshots: dict[str, CycleSnapshot] = {}
        self._stages: set[str] = set()
        self._allocated_at: dict[str, float] = {}
        self.observed_slots: dict[str, tuple[int, float, int, str]] = {}
        self._slots = RuntimeSlots(anchor=monotonic_anchor, schedule=settings.schedule)
        self._output_pipeline = OutputPipeline()

    def ingest(self, device_id: str, role: str, sample: Sample) -> bool:
        """只接受源时标递增样本；安全变更立即让待发候选失效。"""
        with self._lock:
            if device_id not in self._device_ids:
                raise EngineError("unconfigured source device")
            changed = self._updater.ingest(device_id, role, sample)
            if (
                changed
                and role in ("p_meas", "q_meas")
                and (
                    not sample.valid_at(sample.source_timestamp)
                    or isinstance(sample.value, bool | str)
                )
            ):
                self._cycle.invalidate_candidates()
            if changed and role in _SAFETY_ROLES:
                key = (device_id, role)
                prior = self._capabilities.get(key)
                self._capabilities[key] = sample
                # 同值且有效期连续的刷新不改变在途授权，原候选仍受原截止时间约束。
                if (
                    prior is None
                    or type(prior.value) is not type(sample.value)
                    or prior.value != sample.value
                    or prior.quality != sample.quality
                    or not prior.valid_at(sample.source_timestamp)
                    or not sample.valid_at(sample.source_timestamp)
                    or sample.valid_for_s != prior.valid_for_s
                ):
                    self._cycle.invalidate_candidates()
            return changed

    def discard_input(self, device_id: str, role: str) -> None:
        """本次完整快照缺少的点不能沿用上一槽的状态。"""
        with self._lock:
            self._updater.discard(device_id, role)
            self._capabilities.pop((device_id, role), None)
            self._cycle.invalidate_candidates()

    def control_deadline(self, now: float) -> float | None:
        return self._slots.control_deadline(now)

    def manual_candidate(
        self,
        *,
        device: str,
        mode: Mode,
        value: float,
        release: bool,
        key: str,
        source: float,
        expires: float,
        now: float,
    ) -> JointCandidate:
        with self._lock:
            self._inputs.require_manual(mode, device, source, expires, now)
            channel = mode.channel
            revision, sequence, states = self._cycle.current_state()
            matches = [state for state in states if state.definition.device_id == device]
            if len(matches) != 1 or not matches[0].controllable(channel, now):
                raise PermissionError("device is outside current control set")
            state = matches[0]
            if state.definition.is_sample and channel == "p":
                raise PermissionError("sample turbine excluded")
            p = state.numeric("p_meas", now)
            q = state.numeric("q_meas", now)
            if p is None or q is None:
                raise PermissionError("P-Q measurement unavailable")
            special = self._settings.special_commands.get((device, channel))
            if special and special.command_bounds and not special.command_bounds.contains(value):
                raise ValueError("outside configured command limits")
            if release:
                if not special or special.release_setpoint != value or not special.command_bounds:
                    raise PermissionError("release is not mapped")
                bounds = state.p_bounds if channel == "p" else state.q_bounds
                if bounds is None or not all(
                    state.safe_pair(v if channel == "p" else p, v if channel == "q" else q, now)
                    for v in (bounds.lower, bounds.upper)
                ):
                    raise PermissionError("unsafe release transition")
            else:
                rate = state.definition.r_p_rated if channel == "p" else state.definition.r_q_rated
                if rate is not None:
                    actual = p if channel == "p" else q
                    direction = "up" if value >= actual else "down"
                    settings = self._settings.allocation.get((mode, channel, direction))
                    if (
                        not settings
                        or not settings.adjustment_window_s
                        or abs(value - actual) > rate * settings.adjustment_window_s
                    ):
                        raise PermissionError("manual target exceeds ramp limit")
                if channel == "p":
                    p = value
                else:
                    q = value
            if not state.safe_pair(p, q, now):
                raise PermissionError("unsafe joint transition")
            item = JointSetpoint(
                device, value if channel == "p" else None, value if channel == "q" else None, p, q
            )
            return JointCandidate(
                revision,
                sequence,
                key if channel == "p" else None,
                key if channel == "q" else None,
                expires,
                (item,),
            )

    def isolate_devices(self, devices: frozenset[str]) -> None:
        """隔离范围变更后双轴均须重算，禁止裁剪已生成的候选。"""
        with self._lock:
            if devices != self._isolated:
                self._isolated = devices
                self._cycle.require_new_cycle()

    def reserve_manual(self, holds: dict[tuple[str, str], float | None]) -> None:
        with self._lock:
            if self._manual != holds:
                self._manual = holds.copy()
                self._cycle.require_new_cycle()

    def require_new_cycle(self) -> None:
        with self._lock:
            self._cycle.require_new_cycle()

    def invalidate_candidates(self) -> None:
        """Fail closed after any control-cycle computation failure."""
        with self._lock:
            self._cycle.invalidate_candidates()

    def tick_state(
        self,
        *,
        now_monotonic: float,
        now_utc: float,
        busy: bool = False,
        pending: tuple[tuple[JointSetpoint, ...], ...] = (),
    ) -> int | None:
        """按固定状态槽一次发布全部设备状态；逐设备异常保留诊断。"""
        with self._lock:
            claimed = self._slots.claim("control", now=now_monotonic, busy=busy)
            if claimed is None:
                return None
            self._slot = None
            self._issued = None
            self._stages.clear()
            self._snapshots.clear()
            if not math.isfinite(now_utc):
                raise EngineError("invalid UTC state time")
            # 只保留未收束的实际设定值，未控制通道不以零或见证值代替。
            active: dict[str, Interval] = {}
            reactive: dict[str, Interval] = {}
            for batch in pending:
                for point in batch:
                    for axis, value in ((active, point.p_set), (reactive, point.q_set)):
                        if value is None:
                            continue
                        prior = axis.get(point.device_id)
                        axis[point.device_id] = (
                            Interval(value, value)
                            if prior is None
                            else Interval(min(value, prior.lower), max(value, prior.upper))
                        )
            records = tuple(
                self._updater.build(
                    definition,
                    now=now_utc,
                    pending_p=active.get(definition.device_id),
                    pending_q=reactive.get(definition.device_id),
                )
                for definition in self._settings.devices
            )
            self._slot = claimed[1]
            return self._cycle.publish_states(
                records, config_hash=self._settings.active_config.config_hash
            )

    def control_evidence(self, now: float) -> dict[str, int | float]:
        """只读当次控制认领，不因查询完成或结果通知改变槽归属。"""
        slot = self._slot
        if slot is None:
            return {}
        return {
            "generation": self._slots.generation,
            "slot_index": slot.index,
            "due_monotonic": slot.due_at,
            "deadline_monotonic": slot.deadline,
            "claimed_monotonic": now,
            "skipped_before": slot.missed_before,
        }

    def send_due(self, now: float) -> bool:
        slot = self._slot
        return (
            slot is not None and slot.due_at <= now < slot.deadline and "send" not in self._stages
        )

    def _stage(self, name: str, now: float, busy: bool) -> SlotClaim | None:
        if not self.send_due(now) or name in self._stages:
            return None
        self._stages.add(name)
        return None if busy else self._slot

    def deactivate(self, channel: str, *, switching: bool = False) -> None:
        """撤销本通道的候选，在途请求仍由 Commander 追踪。"""
        with self._lock:
            self._last_sample.pop(channel, None)
            self._snapshots.pop(channel, None)
            self._cycle.deactivate(channel, switching=switching)

    def tick_target(
        self,
        channel: str,
        *,
        now_monotonic: float,
        now_utc: float,
        sampled_at_s: float,
        measured: Mapping[str, float],
        feedback_at: float | None = None,
        busy: bool = False,
    ) -> Calculation | None:
        """本槽控制目标；当前有效模式由 InputManager 唯一决定。"""
        if channel not in {"p", "q"}:
            raise EngineError("unknown channel")
        with self._lock:
            selected = self._inputs.selected(channel, now=now_utc)
            if selected is None:
                self.deactivate(channel)
                return None
            if selected.mode is Mode.INR:
                self._cycle.observe_preemption(now=now_utc)
            target = selected.input
            slot = self._stage("target_" + channel, now_monotonic, busy)
            if slot is None:
                return None
            self.observed_slots["target_" + channel] = (
                slot.index,
                slot.due_at,
                slot.missed_before,
                "PERIODIC",
            )
            snapshot = self._cycle.capture(channel, slot, now=now_utc)
            if snapshot is None:
                return None
            # 反馈周期可长于计算周期。相同输入保留控制器输出，
            # 不能对同一采样重复推进控制器，也不能用旧计算替代新目标。
            clocks = (sampled_at_s, feedback_at)
            last = self._cycle.last_calculation(channel)
            if (
                last is not None
                and last.mode == selected.mode
                and last.input_timestamp == target.timestamp
                and now_utc < last.expires_at
                and self._last_sample.get(channel) == clocks
            ):
                self._snapshots[channel] = snapshot
                return None
            result = self._cycle.calculate(
                snapshot, measured=measured, sampled_at_s=sampled_at_s, feedback_at=feedback_at
            )
            self._snapshots[channel] = snapshot
            self._last_sample[channel] = clocks
            return result

    def tick_allocation(
        self,
        channel: str,
        *,
        now_monotonic: float,
        now_utc: float,
        busy: bool = False,
        farm_power: Sample | None = None,
    ) -> AllocationCandidate | None:
        """仅对本槽已核对的有效目标进行分配。"""
        if channel not in {"p", "q"}:
            raise EngineError("unknown channel")
        with self._lock:
            selected = self._inputs.selected(channel, now=now_utc)
            if selected is None:
                self.deactivate(channel)
                return None
            slot = self._stage("allocation_" + channel, now_monotonic, busy)
            if slot is None:
                return None
            self.observed_slots["allocation_" + channel] = (
                slot.index,
                slot.due_at,
                slot.missed_before,
                "PERIODIC",
            )
            snapshot = self._snapshots.pop(channel, None)
            if snapshot is None or snapshot.selected != selected:
                return None
            calculation = self._cycle.last_calculation(channel)
            if calculation is None:
                return None
            # 方向以本轮可信实测总量判定，不能用旧受理命令代替。
            if farm_power is not None:
                if not farm_power.valid_at(now_utc) or isinstance(farm_power.value, bool | str):
                    raise EngineError("invalid farm feedback")
                measurement = float(farm_power.value)
            else:
                measurement = 0.0
                for state in snapshot.states:
                    actual = state.numeric(channel + "_meas", now_utc)
                    if actual is None:
                        raise EngineError("missing measured farm power")
                    measurement += actual
            direction = "up" if calculation.target >= measurement else "down"
            config = self._settings.allocation.get((snapshot.selected.mode, channel, direction))
            if config is None:
                raise EngineError("allocation policy missing for mode/direction")
            last = self._allocated_at.get(channel)
            if last is not None and config.adjustment_window_s and now_monotonic > last:
                config = replace(
                    config,
                    adjustment_window_s=min(config.adjustment_window_s, now_monotonic - last),
                )
            candidate = self._cycle.allocate(
                snapshot,
                calculation,
                farm_power=measurement if farm_power is not None else None,
                feedback_expiry=(
                    farm_power.source_timestamp + farm_power.valid_for_s if farm_power else math.inf
                ),
                settings=config,
                specials={
                    **self._settings.special_commands,
                    # 先按当前通道授权排除退出设备，保留联合下发前的独立复核。
                    **{
                        (device_id, channel): SpecialCommand(device_id, channel, disabled=True)
                        for device_id in (s.definition.device_id for s in snapshot.states)
                        if not self._inputs.device_enabled(device_id, channel)
                    },
                    **{
                        (device, ch): SpecialCommand(device, ch, manual=True, confirmed_value=value)
                        for (device, ch), value in self._manual.items()
                    },
                    **{
                        (device, ch): SpecialCommand(device, ch, io_isolated=True)
                        for device in self._isolated
                        for ch in ("p", "q")
                    },
                },
            )

            self._allocated_at[channel] = now_monotonic
            return candidate

    def validate_submission(self, expected: JointCandidate, now: float) -> None:
        """元数据 RPC 返回后再次核实授权、来源版本及联合能力。"""
        with self._lock:
            config, rev, states = self._cycle.current_state()
            trace = submission_trace.get()
            if trace:
                trace.marks["checked_revision"] = str(rev)
                for channel, cycle in (("p", expected.p_cycle_id), ("q", expected.q_cycle_id)):
                    if not cycle:
                        continue
                    calculated = self._cycle.last_calculation(channel)
                    selected = self._inputs.selected(channel, now=now)
                    if calculated:
                        trace.marks[channel + "_calculated_input"] = str(calculated.input_timestamp)
                    if selected:
                        trace.marks[channel + "_current_input"] = str(selected.input.timestamp)
            # 只复核不可变联合结果的身份、权限及原期限，不重建分配与安全矩形。
            p = self._cycle.latest_candidate("p", now=now)
            q = self._cycle.latest_candidate("q", now=now)
            if (
                expected != self._issued
                or expected.config_hash != config
                or expected.state_revision != rev
                or now >= expected.expires_at
                or expected.p_cycle_id != (p.cycle_id if p else None)
                or expected.q_cycle_id != (q.cycle_id if q else None)
            ):
                raise CandidateSupersededError("control candidate superseded before submit")

    def tick_send(
        self,
        *,
        now_monotonic: float,
        now_utc: float,
        busy: bool = False,
    ) -> EngineSendDecision | None:
        """一次控制槽返回经联合校验的候选，供第三阶段 Commander 提交。"""
        with self._lock:
            slot = self._stage("send", now_monotonic, busy)
            if slot is None:
                return None
            generation = self._slots.generation
            config_hash, revision, states = self._cycle.current_state()
            if revision == 0:
                return EngineSendDecision(slot.index, generation, None, slot.deadline)
            p = self._cycle.latest_candidate("p", now=now_utc)
            q = self._cycle.latest_candidate("q", now=now_utc)
            joint = self._output_pipeline.process(
                p_candidate=p,
                q_candidate=q,
                states=states,
                inputs=self._inputs,
                config_hash=config_hash,
                state_revision=revision,
                now=now_utc,
            )
            self._issued = joint
            return EngineSendDecision(slot.index, generation, joint, slot.deadline)

    def tick_query(self, *, now_monotonic: float, busy: bool = False) -> int | None:
        """原请求结果查询有独立固定周期；不得构造新的命令请求 ID。"""
        with self._lock:
            claimed = self._slots.claim("query", now=now_monotonic, busy=busy)
            return claimed[1].index if claimed is not None else None

    def apply_runtime(
        self,
        settings: EngineSettings,
        *,
        monotonic_anchor: float,
        calculator: ControlCalculator | None = None,
        control_settings_changed: bool = False,
        timing_changed: bool = False,
        device_inputs_changed: bool = False,
    ) -> None:
        """由已验证安全周期边界调用，原子替换内部运行策略。"""
        ids = [device.device_id for device in settings.devices]
        if len(set(ids)) != len(ids):
            raise EngineError("duplicate new device identity")
        with self._lock:
            old_hash = self._settings.active_config.config_hash
            if old_hash == settings.active_config.config_hash:
                return
            self._cycle.replace_config(
                settings.active_config,
                calculator=calculator,
                controls_changed=control_settings_changed,
            )
            self._settings = settings
            self._device_ids = frozenset(ids)
            if device_inputs_changed:
                self._updater = DeviceStateUpdater()
            self._slot = None
            self._issued = None
            self._stages.clear()
            self._snapshots.clear()
            self._last_sample.clear()
            self._allocated_at.clear()
            self._capabilities.clear()
            self.observed_slots.clear()
            if timing_changed:
                self._slots.reconfigure(
                    anchor=monotonic_anchor,
                    schedule=settings.schedule,
                )

    def apply_global_hash(self, value: str, *, applied_at: float) -> None:
        """Re-pin cycles after unrelated Configuration View changes.

        All new cycles use the global hash; controller integrals are retained,
        while old candidates and stale state snapshots are safely discarded.
        """
        with self._lock:
            replacement = replace(self._settings, active_config=ActiveConfig(value, applied_at))
            self.apply_runtime(
                replacement,
                monotonic_anchor=applied_at,
                control_settings_changed=False,
                timing_changed=False,
                device_inputs_changed=False,
            )

    @property
    def power_source(self) -> PowerSource:
        return self._settings.power_source

    def current_states(self) -> tuple[DeviceState, ...]:
        """Return the latest immutable device state snapshot for Watch."""
        with self._lock:
            return self._cycle.current_state()[2]

    def config_hash(self) -> str:
        """Read the active global hash through the published engine boundary."""
        return self._cycle.current_state()[0]

    def next_due(self, *, now_monotonic: float) -> float:
        return self._slots.next_due(now=now_monotonic)

    def missed_slots(self) -> Mapping[str, int]:
        return self._slots.missed()
