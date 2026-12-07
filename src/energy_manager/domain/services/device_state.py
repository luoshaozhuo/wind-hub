"""设备测量、控制权限与 P/Q 联合可行能力的纯领域计算。

此处只接受经边界适配器完成单位和设备语义校验的数据。未声明的设备
能力模型、控制权或源样本不能通过额定值推断为可控。
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from typing import Mapping

from energy_manager.domain.services.filters import FirstOrderFilter
from energy_manager.domain.services.power_models import (
    PhotovoltaicPowerModel,
    PowerModelError,
    WindPowerCurve,
)


class DeviceStateError(ValueError):
    """设备输入、能力模型或安全过渡不可证明有效。"""


class CapabilityPolicy(str, Enum):
    GUARANTEED_RECTANGLE = "guaranteed_rectangle"
    ACTIVE_PRIORITY = "active_priority"
    REACTIVE_PRIORITY = "reactive_priority"
    RESERVED_CAPACITY = "reserved_capacity"


class CapabilityKind(str, Enum):
    GUARANTEED_RECTANGLE = "guaranteed_rectangle"
    APPARENT_CIRCLE = "apparent_circle"


class DispatchPolicy(str, Enum):
    PARTICIPATE = "participate"
    FREE = "free"
    FIXED = "fixed"
    READ_ONLY = "read_only"


@dataclass(frozen=True, slots=True)
class Sample:
    """带原始源时标和质量的测点，时间使用 UTC epoch 秒。"""

    value: float | bool | str
    source_timestamp: float
    quality: str
    valid_for_s: float

    def valid_at(self, now: float) -> bool:
        return (
            math.isfinite(now)
            and math.isfinite(self.source_timestamp)
            and math.isfinite(self.valid_for_s)
            and self.valid_for_s > 0
            and self.quality == "GOOD"
            and 0 <= now - self.source_timestamp <= self.valid_for_s
            and (
                not isinstance(self.value, (float, int))
                or math.isfinite(self.value)
            )
        )


@dataclass(frozen=True, slots=True)
class Interval:
    lower: float
    upper: float

    def __post_init__(self) -> None:
        if not all(math.isfinite(v) for v in (self.lower, self.upper)):
            raise DeviceStateError("nonfinite capability bounds")
        if self.lower > self.upper:
            raise DeviceStateError("empty capability interval")

    def intersect(self, other: Interval) -> Interval:
        return Interval(max(self.lower, other.lower), min(self.upper, other.upper))

    def contains(self, value: float) -> bool:
        return math.isfinite(value) and self.lower <= value <= self.upper

    def magnitude(self) -> float:
        return max(abs(self.lower), abs(self.upper))


@dataclass(frozen=True, slots=True)
class DeviceCapability:
    """厂家已保证的完整矩形，或明确适用的圆形 P-Q 物理模型。"""

    kind: CapabilityKind
    p_physical: Interval
    q_physical: Interval
    s_max: float | None = None

    def __post_init__(self) -> None:
        if self.kind is CapabilityKind.APPARENT_CIRCLE:
            if self.s_max is None or not math.isfinite(self.s_max) or self.s_max <= 0:
                raise DeviceStateError("circular model requires positive apparent capacity")
        elif self.kind is not CapabilityKind.GUARANTEED_RECTANGLE:
            raise DeviceStateError("unverified capability model")

    def contains(self, p: float, q: float) -> bool:
        if not self.p_physical.contains(p) or not self.q_physical.contains(q):
            return False
        return (
            self.kind is CapabilityKind.GUARANTEED_RECTANGLE
            or (
                self.s_max is not None
                and p * p + q * q <= self.s_max * self.s_max
            )
        )

    def rectangle(
        self,
        policy: CapabilityPolicy,
        *,
        p_reserve: float | None = None,
        q_reserve: float | None = None,
    ) -> tuple[Interval, Interval]:
        """构造整个笛卡尔积均位于物理可行域内部的矩形。"""
        p, q = self.p_physical, self.q_physical
        if self.kind is CapabilityKind.GUARANTEED_RECTANGLE:
            if policy is not CapabilityPolicy.GUARANTEED_RECTANGLE:
                raise DeviceStateError("capability policy differs from verified model")
            return p, q
        if self.s_max is None or policy is CapabilityPolicy.GUARANTEED_RECTANGLE:
            raise DeviceStateError("circular model requires a compatible capacity policy")
        s = self.s_max
        if policy is CapabilityPolicy.ACTIVE_PRIORITY:
            widest = p.magnitude()
            if widest > s:
                raise DeviceStateError("active projection exceeds apparent capacity")
            reactive = math.sqrt(max(0, s * s - widest * widest))
            q = q.intersect(Interval(-reactive, reactive))
        elif policy is CapabilityPolicy.REACTIVE_PRIORITY:
            widest = q.magnitude()
            if widest > s:
                raise DeviceStateError("reactive projection exceeds apparent capacity")
            active = math.sqrt(max(0, s * s - widest * widest))
            p = p.intersect(Interval(-active, active))
        elif policy is CapabilityPolicy.RESERVED_CAPACITY:
            if (
                p_reserve is None or q_reserve is None
                or not all(math.isfinite(x) and x >= 0 for x in (p_reserve, q_reserve))
                or p_reserve * p_reserve + q_reserve * q_reserve > s * s
            ):
                raise DeviceStateError("invalid simultaneous capacity reservation")
            p = p.intersect(Interval(-p_reserve, p_reserve))
            q = q.intersect(Interval(-q_reserve, q_reserve))
        else:
            raise DeviceStateError("unknown capacity policy")
        if not all(
            self.contains(active, reactive)
            for active in (p.lower, p.upper)
            for reactive in (q.lower, q.upper)
        ):
            raise DeviceStateError("computed P-Q rectangle is not jointly feasible")
        return p, q


@dataclass(frozen=True, slots=True)
class DeviceDefinition:
    device_id: str
    device_type: str
    model_id: str
    capability: DeviceCapability
    capability_policy: CapabilityPolicy
    dispatch_p: DispatchPolicy
    dispatch_q: DispatchPolicy
    p_lo: float
    p_hi: float
    q_lo: float
    q_hi: float
    is_sample: bool = False
    p_reserve: float | None = None
    q_reserve: float | None = None
    p_fixed_set: float | None = None
    q_fixed_set: float | None = None
    p_rated: float | None = None
    q_rated: float | None = None
    r_p_rated: float | None = None
    r_q_rated: float | None = None
    power_model: WindPowerCurve | PhotovoltaicPowerModel | None = None
    priority_p_up: int = 0
    priority_p_down: int = 0
    priority_q_up: int = 0
    priority_q_down: int = 0
    t_p_filt: float = 0.0
    t_q_filt: float = 0.0

    def __post_init__(self) -> None:
        if not self.device_id or not self.device_type or not self.model_id:
            raise DeviceStateError("missing device identity")
        Interval(self.p_lo, self.p_hi)
        Interval(self.q_lo, self.q_hi)
        if any(
            value is not None and (not math.isfinite(value) or value <= 0)
            for value in (self.p_rated, self.q_rated)
        ):
            raise DeviceStateError("invalid verified rated capacity")
        if not all(
            value is None or (math.isfinite(value) and value >= 0)
            for value in (self.r_p_rated, self.r_q_rated)
        ):
            raise DeviceStateError("invalid device ramp-rate limit")
        if not all(
            math.isfinite(value) and value >= 0
            for value in (self.t_p_filt, self.t_q_filt)
        ):
            raise DeviceStateError("invalid filter time constant")


@dataclass(frozen=True, slots=True)
class DeviceState:
    """发布后不可变；每次使用时仍须重新判定原始源样本有效期。"""

    definition: DeviceDefinition
    signals: Mapping[str, Sample]
    state_revision: int
    state_timestamp: float
    p_bounds: Interval | None
    q_bounds: Interval | None
    owner_p: str
    owner_q: str
    diagnostics: tuple[str, ...] = ()
    pending_p: Interval | None = None
    pending_q: Interval | None = None

    def signal(self, role: str, now: float) -> Sample | None:
        value = self.signals.get(role)
        return value if value is not None and value.valid_at(now) else None

    def numeric(self, role: str, now: float) -> float | None:
        sample = self.signal(role, now)
        if sample is None or isinstance(sample.value, (bool, str)):
            return None
        return float(sample.value)

    def controllable(self, channel: str, now: float) -> bool:
        """读取时即时收紧权限，不用周期发布延长旧 GOOD 样本。"""
        if channel not in {"p", "q"} or not math.isfinite(now):
            return False
        owner = self.owner_p if channel == "p" else self.owner_q
        if owner != "ENERGY_MANAGER":
            return False
        if (self.p_bounds if channel == "p" else self.q_bounds) is None:
            return False
        required = (
            "is_fault", "is_maintenance", "is_grid_connected", "local_state_rep",
            "is_test", "p_enabled" if channel == "p" else "q_enabled",
            "p_external" if channel == "p" else "q_external",
        )
        for name in required:
            if self.signal(name, now) is None:
                return False
        if (
            self.signals["is_fault"].value is not False
            or self.signals["is_maintenance"].value is not False
            or self.signals["is_grid_connected"].value is not True
            or self.signals["is_test"].value is not False
            or self.signals["local_state_rep"].value != "REMOTE"
            or self.signals["p_enabled" if channel == "p" else "q_enabled"].value is not True
            or self.signals["p_external" if channel == "p" else "q_external"].value is not False
        ):
            return False
        return (
            self.definition.dispatch_p if channel == "p"
            else self.definition.dispatch_q
        ) is not DispatchPolicy.READ_ONLY

    def safe_pair(self, p: float, q: float, now: float) -> bool:
        """旧在途区间与新设定值共同验证，绝不假设另一通道为零。"""
        if self.p_bounds is None or self.q_bounds is None:
            return False
        if not self.p_bounds.contains(p) or not self.q_bounds.contains(q):
            return False
        if not self.definition.capability.contains(p, q):
            return False
        actual_p = self.numeric("p_meas", now)
        actual_q = self.numeric("q_meas", now)
        if actual_p is None or actual_q is None:
            return False
        old_p = self.pending_p or Interval(actual_p, actual_p)
        old_q = self.pending_q or Interval(actual_q, actual_q)
        p_interval = Interval(
            min(p, actual_p, old_p.lower), max(p, actual_p, old_p.upper)
        )
        q_interval = Interval(
            min(q, actual_q, old_q.lower), max(q, actual_q, old_q.upper)
        )
        # 对圆模型验证组合矩形的四角；矩形模型直接使用厂家保证区间。
        return all(
            self.definition.capability.contains(a, b)
            for a in (p_interval.lower, p_interval.upper)
            for b in (q_interval.lower, q_interval.upper)
        )


class DeviceStateUpdater:
    """按设备缓存最新原始样本，在状态槽产生一致快照。"""

    def __init__(self) -> None:
        self._latest: dict[str, dict[str, Sample]] = {}
        self._revisions: dict[str, int] = {}
        self._filters: dict[tuple[str, str], FirstOrderFilter] = {}

    def ingest(self, device_id: str, role: str, sample: Sample) -> bool:
        if not device_id or not role:
            raise DeviceStateError("device/role missing")
        if not math.isfinite(sample.source_timestamp):
            return False
        incoming = self._latest.setdefault(device_id, {})
        previous = incoming.get(role)
        if previous is not None and sample.source_timestamp <= previous.source_timestamp:
            return False
        incoming[role] = sample
        return True

    def build(
        self,
        definition: DeviceDefinition,
        *,
        now: float,
        pending_p: Interval | None = None,
        pending_q: Interval | None = None,
    ) -> DeviceState:
        if not math.isfinite(now):
            raise DeviceStateError("invalid state timestamp")
        signals = dict(self._latest.get(definition.device_id, {}))
        diagnostics: list[str] = []
        for role, filtered_role, tau in (
            ("p_meas", "p_filt", definition.t_p_filt),
            ("q_meas", "q_filt", definition.t_q_filt),
        ):
            sample = signals.get(role)
            key = (definition.device_id, role)
            filt = self._filters.setdefault(key, FirstOrderFilter(tau))
            if sample is None or not sample.valid_at(now) or isinstance(sample.value, (bool, str)):
                filt.reset()
                continue
            previous = filt.state
            if previous is not None and sample.source_timestamp < previous.source_timestamp:
                diagnostics.append(f"BACKWARD_SOURCE_TIMESTAMP:{role}")
                filt.reset()
                continue
            if previous is None or sample.source_timestamp > previous.source_timestamp:
                result = filt.update(float(sample.value), sample.source_timestamp)
            else:
                result = previous
            signals[filtered_role] = Sample(
                result.value, result.source_timestamp, "GOOD", sample.valid_for_s
            )
        # 可用功率优先来自有效设备报告；理论功率单独保留。
        observed_avail = signals.get("p_avail_rep")
        if observed_avail is not None and observed_avail.valid_at(now):
            if isinstance(observed_avail.value, (bool, str)) or observed_avail.value < 0:
                diagnostics.append("INVALID_AVAILABLE_POWER_REPORT")
            else:
                signals["p_avail"] = observed_avail
        model = definition.power_model
        if model is not None:
            try:
                if isinstance(model, WindPowerCurve):
                    wind = signals.get("wind_speed")
                    if wind is None or not wind.valid_at(now) or isinstance(wind.value, (bool, str)):
                        raise PowerModelError("wind measurement invalid")
                    p_th = model.theoretical(float(wind.value))
                    model_timestamp = wind.source_timestamp
                    model_valid_for = wind.valid_for_s
                else:
                    irradiance = signals.get("irradiance")
                    temperature = signals.get("module_temperature")
                    if (
                        irradiance is None or temperature is None
                        or not irradiance.valid_at(now) or not temperature.valid_at(now)
                        or isinstance(irradiance.value, (bool, str))
                        or isinstance(temperature.value, (bool, str))
                    ):
                        raise PowerModelError("PV inputs invalid")
                    p_th = model.theoretical(
                        float(irradiance.value), float(temperature.value)
                    )
                    model_timestamp = min(irradiance.source_timestamp, temperature.source_timestamp)
                    model_valid_for = min(irradiance.valid_for_s, temperature.valid_for_s)
                signals["p_th"] = Sample(p_th, model_timestamp, "GOOD", model_valid_for)
                if "p_avail" not in signals:
                    gamma = signals.get("gamma_p")
                    if isinstance(model, WindPowerCurve) and model.contains_internal_derating:
                        estimate = p_th
                    elif (
                        gamma is not None and gamma.valid_at(now)
                        and not isinstance(gamma.value, (bool, str))
                        and 0 <= gamma.value <= 1
                        and definition.p_rated is not None
                    ):
                        estimate = min(p_th, float(gamma.value) * definition.p_rated)
                        model_timestamp = min(model_timestamp, gamma.source_timestamp)
                        model_valid_for = min(model_valid_for, gamma.valid_for_s)
                    else:
                        estimate = None
                    if estimate is not None:
                        signals["p_avail"] = Sample(
                            estimate, model_timestamp, "GOOD", model_valid_for
                        )
            except PowerModelError as exc:
                diagnostics.append(f"UNVERIFIED_POWER_MODEL:{exc}")
        try:
            p_bounds, q_bounds = definition.capability.rectangle(
                definition.capability_policy,
                p_reserve=definition.p_reserve,
                q_reserve=definition.q_reserve,
            )
            p_bounds = p_bounds.intersect(Interval(definition.p_lo, definition.p_hi))
            q_bounds = q_bounds.intersect(Interval(definition.q_lo, definition.q_hi))
            # 有效设备报告值只可收紧物理及控制区间，不推断额定可用功率。
            for role, channel, side in (
                ("p_min_rep", "p", "lower"),
                ("p_max_rep", "p", "upper"),
                ("p_avail", "p", "upper"),
                ("q_min_rep", "q", "lower"),
                ("q_max_rep", "q", "upper"),
            ):
                report = signals.get(role)
                if report is None or not report.valid_at(now):
                    continue
                if isinstance(report.value, (bool, str)):
                    raise DeviceStateError(f"invalid numeric capability report: {role}")
                bound = float(report.value)
                current = p_bounds if channel == "p" else q_bounds
                narrowed = current.intersect(
                    Interval(bound, max(bound, current.upper))
                    if side == "lower"
                    else Interval(min(bound, current.lower), bound)
                )
                if channel == "p":
                    p_bounds = narrowed
                else:
                    q_bounds = narrowed
            if definition.device_type.upper() in {"TURBINE", "PHOTOVOLTAIC"} and (
                (available := signals.get("p_avail")) is None
                or not available.valid_at(now)
            ):
                raise DeviceStateError("generation available power unverified")
            if definition.device_type.upper() == "ENERGY_STORAGE":
                charge = signals.get("p_ch_max")
                discharge = signals.get("p_dis_max")
                if (
                    charge is None or discharge is None
                    or not charge.valid_at(now) or not discharge.valid_at(now)
                    or isinstance(charge.value, (bool, str))
                    or isinstance(discharge.value, (bool, str))
                    or charge.value < 0 or discharge.value < 0
                ):
                    raise DeviceStateError("storage charge/discharge permissions unverified")
                p_bounds = p_bounds.intersect(
                    Interval(-float(charge.value), float(discharge.value))
                )
        except DeviceStateError as exc:
            p_bounds = q_bounds = None
            diagnostics.append(str(exc))
        # 状态与在途范围必须联合可行；不以执行已受理替代实际达到。
        if p_bounds is not None and q_bounds is not None:
            p_possible = Interval(
                min(p_bounds.lower, pending_p.lower),
                max(p_bounds.upper, pending_p.upper),
            ) if pending_p is not None else p_bounds
            q_possible = Interval(
                min(q_bounds.lower, pending_q.lower),
                max(q_bounds.upper, pending_q.upper),
            ) if pending_q is not None else q_bounds
            if not all(
                definition.capability.contains(p, q)
                for p in (p_possible.lower, p_possible.upper)
                for q in (q_possible.lower, q_possible.upper)
            ):
                diagnostics.append("UNSAFE_PQ_TRANSITION")
                p_bounds = q_bounds = None
        # 当前实际运行点已超出物理能力时不发放常规控制许可。
        if p_bounds is not None and q_bounds is not None:
            measured_p = signals.get("p_meas")
            measured_q = signals.get("q_meas")
            if (
                measured_p is not None and measured_q is not None
                and measured_p.valid_at(now) and measured_q.valid_at(now)
                and not isinstance(measured_p.value, (bool, str))
                and not isinstance(measured_q.value, (bool, str))
                and not definition.capability.contains(
                    float(measured_p.value), float(measured_q.value)
                )
            ):
                diagnostics.append("ACTUAL_OUTSIDE_PHYSICAL_CAPABILITY")
                p_bounds = q_bounds = None
        revision = self._revisions.get(definition.device_id, 0) + 1
        self._revisions[definition.device_id] = revision
        remote = (
            signals.get("local_state_rep") is not None
            and signals["local_state_rep"].valid_at(now)
            and signals["local_state_rep"].value == "REMOTE"
        )
        local = signals.get("local_state_rep")
        locally_owned = (
            local is not None and local.valid_at(now)
            and local.value == "LOCAL"
        )

        def owner_for(channel: str) -> str:
            external = signals.get(
                "p_external" if channel == "p" else "q_external"
            )
            if locally_owned:
                return "LOCAL"
            if external is not None and external.valid_at(now):
                if external.value is True:
                    return "EXTERNAL"
                if external.value is False and remote:
                    return "ENERGY_MANAGER"
            return "UNKNOWN"

        return DeviceState(
            definition=definition,
            signals=MappingProxyType(signals),
            state_revision=revision,
            state_timestamp=now,
            p_bounds=p_bounds,
            q_bounds=q_bounds,
            owner_p=owner_for("p"),
            owner_q=owner_for("q"),
            diagnostics=tuple(diagnostics),
            pending_p=pending_p,
            pending_q=pending_q,
        )
