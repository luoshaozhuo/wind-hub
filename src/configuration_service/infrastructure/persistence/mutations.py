"""Atomic constrained SQLite resource mutations with global View Hash."""

from __future__ import annotations

import math
import sqlite3
from collections.abc import Callable
from contextlib import closing
from pathlib import Path

from configuration_service.application.use_cases.changes import Change
from configuration_service.domain.services.changes import (
    validate_update,
)
from configuration_service.infrastructure.persistence.domain_policy import (
    check_policy_transition,
    validate_policies,
)
from configuration_service.infrastructure.persistence.energy_runtime import assemble_energy_manager
from configuration_service.infrastructure.persistence.evaluation_runtime import validate_evaluations
from configuration_service.infrastructure.persistence.inventory import validate_infrastructure
from configuration_service.infrastructure.persistence.resources import _quote
from configuration_service.infrastructure.persistence.sink_ownership import validate_sink_ownership
from configuration_service.infrastructure.persistence.view_snapshot import global_config_hash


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
    from configuration_service.infrastructure.persistence.delivery_catalog import catalog
    from configuration_service.infrastructure.persistence.task_revision import validate_bindings

    validate_bindings(db)
    catalog(db, register=db.in_transaction)
    validate_infrastructure(db)
    validate_sink_ownership(db)
    checks = (
        (
            "Collector Task DeviceGroup must exist in its own Farm",
            """
            SELECT t.id FROM task_collector t
            JOIN serv_collector c ON c.id=t.collector_id
            WHERE NOT EXISTS (
                SELECT 1 FROM dev_group_member d
                WHERE d.farm_id=c.farm_id AND d.device_group=t.device_group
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
                   SELECT 1 FROM dev_group_member d
                   WHERE d.farm_id=s.farm_id AND d.device_group=t.device_group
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
            "Delivery must match source Collector binding",
            """SELECT t.id FROM task_delivery t LEFT JOIN task_collector c
               ON c.id=t.collector_task_id AND c.collector_id=t.collector_id
               AND c.device_group=t.device_group WHERE c.id IS NULL LIMIT 1""",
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
            "Commander Task requires a unique device and valid control points in its Farm",
            """
            SELECT t.id FROM task_commander t
            JOIN serv_commander s ON s.id=t.commander_id
            JOIN inst_device d ON d.id=t.device_id
            JOIN dev_model m ON m.id=d.model_id
            WHERE s.farm_id<>d.farm_id
               OR (t.enabled=1 AND (NOT EXISTS(SELECT 1 FROM json_each(t.control_points))
                   OR EXISTS(SELECT 1 FROM task_commander x
                        WHERE x.device_id=t.device_id AND x.enabled=1 AND x.id<>t.id)))
               OR EXISTS(SELECT 1 FROM json_each(t.control_points) j
                    WHERE j.type<>'text' OR j.value NOT IN ('continuous','discrete')
                    OR NOT EXISTS(SELECT 1 FROM pt_member p
                        WHERE p.table_name=m.point_table_name AND p.point_name=j.key))
               OR (SELECT count(*) FROM json_each(t.control_points))<>
                  (SELECT count(DISTINCT key) FROM json_each(t.control_points))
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


def transact(
    database: Path, changes: list[Change], encode: Callable[[list[str], str], bytes]
) -> bytes:
    """在提交前编码回执，序列化失败时 SQLite 连接关闭并回滚。"""
    with closing(sqlite3.connect(database, timeout=5.0)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE")
        previous_policies = validate_policies(db)
        actions = []
        for change in changes:
            table = change.table
            columns, primary = _table_columns(db, table)
            keys, values = change.keys, change.values
            if not (keys.keys() | values.keys()) <= columns:
                raise ValueError("unknown or duplicate mutation field")
            if set(keys) != set(primary):
                raise ValueError("mutation key differs from physical primary key")
            _validate_values(db, table, {**keys, **values})
            where, args = _where(keys)
            existing = db.execute(f"SELECT 1 FROM {_quote(table)} WHERE {where}", args).fetchone()
            if change.action == "MUTATION_CREATE":
                if existing is not None:
                    raise ValueError("resource already exists")
                if any(name in values and values[name] != value for name, value in keys.items()):
                    raise ValueError("CREATE resource key conflicts with record fields")
                values = {**values, **keys}
                if table == "task_collector":
                    from configuration_service.infrastructure.persistence.task_revision import (
                        snapshot,
                    )

                    values["point_snapshot"] = snapshot(db, str(values["model_id"]))
                names = sorted(values)
                columns_sql = ", ".join(_quote(name) for name in names)
                placeholders = ", ".join("?" for _ in names)
                db.execute(
                    f"INSERT INTO {_quote(table)} ({columns_sql}) VALUES ({placeholders})",
                    [values[name] for name in names],
                )
                action = "CREATED"
            elif change.action == "MUTATION_DELETE":
                if existing is None:
                    raise LookupError("resource to delete does not exist")
                if values:
                    raise ValueError("DELETE must not include mutation fields")
                db.execute(f"DELETE FROM {_quote(table)} WHERE {where}", args)
                action = "DELETED"
            elif change.action in ("MUTATION_UPDATE", "MUTATION_SET_ENABLED"):
                validate_update(
                    existing is not None,
                    change.action == "MUTATION_SET_ENABLED",
                    columns,
                    primary,
                    values,
                )
                names = sorted(values)
                assignments = ", ".join(f"{_quote(name)}=?" for name in names)
                db.execute(
                    f"UPDATE {_quote(table)} SET {assignments} WHERE {where}",
                    [values[name] for name in names] + args,
                )
                action = "UPDATED"
            else:
                raise ValueError("unsupported resource mutation action")
            actions.append(action)
        _validate_point_identity(db)
        _validate_cross_resource_contracts(db)
        validate_energy_configs(db)
        check_policy_transition(previous_policies, validate_policies(db))
        response = encode(actions, global_config_hash(db))
        db.commit()
    return response


def validate_energy_configs(db: sqlite3.Connection) -> None:
    """写入、启动与恢复共用能量管理和评价配置校验。"""
    validate_evaluations(db)
    for (energy_service_id,) in db.execute("SELECT id FROM serv_energy_manager"):
        assemble_energy_manager(db, energy_service_id)
