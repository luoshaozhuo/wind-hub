"""控制输入来源、运行使能及 P/Q 模式优先级的应用层权威。"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum
from threading import RLock
from typing import Mapping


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


_PRIORITY: dict[str, tuple[Mode, ...]] = {
    "p": (Mode.INR, Mode.PFR, Mode.AGC),
    "q": (Mode.PVR, Mode.AVC),
}


@dataclass(frozen=True, slots=True)
class ModeAuthorization:
    """配置提供的最高许可、输入来源与安全有效期上界。"""

    mode: Mode
    allowed: bool
    source: Source
    validity_s: float
    target_max_age_s: float

    def __post_init__(self) -> None:
        if not all(
            math.isfinite(v) and v > 0
            for v in (self.validity_s, self.target_max_age_s)
        ):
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


class ControlInputManager:
    """持久许可与运行许可取交；失效来源绝不自动切换。"""

    def __init__(
        self,
        authorizations: tuple[ModeAuthorization, ...],
        *,
        service_allowed: bool,
        startup_service_enabled: bool = False,
        startup_modes: Mapping[Mode, bool] | None = None,
    ) -> None:
        mapping = {item.mode: item for item in authorizations}
        if len(mapping) != len(authorizations):
            raise InputError("duplicate mode authorization")
        self._lock = RLock()
        self._modes = mapping
        self._service_allowed = service_allowed
        self._service_enabled = service_allowed and startup_service_enabled
        startup = startup_modes or {}
        self._mode_enabled = {
            mode: config.allowed and bool(startup.get(mode, False))
            for mode, config in mapping.items()
        }
        self._device_enabled: dict[tuple[str, str], bool] = {}
        self._targets: dict[Mode, ControlInput] = {}

    @property
    def service_enabled(self) -> bool:
        with self._lock:
            return self._service_enabled

    def set_service_enabled(self, enabled: bool) -> bool:
        with self._lock:
            if enabled and not self._service_allowed:
                raise InputError("service enable exceeds persistent authorization")
            self._service_enabled = enabled
            return self._service_enabled

    def set_mode_enabled(self, mode: Mode, enabled: bool) -> bool:
        with self._lock:
            config = self._modes.get(mode)
            if config is None:
                raise InputError("unknown mode")
            if enabled and not config.allowed:
                raise InputError("mode enable exceeds persistent authorization")
            self._mode_enabled[mode] = enabled
            return self._mode_enabled[mode]

    def set_device_enabled(self, device_id: str, channel: str, enabled: bool) -> bool:
        if not device_id or channel not in {"p", "q"}:
            raise InputError("invalid device/channel authorization")
        with self._lock:
            # 动态设备许可仍由 DeviceState/Commander 作最终强制门禁。
            self._device_enabled[(device_id, channel)] = enabled
            return enabled

    def device_enabled(self, device_id: str, channel: str) -> bool:
        with self._lock:
            return self._device_enabled.get((device_id, channel), False)

    def accept(self, value: ControlInput, *, now: float) -> None:
        if not math.isfinite(now):
            raise InputError("invalid observation time")
        with self._lock:
            config = self._modes.get(value.mode)
            if config is None or not config.allowed or config.source is not value.source:
                raise InputError("unconfigured control input source")
            if value.timestamp > now or now - value.timestamp > config.target_max_age_s:
                raise InputError("stale or future control target")
            if value.expires_at <= now or value.expires_at - value.timestamp > config.validity_s:
                raise InputError("invalid control target expiry")
            previous = self._targets.get(value.mode)
            if previous is not None and value.timestamp <= previous.timestamp:
                if value == previous:
                    return
                raise InputError("out-of-order or conflicting control input")
            self._targets[value.mode] = value

    def available(self, mode: Mode, *, now: float) -> ControlInput | None:
        """仅返回已授权、唯一来源及未过期的本模式输入。"""
        if not math.isfinite(now):
            raise InputError("invalid time")
        with self._lock:
            config = self._modes.get(mode)
            target = self._targets.get(mode)
            if (
                not self._service_enabled or config is None or target is None
                or not config.allowed or not self._mode_enabled.get(mode, False)
                or target.source is not config.source
                or not (target.timestamp <= now < target.expires_at)
                or now - target.timestamp > config.target_max_age_s
                or (mode in {Mode.PFR, Mode.INR, Mode.PVR} and not target.action_active)
            ):
                return None
            return target

    def selected(self, channel: str, *, now: float) -> SelectedInput | None:
        if channel not in _PRIORITY or not math.isfinite(now):
            raise InputError("invalid control channel/time")
        with self._lock:
            if not self._service_enabled:
                return None
            for mode in _PRIORITY[channel]:
                config = self._modes.get(mode)
                if config is None or not config.allowed or not self._mode_enabled[mode]:
                    continue
                target = self._targets.get(mode)
                if target is None or target.source is not config.source:
                    continue
                if not (
                    target.timestamp <= now < target.expires_at
                    and now - target.timestamp <= config.target_max_age_s
                ):
                    continue
                if mode in {Mode.PFR, Mode.INR, Mode.PVR} and not target.action_active:
                    continue
                return SelectedInput(channel, mode, target)
            return None

    def replace_authorizations(
        self,
        authorizations: tuple[ModeAuthorization, ...],
        *,
        service_allowed: bool,
    ) -> None:
        """配置应用收紧授权，不因 Reload 重新使能已禁用的对象。"""
        updated = {value.mode: value for value in authorizations}
        if len(updated) != len(authorizations):
            raise InputError("duplicate mode authorization")
        with self._lock:
            self._service_allowed = service_allowed
            self._service_enabled &= service_allowed
            self._mode_enabled = {
                mode: existing and config.allowed
                for mode, config in updated.items()
                for existing in [self._mode_enabled.get(mode, False)]
            }
            # 来源改变时旧目标不允许跨来源继续控制。
            self._targets = {
                mode: target for mode, target in self._targets.items()
                if mode in updated and updated[mode].source is target.source
            }
            self._modes = updated
