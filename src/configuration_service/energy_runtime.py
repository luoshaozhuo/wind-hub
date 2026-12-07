"""Assemble the EnergyManager typed DTO from the five authoritative Views.

This belongs to Configuration, not the EnergyManager runtime process. Every
read executes inside the caller's SQLite snapshot; invalid references fail
closed without materializing any partial configuration.
"""

from __future__ import annotations

import math
import sqlite3
from typing import cast

from google.protobuf.message import DecodeError, Message

from contracts import energy_manager_config_pb2 as config_pb
from contracts import energy_manager_pb2 as energy_pb

_VALID_TRIGGERS = frozenset(
    {
        config_pb.ENERGY_ALLOCATION_EVENT_TARGET_UPDATED,
        config_pb.ENERGY_ALLOCATION_EVENT_CAPABILITY_CHANGED,
        config_pb.ENERGY_ALLOCATION_EVENT_PERMISSION_CHANGED,
        config_pb.ENERGY_ALLOCATION_EVENT_MODE_CHANGED,
        config_pb.ENERGY_ALLOCATION_EVENT_CONFIG_APPLIED,
    }
)
_MANDATORY_TRIGGERS = frozenset({config_pb.ENERGY_ALLOCATION_EVENT_PERMISSION_CHANGED})


def _rows(db: sqlite3.Connection, sql: str, *args: object) -> list[sqlite3.Row]:
    return list(db.execute(sql, args))


def _one(db: sqlite3.Connection, sql: str, *args: object) -> sqlite3.Row:
    rows = _rows(db, sql, *args)
    if len(rows) != 1:
        raise ValueError("EnergyManager configuration must resolve exactly one resource")
    return rows[0]


def _decode(message: Message, payload: bytes, what: str) -> None:
    try:
        message.ParseFromString(payload)
    except DecodeError as exc:
        raise ValueError(f"invalid EnergyManager typed {what}") from exc


def _mode_key(mode: int) -> str:
    if mode == energy_pb.CONTROL_MODE_UNSPECIFIED:
        raise ValueError("EnergyManager control mode is unspecified")
    name = energy_pb.ControlMode.Name(cast("energy_pb.ControlMode.ValueType", mode))
    return name.removeprefix("CONTROL_MODE_")


def _channel_key(channel: int) -> str:
    if channel == energy_pb.CONTROL_CHANNEL_UNSPECIFIED:
        raise ValueError("EnergyManager control channel is unspecified")
    name = energy_pb.ControlChannel.Name(cast("energy_pb.ControlChannel.ValueType", channel))
    return name.removeprefix("CONTROL_CHANNEL_")


def _direction_key(direction: int) -> str:
    if direction == config_pb.ENERGY_DIRECTION_UNSPECIFIED:
        raise ValueError("EnergyManager allocation direction is unspecified")
    name = config_pb.EnergyDirection.Name(cast("config_pb.EnergyDirection.ValueType", direction))
    return name.removeprefix("ENERGY_DIRECTION_")


def _positive(value: float, what: str) -> None:
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"invalid positive EnergyManager {what}")


