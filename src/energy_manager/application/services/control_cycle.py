"""EnergyManager 一致周期快照、模式计算与候选分配协调。

本层仅管理已校验的内存业务状态；不直接接入 Redis、gRPC、
Configuration 或 Commander。外部授权与设备状态再次验证属于下发阶段。
"""

from __future__ import annotations

import math
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from threading import RLock

from energy_manager.application.dto.control_input import (
    ControlInput,
    Mode,
    SelectedInput,
)
from energy_manager.application.use_cases.control_input import ControlInputManager
from energy_manager.domain.entities.device import DeviceState
from energy_manager.domain.services.allocation_planner import (
    AllocationPlanner,
    AllocationSettings,
    ChannelPlan,
    PlanningError,
    SpecialCommand,
)
from energy_manager.domain.services.control_law import (
    ControllerParameters,
    ControllerSample,
    Law,
    StatefulController,
)
from energy_manager.domain.services.control_target import (
    ControlLaw,
    EventBaselines,
    TargetKind,
    avc_target,
    inr_target,
    pfr_target,
    pvr_target,
)
from energy_manager.domain.services.fixed_slots import SlotClaim
from energy_manager.domain.services.pfr_target_constraints import (
    PfrBias,
    PfrRateLimiter,
    PfrRateLimits,
)
from energy_manager.domain.services.signal_processing import (
    DeadbandOperator,
    SignalPipeline,
    SignalValue,
)


class CycleError(ValueError):
    """周期使用了失效输入、不一致配置或不可安全分配的设备。"""


@dataclass(frozen=True, slots=True)
class ActiveConfig:
    """对应 Configuration 同事务装配结果的生效身份。"""

    config_hash: str
    applied_at: float

    def __post_init__(self) -> None:
        if not self.config_hash or not math.isfinite(self.applied_at):
            raise CycleError("invalid active configuration")


@dataclass(frozen=True, slots=True)
class CycleSnapshot:
    cycle_id: str
    channel: str
    slot_index: int
    config_hash: str
    state_revision: int
    captured_at: float
    states: tuple[DeviceState, ...]
    selected: SelectedInput
    safety_revision: int


@dataclass(frozen=True, slots=True)
class ControllerResult:
    """保留同一次计算的参考值、死区处理结果和控制输出。"""

    reference: float
    deadband_target: float
    output: float


@dataclass(frozen=True, slots=True)
class Calculation:
    cycle_id: str
    config_hash: str
    state_revision: int
    channel: str
    mode: Mode
    controller: ControllerResult
    calculated_at: float
    input_timestamp: float
    expires_at: float

    @property
    def target(self) -> float:
        return self.controller.output


@dataclass(frozen=True, slots=True)
class AllocationCandidate:
    cycle_id: str
    control_cycle_id: str
    config_hash: str
    state_revision: int
    channel: str
    slot_index: int
    generated_at: float
    expires_at: float
    plan: ChannelPlan
    safety_revision: int = 0


@dataclass(frozen=True, slots=True)
class CalculationConfig:
    mode: Mode
    law: Law
    params: ControllerParameters
    pfr_target_mode: int = 1
    k_agc_set: float = 1
    k_j: float = 0
    inr_baseline_mode: str = "event_locked"
    k_u: float = 0
    k_qu: float = 0
    q_direction: int = 1
    pfr_bias: PfrBias | None = None
    pfr_rate_limits: PfrRateLimits | None = None
    epsilon: float = 0.0


