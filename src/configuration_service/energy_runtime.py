"""Assemble the EnergyManager typed DTO from the five authoritative Views.

This belongs to Configuration, not the EnergyManager runtime process. Every
read executes inside the caller's SQLite snapshot; invalid references fail
closed without materializing any partial configuration.
"""

from __future__ import annotations

import math
import sqlite3

from google.protobuf.message import DecodeError, Message

from contracts import energy_manager_config_pb2 as config_pb
from contracts import energy_manager_pb2 as energy_pb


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
    return energy_pb.ControlMode.Name(mode).removeprefix("CONTROL_MODE_")


def _channel_key(channel: int) -> str:
    if channel == energy_pb.CONTROL_CHANNEL_UNSPECIFIED:
        raise ValueError("EnergyManager control channel is unspecified")
    return energy_pb.ControlChannel.Name(channel).removeprefix("CONTROL_CHANNEL_")


def _direction_key(direction: int) -> str:
    if direction == config_pb.ENERGY_DIRECTION_UNSPECIFIED:
        raise ValueError("EnergyManager allocation direction is unspecified")
    return config_pb.EnergyDirection.Name(direction).removeprefix("ENERGY_DIRECTION_")


def _positive(value: float, what: str) -> None:
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"invalid positive EnergyManager {what}")


def assemble_energy_manager(
    db: sqlite3.Connection, service_id: str
) -> config_pb.EnergyManagerRuntimeConfig:
    """Build one type-safe, referenced and farm-scoped EnergyManager snapshot."""
    service = _one(
        db, "SELECT * FROM serv_energy_manager_view WHERE id=?", service_id
    )
    farm_id = str(service["farm_id"])
    result = config_pb.EnergyManagerRuntimeConfig(
        service_id=service_id,
        farm_id=farm_id,
        enabled=bool(service["enabled"]) and bool(service["farm_enabled"]),
    )
    opts = result.service
    for field in ("bind_host", "redis_endpoint", "commander_endpoint"):
        value = service[field]
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"missing EnergyManager Service field: {field}")
        setattr(opts, field, value)
    opts.port = int(service["port"])
    if not 1 <= opts.port <= 65535:
        raise ValueError("invalid EnergyManager gRPC port")
    for field in ("t_config_rpc_s", "t_send_s", "t_rpc_s", "t_query_s", "t_state_s"):
        value = float(service[field])
        _positive(value, field)
        setattr(opts, field, value)
    for field in ("batch_size", "stream_buffer_size", "max_subscriptions"):
        value = int(service[field])
        if value <= 0:
            raise ValueError(f"invalid EnergyManager capacity: {field}")
        setattr(opts, field, value)
    _decode(opts.startup_control_policy, service["startup_control_policy"], "startup policy")

    mode_names: set[str] = set()
    for row in _rows(
        db,
        "SELECT * FROM serv_energy_manager_mode_view "
        "WHERE service_id=? ORDER BY control_mode",
        service_id,
    ):
        item = result.control_modes.add()
        _decode(item, row["options"], "control mode")
        name = _mode_key(item.mode)
        if name != row["control_mode"] or name in mode_names:
            raise ValueError("EnergyManager mode key differs from typed payload")
        if item.channel == energy_pb.CONTROL_CHANNEL_UNSPECIFIED:
            raise ValueError("EnergyManager mode channel is unspecified")
        if item.enabled:
            _positive(item.cycle_s, "mode cycle")
            _positive(item.input_validity_s, "input validity")
            _positive(item.target_max_age_s, "target age")
        mode_names.add(name)
    if result.enabled and not mode_names:
        raise ValueError("enabled EnergyManager requires configured control modes")

    policies: set[tuple[str, str, str]] = set()
    for row in _rows(
        db,
        "SELECT * FROM serv_energy_manager_policy_view "
        "WHERE service_id=? ORDER BY control_mode,channel,direction",
        service_id,
    ):
        item = result.allocation_policies.add()
        _decode(item, row["options"], "allocation policy")
        mode, channel, direction = (
            _mode_key(item.control_mode),
            _channel_key(item.channel),
            _direction_key(item.direction),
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
        _positive(item.cycle_s, "allocation cycle")
        policies.add(key)

    devices: dict[str, sqlite3.Row] = {}
    for row in _rows(
        db,
        "SELECT * FROM serv_energy_manager_device_view "
        "WHERE service_id=? ORDER BY device_id",
        service_id,
    ):
        item = result.device_bindings.add()
        _decode(item, row["options"], "device binding")
        ident = str(row["device_id"])
        if ident in devices or ident != item.device_id:
            raise ValueError("EnergyManager device binding identity mismatch")
        device = _one(db, "SELECT * FROM inst_device_view WHERE id=?", ident)
        if (
            device["farm_id"] != farm_id
            or item.farm_id != farm_id
            or item.model_id != device["model_id"]
        ):
            raise ValueError("EnergyManager device/model crosses the Service Farm")
        devices[ident] = device

    bindings: set[tuple[str, str, str, str]] = set()
    for row in _rows(
        db,
        "SELECT * FROM serv_energy_manager_point_view "
        "WHERE service_id=? ORDER BY id",
        service_id,
    ):
        item = result.point_bindings.add()
        _decode(item, row["options"], "point binding")
        ident = str(row["device_id"] or "")
        scope = str(row["scope"])
        if (
            item.scope != scope
            or item.device_id != ident
            or item.point_role != row["point_role"]
        ):
            raise ValueError("EnergyManager point identity differs from typed payload")
        if scope == "DEVICE" and ident not in devices:
            raise ValueError("EnergyManager point references an unbound device")
        if scope == "FARM" and ident:
            raise ValueError("Farm-level EnergyManager point has a device")
        if item.valid_for_s:
            _positive(item.valid_for_s, "point freshness")
        key = (scope, ident, item.point_role, str(row["channel"]))
        if key in bindings:
            raise ValueError("duplicate EnergyManager point role binding")
        bindings.add(key)
        if item.business_point_id:
            point = _one(
                db,
                "SELECT dtype,unit FROM pt_business_point WHERE name=?",
                item.business_point_id,
            )
            if item.data_type != point["dtype"] or item.unit != point["unit"]:
                raise ValueError("EnergyManager point type or unit mismatch")
            if scope == "DEVICE":
                dev = devices[ident]
                point_row = db.execute(
                    "SELECT 1 FROM pt_table_view WHERE table_name=? "
                    "AND business_point_name=? LIMIT 1",
                    (dev["point_table_name"], item.business_point_id),
                ).fetchone()
                if point_row is None:
                    raise ValueError("EnergyManager point not present in device PointTable")
    return result
