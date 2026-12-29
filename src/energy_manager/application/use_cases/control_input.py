"""控制输入受理、幂等、运行授权与模式选择用例。"""

from __future__ import annotations

import math
from collections.abc import Mapping
from threading import RLock

from energy_manager.application.dto.control_input import (
    ControlInput,
    InputError,
    Mode,
    ModeAuthorization,
    SelectedInput,
    Source,
)

_PRIORITY: dict[str, tuple[Mode, ...]] = {
    "p": (Mode.INR, Mode.PFR, Mode.AGC),
    "q": (Mode.PVR, Mode.AVC),
}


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
        self._manual_axes: set[str] = set()
        self._targets: dict[Mode, ControlInput] = {}
        self._safety_revision = 0

    @property
    def safety_revision(self) -> int:
        """撤权后即使立即重入也不能恢复已经失效的旧槽。"""
        with self._lock:
            return self._safety_revision

    def target_deadline(self, target: ControlInput) -> float:
        with self._lock:
            return min(
                target.expires_at, target.timestamp + self._modes[target.mode].target_max_age_s
            )

    @property
    def service_enabled(self) -> bool:
        with self._lock:
            return self._service_enabled

    def isolate_axis(self, channel: str) -> None:
        """恢复时有旧人工责任的轴保持停用，操作员须重新确认退出。"""
        with self._lock:
            self._safety_revision += 1
            self._manual_axes.discard(channel)
            for mode in _PRIORITY[channel]:
                if mode in self._mode_enabled:
                    self._mode_enabled[mode] = False
                self._targets.pop(mode, None)

    def set_service_enabled(self, enabled: bool) -> bool:
        with self._lock:
            if enabled and not self._service_allowed:
                raise InputError("service enable exceeds persistent authorization")
            if self._service_enabled != enabled:
                self._safety_revision += 1
            self._service_enabled = enabled
            if not enabled:
                self._manual_axes.clear()
            return self._service_enabled

    def set_mode_enabled(self, mode: Mode, enabled: bool) -> bool:
        with self._lock:
            config = self._modes.get(mode)
            if config is None:
                raise InputError("unknown mode")
            if enabled and not config.allowed:
                raise InputError("mode enable exceeds persistent authorization")
            axis = mode.channel
            if enabled and axis in self._manual_axes:
                # 人工期间收到的调度目标不能在重新投入时补发。
                for item in _PRIORITY[axis]:
                    self._targets.pop(item, None)
                self._manual_axes.discard(axis)
            if self._mode_enabled[mode] != enabled:
                self._safety_revision += 1
            self._mode_enabled[mode] = enabled
            if (
                not enabled
                and self._service_enabled
                and config.allowed
                and not any(self._mode_enabled.get(item, False) for item in _PRIORITY[axis])
            ):
                self._manual_axes.add(axis)
            return self._mode_enabled[mode]

    def set_device_enabled(self, device_id: str, channel: str, enabled: bool) -> bool:
        if not device_id or channel not in {"p", "q"}:
            raise InputError("invalid device/channel authorization")
        with self._lock:
            # 动态设备许可仍由 DeviceState/Commander 作最终强制门禁。
            if self._device_enabled.get((device_id, channel), False) != enabled:
                self._safety_revision += 1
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
            if value.mode in (Mode.PFR, Mode.INR, Mode.PVR):
                if value.action_active or (previous and previous.action_active):
                    self._safety_revision += 1
            elif previous is not None and (
                value.event_id != previous.event_id
                or value.action_active != previous.action_active
                or value.target_kind != previous.target_kind
                or now >= self.target_deadline(previous)
            ):
                self._safety_revision += 1
            self._targets[value.mode] = value

    def require_manual(
        self, mode: Mode, device: str, source_time: float, expiry: float, now: float
    ) -> None:
        with self._lock:
            config = self._modes.get(mode)
            if not (
                config
                and config.allowed
                and config.source is Source.GRPC
                and self._service_enabled
                and mode.channel in self._manual_axes
                and not any(self._mode_enabled.get(item, False) for item in _PRIORITY[mode.channel])
                and self.device_enabled(device, mode.channel)
            ):
                raise PermissionError("manual device control is not enabled")
            if not (
                source_time <= now < expiry
                and now - source_time <= config.target_max_age_s
                and expiry - source_time <= config.validity_s
            ):
                raise InputError("invalid manual target validity")

    def available(self, mode: Mode, *, now: float) -> ControlInput | None:
        """仅返回已授权、唯一来源及未过期的本模式输入。"""
        if not math.isfinite(now):
            raise InputError("invalid time")
        with self._lock:
            config = self._modes.get(mode)
            target = self._targets.get(mode)
            if (
                not self._service_enabled
                or config is None
                or target is None
                or not config.allowed
                or not self._mode_enabled.get(mode, False)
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

    def revoke_redis(self, mode: Mode) -> None:
        """撤销失效的工业输入，不影响软件设定及其他模式。"""
        with self._lock:
            target = self._targets.get(mode)
            if target is not None and target.source is Source.REDIS:
                self._safety_revision += 1
                del self._targets[mode]

    def clear_targets(self) -> None:
        """Invalidate all accepted targets after a changed control generation."""
        with self._lock:
            self._safety_revision += 1
            self._targets.clear()
            self._manual_axes.clear()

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
            self._manual_axes.clear()
            self._safety_revision += 1
            self._service_allowed = service_allowed
            self._service_enabled &= service_allowed
            self._mode_enabled = {
                mode: existing and config.allowed
                for mode, config in updated.items()
                for existing in [self._mode_enabled.get(mode, False)]
            }
            # 来源改变时旧目标不允许跨来源继续控制。
            self._targets = {
                mode: target
                for mode, target in self._targets.items()
                if mode in updated and updated[mode].source is target.source
            }
            self._modes = updated
