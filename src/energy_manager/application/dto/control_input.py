"""输入来源、授权与控制目标的数据传输对象。"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum


class InputError(ValueError):
    """输入来源、运行授权、事件身份或时效不合法。"""


class Mode(str, Enum):
    AGC = "agc"
    PFR = "pfr"
    INR = "inr"
    AVC = "avc"
    PVR = "pvr"

    @property
    def channel(self) -> str:
        return "p" if self in {Mode.AGC, Mode.PFR, Mode.INR} else "q"


class Source(str, Enum):
    GRPC = "grpc"
    REDIS = "redis"
    INTERNAL = "internal"


@dataclass(frozen=True, slots=True)
class ModeAuthorization:
    """配置提供的最高许可、输入来源与安全有效期上界。"""

    mode: Mode
    allowed: bool
    source: Source
    validity_s: float
    target_max_age_s: float

    def __post_init__(self) -> None:
        if not all(math.isfinite(v) and v > 0 for v in (self.validity_s, self.target_max_age_s)):
            raise InputError("invalid input time limits")


@dataclass(frozen=True, slots=True)
class ControlInput:
    """接受的已校验模式输入：数值语义由正式模式配置约束。"""

    mode: Mode
    source: Source
    target_kind: str
    value: float
    timestamp: float
    expires_at: float
    event_id: str = ""
    action_active: bool = False
    request_id: str = field(default="", compare=False)

    def __post_init__(self) -> None:
        if (
            not self.target_kind
            or not all(math.isfinite(v) for v in (self.value, self.timestamp, self.expires_at))
            or self.expires_at <= self.timestamp
        ):
            raise InputError("invalid control input")
        if self.mode in {Mode.PFR, Mode.INR, Mode.PVR} and self.action_active and not self.event_id:
            raise InputError("fast-action target requires event ID")


@dataclass(frozen=True, slots=True)
class SelectedInput:
    channel: str
    mode: Mode
    input: ControlInput
