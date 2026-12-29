"""特殊设备策略与普通/优化功率分配的统一领域编排。"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass

from energy_manager.domain.entities.device import DeviceState
from energy_manager.domain.services.allocation import (
    AllocationProblem,
    AllocationRegistry,
    default_allocation_registry,
    validate_allocation,
)
from energy_manager.domain.services.optimization import Objective
from energy_manager.domain.services.power_allocation import (
    AllocationStrategy,
    AllocationUnit,
    WeightBasis,
)
from energy_manager.domain.value_objects.device import (
    DispatchPolicy,
    Interval,
)


class PlanningError(ValueError):
    """分配的设备状态、固定贡献或策略无法证明安全。"""


@dataclass(frozen=True, slots=True)
class AllocationSettings:
    """按通道及方向从 Configuration 已生效策略编译的参数。"""

    strategy: AllocationStrategy | Objective
    tolerance: float
    weight_basis: WeightBasis = WeightBasis.EQUAL
    mixed_weights: Mapping[WeightBasis, float] | None = None
    optimizer_weights: Mapping[str, float] | None = None
    eta: float | None = None
    iteration_limit: int = 128
    redistribute_enabled: bool = False
    adjustment_window_s: float | None = None
    time_budget_s: float | None = None


@dataclass(frozen=True, slots=True)
class SpecialCommand:
    """已验证设备接口语义所允许的特殊通道指令。

    release_setpoint 由设备命令映射明确提供；绝不能由额定值猜测。
    """

    device_id: str
    channel: str
    release_setpoint: float | None = None
    command_bounds: Interval | None = None
    standby_setpoint: float | None = None
    tracking_fixed: bool = False
    manual: bool = False
    confirmed_value: float | None = None
    io_isolated: bool = False
    disabled: bool = False


@dataclass(frozen=True, slots=True)
class PlannedDevice:
    device_id: str
    channel: str
    participating: bool
    setpoint: float | None
    expected_contribution: float
    reason: str
    allocation_bounds: tuple[float, float] | None = None


@dataclass(frozen=True, slots=True)
class ChannelPlan:
    channel: str
    requested: float
    feasible: float
    unmet: float
    devices: tuple[PlannedDevice, ...]
    diagnostics: tuple[str, ...]

    def setpoints(self) -> dict[str, float]:
        return {item.device_id: item.setpoint for item in self.devices if item.setpoint is not None}


def _mode(state: DeviceState, channel: str) -> DispatchPolicy:
    return state.definition.dispatch_p if channel == "p" else state.definition.dispatch_q


def _bounds(state: DeviceState, channel: str) -> Interval | None:
    return state.p_bounds if channel == "p" else state.q_bounds


def _plan_channel(
    *,
    channel: str,
    requested: float,
    states: tuple[DeviceState, ...],
    now: float,
    settings: AllocationSettings,
    specials: Mapping[tuple[str, str], SpecialCommand] | None,
    farm_power: float | None,
    registry: AllocationRegistry,
) -> ChannelPlan:
    """场站总量扣除可观测设备的实测和，剩余贡献整体保留。"""
    if (
        channel not in {"p", "q"}
        or not all(math.isfinite(x) for x in (requested, now, settings.tolerance))
        or settings.tolerance <= 0
        or settings.iteration_limit <= 0
    ):
        raise PlanningError("invalid allocation channel or parameters")
    if len({state.definition.device_id for state in states}) != len(states):
        raise PlanningError("duplicate state identity")
    overrides = specials or {}
    participants: list[AllocationUnit] = []
    result_items: dict[str, PlannedDevice] = {}
    if farm_power is not None and not math.isfinite(farm_power):
        raise PlanningError("invalid farm measurement")
    fixed_total = 0.0 if farm_power is None else farm_power
    excluded: list[str] = []
    for state in states:
        ident = state.definition.device_id
        policy = _mode(state, channel)
        actual = state.numeric("p_meas" if channel == "p" else "q_meas", now)
        if farm_power is not None:
            if (
                not state.online(now)
                or actual is None
                or state.numeric("p_meas" if channel == "q" else "q_meas", now) is None
            ):
                excluded.append(ident)
                continue
            # 后续固定设备按预计值加回。差额包含失联机组及场内损耗，不拆成虚构的逐机功率。
            fixed_total -= actual
        if actual is None:
            raise PlanningError(f"{ident}: untrusted nonparticipant contribution")
        limits = _bounds(state, channel)
        if limits is not None:
            rate = state.definition.r_p_rated if channel == "p" else state.definition.r_q_rated
            if rate is not None:
                window = settings.adjustment_window_s
                if window is None or not math.isfinite(window) or window <= 0:
                    raise PlanningError(f"{ident}: missing dynamic ramp window")
                limit = rate * window
                if not math.isfinite(limit):
                    raise PlanningError(f"{ident}: ramp bound numerical overflow")
                try:
                    limits = limits.intersect(Interval(actual - limit, actual + limit))
                except ValueError as exc:
                    raise PlanningError(f"{ident}: incompatible ramp and physical bounds") from exc
        blocker = state.control_blocker(channel, now)
        authorized = not blocker
        special = overrides.get((ident, channel))
        if special is not None and (special.device_id != ident or special.channel != channel):
            raise PlanningError(f"{ident}: special command binding mismatch")
        if special and special.io_isolated:
            result_items[ident] = PlannedDevice(ident, channel, False, None, actual, "IO_UNSETTLED")
            fixed_total += actual
            continue
        if special and special.disabled:
            result_items[ident] = PlannedDevice(
                ident, channel, False, None, actual, "DEVICE_DISABLED"
            )
            fixed_total += actual
            continue
        if special and special.manual:
            # 已发手动指令绝不随自动周期重发。隔离设备只按可信实测扣除。
            fixed = special.confirmed_value
            if fixed is not None and (
                not math.isfinite(fixed)
                or not authorized
                or limits is None
                or not limits.contains(fixed)
            ):
                raise PlanningError(f"{ident}: manual fixed output no longer safe")
            contribution = actual if fixed is None else fixed
            result_items[ident] = PlannedDevice(
                ident, channel, False, None, contribution, "ISOLATED" if fixed is None else "MANUAL"
            )
            fixed_total += contribution
            continue
        if (
            policy is DispatchPolicy.PARTICIPATE
            and not (state.definition.is_sample and channel == "p")
            and authorized
            and limits is not None
        ):
            direction_supply = (
                state.numeric("p_avail", now) if channel == "p" else limits.magnitude()
            )
            if (
                channel == "p"
                and direction_supply is None
                and state.definition.device_type.upper() in {"ESS", "BESS", "STORAGE"}
            ):
                charge = state.numeric("p_ch_max", now)
                discharge = state.numeric("p_dis_max", now)
                if charge is not None and discharge is not None:
                    direction_supply = max(charge, discharge)
            definition = state.definition
            participants.append(
                AllocationUnit(
                    device_id=ident,
                    measured=actual,
                    minimum=limits.lower,
                    maximum=limits.upper,
                    lower_policy=limits.lower,
                    upper_policy=limits.upper,
                    rated=definition.p_rated if channel == "p" else definition.q_rated,
                    available=direction_supply,
                    priority_up=(
                        definition.priority_p_up if channel == "p" else definition.priority_q_up
                    ),
                    priority_down=(
                        definition.priority_p_down if channel == "p" else definition.priority_q_down
                    ),
                )
            )
            continue

        proposed: float | None = None
        expected = actual
        reason = "READ_ONLY"
        if authorized and limits is not None:
            if policy is DispatchPolicy.FIXED:
                proposed = (
                    state.definition.p_fixed_set if channel == "p" else state.definition.q_fixed_set
                )
                if proposed is None or not limits.contains(proposed):
                    raise PlanningError(f"{ident}: invalid fixed setpoint")
                if special is None or not special.tracking_fixed:
                    # 限发上限不是实际输出；无可信预测模型禁止把上限记成出力。
                    raise PlanningError(f"{ident}: fixed contribution model unverified")
                expected = proposed
                reason = "FIXED"
            elif policy is DispatchPolicy.FREE or (state.definition.is_sample and channel == "p"):
                reason = (
                    "SAMPLE_RELEASE" if state.definition.is_sample and channel == "p" else "FREE"
                )
                if special is not None:
                    proposed = special.release_setpoint
                if proposed is not None and (
                    special is None
                    or special.command_bounds is None
                    or not special.command_bounds.contains(proposed)
                ):
                    raise PlanningError(f"{ident}: release setpoint lacks verified command limits")
        elif policy is DispatchPolicy.PARTICIPATE:
            reason = blocker or "NO_CONTROL_AUTHORIZATION"
        if not math.isfinite(expected):
            raise PlanningError(f"{ident}: invalid expected contribution")
        fixed_total += expected
        result_items[ident] = PlannedDevice(ident, channel, False, proposed, expected, reason)

    optimizer_weights = settings.optimizer_weights
    if isinstance(settings.strategy, Objective) and optimizer_weights is not None:
        known = {state.definition.device_id for state in states}
        participating = {unit.device_id for unit in participants}
        if not set(optimizer_weights).issubset(known):
            raise PlanningError("optimizer weights contain unknown devices")
        if not participating.issubset(optimizer_weights):
            raise PlanningError("optimizer weights missing participating devices")
        optimizer_weights = {
            unit.device_id: optimizer_weights[unit.device_id] for unit in participants
        }

    problem = AllocationProblem(
        requested=requested,
        fixed_contribution=fixed_total,
        units=tuple(participants),
        tolerance=settings.tolerance,
        weight_basis=settings.weight_basis,
        mixed_weights=settings.mixed_weights,
        optimizer_weights=optimizer_weights,
        eta=settings.eta,
        iteration_limit=settings.iteration_limit,
        redistribute_enabled=settings.redistribute_enabled,
        time_budget_s=settings.time_budget_s,
    )
    try:
        algorithm = registry.resolve(settings.strategy)
        solution = algorithm.solve(problem)
        validate_allocation(problem, solution)
    except ValueError as exc:
        raise PlanningError("allocation strategy or verification failed") from exc
    setpoints = solution.values
    feasible = solution.feasible
    unmet = solution.unmet
    diagnostics = solution.diagnostics

    for unit in participants:
        value = setpoints[unit.device_id]
        result_items[unit.device_id] = PlannedDevice(
            unit.device_id, channel, True, value, value, "ALLOCATED", unit.bounds()
        )
    # 不把目标裁剪造成的缺额误报成功；非参与设备均保留原记录。
    return ChannelPlan(
        channel=channel,
        requested=requested,
        feasible=feasible,
        unmet=unmet,
        devices=tuple(
            result_items[item.definition.device_id]
            for item in states
            if item.definition.device_id in result_items
        ),
        diagnostics=diagnostics + tuple(f"UNOBSERVED:{ident}" for ident in excluded),
    )


class AllocationPlanner:
    """固定的领域分配流程；策略变化不改变设备准入和安全校核。"""

    def __init__(self, registry: AllocationRegistry | None = None) -> None:
        self._registry = registry if registry is not None else default_allocation_registry()

    def plan(
        self,
        *,
        channel: str,
        requested: float,
        states: tuple[DeviceState, ...],
        now: float,
        settings: AllocationSettings,
        farm_power: float | None = None,
        specials: Mapping[tuple[str, str], SpecialCommand] | None = None,
    ) -> ChannelPlan:
        """统一筛选设备、建约束、求解与校核；不执行网络 I/O。"""
        return _plan_channel(
            channel=channel,
            requested=requested,
            states=states,
            now=now,
            settings=settings,
            specials=specials,
            farm_power=farm_power,
            registry=self._registry,
        )