class ControlCalculator:
    """模式专属控制器隔离；模式/配置切换时不继承积分状态。"""

    def __init__(self, options: tuple[CalculationConfig, ...]) -> None:
        self._options = {item.mode: item for item in options}
        if len(options) != len(self._options):
            raise CycleError("duplicate control law configuration")
        self._controllers = {
            mode: StatefulController(item.law, item.params) for mode, item in self._options.items()
        }
        self._events = EventBaselines()
        pfr = self._options.get(Mode.PFR)
        self._pfr_limiter = (
            PfrRateLimiter(pfr.pfr_rate_limits)
            if pfr is not None and pfr.pfr_rate_limits is not None
            else None
        )
        self._pfr_event_id: str | None = None
        self._last_selected: dict[str, Mode] = {}

    def release_pfr(self) -> None:
        """结束调频事件并释放限速锚点。惯量暂时抢占不代表事件结束。"""
        self._events.clear("pfr")
        self._pfr_event_id = None

    def deactivate(self, channel: str, *, switching: bool = False) -> None:
        """输入失效或动作结束时释放通道所属事件及控制器状态。"""
        previous = self._last_selected.pop(channel, None)
        if previous is not None:
            self._controllers[previous].reset()
        if channel == "p" and not switching:
            self.release_pfr()
            self._events.clear("inr")

    def reset(self) -> None:
        for controller in self._controllers.values():
            controller.reset()
        self._events = EventBaselines()
        pfr = self._options.get(Mode.PFR)
        self._pfr_limiter = (
            PfrRateLimiter(pfr.pfr_rate_limits)
            if pfr is not None and pfr.pfr_rate_limits is not None
            else None
        )
        self._pfr_event_id = None
        self._last_selected.clear()

    def compute(
        self,
        selected: SelectedInput,
        *,
        measured: Mapping[str, float],
        sampled_at_s: float,
        feedback_at: float | None = None,
        agc: ControlInput | None = None,
    ) -> ControllerResult:
        mode = selected.mode
        config = self._options.get(mode)
        if config is None:
            raise CycleError("missing control mode calculation configuration")
        if not math.isfinite(sampled_at_s):
            raise CycleError("invalid control calculation time")
        previous = self._last_selected.get(mode.channel)
        if previous is not mode:
            if previous is Mode.INR:
                self._events.clear("inr")
            if mode is Mode.AGC:
                self.release_pfr()
            self._controllers[mode].reset()
            self._last_selected[mode.channel] = mode

        request = selected.input
        feedback_role = "p_filt" if mode.channel == "p" else "q_filt"
        feedback = measured.get(feedback_role)
        if feedback is None or not math.isfinite(feedback):
            raise CycleError("missing filtered power feedback")
        value = request.value
        try:
            if mode is Mode.AGC:
                if request.target_kind != "absolute":
                    raise CycleError("AGC requires absolute power target")
                reference = value
            elif mode is Mode.PFR:
                if request.target_kind not in {"absolute", "increment"}:
                    raise CycleError("invalid PFR target kind")
                p_agc = agc.value if agc is not None else 0.0
                event = self._events.enter(
                    "pfr",
                    request.event_id,
                    p_0=measured["p_filt"],
                    p_agc_0=p_agc,
                )
                biased = (
                    config.pfr_bias.apply(value)
                    if config.pfr_bias is not None and request.target_kind == "absolute"
                    else value
                )
                reference = pfr_target(
                    event=event,
                    p_filt=feedback,
                    p_agc=p_agc if agc is not None else event.p_agc_0,
                    agc_valid=agc is not None,
                    p_pfr=biased if request.target_kind == "absolute" else None,
                    delta_p_pfr=value if request.target_kind == "increment" else None,
                    target_kind=(
                        TargetKind.ABSOLUTE
                        if request.target_kind == "absolute"
                        else TargetKind.INCREMENT
                    ),
                    pfr_target_mode=config.pfr_target_mode,
                    k_agc_set=config.k_agc_set,
                    law=ControlLaw.DIRECT,
                )
                if self._pfr_limiter is not None:
                    if self._pfr_event_id != request.event_id:
                        self._pfr_limiter.initialize(
                            baseline=event.p_0,
                            source_timestamp=request.timestamp,
                        )
                        self._pfr_event_id = request.event_id
                    reference = self._pfr_limiter.apply(
                        target=reference, source_timestamp=sampled_at_s
                    )
            elif mode is Mode.INR:
                event = self._events.enter("inr", request.event_id, p_0=measured["p_filt"])
                if request.target_kind == "absolute":
                    reference = inr_target(event=event, kind=TargetKind.ABSOLUTE, p_inr=value)
                elif request.target_kind == "increment":
                    reference = inr_target(
                        event=event,
                        kind=TargetKind.INCREMENT,
                        delta_p_inr=value,
                        baseline_mode=config.inr_baseline_mode,
                        p_meas=measured.get("p_meas"),
                    )
                elif request.target_kind == "rocof":
                    rate = measured.get("df_dt_filt")
                    if rate is None:
                        raise CycleError("missing filtered frequency derivative")
                    reference = inr_target(event=event, kind=None, df_dt_filt=rate, k_j=config.k_j)
                else:
                    raise CycleError("invalid inertia target kind")
            elif mode is Mode.AVC:
                if request.target_kind == "reactive":
                    reference = avc_target(avc_mode="reactive", q_avc=value)
                elif request.target_kind == "voltage":
                    reference = avc_target(
                        avc_mode="voltage",
                        q_0=measured["q_0"],
                        u_ref=value,
                        u_filt=measured["u_filt"],
                        k_u=config.k_u,
                    )
                elif request.target_kind == "power_factor":
                    reference = avc_target(
                        avc_mode="power_factor",
                        p_filt=measured["p_filt"],
                        power_factor_ref=value,
                        q_direction=config.q_direction,
                    )
                else:
                    raise CycleError("invalid AVC target kind")
            elif mode is Mode.PVR:
                if request.target_kind == "reactive":
                    reference = pvr_target(q_pvr=value)
                elif request.target_kind == "voltage":
                    reference = pvr_target(
                        q_0=measured["q_0"],
                        u_ref=value,
                        u_filt=measured["u_filt"],
                        k_qu=config.k_qu,
                    )
                else:
                    raise CycleError("invalid PVR target kind")
            else:
                raise CycleError("unsupported control mode")
            if not math.isfinite(config.epsilon) or config.epsilon < 0:
                raise CycleError("invalid configured control deadband")
            # Target 阶段在控制律前运行；校验后的信号才进入积分状态。
            target_pipeline = SignalPipeline(
                (DeadbandOperator(feedback=feedback, threshold=config.epsilon),)
            )
            target_value = target_pipeline.apply(
                SignalValue(
                    value=reference,
                    source_timestamp=sampled_at_s,
                    unit="kW" if mode.channel == "p" else "kvar",
                )
            ).value
            if abs(reference - feedback) <= config.epsilon:
                self._controllers[mode].reset()
                return ControllerResult(reference, target_value, target_value)
            output = self._controllers[mode].update(
                ControllerSample(
                    target=target_value,
                    feedback=feedback,
                    sampled_at_s=sampled_at_s if feedback_at is None else feedback_at,
                )
            )
            return ControllerResult(reference, target_value, output.value)
        except (KeyError, ValueError) as exc:
            raise CycleError(f"invalid {mode.value} control calculation") from exc


