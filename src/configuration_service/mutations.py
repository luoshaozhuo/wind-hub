"""Atomic constrained SQLite resource mutations with global View Hash."""

from __future__ import annotations

import hashlib
import math
import sqlite3
from collections import OrderedDict
from collections.abc import Iterable
from contextlib import closing
from pathlib import Path

from configuration_service.domain_policy import check_policy_transition, validate_policies
from configuration_service.energy_runtime import assemble_energy_manager
from configuration_service.evaluation_runtime import validate_evaluations
from configuration_service.infrastructure import validate_infrastructure
from configuration_service.resources import _quote, _source_table
from configuration_service.sink_ownership import validate_sink_ownership
from configuration_service.view_snapshot import global_config_hash
from contracts import common_pb2
from contracts import configuration_pb2 as pb

_PROTECTED = frozenset(
    {
        "meta_db_version",
        "serv_configuration",
    }
)
_MAX_REQUEST_MUTATIONS = 128
_MAX_REPLAY_CACHE = 1024


def _decode(value: common_pb2.ScalarValue) -> object:
    kind = value.WhichOneof("kind")
    if kind is None:
        return None  # Unset ScalarValue represents SQL NULL.
    return getattr(value, kind)


def _fields(
    fields: Iterable[pb.ScalarField],
    columns: set[str],
) -> dict[str, object]:
    result: dict[str, object] = {}
    for field in fields:
        if field.column not in columns or field.column in result:
            raise ValueError("unknown or duplicate mutation field")
        result[field.column] = _decode(field.value)
    return result


def _table_columns(db: sqlite3.Connection, table: str) -> tuple[set[str], list[str]]:
    info = list(db.execute(f"PRAGMA table_info({_quote(table)})"))
    if not info:
        raise ValueError("resource table is missing")
    primary = [item["name"] for item in sorted(info, key=lambda row: row["pk"]) if item["pk"] > 0]
    return {item["name"] for item in info}, primary


def _validate_values(db: sqlite3.Connection, table: str, values: dict[str, object]) -> None:
    definitions = {row["name"]: row for row in db.execute(f"PRAGMA table_info({_quote(table)})")}
    for column, value in values.items():
        definition = definitions[column]
        if value is None:
            if definition["notnull"] or definition["pk"]:
                raise ValueError(f"{column} is non-nullable")
            continue
        declared = definition["type"].upper()
        if declared == "INTEGER" and (type(value) is not int and type(value) is not bool):
            raise ValueError(f"{column} requires SQLite INTEGER")
        if declared == "REAL" and (
            type(value) not in (float, int)
            or not isinstance(value, float | int)
            or not math.isfinite(value)
        ):
            raise ValueError(f"{column} requires a finite SQLite REAL")
        if declared == "TEXT" and not isinstance(value, str):
            raise ValueError(f"{column} requires SQLite TEXT")
        if declared == "BLOB" and not isinstance(value, bytes):
            raise ValueError(f"{column} requires SQLite BLOB")
        if declared == "INTEGER" and type(value) is int and not -(2**63) <= value < 2**63:
            raise ValueError(f"{column} exceeds SQLite INTEGER width")


def _where(keys: dict[str, object]) -> tuple[str, list[object]]:
    return " AND ".join(f"{_quote(name)}=?" for name in sorted(keys)), [
        keys[name] for name in sorted(keys)
    ]


def _validate_point_identity(db: sqlite3.Connection) -> None:
    conflict = db.execute(
        """SELECT m.table_name,p.business_point_name
           FROM pt_member m
           JOIN pt_point p ON p.name=m.point_name AND p.set_id=m.point_set_id
           GROUP BY m.table_name,p.business_point_name
           HAVING COUNT(*)>1 LIMIT 1"""
    ).fetchone()
    if conflict is not None:
        raise ValueError("multiple protocol points map to one business point in a PointTable")


