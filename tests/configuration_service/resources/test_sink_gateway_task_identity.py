"""S-3: Gateway delivery targets use Gateway Task ID, not Gateway Service ID."""

from __future__ import annotations

import sqlite3

import pytest

from configuration_service.infrastructure.persistence.mutations import (
    _validate_cross_resource_contracts,
)


def _database() -> sqlite3.Connection:
    """Small, in-memory graph exercising every relevant cross-resource predicate."""
    db = sqlite3.connect(":memory:")
    db.executescript(
        """
        CREATE TABLE inst_server(id TEXT, managed INTEGER);
        CREATE TABLE inst_infrastructure(server_id TEXT, managed INTEGER);
        CREATE TABLE inst_server_farm(server_id TEXT, farm_id TEXT);
        CREATE TABLE inst_dependency(id TEXT);
        CREATE VIEW infrastructure_endpoint AS SELECT id FROM inst_dependency;
        CREATE VIEW infrastructure_conflict AS SELECT id FROM infrastructure_endpoint;
        CREATE TABLE task_collector(
            id TEXT, collector_id TEXT, device_group TEXT
        );
        CREATE TABLE serv_collector(
            id TEXT, farm_id TEXT, broker_id TEXT, delivery_mode TEXT
        );
        CREATE TABLE inst_device(
            id TEXT, farm_id TEXT, "group" TEXT, protocol TEXT, model_id TEXT
        );
        CREATE TABLE task_delivery(
            id TEXT, collector_id TEXT, sink_service_id TEXT, sink_id TEXT,
            device_group TEXT, delivery_mode TEXT, enabled INTEGER DEFAULT 1
        );
        CREATE TABLE serv_sink(
            id TEXT, farm_id TEXT, broker_id TEXT, enabled INTEGER DEFAULT 1
        );
        CREATE TABLE inst_sink(
            id TEXT, target_type TEXT, hostname TEXT, ip TEXT, port INTEGER,
            enabled INTEGER DEFAULT 1
        );
        CREATE TABLE inst_sink_ext_gateway(
            sink_id TEXT, gateway_id TEXT
        );
        CREATE TABLE task_gateway(
            id TEXT, gateway_id TEXT, device_id TEXT
        );
        CREATE TABLE serv_gateway(
            id TEXT, farm_id TEXT
        );
        CREATE TABLE task_commander(
            id TEXT, commander_id TEXT, device_id TEXT, gateway_task_id TEXT
        );
        CREATE TABLE serv_commander(
            id TEXT, farm_id TEXT
        );
        CREATE TABLE dev_model(
            id TEXT, point_table_name TEXT
        );
        CREATE TABLE pt_table(
            name TEXT, protocol TEXT
        );
        CREATE TABLE pt_member(
            table_name TEXT, point_name TEXT, point_set_id TEXT
        );
        CREATE TABLE pt_point(
            name TEXT, set_id TEXT, protocol TEXT
        );
        CREATE TABLE inst_dev_ext_ads(device_id TEXT);
        CREATE TABLE inst_dev_ext_iec104(device_id TEXT);
        CREATE TABLE inst_dev_ext_modbus(device_id TEXT);
        CREATE TABLE inst_sink_ext_kafka(sink_id TEXT, bootstrap_servers TEXT);
        CREATE TABLE inst_sink_ext_redis(sink_id TEXT);
        CREATE TABLE inst_sink_ext_modbus(sink_id TEXT);
        INSERT INTO serv_collector VALUES ('col', 'farm-a', 'broker', 'realtime');
        INSERT INTO task_collector VALUES ('collect', 'col', 'turbines');
        INSERT INTO inst_device VALUES ('WT01', 'farm-a', 'turbines', 'modbus', 'model');
        INSERT INTO inst_dev_ext_modbus VALUES ('WT01');
        INSERT INTO dev_model VALUES ('model', 'pt-modbus');
        INSERT INTO pt_table VALUES ('pt-modbus', 'modbus');
        INSERT INTO serv_sink(id, farm_id, broker_id, enabled)
            VALUES ('sink', 'farm-a', 'broker', 1);
        INSERT INTO inst_sink(id, target_type, hostname, ip, port, enabled)
            VALUES ('delivery-g1', 'gateway', 'gw.local', NULL, 443, 1);
        INSERT INTO task_delivery(
            id, collector_id, sink_service_id, sink_id,
            device_group, delivery_mode, enabled
        ) VALUES ('deliver', 'col', 'sink', 'delivery-g1', 'turbines', 'realtime', 1);
        INSERT INTO serv_gateway VALUES ('gateway-service', 'farm-a');
        INSERT INTO task_gateway VALUES ('gateway-task', 'gateway-service', 'WT01');
        INSERT INTO inst_sink_ext_gateway VALUES ('delivery-g1', 'gateway-task');
        """
    )
    return db


def test_sink_gateway_target_accepts_real_gateway_task_identity() -> None:
    with _database() as db:
        _validate_cross_resource_contracts(db)


def test_sink_gateway_target_rejects_gateway_service_identity() -> None:
    with _database() as db:
        db.execute("UPDATE inst_sink_ext_gateway SET gateway_id='gateway-service'")
        with pytest.raises(ValueError, match="Gateway Sink target"):
            _validate_cross_resource_contracts(db)


def test_sink_gateway_target_rejects_cross_farm_task() -> None:
    with _database() as db:
        db.execute("UPDATE serv_gateway SET farm_id='farm-b'")
        with pytest.raises(ValueError, match="Gateway Sink target"):
            _validate_cross_resource_contracts(db)


def test_sink_gateway_target_rejects_unknown_task_identity() -> None:
    with _database() as db:
        db.execute("UPDATE inst_sink_ext_gateway SET gateway_id='unknown-task'")
        with pytest.raises(ValueError, match="Gateway Sink target"):
            _validate_cross_resource_contracts(db)