class CycleCoordinator:
    """以同一配置和设备状态版本产生 P/Q 计算及最新分配候选。"""

    def __init__(
        self,
        *,
        inputs: ControlInputManager,
        calculator: ControlCalculator,
        active_config: ActiveConfig,
        runtime_instance_id: str | None = None,
    ) -> None:
        self._lock = RLock()
        self._inputs = inputs
        self._calculator = calculator
        self._config = active_config
        self._instance = runtime_instance_id or uuid.uuid4().hex
        self._revision = 0
        self._states: tuple[DeviceState, ...] = ()
        self._last_calculation: dict[str, Calculation] = {}
        self._latest_candidates: dict[str, AllocationCandidate] = {}
        self._allocation_planner = AllocationPlanner()

    def publish_states(self, states: tuple[DeviceState, ...], *, config_hash: str) -> int:
        with self._lock:
            if config_hash != self._config.config_hash:
                raise CycleError("state publication config mismatch")
            if len({s.definition.device_id for s in states}) != len(states):
                raise CycleError("duplicate device state")
            self._states = states
            self._revision += 1
            self._latest_candidates.clear()
            return self._revision

    def replace_config(
        self,
        config: ActiveConfig,
        *,
        calculator: ControlCalculator | None = None,
        controls_changed: bool = False,
    ) -> None:
        """配置安全应用后原子替换代际；无关全局 Hash 变化不重置积分。"""
        with self._lock:
            if config.config_hash == self._config.config_hash:
                return
            self._config = config
            self._states = ()
            self._revision += 1
            self._last_calculation.clear()
            self._latest_candidates.clear()
            if calculator is not None:
                self._calculator = calculator
            elif controls_changed:
                self._calculator.reset()

    def deactivate(self, channel: str, *, switching: bool = False) -> None:
        """仅释放退出通道的计算结果，保留另一个通道的有效状态。"""
        with self._lock:
            self._latest_candidates.pop(channel, None)
            self._last_calculation.pop(channel, None)
            self._calculator.deactivate(channel, switching=switching)

    def observe_preemption(self, *, now: float) -> None:
        """在目标槽调度前观察失效，避免抢占期间无空闲槽而保留过期基准。"""
        with self._lock:
            if self._inputs.available(Mode.PFR, now=now) is None:
                self._calculator.release_pfr()

    def capture(self, channel: str, slot: SlotClaim, *, now: float) -> CycleSnapshot | None:
        with self._lock:
            revision = self._inputs.safety_revision
            selected = self._inputs.selected(channel, now=now)
            if selected is None:
                self.deactivate(channel)
                return None
            if not self._states:
                raise CycleError("no device state snapshot")
            return CycleSnapshot(
                cycle_id=f"{self._instance}-{channel}-{slot.index}",
                channel=channel,
                slot_index=slot.index,
                config_hash=self._config.config_hash,
                state_revision=self._revision,
                captured_at=now,
                states=self._states,
                selected=selected,
                safety_revision=revision,
            )

    def calculate(
        self,
        snapshot: CycleSnapshot,
        *,
        measured: Mapping[str, float],
        sampled_at_s: float,
        feedback_at: float | None = None,
    ) -> Calculation:
        with self._lock:
            self._assert_current(snapshot)
            controller = self._calculator.compute(
                snapshot.selected,
                measured=measured,
                sampled_at_s=sampled_at_s,
                feedback_at=feedback_at,
                agc=self._inputs.available(Mode.AGC, now=snapshot.captured_at)
                if snapshot.selected.mode is Mode.PFR
                else None,
            )
            result = Calculation(
                cycle_id=snapshot.cycle_id,
                config_hash=snapshot.config_hash,
                state_revision=snapshot.state_revision,
                channel=snapshot.channel,
                mode=snapshot.selected.mode,
                controller=controller,
                calculated_at=snapshot.captured_at,
                input_timestamp=snapshot.selected.input.timestamp,
                expires_at=snapshot.selected.input.expires_at,
            )
            self._last_calculation[snapshot.channel] = result
            return result

    def allocate(
        self,
        snapshot: CycleSnapshot,
        calculation: Calculation,
        *,
        farm_power: float | None = None,
        feedback_expiry: float = math.inf,
        settings: AllocationSettings,
        specials: Mapping[tuple[str, str], SpecialCommand] | None = None,
    ) -> AllocationCandidate:
        with self._lock:
            self._assert_current(snapshot)
            if (
                calculation.channel != snapshot.channel
                or calculation.config_hash != snapshot.config_hash
                or calculation.mode != snapshot.selected.mode
                or calculation.input_timestamp != snapshot.selected.input.timestamp
                or calculation.expires_at <= snapshot.captured_at
                or self._last_calculation.get(snapshot.channel) != calculation
            ):
                raise CycleError("calculation/cycle mismatch")
            try:
                plan = self._allocation_planner.plan(
                    channel=snapshot.channel,
                    farm_power=farm_power,
                    requested=calculation.target,
                    states=snapshot.states,
                    now=snapshot.captured_at,
                    settings=settings,
                    specials=specials,
                )
            except PlanningError as exc:
                raise CycleError("power allocation rejected") from exc
            candidate = AllocationCandidate(
                cycle_id=snapshot.cycle_id,
                control_cycle_id=calculation.cycle_id,
                config_hash=snapshot.config_hash,
                state_revision=snapshot.state_revision,
                channel=snapshot.channel,
                slot_index=snapshot.slot_index,
                generated_at=snapshot.captured_at,
                expires_at=min(
                    self._inputs.target_deadline(snapshot.selected.input), feedback_expiry
                ),
                plan=plan,
                safety_revision=snapshot.safety_revision,
            )
            self._latest_candidates[snapshot.channel] = candidate
            return candidate

    def last_calculation(self, channel: str) -> Calculation | None:
        """相同源样本只推进一次控制器，分配使用本槽设备快照。"""
        with self._lock:
            return self._last_calculation.get(channel)

    def latest_candidate(self, channel: str, *, now: float) -> AllocationCandidate | None:
        with self._lock:
            candidate = self._latest_candidates.get(channel)
            selected = self._inputs.selected(channel, now=now)
            calculated = self._last_calculation.get(channel)
            if (
                candidate is None
                or selected is None
                or calculated is None
                or candidate.config_hash != self._config.config_hash
                or candidate.state_revision != self._revision
                or not math.isfinite(now)
                or now >= candidate.expires_at
                or calculated.mode is not selected.mode
                or candidate.safety_revision != self._inputs.safety_revision
                or (
                    selected.mode not in (Mode.AGC, Mode.AVC)
                    and calculated.input_timestamp != selected.input.timestamp
                )
            ):
                return None
            return candidate

    def current_state(self) -> tuple[str, int, tuple[DeviceState, ...]]:
        """返回同一配置代际的设备状态版本与快照。"""
        with self._lock:
            return self._config.config_hash, self._revision, self._states

    def require_new_cycle(self) -> None:
        """解除旧写隔离后，旧快照和计算结果不能供新的控制槽使用。"""
        with self._lock:
            self._states = ()
            self._revision += 1
            self._last_calculation.clear()
            self._latest_candidates.clear()

    def invalidate_candidates(self) -> None:
        """安全相关源状态变化时立即阻断尚未提交的计算结果。"""
        with self._lock:
            self._latest_candidates.clear()

    def _assert_current(self, snapshot: CycleSnapshot) -> None:
        if (
            snapshot.config_hash != self._config.config_hash
            or snapshot.state_revision != self._revision
            or snapshot.safety_revision != self._inputs.safety_revision
        ):
            raise CycleError("stale cycle snapshot was superseded")
