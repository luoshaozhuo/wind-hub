"""设备定义与不可变运行状态实体。"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, Mapping

from energy_manager.domain.exceptions import DeviceStateError
from energy_manager.domain.value_objects.device import (
    CapabilityPolicy,
    DeviceCapability,
    DeviceType,
    DispatchPolicy,
    Interval,
    Sample,
)

if TYPE_CHECKING:
    from energy_manager.domain.services.power_models import (
        PhotovoltaicPowerModel,
        WindPowerCurve,
    )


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
        if self.device_type not in {kind.value for kind in DeviceType}:
            raise DeviceStateError("unsupported authoritative device type")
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
