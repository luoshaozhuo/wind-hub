"""设备测量、物理可行域与控制策略值对象。"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum

from energy_manager.domain.exceptions import DeviceStateError


class DeviceType(str, Enum):
    """Configuration dev_model.device_type supported for physical control."""

    TURBINE = "TURBINE"
    PHOTOVOLTAIC = "PHOTOVOLTAIC"
    ENERGY_STORAGE = "ENERGY_STORAGE"
    SVG = "SVG"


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
    sample_id: str = field(default="", compare=False)
    batch_id: str = field(default="", compare=False)
    source_device: str = field(default="", compare=False)
    device_time: str = field(default="", compare=False)
    read_ns: int = field(default=0, compare=False)
    received_ns: int = field(default=0, compare=False)
    read_duration_ns: int = field(default=0, compare=False)

    def valid_at(self, now: float) -> bool:
        return (
            math.isfinite(now)
            and math.isfinite(self.source_timestamp)
            and math.isfinite(self.valid_for_s)
            and self.valid_for_s > 0
            and self.quality == "GOOD"
            and 0 <= now - self.source_timestamp <= self.valid_for_s
            and (not isinstance(self.value, float | int) or math.isfinite(self.value))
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
        return self.kind is CapabilityKind.GUARANTEED_RECTANGLE or (
            self.s_max is not None and math.hypot(p, q) <= self.s_max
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
                p_reserve is None
                or q_reserve is None
                or not all(math.isfinite(x) and x >= 0 for x in (p_reserve, q_reserve))
                or math.hypot(p_reserve, q_reserve) > s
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
