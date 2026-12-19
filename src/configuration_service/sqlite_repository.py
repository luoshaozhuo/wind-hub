"""Consistent, typed runtime configuration assembled from the current SQLite database.

The database is a single source of truth. The reader neither creates tables
nor reads service YAML, previous revisions, or local snapshots.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

from google.protobuf.internal.containers import RepeatedCompositeFieldContainer

from configuration_service.domain_policy import runtime_policies
from configuration_service.energy_runtime import assemble_energy_manager
from configuration_service.evaluation_runtime import assemble_evaluator
from configuration_service.infrastructure import validate_infrastructure
from configuration_service.sink_ownership import validate_sink_ownership
from configuration_service.view_snapshot import global_config_hash
from contracts import configuration_pb2 as pb

_SERVICE_TABLES = {
    pb.SERVICE_ENERGY_EVALUATOR: ("serv_energy_evaluator", "energy_evaluator"),
    pb.SERVICE_COLLECTOR: ("serv_collector", "collector"),
    pb.SERVICE_SINK: ("serv_sink", "sink"),
    pb.SERVICE_STORAGE: ("serv_storage", "storage"),
    pb.SERVICE_COMMANDER: ("serv_commander", "commander"),
    pb.SERVICE_GATEWAY: ("serv_gateway", "gateway"),
    pb.SERVICE_DATA_GENERATOR: ("serv_data_generator", "data_generator"),
    pb.SERVICE_ENERGY_MANAGER: ("serv_energy_manager", "energy_manager"),
}
_TASK_TABLES = {
    pb.SERVICE_COLLECTOR: ("task_collector", "collector_id"),
    pb.SERVICE_SINK: ("task_delivery", "sink_service_id"),
    pb.SERVICE_COMMANDER: ("task_commander", "commander_id"),
    pb.SERVICE_GATEWAY: ("task_gateway", "gateway_id"),
    pb.SERVICE_DATA_GENERATOR: ("task_data_generator", "generator_id"),
}
_POINT_EXTENSION_TABLES = {
    "ads": "pt_point_ext_ads",
    "iec104": "pt_point_ext_iec104",
    "modbus": "pt_point_ext_modbus",
}
_SINK_EXTENSION_TABLES = {
    "gateway": "inst_sink_ext_gateway",
    "kafka": "inst_sink_ext_kafka",
    "modbus_tcp": "inst_sink_ext_modbus",
    "redis": "inst_sink_ext_redis",
}


def _one(db: sqlite3.Connection, sql: str, *args: object) -> sqlite3.Row:
    value: sqlite3.Row | None = db.execute(sql, args).fetchone()
    if value is None:
        raise LookupError("missing required configuration resource")
    return value


def _rows(db: sqlite3.Connection, sql: str, *args: object) -> list[sqlite3.Row]:
    return list(db.execute(sql, args))


def _scalar(target: pb.ScalarField, column: str, value: object) -> None:
    target.column = column
    if isinstance(value, bool):
        target.value.bool_value = value
    elif isinstance(value, int):
        if value < 0:
            target.value.sint64_value = value
        else:
            target.value.uint64_value = value
    elif isinstance(value, float):
        target.value.double_value = value
    elif isinstance(value, str):
        target.value.string_value = value
    elif isinstance(value, bytes):
        target.value.bytes_value = value
    else:
        raise TypeError(f"unsupported SQLite value for {column}")


def _parameters(target: pb.ResourceRecord, table: str, row: sqlite3.Row) -> None:
    target.type = pb.ResourceType.Value("RESOURCE_" + table.upper())
    for key in sorted(row.keys()):
        if row[key] is not None:
            _scalar(target.fields.add(), key, row[key])


def _base(target: pb.RuntimeServiceBase, row: sqlite3.Row) -> None:
    target.service_id = row["id"]
    target.hostname = row["hostname"]
    target.bind_host = row["bind_host"]
    target.port = row["port"]
    target.enabled = bool(row["enabled"])
    columns = row.keys()
    if "farm_id" in columns:
        target.farm_id = row["farm_id"]


def _farm(db: sqlite3.Connection, farm_id: str, target: pb.RuntimeFarm) -> None:
    row = _one(db, "SELECT id, enabled FROM dev_farm WHERE id=?", farm_id)
    target.farm_id = row["id"]
    target.enabled = bool(row["enabled"])


def _device(db: sqlite3.Connection, row: sqlite3.Row, target: pb.RuntimeDevice) -> None:
    target.device_id = row["id"]
    target.farm_id = row["farm_id"]
    target.group = row["group"]
    target.model_id = row["model_id"]
    target.protocol = row["protocol"]
    target.ip = row["ip"]
    target.port = row["port"]
    target.enabled = bool(row["enabled"])
    model = _one(db, "SELECT * FROM dev_model WHERE id=?", target.model_id)
    target.device_type = model["device_type"]
    target.point_table_name = model["point_table_name"]
    extension = {
        "ads": "inst_dev_ext_ads",
        "iec104": "inst_dev_ext_iec104",
        "modbus": "inst_dev_ext_modbus",
    }.get(target.protocol)
    if extension is None:
        raise ValueError("unsupported device protocol")
    detail = _one(db, f'SELECT * FROM "{extension}" WHERE device_id=?', target.device_id)
    for column in sorted(detail.keys()):
        if column != "device_id" and detail[column] is not None:
            _scalar(target.protocol_parameters.add(), column, detail[column])


def _point_tables(
    db: sqlite3.Connection,
    devices: list[sqlite3.Row],
    target: RepeatedCompositeFieldContainer[pb.RuntimePointTable],
) -> None:
    models = {}
    for device in devices:
        model = _one(db, "SELECT * FROM dev_model WHERE id=?", device["model_id"])
        table_name = model["point_table_name"]
        table = _one(db, "SELECT * FROM pt_table WHERE name=?", table_name)
        if device["protocol"] != table["protocol"]:
            raise ValueError("device protocol does not match its point table")
        models[table_name] = table
    for name in sorted(models):
        table = models[name]
        result = target.add()
        result.table_name = name
        result.protocol = table["protocol"]
        points = _rows(
            db,
            """SELECT p.*, b.dtype AS business_dtype, b.unit AS business_unit,
                      ru.quantity AS raw_quantity, ru.symbol AS raw_unit_symbol,
                      ru.scale_to_base AS raw_scale_to_base,
                      ru.offset_to_base AS raw_offset_to_base,
                      bu.quantity AS business_quantity, bu.symbol AS business_unit_symbol,
                      bu.scale_to_base AS business_scale_to_base,
                      bu.offset_to_base AS business_offset_to_base
               FROM pt_member m
               JOIN pt_point p ON p.name=m.point_name AND p.set_id=m.point_set_id
               JOIN pt_business_point b ON b.name=p.business_point_name
               JOIN meta_unit ru ON ru.unit=p.raw_unit
               JOIN meta_unit bu ON bu.unit=b.unit
               WHERE m.table_name=? ORDER BY p.name,p.set_id""",
            name,
        )
        business_ids: set[str] = set()
        for point in points:
            if point["business_point_name"] in business_ids:
                raise ValueError("point table contains a duplicate business point mapping")
            business_ids.add(point["business_point_name"])
            item = result.points.add()
            item.point_name = point["name"]
            item.point_set_id = point["set_id"]
            item.business_point_name = point["business_point_name"]
            item.protocol = point["protocol"]
            item.raw_dtype = point["raw_dtype"]
            item.dtype = point["business_dtype"]
            item.raw_unit = point["raw_unit"]
            item.business_unit = point["business_unit"]
            item.raw_quantity = point["raw_quantity"]
            item.business_quantity = point["business_quantity"]
            item.raw_unit_symbol = point["raw_unit_symbol"]
            item.business_unit_symbol = point["business_unit_symbol"]
            item.raw_scale_to_base = point["raw_scale_to_base"]
            item.raw_offset_to_base = point["raw_offset_to_base"]
            item.business_scale_to_base = point["business_scale_to_base"]
            item.business_offset_to_base = point["business_offset_to_base"]
            item.scale = point["scale"]
            item.offset = point["offset"]
            if item.protocol != result.protocol:
                raise ValueError("point protocol does not match its point table")
            for group in _rows(
                db,
                """SELECT "group" FROM pt_point_group
                   WHERE point_name=? AND point_set_id=? ORDER BY "group" """,
                item.point_name,
                item.point_set_id,
            ):
                item.point_groups.append(group["group"])
            extension = _POINT_EXTENSION_TABLES.get(item.protocol)
            if extension is None:
                raise ValueError("unsupported point protocol")
            record = _one(
                db,
                f'SELECT * FROM "{extension}" WHERE point_name=? AND point_set_id=?',
                item.point_name,
                item.point_set_id,
            )
            for column in sorted(record.keys()):
                if column not in ("point_name", "point_set_id") and record[column] is not None:
                    _scalar(item.protocol_address_fields.add(), column, record[column])


def _devices(db: sqlite3.Connection, farm_id: str, groups: set[str]) -> list[sqlite3.Row]:
    # All table names and SQL identifiers are static; user values are parameters.
    rows = _rows(db, "SELECT * FROM inst_device WHERE farm_id=? ORDER BY id", farm_id)
    if not groups:
        return []
    selected = [row for row in rows if row["group"] in groups]
    present = {row["group"] for row in selected}
    if groups - present:
        raise ValueError("Collector/Delivery references a device group without devices")
    return selected


def _broker(db: sqlite3.Connection, broker_id: str, target: pb.RuntimeBroker) -> None:
    row = _one(db, "SELECT * FROM inst_broker WHERE id=?", broker_id)
    target.id = row["id"]
    target.hostname = row["hostname"]
    target.port = row["port"]
    target.enabled = bool(row["enabled"])


def _sink_target(db: sqlite3.Connection, sink_id: str, target: pb.RuntimeSinkTarget) -> None:
    row = _one(db, "SELECT * FROM inst_sink WHERE id=?", sink_id)
    target.id = row["id"]
    target.target_type = row["target_type"]
    target.hostname = row["hostname"] or ""
    target.ip = row["ip"] or ""
    target.port = row["port"]
    target.enabled = bool(row["enabled"])
    extension = _SINK_EXTENSION_TABLES[target.target_type]
    detail = _one(db, f'SELECT * FROM "{extension}" WHERE sink_id=?', sink_id)
    for column in sorted(detail.keys()):
        if column != "sink_id" and detail[column] is not None:
            _scalar(target.target_parameters.add(), column, detail[column])


def _gateway_task(row: sqlite3.Row, item: pb.RuntimeGatewayTask, enabled: bool) -> None:
    item.id = row["id"]
    item.gateway_id = row["gateway_id"]
    item.device_id = row["device_id"]
    item.listen_host = row["listen_host"]
    item.listen_port = row["listen_port"]
    item.enabled = bool(row["enabled"])
    item.effective_enabled = bool(row["enabled"]) and enabled
    _scalar(item.control_parameters.add(), "control", row["control"])
    # Carry the management endpoint for authoritative Commander routing.
    # This is distinct from the industrial protocol listen address.
    # Caller fills endpoint from the service record within the same transaction.


def _assemble(
    db: sqlite3.Connection, service_type: pb.ServiceType.ValueType, service_id: str
) -> pb.ServiceRuntimeConfigResponse:
    table, branch = _SERVICE_TABLES[service_type]
    service = _one(db, f'SELECT * FROM "{table}_view" WHERE id=?', service_id)
    response = pb.ServiceRuntimeConfigResponse(service_type=service_type, service_id=service_id)
    if service_type == pb.SERVICE_ENERGY_EVALUATOR:
        response.energy_evaluator.CopyFrom(assemble_evaluator(db, service_id))
        response.config_hash = global_config_hash(db)
        return response
    if service_type == pb.SERVICE_ENERGY_MANAGER:
        response.energy_manager.CopyFrom(assemble_energy_manager(db, service_id))
        response.config_hash = global_config_hash(db)
        # Commander 使用同一快照的全局 Hash。将其写回参与哈希的点表会形成自引用。
        for point in response.energy_manager.point_bindings:
            if point.commander_point_id and point.expected_commander_revision == "@config_hash":
                point.expected_commander_revision = response.config_hash
        return response
    config = getattr(response, branch)
    _base(config.service, service)
    _parameters(config.service_parameters, table, service)
    if service_type == pb.SERVICE_STORAGE:
        for farm in _rows(
            db,
            """SELECT f.id,f.enabled FROM serv_storage_farm sf
               JOIN dev_farm f ON f.id=sf.farm_id
               WHERE sf.storage_id=? ORDER BY f.id""",
            service_id,
        ):
            binding = config.farms.add()
            binding.farm_id = farm["id"]
            binding.enabled = bool(farm["enabled"])
        if not config.farms:
            raise ValueError("Storage must be associated with at least one Farm")
        _sink_target(db, service["kafka_sink_id"], config.kafka)
        if config.kafka.target_type != "kafka":
            raise ValueError("Storage requires a Kafka target")
        devices = _rows(
            db,
            """SELECT d.* FROM inst_device d
               JOIN serv_storage_farm sf ON sf.farm_id=d.farm_id
               WHERE sf.storage_id=? ORDER BY d.farm_id,d.id""",
            service_id,
        )
        for device in devices:
            _device(db, device, config.devices.add())
        _point_tables(db, devices, config.point_tables)
    else:
        _farm(db, service["farm_id"], config.farm)
        tasks = _rows(
            db,
            f'SELECT * FROM "{_TASK_TABLES[service_type][0]}_view" '
            f'WHERE "{_TASK_TABLES[service_type][1]}"=? ORDER BY id',
            service_id,
        )
        effective = bool(service["enabled"]) and bool(config.farm.enabled)
        if service_type == pb.SERVICE_COLLECTOR:
            _broker(db, service["broker_id"], config.broker)
            for row in tasks:
                item = config.tasks.add()
                item.id = row["id"]
                item.collector_id = row["collector_id"]
                item.device_group = row["device_group"]
                item.point_group = row["point_group"]
                item.interval_ms = row["interval_ms"]
                item.enabled = bool(row["enabled"])
                item.effective_enabled = bool(row["enabled"]) and effective
            devices = _devices(db, service["farm_id"], {t["device_group"] for t in tasks})
        elif service_type == pb.SERVICE_SINK:
            _broker(db, service["broker_id"], config.broker)
            sink_ids = set()
            for row in tasks:
                source = _one(
                    db,
                    "SELECT farm_id,broker_id FROM serv_collector WHERE id=?",
                    row["collector_id"],
                )
                if (
                    source["farm_id"] != service["farm_id"]
                    or source["broker_id"] != service["broker_id"]
                ):
                    raise ValueError("Delivery must match Collector Farm and Broker")
                item = config.deliveries.add()
                item.id = row["id"]
                item.sink_service_id = row["sink_service_id"]
                item.collector_id = row["collector_id"]
                item.sink_id = row["sink_id"]
                item.device_group = row["device_group"]
                item.point_group = row["point_group"] or ""
                item.data_level = row["data_level"]
                item.delivery_mode = row["delivery_mode"]
                item.enabled = bool(row["enabled"])
                item.effective_enabled = bool(row["enabled"]) and effective
                for column in sorted(row.keys()):
                    if (
                        column
                        not in {
                            "id",
                            "sink_service_id",
                            "collector_id",
                            "sink_id",
                            "device_group",
                            "point_group",
                            "data_level",
                            "delivery_mode",
                            "enabled",
                            "description",
                        }
                        and row[column] is not None
                    ):
                        _scalar(item.delivery_parameters.add(), column, row[column])
                sink_ids.add(row["sink_id"])
            for sink_id in sorted(sink_ids):
                _sink_target(db, sink_id, config.targets.add())
            devices = _devices(db, service["farm_id"], {t["device_group"] for t in tasks})
        elif service_type == pb.SERVICE_GATEWAY:
            device_ids = set()
            for row in tasks:
                device = _one(
                    db, "SELECT farm_id,enabled FROM inst_device WHERE id=?", row["device_id"]
                )
                if device["farm_id"] != service["farm_id"]:
                    raise ValueError("Gateway task device must belong to its Farm")
                item = config.tasks.add()
                _gateway_task(row, item, effective and bool(device["enabled"]))
                gateway = _one(
                    db,
                    "SELECT hostname,port FROM serv_gateway WHERE id=?",
                    row["gateway_id"],
                )
                item.gateway_hostname = gateway["hostname"]
                item.gateway_port = gateway["port"]
                device_ids.add(row["device_id"])
            devices = [
                _one(db, "SELECT * FROM inst_device WHERE id=?", name)
                for name in sorted(device_ids)
            ]
        elif service_type == pb.SERVICE_COMMANDER:
            device_ids = set()
            for row in tasks:
                gateway_task = _one(
                    db, "SELECT * FROM task_gateway WHERE id=?", row["gateway_task_id"]
                )
                gateway = _one(
                    db,
                    "SELECT farm_id,enabled FROM serv_gateway WHERE id=?",
                    gateway_task["gateway_id"],
                )
                device = _one(
                    db, "SELECT farm_id,enabled FROM inst_device WHERE id=?", row["device_id"]
                )
                if (
                    gateway_task["device_id"] != row["device_id"]
                    or gateway["farm_id"] != service["farm_id"]
                    or device["farm_id"] != service["farm_id"]
                ):
                    raise ValueError("Commander control route spans an invalid Farm or device")
                item = config.tasks.add()
                item.id = row["id"]
                item.commander_id = row["commander_id"]
                item.device_id = row["device_id"]
                item.gateway_task_id = row["gateway_task_id"]
                item.enabled = bool(row["enabled"])
                item.effective_enabled = (
                    bool(row["enabled"])
                    and effective
                    and bool(gateway["enabled"])
                    and bool(gateway_task["enabled"])
                    and bool(device["enabled"])
                )
                route = config.gateway_tasks.add()
                _gateway_task(
                    gateway_task,
                    route,
                    effective and bool(gateway["enabled"]) and bool(device["enabled"]),
                )
                endpoint = _one(
                    db,
                    "SELECT hostname,port FROM serv_gateway WHERE id=?",
                    gateway_task["gateway_id"],
                )
                route.gateway_hostname = endpoint["hostname"]
                route.gateway_port = endpoint["port"]
                device_ids.add(row["device_id"])
            devices = [
                _one(db, "SELECT * FROM inst_device WHERE id=?", name)
                for name in sorted(device_ids)
            ]
        else:
            for row in tasks:
                item = config.tasks.add()
                item.id = row["id"]
                item.generator_id = row["generator_id"]
                item.scenario_json = row["scenario"]
                item.model_parameters_json = row["model_parameters"]
                item.enabled = bool(row["enabled"])
                item.effective_enabled = bool(row["enabled"]) and effective
            devices = _rows(
                db,
                "SELECT * FROM inst_device WHERE farm_id=? ORDER BY id",
                service["farm_id"],
            )
            gateway_tasks = _rows(
                db,
                """SELECT t.*,g.hostname AS gateway_hostname,
                          g.port AS gateway_port,g.enabled AS service_enabled,
                          d.enabled AS device_enabled,d.farm_id AS device_farm_id
                   FROM task_gateway t
                   JOIN serv_gateway g ON g.id=t.gateway_id
                   JOIN inst_device d ON d.id=t.device_id
                   WHERE g.farm_id=? ORDER BY t.id""",
                service["farm_id"],
            )
            for route_row in gateway_tasks:
                if route_row["device_farm_id"] != service["farm_id"]:
                    raise ValueError("Generator Gateway route crosses Farm boundary")
                route = config.gateway_tasks.add()
                _gateway_task(
                    route_row,
                    route,
                    effective
                    and bool(route_row["service_enabled"])
                    and bool(route_row["device_enabled"]),
                )
                route.gateway_hostname = route_row["gateway_hostname"]
                route.gateway_port = route_row["gateway_port"]
        for device in devices:
            _device(db, device, config.devices.add())
        _point_tables(db, devices, config.point_tables)
    response.config_hash = global_config_hash(db)
    return response


class ConfigurationReader:
    """Open one SQLite read transaction for every full runtime DTO."""

    def __init__(self, database: Path) -> None:
        self._database = database

    def get_runtime_config(
        self, service_type: pb.ServiceType.ValueType, service_id: str
    ) -> pb.ServiceRuntimeConfigResponse:
        if service_type not in _SERVICE_TABLES or not service_id.strip():
            raise ValueError("invalid service type or identity")
        with closing(
            sqlite3.connect(f"file:{self._database.resolve()}?mode=ro", uri=True, timeout=5.0)
        ) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN")
            version = _one(db, "SELECT version FROM meta_db_version")["version"]
            if version != "2.3.0":
                raise ValueError("unsupported Configuration SQLite schema version")
            validate_infrastructure(db)
            if service_type == pb.SERVICE_SINK:
                validate_sink_ownership(db)
            response = _assemble(db, service_type, service_id)
            response.policies.extend(runtime_policies(db, response))
            db.commit()
            return response