def _validate_cross_resource_contracts(db: sqlite3.Connection) -> None:
    """Reject resource graphs that satisfy FKs but violate service boundaries."""
    validate_infrastructure(db)
    validate_sink_ownership(db)
    checks = (
        (
            "Collector Task DeviceGroup must exist in its own Farm",
            """
            SELECT t.id FROM task_collector t
            JOIN serv_collector c ON c.id=t.collector_id
            WHERE NOT EXISTS (
                SELECT 1 FROM inst_device d
                WHERE d.farm_id=c.farm_id AND d."group"=t.device_group
            ) LIMIT 1
            """,
        ),
        (
            "Delivery Collector, Sink, Broker, and DeviceGroup must share Farm",
            """
            SELECT t.id FROM task_delivery t
            JOIN serv_collector c ON c.id=t.collector_id
            JOIN serv_sink s ON s.id=t.sink_service_id
            WHERE s.farm_id<>c.farm_id OR s.broker_id<>c.broker_id
               OR NOT EXISTS (
                   SELECT 1 FROM inst_device d
                   WHERE d.farm_id=s.farm_id AND d."group"=t.device_group
               )
            LIMIT 1
            """,
        ),
        (
            "Delivery must reference a Collector Task for the selected device group",
            """
            SELECT t.id FROM task_delivery t
            WHERE NOT EXISTS (
                SELECT 1 FROM task_collector c
                WHERE c.collector_id=t.collector_id AND c.device_group=t.device_group
            )
            LIMIT 1
            """,
        ),
        (
            "Gateway Sink target must belong to the same Farm as its Delivery",
            """
            SELECT t.id FROM task_delivery t
            JOIN serv_sink s ON s.id=t.sink_service_id
            JOIN inst_sink i ON i.id=t.sink_id
            JOIN inst_sink_ext_gateway e ON e.sink_id=i.id
            LEFT JOIN task_gateway gt ON gt.id=e.gateway_id
            LEFT JOIN serv_gateway g ON g.id=gt.gateway_id
            WHERE gt.id IS NULL OR g.id IS NULL OR s.farm_id<>g.farm_id LIMIT 1
            """,
        ),
        (
            "Delivery mode must match source Collector mode",
            """
            SELECT t.id FROM task_delivery t
            JOIN serv_collector c ON c.id=t.collector_id
            WHERE t.delivery_mode<>c.delivery_mode LIMIT 1
            """,
        ),
        (
            "Gateway Task device must belong to its Gateway Farm",
            """
            SELECT t.id FROM task_gateway t
            JOIN serv_gateway s ON s.id=t.gateway_id
            JOIN inst_device d ON d.id=t.device_id
            WHERE d.farm_id<>s.farm_id LIMIT 1
            """,
        ),
        (
            "Commander Task and routed Gateway must control same Farm/device",
            """
            SELECT t.id FROM task_commander t
            JOIN serv_commander s ON s.id=t.commander_id
            JOIN inst_device d ON d.id=t.device_id
            JOIN task_gateway g ON g.id=t.gateway_task_id
            JOIN serv_gateway gs ON gs.id=g.gateway_id
            WHERE s.farm_id<>d.farm_id OR s.farm_id<>gs.farm_id
               OR t.device_id<>g.device_id
            LIMIT 1
            """,
        ),
        (
            "Device protocol must match model point table protocol",
            """
            SELECT d.id FROM inst_device d
            JOIN dev_model m ON m.id=d.model_id
            JOIN pt_table pt ON pt.name=m.point_table_name
            WHERE d.protocol<>pt.protocol LIMIT 1
            """,
        ),
        (
            "Protocol point must match its point table protocol",
            """
            SELECT m.table_name FROM pt_member m
            JOIN pt_table t ON t.name=m.table_name
            JOIN pt_point p ON p.name=m.point_name AND p.set_id=m.point_set_id
            WHERE p.protocol<>t.protocol LIMIT 1
            """,
        ),
    )
    for message, sql in checks:
        if db.execute(sql).fetchone() is not None:
            raise ValueError(message)

    invalid_delivery = db.execute(
        """SELECT t.id FROM task_delivery t
           JOIN inst_sink s ON s.id=t.sink_id
           WHERE (t.delivery_mode='reliable' AND s.target_type<>'kafka')
              OR (t.delivery_mode='realtime' AND s.target_type='kafka')
           LIMIT 1"""
    ).fetchone()
    if invalid_delivery is not None:
        raise ValueError("Delivery mode and Sink target protocol type are incompatible")

    device_extensions = {
        "ads": "inst_dev_ext_ads",
        "iec104": "inst_dev_ext_iec104",
        "modbus": "inst_dev_ext_modbus",
    }
    for device_id, protocol in db.execute("SELECT id,protocol FROM inst_device"):
        required = device_extensions.get(protocol)
        if required is None:
            raise ValueError("Device protocol is not supported")
        for table in device_extensions.values():
            present = (
                db.execute(
                    f'SELECT 1 FROM "{table}" WHERE device_id=?',
                    (device_id,),
                ).fetchone()
                is not None
            )
            if present != (table == required):
                raise ValueError("Device protocol extension does not match device protocol")

    extensions = {
        "kafka": "inst_sink_ext_kafka",
        "redis": "inst_sink_ext_redis",
        "gateway": "inst_sink_ext_gateway",
        "modbus_tcp": "inst_sink_ext_modbus",
    }
    for item in db.execute("SELECT id,target_type FROM inst_sink"):
        target_id, target_type = item
        matching = extensions.get(target_type)
        if matching is None:
            raise ValueError("unknown Sink target type")
        for table in extensions.values():
            present = (
                db.execute(
                    f'SELECT 1 FROM "{table}" WHERE sink_id=?',
                    (target_id,),
                ).fetchone()
                is not None
            )
            if present != (table == matching):
                raise ValueError("Sink target protocol extension does not match TargetType")


