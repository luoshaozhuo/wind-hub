"""Consistent, typed runtime configuration assembled from the current SQLite database.

The database is a single source of truth. The reader neither creates tables
nor reads service YAML, previous revisions, or local snapshots.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path

from configuration_service.application.use_cases.runtime import read_runtime
from configuration_service.infrastructure.persistence.domain_policy import runtime_policies
from configuration_service.infrastructure.persistence.energy_runtime import assemble_energy_manager
from configuration_service.infrastructure.persistence.evaluation_runtime import assemble_evaluator
from configuration_service.infrastructure.persistence.inventory import validate_infrastructure
from configuration_service.infrastructure.persistence.runtime_tables import device as _device
from configuration_service.infrastructure.persistence.runtime_tables import devices as _devices
from configuration_service.infrastructure.persistence.runtime_tables import one as _one
from configuration_service.infrastructure.persistence.runtime_tables import (
    point_tables as _point_tables,
)
from configuration_service.infrastructure.persistence.runtime_tables import rows as _rows
from configuration_service.infrastructure.persistence.runtime_tables import scalar as _scalar
from configuration_service.infrastructure.persistence.sink_ownership import validate_sink_ownership
from configuration_service.infrastructure.persistence.task_revision import validate_bindings
from configuration_service.infrastructure.persistence.view_snapshot import global_config_hash
from contracts import configuration_pb2 as pb

_TASK_TABLES = {
    pb.SERVICE_COLLECTOR: ("task_collector", "collector_id"),
    pb.SERVICE_SINK: ("task_delivery", "sink_service_id"),
    pb.SERVICE_COMMANDER: ("task_commander", "commander_id"),
    pb.SERVICE_GATEWAY: ("task_gateway", "gateway_id"),
    pb.SERVICE_DATA_GENERATOR: ("task_data_generator", "generator_id"),
}
_SINK_EXTENSION_TABLES = {
    "gateway": "inst_sink_ext_gateway",
    "kafka": "inst_sink_ext_kafka",
    "modbus_tcp": "inst_sink_ext_modbus",
    "redis": "inst_sink_ext_redis",
}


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
    db: sqlite3.Connection,
    service_type: pb.ServiceType.ValueType,
    service_id: str,
    table: str,
    branch: str,
) -> pb.ServiceRuntimeConfigResponse:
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
    from configuration_service.infrastructure.persistence.delivery_catalog import catalog

    validate_bindings(db)
    frozen = (
        catalog(db)
        if service_type
        in (pb.SERVICE_SINK, pb.SERVICE_STORAGE, pb.SERVICE_COLLECTOR, pb.SERVICE_GATEWAY)
        else {}
    )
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
        farms = {f.farm_id for f in config.farms}
        config.history.extend(
            t for t in frozen.values() if t.farm_id in farms and t.sink_id == config.kafka.id
        )
    else:
        _farm(db, service["farm_id"], config.farm)
        tasks = _rows(
            db,
            f'SELECT * FROM "{_TASK_TABLES[service_type][0]}_view" '
            f'WHERE "{_TASK_TABLES[service_type][1]}"=? ORDER BY id',
            service_id,
        )
        if service_type in (pb.SERVICE_COLLECTOR, pb.SERVICE_SINK):
            tasks = [row for row in tasks if not row["retired"]]
            confirmed = {
                r[0]
                for r in db.execute("""SELECT collector_task_id FROM task_delivery_view
                WHERE delivery_mode='reliable' AND effective_enabled AND NOT retired""")
            }
        effective = bool(service["enabled"]) and bool(config.farm.enabled)
        if service_type == pb.SERVICE_COLLECTOR:
            _broker(db, service["broker_id"], config.broker)
            targets: set[str] = set()

            for route in _rows(
                db,
                """SELECT d.id,d.collector_task_id,d.sink_id,d.delivery_mode,
                 i.target_type,s.reliable_stream,s.broker_id,s.farm_id FROM task_delivery_view d
                 JOIN inst_sink i ON i.id=d.sink_id JOIN serv_sink s ON s.id=d.sink_service_id
                 WHERE d.collector_id=? AND d.effective_enabled AND NOT d.retired ORDER BY d.id""",
                service_id,
            ):
                if (
                    route["broker_id"] != service["broker_id"]
                    or route["farm_id"] != service["farm_id"]
                ):
                    raise ValueError("分发与采集来源不一致")
                if route["delivery_mode"] == "reliable":
                    if (
                        config.reliable_stream
                        and config.reliable_stream != route["reliable_stream"]
                    ):
                        raise ValueError("同一采集器的可靠流不唯一")
                    config.reliable_stream = route["reliable_stream"]
                elif route["target_type"] == "redis":
                    item = frozen[route["id"]]
                    if not any(
                        s.task_id == item.collector_task_id and s.sink_id == item.sink_id
                        for s in config.redis_sources
                    ):
                        config.redis_sources.add(
                            task_id=item.collector_task_id,
                            collector_id=item.collector_id,
                            farm_id=item.farm_id,
                            interval_ms=item.interval_ms,
                            devices=item.devices,
                            point_table=item.point_table,
                            source_point_group=item.source_point_group,
                            sink_id=item.sink_id,
                            data_level="protocol",
                        )
                    if route["sink_id"] not in targets:
                        _sink_target(db, route["sink_id"], config.redis_targets.add())
                        targets.add(route["sink_id"])

            for row in tasks:
                item = config.tasks.add()
                item.id = row["id"]
                item.collector_id = row["collector_id"]
                item.device_group = row["device_group"]
                item.point_group = row["point_group"]
                item.interval_ms = row["interval_ms"]
                item.model_id = row["model_id"]
                item.requires_ack = item.id in confirmed
                item.enabled = bool(row["enabled"])
                item.effective_enabled = bool(row["enabled"]) and effective
            # 停用任务仍需下发 STOP。按本服务的型号和成员关系选组，启用任务优先。
            devices = _rows(
                db,
                """WITH candidates AS (
                    SELECT g.device_id,g.device_group,
                           ROW_NUMBER() OVER (PARTITION BY g.device_id ORDER BY t.enabled
                               DESC,t.id) AS priority
                    FROM dev_group_member g JOIN inst_device d ON d.id=g.device_id AND
                        d.farm_id=g.farm_id
                    JOIN task_collector t ON t.device_group=g.device_group AND t.model_id=d.model_id
                    WHERE g.farm_id=? AND t.collector_id=? AND NOT t.retired
                )
                SELECT d.*,c.device_group AS "group" FROM inst_device d
                JOIN candidates c ON c.device_id=d.id AND c.priority=1 ORDER BY d.id""",
                service["farm_id"],
                service_id,
            )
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
                item.device_order.extend(d.device_id for d in frozen[item.id].devices)
                binding = _one(
                    db,
                    "SELECT * FROM task_collector_view WHERE id=? AND NOT retired",
                    row["collector_task_id"],
                )
                item.model_id = binding["model_id"]
                item.collector_task_id = binding["id"]
                item.source_point_group = binding["point_group"]
                _scalar(
                    item.delivery_parameters.add(),
                    "source_interval_ms",
                    binding["interval_ms"],
                )
                item.source_requires_ack = binding["id"] in confirmed
                if row["enabled"] and effective and not binding["effective_enabled"]:
                    raise ValueError("启用分发缺少活动采集来源")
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
                            "retired",
                            "collector_task_id",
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
            # 目标变量授权来自原有映射，协议帧位置只由同一采集任务确定。
            for mapping in _rows(
                db,
                """SELECT d.id,d.target_mappings,g.id AS server_id,d.collector_task_id
                 FROM task_delivery_view d JOIN inst_sink_ext_gateway i ON i.sink_id=d.sink_id
                 JOIN task_gateway g ON i.gateway_id=g.id WHERE g.gateway_id=? AND g.enabled
                 AND d.effective_enabled AND NOT d.retired ORDER BY d.id""",
                service_id,
            ):
                sources = _rows(
                    db,
                    """SELECT DISTINCT d.sink_id FROM task_delivery_view d
                    JOIN inst_sink i ON i.id=d.sink_id WHERE d.collector_task_id=?
                    AND d.effective_enabled AND NOT d.retired AND i.target_type='redis'""",
                    mapping["collector_task_id"],
                )
                layout = frozen[mapping["id"]]
                if (
                    len(sources) != 1
                    or layout.farm_id != config.farm.farm_id
                    or not mapping["target_mappings"]
                ):
                    raise ValueError("Gateway 必须绑定同风场唯一实时采集源")
                binding = config.inputs.add(
                    server_id=mapping["server_id"],
                    mapping=layout,
                    target_mappings=mapping["target_mappings"],
                )
                _sink_target(db, sources[0]["sink_id"], binding.redis)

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
                device = _one(
                    db, "SELECT farm_id,enabled FROM inst_device WHERE id=?", row["device_id"]
                )
                if device["farm_id"] != service["farm_id"]:
                    raise ValueError("Commander device crosses Farm boundary")
                if (
                    row["enabled"]
                    and db.execute(
                        "SELECT count(*) FROM task_commander WHERE enabled=1 AND device_id=?",
                        (row["device_id"],),
                    ).fetchone()[0]
                    != 1
                ):
                    raise ValueError("multiple active control owners")
                points = json.loads(row["control_points"])
                if db.execute(
                    "SELECT count(*) FROM json_each(?)", (row["control_points"],)
                ).fetchone()[0] != len(points):
                    raise ValueError("duplicate control point")
                if not isinstance(points, dict) or any(
                    not k.strip() or v not in ("continuous", "discrete") for k, v in points.items()
                ):
                    raise ValueError("invalid control point policy")
                item = config.tasks.add()
                item.id = row["id"]
                item.commander_id = row["commander_id"]
                item.device_id = row["device_id"]
                item.control_points.update(points)
                item.enabled = bool(row["enabled"])
                item.effective_enabled = bool(row["enabled"] and effective and device["enabled"])
                if item.effective_enabled and not points:
                    raise ValueError("empty control point policy")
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
        if service_type not in pb.ServiceType.values() or not service_id.strip():
            raise ValueError("invalid service type or identity")
        with closing(
            sqlite3.connect(f"file:{self._database.resolve()}?mode=ro", uri=True, timeout=5.0)
        ) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN")
            version = _one(db, "SELECT version FROM meta_db_version")["version"]
            response = read_runtime(
                pb.ServiceType.Name(service_type),
                service_id,
                version,
                lambda: validate_infrastructure(db),
                lambda: validate_sink_ownership(db),
                lambda table, branch: _assemble(db, service_type, service_id, table, branch),
            )
            response.policies.extend(runtime_policies(db, response))
            if service_type in (
                pb.SERVICE_ENERGY_MANAGER,
                pb.SERVICE_ENERGY_EVALUATOR,
                pb.SERVICE_COMMANDER,
            ):
                from configuration_service.infrastructure.persistence.delivery_catalog import (
                    catalog,
                )

                policies = {p.id: p for p in response.policies}
                grants = {
                    p.binding_spec.resource_id
                    for p in response.policies
                    if p.enabled
                    and p.HasField("binding_spec")
                    and p.binding_spec.consumer == service_id
                    and p.binding_spec.access == "read"
                }
                resources = [
                    policies[k]
                    for k in sorted(grants)
                    if k in policies
                    and policies[k].enabled
                    and policies[k].resource_spec.kind == "redis"
                ]
                if resources:
                    available = catalog(db)
                    sent: set[str] = set()
                    for policy in resources:
                        spec = policy.resource_spec
                        item = available.get(spec.delivery_id)
                        if (
                            item is None
                            or item.farm_id != policy.farm_id
                            or item.sink_id != spec.sink_id
                        ):
                            raise ValueError("分发定义与读取授权不符")
                        if item.delivery_id not in sent:
                            response.redis_layouts.add().CopyFrom(item)
                            sent.add(item.delivery_id)
            db.commit()
            return response