def assemble_energy_manager(
    db: sqlite3.Connection, service_id: str
) -> config_pb.EnergyManagerRuntimeConfig:
    """Build one type-safe, referenced and farm-scoped EnergyManager snapshot."""
    service = _one(db, "SELECT * FROM serv_energy_manager_view WHERE id=?", service_id)
    farm_id = str(service["farm_id"])
    result = config_pb.EnergyManagerRuntimeConfig(
        service_id=service_id,
        farm_id=farm_id,
        enabled=bool(service["enabled"]) and bool(service["farm_enabled"]),
    )
    service_options = result.service
    for field in ("bind_host", "redis_endpoint", "commander_endpoint"):
        value = service[field]
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"missing EnergyManager Service field: {field}")
        setattr(service_options, field, value)
    service_options.port = int(service["port"])
    if not 1 <= service_options.port <= 65535:
        raise ValueError("invalid EnergyManager gRPC port")
    for field in ("t_config_rpc_s", "t_send_s", "t_rpc_s", "t_query_s", "t_state_s"):
        value = float(service[field])
        _positive(value, field)
        setattr(service_options, field, value)
    for field in ("batch_size", "stream_buffer_size", "max_subscriptions"):
        value = int(service[field])
        if value <= 0:
            raise ValueError(f"invalid EnergyManager capacity: {field}")
        setattr(service_options, field, value)
    _decode(
        service_options.startup_control_policy,
        service["startup_control_policy"],
        "startup policy",
    )

    mode_names: set[str] = set()
    for row in _rows(
        db,
        "SELECT * FROM serv_energy_manager_mode_view " "WHERE service_id=? ORDER BY control_mode",
        service_id,
    ):
        mode_option = result.control_modes.add()
        _decode(mode_option, row["options"], "control mode")
        name = _mode_key(mode_option.mode)
        if name != row["control_mode"] or name in mode_names:
            raise ValueError("EnergyManager mode key differs from typed payload")
        if mode_option.channel == energy_pb.CONTROL_CHANNEL_UNSPECIFIED:
            raise ValueError("EnergyManager mode channel is unspecified")
        if mode_option.enabled:
            _positive(mode_option.cycle_s, "mode cycle")
            _positive(mode_option.input_validity_s, "input validity")
            _positive(mode_option.target_max_age_s, "target age")
            if mode_option.target_source == config_pb.ENERGY_TARGET_SOURCE_UNSPECIFIED:
                raise ValueError("EnergyManager mode target source is unspecified")
            if mode_option.control_law == config_pb.ENERGY_CONTROL_LAW_UNSPECIFIED:
                raise ValueError("EnergyManager mode control law is unspecified")
        mode_names.add(name)
    if result.enabled and not mode_names:
        raise ValueError("enabled EnergyManager requires configured control modes")

    policies: set[tuple[str, str, str]] = set()
    policy_cycles: dict[tuple[str, str], float] = {}
    for row in _rows(
        db,
        "SELECT * FROM serv_energy_manager_policy_view "
        "WHERE service_id=? ORDER BY control_mode,channel,direction",
        service_id,
    ):
        policy = result.allocation_policies.add()
        _decode(policy, row["options"], "allocation policy")
        mode, channel, direction = (
            _mode_key(policy.control_mode),
            _channel_key(policy.channel),
            _direction_key(policy.direction),
        )
        key = (mode, channel, direction)
        if (
            mode != row["control_mode"]
            or channel != row["channel"]
            or direction != row["direction"]
            or key in policies
            or mode not in mode_names
        ):
            raise ValueError("EnergyManager policy keys or references are invalid")
        if policy.strategy == config_pb.ENERGY_ALLOCATION_STRATEGY_UNSPECIFIED:
            raise ValueError("EnergyManager allocation strategy is unspecified")
        _positive(policy.cycle_s, "allocation cycle")
        pair = (mode, channel)
        known_cycle = policy_cycles.get(pair)
        if known_cycle is not None and known_cycle != policy.cycle_s:
            raise ValueError("up and down EnergyManager cycles differ on one channel")
        policy_cycles[pair] = policy.cycle_s
        triggers = list(policy.event_triggers)
        if len(triggers) != len(set(triggers)):
            raise ValueError("duplicate EnergyManager allocation event triggers")
        if any(trigger not in _VALID_TRIGGERS for trigger in triggers):
            raise ValueError("undeclared EnergyManager allocation event trigger")
        if not _MANDATORY_TRIGGERS.issubset(triggers):
            raise ValueError("mandatory EnergyManager safety trigger is disabled")
        policies.add(key)

    devices: dict[str, sqlite3.Row] = {}
    for row in _rows(
        db,
        "SELECT * FROM serv_energy_manager_device_view " "WHERE service_id=? ORDER BY device_id",
        service_id,
    ):
        binding = result.device_bindings.add()
        _decode(binding, row["options"], "device binding")
        ident = str(row["device_id"])
        if ident in devices or ident != binding.device_id:
            raise ValueError("EnergyManager device binding identity mismatch")
        device = _one(db, "SELECT * FROM inst_device_view WHERE id=?", ident)
        if (
            device["farm_id"] != farm_id
            or binding.farm_id != farm_id
            or binding.model_id != device["model_id"]
        ):
            raise ValueError("EnergyManager device/model crosses the Service Farm")
        devices[ident] = device

    bindings: set[tuple[str, str, str, str]] = set()
    for row in _rows(
        db,
        "SELECT * FROM serv_energy_manager_point_view " "WHERE service_id=? ORDER BY id",
        service_id,
    ):
        point = result.point_bindings.add()
        _decode(point, row["options"], "point binding")
        ident = str(row["device_id"] or "")
        scope = str(row["scope"])
        if (
            point.scope != scope
            or point.device_id != ident
            or point.point_role != row["point_role"]
        ):
            raise ValueError("EnergyManager point identity differs from typed payload")
        if scope == "DEVICE" and ident not in devices:
            raise ValueError("EnergyManager point references an unbound device")
        if scope == "FARM" and ident:
            raise ValueError("Farm-level EnergyManager point has a device")
        if point.valid_for_s:
            _positive(point.valid_for_s, "point freshness")
        binding_key = (scope, ident, point.point_role, str(row["channel"]))
        if binding_key in bindings:
            raise ValueError("duplicate EnergyManager point role binding")
        bindings.add(binding_key)
        if point.business_point_id:
            business_point = _one(
                db,
                "SELECT dtype,unit FROM pt_business_point WHERE name=?",
                point.business_point_id,
            )
            if point.data_type != business_point["dtype"] or point.unit != business_point["unit"]:
                raise ValueError("EnergyManager point type or unit mismatch")
            if scope == "DEVICE":
                dev = devices[ident]
                point_row = db.execute(
                    "SELECT 1 FROM pt_table_view WHERE table_name=? "
                    "AND business_point_name=? LIMIT 1",
                    (dev["point_table_name"], point.business_point_id),
                ).fetchone()
                if point_row is None:
                    raise ValueError("EnergyManager point not present in device PointTable")
    return result
