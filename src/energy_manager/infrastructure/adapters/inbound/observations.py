"""Serialize actual control-cycle device evidence without inventing measurements."""

from __future__ import annotations

import math
from collections.abc import Mapping
from datetime import UTC, datetime

from contracts import energy_manager_pb2 as em
from energy_manager.domain.entities.device import DeviceState
from energy_manager.domain.value_objects.device import Sample

_QUALITY = {
    "GOOD": em.DATA_QUALITY_GOOD,
    "BAD": em.DATA_QUALITY_BAD,
    "UNCERTAIN": em.DATA_QUALITY_UNCERTAIN,
    "NOT_COLLECTED": em.DATA_QUALITY_NOT_COLLECTED,
}
_SAMPLE_ROLES = (
    "p_meas",
    "q_meas",
    "p_fb",
    "q_fb",
    "p_filt",
    "q_filt",
    "p_th",
    "p_avail",
    "u_meas",
    "i_meas",
    "s_meas",
    "power_factor_meas",
    "p_avail_rep",
    "p_min_rep",
    "p_max_rep",
    "q_min_rep",
    "q_max_rep",
    "gamma",
    "gamma_p",
    "wind_speed",
    "pitch_angle",
    "rotor_speed",
    "irradiance",
    "module_temperature",
    "soc",
    "soh",
    "p_ch_max",
    "p_dis_max",
    "is_standby",
    "is_fault",
    "is_maintenance",
    "is_grid_connected",
    "local_state_rep",
    "p_enabled",
    "q_enabled",
    "p_external",
    "q_external",
    "is_derated",
    "is_test",
    "comm_state_rep",
)


def fill_sample(
    result: em.SampledValue,
    sample: Sample,
    *,
    unit: str,
    now: float,
) -> None:
    """Keep the original source timestamp and declared quality distinct."""
    result.unit = unit
    result.quality = _QUALITY.get(sample.quality, em.DATA_QUALITY_UNSPECIFIED)
    result.valid = sample.valid_at(now)
    if math.isfinite(sample.source_timestamp):
        result.source_timestamp.FromDatetime(datetime.fromtimestamp(sample.source_timestamp, UTC))
    if not result.valid:
        result.invalid_reason = "source_quality_or_age"
    value = sample.value
    if type(value) is bool:
        result.value.bool_value = value
    elif type(value) is int:
        if not -(2**63) <= value < 2**64:
            result.valid = False
            result.invalid_reason = "out_of_range_integer"
        elif value < 0:
            result.value.sint64_value = value
        else:
            result.value.uint64_value = value
    elif type(value) is float and math.isfinite(value):
        result.value.double_value = value
    elif type(value) is str:
        result.value.string_value = value
    else:
        result.valid = False
        result.invalid_reason = "invalid_scalar_value"


def device_state_record(
    state: DeviceState,
    *,
    now: float,
    units: Mapping[tuple[str, str], str],
) -> em.DeviceCycleState:
    """Expose all real samples and separately identified calculated bounds."""
    device = state.definition
    record = em.DeviceCycleState(
        device_id=device.device_id,
        model_id=device.model_id,
        device_type=device.device_type,
        control_authorized_p=state.controllable("p", now),
        control_authorized_q=state.controllable("q", now),
        dispatch_policy_p=device.dispatch_p.value,
        dispatch_policy_q=device.dispatch_q.value,
        owner_p=state.owner_p,
        owner_q=state.owner_q,
        valid_p=state.p_bounds is not None,
        valid_q=state.q_bounds is not None,
    )
    record.state_timestamp.FromDatetime(datetime.fromtimestamp(now, UTC))
    record.diagnostic_codes.extend(state.diagnostics)
    grid = state.signal("is_grid_connected", now)
    record.run_state = (
        ("CONNECTED" if grid.value is True else "DISCONNECTED") if grid is not None else "UNKNOWN"
    )
    comm = state.signal("comm_state_rep", now)
    record.communication_state = (
        "ONLINE"
        if state.online(now)
        else "OFFLINE"
        if comm is not None and (comm.value is False or comm.value == "OFFLINE")
        else "UNKNOWN"
    )
    record.participating_p = (
        record.control_authorized_p and device.dispatch_p.value == "participate"
    )
    record.participating_q = (
        record.control_authorized_q and device.dispatch_q.value == "participate"
    )
    if not record.participating_p:
        record.exclusion_reason_p = state.owner_p
    if not record.participating_q:
        record.exclusion_reason_q = state.owner_q
    for name in _SAMPLE_ROLES:
        sample = state.signals.get(name)
        if sample is not None:
            fill_sample(
                getattr(record, name),
                sample,
                unit=units.get((device.device_id, name), ""),
                now=now,
            )
    for name, value, unit in (
        ("p_phy_min", device.capability.p_physical.lower, "kW"),
        ("p_phy_max", device.capability.p_physical.upper, "kW"),
        ("q_phy_min", device.capability.q_physical.lower, "kvar"),
        ("q_phy_max", device.capability.q_physical.upper, "kvar"),
    ):
        fill_sample(getattr(record, name), Sample(value, now, "GOOD", 1.0), unit=unit, now=now)
    for name, bounds, end, unit in (
        ("p_min", state.p_bounds, "lower", "kW"),
        ("p_max", state.p_bounds, "upper", "kW"),
        ("q_min", state.q_bounds, "lower", "kvar"),
        ("q_max", state.q_bounds, "upper", "kvar"),
    ):
        if bounds is not None:
            fill_sample(
                getattr(record, name),
                Sample(getattr(bounds, end), now, "GOOD", 1.0),
                unit=unit,
                now=now,
            )
    for name, number, unit in (
        ("s_max", device.capability.s_max, "kVA"),
        ("r_p", device.r_p_rated, "kW/s"),
        ("r_q", device.r_q_rated, "kvar/s"),
    ):
        if number is not None:
            fill_sample(
                getattr(record, name),
                Sample(number, now, "GOOD", 1.0),
                unit=unit,
                now=now,
            )
    return record
