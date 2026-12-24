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

# Sink Redis values contain only value, timestamp and quality. No event identity
# or active/release flag is present. Event-driven modes are therefore disallowed
# on this source until an explicit event contract exists.
REDIS_TARGET_ROLES: dict[Mode, dict[str, tuple[str, str]]] = {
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
        for route in self._routes.values():
            if route.source is not Source.REDIS:
                continue
            sample = samples.get(("", route.redis_role))
            if sample is None or not sample.valid_at(now) or type(sample.value) not in (float, int):
                continue
            value = float(sample.value)
            if route.target_kind == "power_factor" and not 0 < abs(value) <= 1:
                raise InputError("invalid Redis target power factor")
            self._inputs.accept(
                ControlInput(
                    mode=route.mode,
                    source=Source.REDIS,
                    target_kind=route.target_kind,
                    value=value,
                    timestamp=sample.source_timestamp,
                    expires_at=sample.source_timestamp + min(sample.valid_for_s, route.validity_s),
                ),
                now=now,
            )

    def set_service_enabled(self, enabled: bool, *, ready: bool) -> bool:
        with self._lock:
            if enabled and not ready:
                raise RuntimeError("EnergyManager is not ready for control")
            return self._inputs.set_service_enabled(enabled)

    def set_mode_enabled(self, mode: Mode, enabled: bool, *, ready: bool) -> bool:
        with self._lock:
            if enabled and not ready:
                raise RuntimeError("EnergyManager is not ready for control")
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