class ConfigurationWriter:
    """One writer transaction per UpdateResources request.

    The in-process replay cache is only an optimization. Durable replay after
    process restart requires adding an operation ledger to the frozen SQLite
    schema; this implementation does not claim that stronger guarantee.
    """

    def __init__(self, database: Path) -> None:
        self._database = database
        self._replays: OrderedDict[str, tuple[str, bytes]] = OrderedDict()

    def invalidate_after_restore(self) -> None:
        self._replays.clear()

    def update(self, request: pb.UpdateResourcesRequest) -> pb.UpdateResourcesResponse:
        if not request.request_id or len(request.request_id.encode("utf-8")) > 256:
            raise ValueError("request_id must contain 1..256 UTF-8 bytes")
        if not 1 <= len(request.mutations) <= _MAX_REQUEST_MUTATIONS:
            raise ValueError("UpdateResources requires 1..128 mutations")
        digest = hashlib.sha256(request.SerializeToString(deterministic=True)).hexdigest()
        previous = self._replays.get(request.request_id)
        if previous is not None:
            if previous[0] != digest:
                raise ValueError("request_id reused with different mutation payload")
            self._replays.move_to_end(request.request_id)
            return pb.UpdateResourcesResponse.FromString(previous[1])

        with closing(sqlite3.connect(self._database, timeout=5.0)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            previous_policies = validate_policies(db)
            reply = pb.UpdateResourcesResponse()
            for mutation in request.mutations:
                table = _source_table(mutation.key.type)
                if table in _PROTECTED:
                    raise PermissionError(f"resource {table} is protected")
                if mutation.record.type not in (0, mutation.key.type):
                    raise ValueError("mutation record type does not match key type")
                columns, primary = _table_columns(db, table)
                keys = _fields(mutation.key.key_fields, columns)
                if set(keys) != set(primary):
                    raise ValueError("mutation key differs from physical primary key")
                values = _fields(mutation.record.fields, columns)
                _validate_values(db, table, {**keys, **values})
                where, args = _where(keys)
                existing = db.execute(
                    f"SELECT 1 FROM {_quote(table)} WHERE {where}", args
                ).fetchone()
                if mutation.action == pb.MUTATION_CREATE:
                    if existing is not None:
                        raise ValueError("resource already exists")
                    if any(
                        name in values and values[name] != value for name, value in keys.items()
                    ):
                        raise ValueError("CREATE resource key conflicts with record fields")
                    values = {**values, **keys}
                    names = sorted(values)
                    columns_sql = ", ".join(_quote(name) for name in names)
                    placeholders = ", ".join("?" for _ in names)
                    db.execute(
                        f"INSERT INTO {_quote(table)} ({columns_sql}) VALUES ({placeholders})",
                        [values[name] for name in names],
                    )
                    action = "CREATED"
                elif mutation.action == pb.MUTATION_DELETE:
                    if existing is None:
                        raise LookupError("resource to delete does not exist")
                    if values:
                        raise ValueError("DELETE must not include mutation fields")
                    db.execute(f"DELETE FROM {_quote(table)} WHERE {where}", args)
                    action = "DELETED"
                elif mutation.action in (pb.MUTATION_UPDATE, pb.MUTATION_SET_ENABLED):
                    if existing is None:
                        raise LookupError("resource to modify does not exist")
                    if mutation.action == pb.MUTATION_SET_ENABLED:
                        if "enabled" not in columns or set(values) != {"enabled"}:
                            raise ValueError("SET_ENABLED requires only an enabled field")
                        if type(values["enabled"]) is not bool:
                            raise ValueError("enabled must use ScalarValue.bool_value")
                    if not values or any(name in primary for name in values):
                        raise ValueError("UPDATE needs mutable non-key fields")
                    names = sorted(values)
                    assignments = ", ".join(f"{_quote(name)}=?" for name in names)
                    db.execute(
                        f"UPDATE {_quote(table)} SET {assignments} WHERE {where}",
                        [values[name] for name in names] + args,
                    )
                    action = "UPDATED"
                else:
                    raise ValueError("unsupported resource mutation action")
                entry = reply.results.add(result=action)
                entry.key.CopyFrom(mutation.key)
            _validate_point_identity(db)
            _validate_cross_resource_contracts(db)
            validate_energy_configs(db)
            check_policy_transition(previous_policies, validate_policies(db))
            reply.config_hash = global_config_hash(db)
            db.commit()
        self._replays[request.request_id] = (digest, reply.SerializeToString(deterministic=True))
        self._replays.move_to_end(request.request_id)
        if len(self._replays) > _MAX_REPLAY_CACHE:
            self._replays.popitem(last=False)
        return reply


def validate_energy_configs(db: sqlite3.Connection) -> None:
    """写入、启动与恢复共用能量管理和评价配置校验。"""
    validate_evaluations(db)
    for (energy_service_id,) in db.execute("SELECT id FROM serv_energy_manager"):
        assemble_energy_manager(db, energy_service_id)
