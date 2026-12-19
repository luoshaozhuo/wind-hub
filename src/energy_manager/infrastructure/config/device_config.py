"""Compile authenticated Configuration device DTOs into safe domain definitions.

No device type, power curve, control point or command semantics is inferred.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import cast

from google.protobuf.message import Message

from contracts import energy_manager_config_pb2 as cfg
from contracts import energy_manager_pb2 as em
from energy_manager.application.dto.commander import CommandBinding
from energy_manager.domain.entities.device import DeviceDefinition
from energy_manager.domain.services.allocation_planner import SpecialCommand
from energy_manager.domain.services.power_models import (
    PhotovoltaicPowerModel,
    WindPowerCurve,
)
from energy_manager.domain.value_objects.device import (
    CapabilityKind,
    CapabilityPolicy,
    DeviceCapability,
    DeviceType,
    DispatchPolicy,
    Interval,
)
from energy_manager.infrastructure.business_units import control_unit


class DeviceConfigError(ValueError):
    """The physical model or configured command route is unproven."""


_CAPABILITY = {
    cfg.ENERGY_CAPABILITY_GUARANTEED_RECTANGLE: CapabilityKind.GUARANTEED_RECTANGLE,
    cfg.ENERGY_CAPABILITY_APPARENT_CIRCLE: CapabilityKind.APPARENT_CIRCLE,
}
_POLICY = {
    cfg.ENERGY_CAPABILITY_POLICY_GUARANTEED_RECTANGLE: CapabilityPolicy.GUARANTEED_RECTANGLE,
    cfg.ENERGY_CAPABILITY_POLICY_ACTIVE_PRIORITY: CapabilityPolicy.ACTIVE_PRIORITY,
    cfg.ENERGY_CAPABILITY_POLICY_REACTIVE_PRIORITY: CapabilityPolicy.REACTIVE_PRIORITY,
    cfg.ENERGY_CAPABILITY_POLICY_RESERVED_CAPACITY: CapabilityPolicy.RESERVED_CAPACITY,
}
_DISPATCH = {item.value: item for item in DispatchPolicy}
_TYPES = frozenset(kind.value for kind in DeviceType)


@dataclass(frozen=True, slots=True)
class CompiledDevices:
    definitions: tuple[DeviceDefinition, ...]
    commands: tuple[CommandBinding, ...]
    special_commands: Mapping[tuple[str, str], SpecialCommand]


def _optional(message: object, field: str) -> float | None:
    # Protobuf optional scalar presence cannot be approximated with truthiness.
    return float(getattr(message, field)) if message.HasField(field) else None  # type: ignore[attr-defined]


def _finite(value: float, label: str, *, positive: bool = False) -> float:
    if not math.isfinite(value) or (positive and value <= 0):
        raise DeviceConfigError(f"unverified device model {label}")
    return value


def _curve(binding: cfg.EnergyDeviceBinding) -> WindPowerCurve | PhotovoltaicPowerModel | None:
    if not binding.HasField("power_model"):
        return None
    model = binding.power_model.WhichOneof("model")
    if model == "wind":
        if binding.device_type.upper() != "TURBINE":
            raise DeviceConfigError("wind power model assigned to non-wind device")
        wind = binding.power_model.wind
        return WindPowerCurve(
            tuple((item.wind_speed_m_s, item.power_kw) for item in wind.knots),
            wind.contains_internal_derating,
        )
    if model == "photovoltaic":
        if binding.device_type.upper() != "PHOTOVOLTAIC":
            raise DeviceConfigError("PV model assigned to non-PV device")
        pv = binding.power_model.photovoltaic
        return PhotovoltaicPowerModel(
            p_reference=pv.p_reference_kw,
            irradiance_reference=pv.irradiance_reference_w_m2,
            temperature_reference=pv.temperature_reference_c,
            temperature_coefficient=pv.temperature_coefficient_per_c,
            p_ac_limit=pv.p_ac_limit_kw,
            temperature_min=pv.temperature_min_c,
            temperature_max=pv.temperature_max_c,
        )
    raise DeviceConfigError("missing or unknown typed theoretical power model")


def _definition(binding: cfg.EnergyDeviceBinding) -> DeviceDefinition:
    if not binding.device_id or not binding.model_id or not binding.farm_id:
        raise DeviceConfigError("missing authoritative device identity")
    dtype = binding.device_type.strip().upper()
    if dtype not in _TYPES:
        raise DeviceConfigError("device type not projected from authoritative model")
    if not binding.HasField("capability"):
        raise DeviceConfigError("physical capability missing")
    value = binding.capability
    kind = _CAPABILITY.get(value.kind)
    policy = _POLICY.get(value.policy)
    if kind is None or policy is None:
        raise DeviceConfigError("unknown physical capability kind or projection")
    if kind is CapabilityKind.GUARANTEED_RECTANGLE and (
        policy is not CapabilityPolicy.GUARANTEED_RECTANGLE or value.HasField("s_max_kva")
    ):
        raise DeviceConfigError("rectangular model requires joint manufacturer guarantee")
    if kind is CapabilityKind.APPARENT_CIRCLE and not value.HasField("s_max_kva"):
        raise DeviceConfigError("circular capability requires verified apparent limit")
    for label in ("p_min_kw", "p_max_kw", "q_min_kvar", "q_max_kvar"):
        _finite(getattr(value, label), label)
    p_bounds = Interval(value.p_min_kw, value.p_max_kw)
    q_bounds = Interval(value.q_min_kvar, value.q_max_kvar)
    s_max = _optional(value, "s_max_kva")
    if s_max is not None:
        _finite(s_max, "s_max_kva", positive=True)
    capability = DeviceCapability(kind, p_bounds, q_bounds, s_max)
    # Verify the entire simultaneous rectangle before authorizing a route.
    capability.rectangle(
        policy,
        p_reserve=_optional(value, "p_reserve_kw"),
        q_reserve=_optional(value, "q_reserve_kvar"),
    )
    for field in ("filter_p_s", "filter_q_s"):
        if _finite(getattr(value, field), field) < 0:
            raise DeviceConfigError("negative filter time")
    for field in ("ramp_p_kw_s", "ramp_q_kvar_s", "p_reserve_kw", "q_reserve_kvar"):
        option = _optional(value, field)
        if option is not None and _finite(option, field) < 0:
            raise DeviceConfigError("negative ramp/reservation capacity")
    for field in ("p_rated_kw", "q_rated_kvar"):
        option = _optional(value, field)
        if option is not None:
            _finite(option, field, positive=True)
    p_policy = _DISPATCH.get(binding.dispatch_policy_p.lower())
    q_policy = _DISPATCH.get(binding.dispatch_policy_q.lower())
    if p_policy is None or q_policy is None:
        raise DeviceConfigError("unknown device dispatch policy")
    if p_policy is not DispatchPolicy.READ_ONLY and not binding.HasField("command_p"):
        raise DeviceConfigError("P dispatch requires verified command semantics")
    if q_policy is not DispatchPolicy.READ_ONLY and not binding.HasField("command_q"):
        raise DeviceConfigError("Q dispatch requires verified command semantics")
    return DeviceDefinition(
        device_id=binding.device_id,
        device_type=dtype,
        model_id=binding.model_id,
        capability=capability,
        capability_policy=policy,
        dispatch_p=p_policy,
        dispatch_q=q_policy,
        p_lo=value.p_min_kw,
        p_hi=value.p_max_kw,
        q_lo=value.q_min_kvar,
        q_hi=value.q_max_kvar,
        p_reserve=_optional(value, "p_reserve_kw"),
        q_reserve=_optional(value, "q_reserve_kvar"),
        p_rated=_optional(value, "p_rated_kw"),
        q_rated=_optional(value, "q_rated_kvar"),
        r_p_rated=_optional(value, "ramp_p_kw_s"),
        r_q_rated=_optional(value, "ramp_q_kvar_s"),
        p_fixed_set=_optional(value, "p_fixed_kw"),
        q_fixed_set=_optional(value, "q_fixed_kvar"),
        t_p_filt=value.filter_p_s,
        t_q_filt=value.filter_q_s,
        is_sample=binding.sample_p,
        power_model=_curve(binding),
        priority_p_up=binding.priority_p_up,
        priority_p_down=binding.priority_p_down,
        priority_q_up=binding.priority_q_up,
        priority_q_down=binding.priority_q_down,
    )


def compile_devices(dto: cfg.EnergyManagerRuntimeConfig) -> CompiledDevices:
    """Fail closed unless every configured writable P/Q channel has one point."""
    definitions: list[DeviceDefinition] = []
    commands: list[CommandBinding] = []
    special: dict[tuple[str, str], SpecialCommand] = {}
    seen: set[str] = set()
    for item in dto.device_bindings:
        if item.device_id in seen or item.farm_id != dto.farm_id:
            raise DeviceConfigError("duplicate or cross-Farm device")
        seen.add(item.device_id)
        definition = _definition(item)
        definitions.append(definition)
        for channel, numeric, policy, options, unit in (
            ("p", em.CONTROL_CHANNEL_P, definition.dispatch_p, item.command_p, "kW"),
            ("q", em.CONTROL_CHANNEL_Q, definition.dispatch_q, item.command_q, "kvar"),
        ):
            if policy is DispatchPolicy.READ_ONLY:
                if cast(Message, item).HasField(f"command_{channel}"):
                    raise DeviceConfigError("read-only channel must not have a write command")
                continue
            if options.semantic not in (
                cfg.ENERGY_COMMAND_POWER_TRACKING,
                cfg.ENERGY_COMMAND_CURTAILMENT_UPPER_LIMIT,
            ) or (channel == "q" and options.semantic != cfg.ENERGY_COMMAND_POWER_TRACKING):
                raise DeviceConfigError("unsupported command type on channel")
            if options.measurement_location not in (
                cfg.ENERGY_MEASUREMENT_DEVICE_TERMINAL,
                cfg.ENERGY_MEASUREMENT_PLANT_PCC,
            ):
                raise DeviceConfigError("undeclared power measurement location")
            if options.HasField("measurement_scale") != options.HasField("measurement_offset"):
                raise DeviceConfigError("partial measurement conversion is unsafe")
            if options.HasField("measurement_scale"):
                _finite(options.measurement_scale, "measurement scale")
                _finite(options.measurement_offset, "measurement offset")
                if options.measurement_scale != 1 or options.measurement_offset != 0:
                    # Conversion is not yet applied by the control engine.
                    raise DeviceConfigError("nonidentity power conversion is not implemented")
            if options.semantic == cfg.ENERGY_COMMAND_CURTAILMENT_UPPER_LIMIT and policy in {
                DispatchPolicy.PARTICIPATE,
                DispatchPolicy.FIXED,
            }:
                # Available power is NOT guaranteed production under curtailment.
                raise DeviceConfigError("curtailment upper limit cannot be counted as tracking")
            matching = [
                point
                for point in dto.point_bindings
                if point.scope == "DEVICE"
                and point.device_id == item.device_id
                and point.channel == numeric
                and point.commander_point_id
            ]
            if len(matching) != 1:
                raise DeviceConfigError("nonunique P/Q Commander binding")
            point = matching[0]
            if control_unit(point.unit) != unit or not point.expected_commander_revision:
                raise DeviceConfigError("unverified Commander point unit or revision")
            commands.append(
                CommandBinding(
                    device_id=item.device_id,
                    channel=channel,
                    point_id=point.commander_point_id,
                    expected_revision=point.expected_commander_revision,
                    unit=unit,
                )
            )
            bounds = None
            if options.HasField("command_lower") != options.HasField("command_upper"):
                raise DeviceConfigError("incomplete command bounds")
            if options.HasField("command_lower"):
                bounds = Interval(
                    _finite(options.command_lower, "command lower"),
                    _finite(options.command_upper, "command upper"),
                )
            release = _optional(options, "release_setpoint")
            if release is not None and (bounds is None or not bounds.contains(release)):
                raise DeviceConfigError("release setpoint requires verified command limits")
            if (policy is DispatchPolicy.FREE or (item.sample_p and channel == "p")) and (
                options.semantic == cfg.ENERGY_COMMAND_CURTAILMENT_UPPER_LIMIT and release is None
            ):
                raise DeviceConfigError("curtailment release requires verified setpoint")
            if (
                policy is DispatchPolicy.FIXED
                and options.semantic != cfg.ENERGY_COMMAND_POWER_TRACKING
            ):
                raise DeviceConfigError("fixed output requires tracking command")
            if (
                policy is not DispatchPolicy.PARTICIPATE
                or item.sample_p
                or release is not None
                or bounds is not None
            ):
                special[(item.device_id, channel)] = SpecialCommand(
                    device_id=item.device_id,
                    channel=channel,
                    release_setpoint=release,
                    command_bounds=bounds,
                    tracking_fixed=options.semantic == cfg.ENERGY_COMMAND_POWER_TRACKING,
                )
    if dto.enabled and not definitions:
        raise DeviceConfigError("enabled farm has no configured devices")
    return CompiledDevices(tuple(definitions), tuple(commands), special)
