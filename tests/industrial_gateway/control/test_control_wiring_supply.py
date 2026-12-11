"""Isolated SQL supply regression: G1 stays Modbus for all three PLC protocols."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator

import pytest

from tests.cross_module.prepare_control_wiring import provision

pytestmark = [pytest.mark.module, pytest.mark.functional, pytest.mark.mock_service]


@pytest.fixture
def config_db() -> Iterator[sqlite3.Connection]:
    db = sqlite3.connect(":memory:")
    db.executescript(
        """
        CREATE TABLE inst_device(id TEXT PRIMARY KEY,protocol TEXT,model_id TEXT);
        CREATE TABLE dev_model(id TEXT PRIMARY KEY,point_table_name TEXT);
        CREATE TABLE pt_member(table_name TEXT,point_name TEXT);
        CREATE TABLE task_gateway(
            id TEXT PRIMARY KEY,gateway_id TEXT,device_id TEXT,listen_host TEXT,
            listen_port INTEGER,control TEXT,enabled INTEGER,description TEXT
        );
        CREATE TABLE task_commander(
            id TEXT PRIMARY KEY,commander_id TEXT,device_id TEXT,
            gateway_task_id TEXT,enabled INTEGER,description TEXT
        );
        INSERT INTO dev_model VALUES ('mod','modbus_wtg_sim'),
                                     ('ads','ads_wtg_sim'),
                                     ('i104','iec104_wtg_sim');
        INSERT INTO inst_device VALUES ('WTG_SIM01','modbus','mod'),
                                       ('WTG_ADS_SIM','ads','ads'),
                                       ('WTG_I104_SIM','iec104','i104');
        INSERT INTO pt_member VALUES ('modbus_wtg_sim','ctrlActPow'),
                                    ('ads_wtg_sim','active_power_setpoint'),
                                    ('iec104_wtg_sim','active_power_setpoint');
        """
    )
    base = {
        "enabled": True,
        "target": {
            "kind": "commander",
            "endpoint": "commander:50052",
            "token_env": "WIND_HUB_GATEWAY_COMMANDER_TOKEN",
        },
        "mappings": [{"variable_id": "ctrlActPow", "target_point_id": "ctrlActPow"}],
        "simulation": {
            "endpoint": "data-generator:50061",
            "token_env": "WIND_HUB_GATEWAY_GENERATOR_TOKEN",
            "scenario_id": "wind-plant-modbus",
        },
    }
    db.execute(
        "INSERT INTO task_gateway VALUES (?,?,?,?,?,?,?,?)",
        (
            "gateway:gw-g1-wtg",
            "gateway-g1",
            "WTG_SIM01",
            "127.0.0.1",
            15021,
            json.dumps(base),
            1,
            "G1 Modbus",
        ),
    )
    for name, device_id in (
        ("gateway-sim:gw-wtg-i104", "WTG_I104_SIM"),
        ("gateway-sim:gw-wtg-ads", "WTG_ADS_SIM"),
    ):
        db.execute(
            "INSERT INTO task_gateway VALUES (?,?,?,?,?,?,?,?)",
            (
                name,
                "gateway-g2",
                device_id,
                "127.0.0.1",
                18000,
                json.dumps(
                    {
                        "enabled": False,
                        "target": {"kind": "none"},
                        "mappings": [],
                    }
                ),
                0,
                "G2",
            ),
        )
    yield db
    db.close()


def test_all_dcems_listeners_are_modbus_and_route_to_distinct_plcs(
    config_db: sqlite3.Connection,
) -> None:
    provision(config_db)
    rows = config_db.execute(
        "SELECT t.id,t.device_id,d.protocol,t.control "
        "FROM task_gateway t JOIN inst_device d ON d.id=t.device_id "
        "WHERE t.gateway_id='gateway-g1' ORDER BY t.id"
    ).fetchall()
    assert len(rows) == 3
    assert {row[2] for row in rows} == {"modbus"}
    mapped = [
        json.loads(row[3])["mappings"][0]["target_device_id"]
        for row in rows
        if row[0] != "gateway:gw-g1-wtg"
    ]
    assert set(mapped) == {"WTG_ADS_SIM", "WTG_I104_SIM"}
    assert config_db.execute("SELECT COUNT(*) FROM task_commander").fetchone()[0] == 2
    provision(config_db)
    assert config_db.execute("SELECT COUNT(*) FROM task_gateway").fetchone()[0] == 5
    assert config_db.execute("SELECT COUNT(*) FROM task_commander").fetchone()[0] == 2


def test_conflicting_listen_port_fails_closed(config_db: sqlite3.Connection) -> None:
    config_db.execute(
        "INSERT INTO task_gateway VALUES (?,?,?,?,?,?,?,?)",
        ("conflict", "gateway-g1", "WTG_SIM01", "127.0.0.1", 15022, "{}", 0, ""),
    )
    with pytest.raises(ValueError, match="already occupied"):
        provision(config_db)


def test_missing_simulation_binding_requires_explicit_test_credentials(
    config_db: sqlite3.Connection,
) -> None:
    row = config_db.execute(
        "SELECT control FROM task_gateway WHERE id='gateway:gw-g1-wtg'"
    ).fetchone()
    assert row is not None
    control = json.loads(row[0])
    control.pop("simulation")
    config_db.execute(
        "UPDATE task_gateway SET control=? WHERE id='gateway:gw-g1-wtg'",
        (json.dumps(control),),
    )
    with pytest.raises(ValueError, match="endpoint and token reference"):
        provision(config_db)
    provision(
        config_db,
        generator_endpoint="data-generator:50061",
        generator_token_env="WIND_HUB_GATEWAY_GENERATOR_TOKEN",
    )
    g2 = config_db.execute(
        "SELECT control FROM task_gateway WHERE id='gateway-sim:gw-wtg-ads'"
    ).fetchone()
    assert g2 is not None
    assert json.loads(g2[0])["simulation"]["scenario_id"] == "wind-plant-ads"
