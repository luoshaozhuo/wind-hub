"""Application-level control target admission and runtime authorization.

Protocol adapters provide validated numbers, source timestamps, and stable
device/role identities. This service enforces the configured single source.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from threading import RLock

from energy_manager.application.dto.control_input import (
    ControlInput,
    InputError,
    Mode,
    ModeAuthorization,
    Source,
)
from energy_manager.application.use_cases.control_input import ControlInputManager
from energy_manager.domain.value_objects.device import Sample

# 快速动作按同一采集设备、批次、源时标成组读取。
FAST_MODES = frozenset((Mode.PFR, Mode.INR, Mode.PVR))
REDIS_TARGET_ROLES: dict[Mode, dict[str, tuple[str, str]]] = {
    Mode.PFR: {"absolute": ("p_pfr", "kW"), "increment": ("delta_p_pfr", "kW")},
    Mode.INR: {"absolute": ("p_inr", "kW"), "increment": ("delta_p_inr", "kW")},
    Mode.PVR: {"reactive": ("q_pvr", "kvar")},
    Mode.AGC: {"absolute": ("p_agc", "kW")},
    Mode.AVC: {
        "reactive": ("q_avc", "kvar"),
        "voltage": ("u_ref", "V"),
        "power_factor": ("power_factor_ref", "1"),
    },
}


@dataclass(frozen=True, slots=True)
class TargetRoute:
    mode: Mode
    source: Source
    target_kind: str
    redis_role: str = ""
    validity_s: float = 0.0
    require_permit: bool = False

    def __post_init__(self) -> None:
        if not self.target_kind or not math.isfinite(self.validity_s) or self.validity_s <= 0:
            raise InputError("missing target kind or invalid source validity limit")
        if self.source is Source.REDIS:
            role = REDIS_TARGET_ROLES.get(self.mode, {}).get(self.target_kind)
            if role is None or self.redis_role != role[0]:
                raise InputError("unverified Redis target role or event semantics")
        elif self.redis_role:
            raise InputError("non-Redis target cannot declare a Redis role")


class ControlTargetsUseCase:
    """Accept external control references and enforce live control permissions."""

    def __init__(
        self,
        inputs: ControlInputManager,
        routes: tuple[TargetRoute, ...],
        devices: frozenset[str],
    ) -> None:
        self._inputs = inputs
        self._lock = RLock()
        self._accepted: dict[Mode, ControlInput] = {}
        self._missing: set[Mode] = set()
        self._closed: dict[Mode, int] = {}
        self._armed: set[Mode] = set()
        self.replace(routes, devices)

    @staticmethod
    def _validated_routes(
        routes: tuple[TargetRoute, ...], devices: frozenset[str]
    ) -> dict[Mode, TargetRoute]:
        indexed = {route.mode: route for route in routes}
        if len(indexed) != len(routes) or not all(devices):
            raise InputError("duplicate control target mode or invalid device ID")
        return indexed

    def replace(self, routes: tuple[TargetRoute, ...], devices: frozenset[str]) -> None:
        indexed = self._validated_routes(routes, devices)
        with self._lock:
            self._accepted.clear()
            self._missing.clear()
            self._closed.clear()
            self._armed.clear()
            self._routes = indexed
            self._devices = devices

    def apply_generation(
        self,
        routes: tuple[TargetRoute, ...],
        devices: frozenset[str],
        authorizations: tuple[ModeAuthorization, ...],
        *,
        service_allowed: bool,
    ) -> None:
        """Atomically revoke old targets and install the new authority."""
        indexed = self._validated_routes(routes, devices)
        with self._lock:
            self._inputs.clear_targets()
            self._inputs.replace_authorizations(authorizations, service_allowed=service_allowed)
            self._accepted.clear()
            self._missing.clear()
            self._closed.clear()
            self._armed.clear()
            self._routes = indexed
            self._devices = devices

    def accept_grpc(
        self,
        *,
        mode: Mode,
        target_kind: str,
        value: float,
        now_utc: float,
        source_timestamp: float,
        expires_at: float,
        event_id: str,
        action_active: bool,
        endpoint_available: bool,
        request_id: str = "",
    ) -> None:
        if not endpoint_available:
            raise RuntimeError("EnergyManager dependencies are unavailable")
        with self._lock:
            route = self._routes.get(mode)
            if route is None or route.source is not Source.GRPC:
                raise InputError("remote target mode/source is not configured")
            if route.target_kind != target_kind:
                raise InputError("remote target kind differs from configured mode")
            self._inputs.accept(
                ControlInput(
                    mode=mode,
                    source=Source.GRPC,
                    target_kind=target_kind,
                    value=value,
                    timestamp=source_timestamp,
                    expires_at=expires_at,
                    event_id=event_id,
                    action_active=action_active,
                    request_id=request_id,
                ),
                now=now_utc,
            )

    def accept_redis(self, samples: Mapping[tuple[str, str], Sample], *, now: float) -> None:
        with self._lock:
            self._accept_redis_locked(samples, now=now)

    def _accept_redis_locked(
        self, samples: Mapping[tuple[str, str], Sample], *, now: float
    ) -> None:
        error: InputError | None = None
        for route in self._routes.values():
            if route.source is not Source.REDIS:
                continue
            try:
                self._receive(route, samples, now)
            except InputError as exc:
                self._withdraw(route.mode)
                error = error or exc
        if error is not None:
            raise error

    def _withdraw(self, mode: Mode) -> None:
        self._inputs.revoke_redis(mode)
        self._armed.discard(mode)
        old = self._accepted.get(mode)
        if old and old.action_active:
            self._closed[mode] = int(old.event_id)

    def _receive(
        self, route: TargetRoute, samples: Mapping[tuple[str, str], Sample], now: float
    ) -> None:
        mode = route.mode
        fast = mode in FAST_MODES
        roles = [route.redis_role]
        if fast:
            roles.extend((mode.value + "_active", mode.value + "_event_id"))
        if fast or route.require_permit:
            roles.append(mode.value + "_permit")
        group = []
        for role in roles:
            item = samples.get(("", role))
            if item is None or not item.valid_at(now):
                if not fast and item is None and self._inputs.available(mode, now=now) is not None:
                    self._missing.add(mode)
                self._withdraw(mode)
                return
            group.append(item)
        first = group[0]
        if type(first.value) not in (float, int) or not math.isfinite(float(first.value)):
            self._withdraw(mode)
            return
        if len(group) > 1:
            identity = (first.source_device, first.batch_id, first.source_timestamp)
            if (
                not first.batch_id
                or not first.source_device
                or any((x.source_device, x.batch_id, x.source_timestamp) != identity for x in group)
                or group[-1].value is not True
            ):
                self._withdraw(mode)
                return
        value = float(first.value)
        if route.target_kind == "power_factor" and not 0 < abs(value) <= 1:
            raise InputError("invalid Redis target power factor")
        previous = self._accepted.get(mode)
        stamp = first.source_timestamp
        if previous and stamp < previous.timestamp:
            raise InputError("out-of-order industrial input")
        active = False
        event = ""
        if fast:
            flag, seq = group[1].value, group[2].value
            if type(flag) is not bool or type(seq) is not int or not 0 <= seq <= 2147483647:
                raise InputError("invalid industrial action or event number")
            active = flag
            event = str(seq)
            if previous and previous.expires_at <= now:
                self._withdraw(mode)
            floor = self._closed.get(mode, -1)
            if active:
                if mode not in self._armed or seq <= max(floor, 0):
                    self._withdraw(mode)
                    return
                if previous and previous.action_active and previous.event_id != event:
                    raise InputError("missing industrial event release")
            elif seq < floor or (
                previous and previous.action_active and previous.event_id != event
            ):
                raise InputError("invalid industrial release")
        target = ControlInput(
            mode,
            Source.REDIS,
            route.target_kind,
            value,
            stamp,
            stamp + min(route.validity_s, *(x.valid_for_s for x in group)),
            event,
            active,
        )
        # 普通目标的有效期可能短于测点有效期，到期只撤销本模式。
        if not fast and target.expires_at <= now:
            self._withdraw(mode)
            return
        if previous and previous.timestamp == stamp:
            if previous != target:
                raise InputError("conflicting industrial samples")
            # 同一有效普通设定在缺键恢复后可重新采用，快速事件仍须重新布防。
            if mode in self._missing:
                self._inputs.accept(target, now=now)
                self._missing.discard(mode)
            return
        self._inputs.accept(target, now=now)
        self._missing.discard(mode)
        self._accepted[mode] = target
        if fast and not active:
            self._closed[mode] = int(event)
            self._armed.add(mode)

    def set_service_enabled(self, enabled: bool, *, ready: bool) -> bool:
        with self._lock:
            if enabled and not ready:
                raise RuntimeError("EnergyManager is not ready for control")
            self._missing.clear()
            return self._inputs.set_service_enabled(enabled)

    def set_mode_enabled(self, mode: Mode, enabled: bool, *, ready: bool) -> bool:
        with self._lock:
            if enabled and not ready:
                raise RuntimeError("EnergyManager is not ready for control")
            self._missing.discard(mode)
            return self._inputs.set_mode_enabled(mode, enabled)

    def assert_device_binding(self, device_id: str, channel: str) -> None:
        with self._lock:
            if channel not in {"p", "q"}:
                raise InputError("invalid device control channel")
            if device_id not in self._devices:
                raise KeyError("unknown configured EnergyManager device")

    def set_device_enabled(
        self, device_id: str, channel: str, enabled: bool, *, ready: bool
    ) -> bool:
        with self._lock:
            self.assert_device_binding(device_id, channel)
            if enabled and not ready:
                raise RuntimeError("EnergyManager is not ready for control")
            return self._inputs.set_device_enabled(device_id, channel, enabled)
