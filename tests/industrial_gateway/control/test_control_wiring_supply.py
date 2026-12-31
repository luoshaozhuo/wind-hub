"""验证冻结 Gateway 唯一约束下的隔离 DCEMS 三协议供给和真实反馈。"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from commander.infrastructure.runtime_config import commander_plan
from configuration_service.infrastructure.persistence.sqlite_repository import ConfigurationReader
from contracts import configuration_pb2 as config_pb
from core.application.runtime_config_model import ConfigSource
from data_generator.infrastructure.runtime_config import generator_plan
from industrial_gateway.infrastructure.runtime_config import build_gateway_runtime
from scripts.deployment.align_dcems_seed import _contract, apply
from scripts.rehearse_configuration_schema import rehearse
from sink_service.infrastructure.runtime_config import sink_plan
from tests.cross_module.prepare_control_wiring import provision, rewrite_int_draft
from tests.cross_module.prepare_control_world import supply_control_world

pytestmark = [pytest.mark.module, pytest.mark.functional]

_FEEDBACK = {"iec104": "actual_active_power", "ads": "actual_active_power"}


@pytest.fixture
def config_db() -> Iterator[sqlite3.Connection]:
    """保留真实 task_gateway 两条 UNIQUE 及实际涉及的供给表契约。"""
    db = sqlite3.connect(":memory:")
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript(
        """
        CREATE TABLE dev_group(
            "group" TEXT, farm_id TEXT, description TEXT, PRIMARY KEY(farm_id,"group")
        );
        CREATE TABLE pt_set(id TEXT PRIMARY KEY,name TEXT,description TEXT);
        CREATE TABLE pt_table(name TEXT PRIMARY KEY,protocol TEXT,description TEXT);
        CREATE TABLE pt_business_point(name TEXT PRIMARY KEY,dtype TEXT,unit TEXT,description TEXT);
        CREATE TABLE pt_point(
            name TEXT,set_id TEXT,protocol TEXT,raw_dtype TEXT,business_point_name TEXT,
            raw_unit TEXT,scale REAL,offset REAL,description TEXT,
            PRIMARY KEY(name,set_id),
            FOREIGN KEY(set_id) REFERENCES pt_set(id)
        );
        CREATE TABLE pt_point_ext_modbus(
            point_name TEXT,point_set_id TEXT,register_type TEXT,address INTEGER,
            count INTEGER,slave_id INTEGER,PRIMARY KEY(point_name,point_set_id),
            FOREIGN KEY(point_name,point_set_id) REFERENCES pt_point(name,set_id)
        );
        CREATE TABLE pt_point_group(
            point_name TEXT,point_set_id TEXT,"group" TEXT,
            PRIMARY KEY(point_name,point_set_id,"group"),
            FOREIGN KEY(point_name,point_set_id) REFERENCES pt_point(name,set_id)
        );
        CREATE TABLE pt_member(
            table_name TEXT,point_name TEXT,point_set_id TEXT,
            PRIMARY KEY(table_name,point_name,point_set_id),
            FOREIGN KEY(table_name) REFERENCES pt_table(name),
            FOREIGN KEY(point_name,point_set_id) REFERENCES pt_point(name,set_id)
        );
        CREATE TABLE dev_model(
            id TEXT PRIMARY KEY,name TEXT,device_type TEXT,point_table_name TEXT,
            description TEXT,FOREIGN KEY(point_table_name) REFERENCES pt_table(name)
        );
        CREATE TABLE inst_device(
            id TEXT PRIMARY KEY,name TEXT,model_id TEXT,farm_id TEXT,
            protocol TEXT,ip TEXT,port INTEGER,enabled INTEGER,description TEXT,
            FOREIGN KEY(model_id) REFERENCES dev_model(id)
        );
        CREATE TABLE dev_group_member(
            farm_id TEXT, device_group TEXT, device_id TEXT REFERENCES inst_device(id),
            PRIMARY KEY(farm_id,device_group,device_id),
            FOREIGN KEY(farm_id,device_group) REFERENCES dev_group(farm_id,"group")
        );
        CREATE VIEW inst_device_view AS
            SELECT d.*,g.device_group AS "group" FROM inst_device d
            JOIN dev_group_member g ON d.id=g.device_id AND d.farm_id=g.farm_id;
        CREATE TABLE task_collector(
            id TEXT PRIMARY KEY,model_id TEXT,collector_id TEXT,enabled INTEGER,retired INTEGER
        );
        CREATE TABLE inst_dev_ext_modbus(
            device_id TEXT PRIMARY KEY,slave_id INTEGER,word_order TEXT,
            read_merge_max_gap INTEGER,read_plan_cache_size INTEGER,
            FOREIGN KEY(device_id) REFERENCES inst_device(id)
        );
        CREATE TABLE serv_commander(id TEXT PRIMARY KEY,hostname TEXT,port INTEGER);
        CREATE TABLE serv_data_generator(id TEXT PRIMARY KEY,hostname TEXT,port INTEGER);
        CREATE TABLE task_gateway(
            id TEXT PRIMARY KEY,gateway_id TEXT,device_id TEXT,listen_host TEXT,
            listen_port INTEGER,control TEXT,enabled INTEGER,description TEXT,
            UNIQUE(gateway_id,device_id),
            UNIQUE(gateway_id,listen_host,listen_port),
            FOREIGN KEY(device_id) REFERENCES inst_device(id)
        );
        CREATE TABLE task_commander(
            id TEXT PRIMARY KEY,commander_id TEXT,device_id TEXT,
            control_points TEXT,enabled INTEGER,description TEXT
        );
        CREATE TABLE inst_sink(
            id TEXT PRIMARY KEY,target_type TEXT,hostname TEXT,ip TEXT,
            port INTEGER,enabled INTEGER,description TEXT
        );
        CREATE TABLE inst_sink_ext_gateway(
            sink_id TEXT PRIMARY KEY,gateway_id TEXT,write_timeout_ms INTEGER,
            lease_ms INTEGER,max_batch_size INTEGER,
            FOREIGN KEY(sink_id) REFERENCES inst_sink(id)
        );
        CREATE TABLE task_delivery(
            id TEXT PRIMARY KEY,sink_service_id TEXT,collector_id TEXT,
            device_group TEXT,point_group TEXT,sink_id TEXT,data_level TEXT,
            delivery_mode TEXT,policy TEXT,heartbeat_ms INTEGER,sampling_multiplier INTEGER,
            absolute_threshold REAL,relative_threshold REAL,max_age_ms INTEGER,
            retry_base_ms INTEGER,retry_max_ms INTEGER,dead_letter_subject TEXT,
            target_mappings TEXT,enabled INTEGER,description TEXT,
            collector_task_id TEXT NOT NULL REFERENCES task_collector(id),retired INTEGER DEFAULT 0,
            FOREIGN KEY(sink_id) REFERENCES inst_sink(id)
        );
        INSERT INTO dev_group VALUES ('simulation-listen','farm-1','real source devices');
        INSERT INTO pt_set VALUES ('dcems_g1','DCEMS','vendor catalog'),
                                  ('ads_points','ADS','source'),
                                  ('iec104_points','IEC104','source');
        INSERT INTO pt_table VALUES ('modbus_wtg_sim','modbus','source'),
                                    ('ads_wtg_sim','ads','source'),
                                    ('iec104_wtg_sim','iec104','source');
        INSERT INTO dev_model VALUES
            ('mod','Modbus','turbine','modbus_wtg_sim','source'),
            ('ads','ADS','turbine','ads_wtg_sim','source'),
            ('i104','IEC104','turbine','iec104_wtg_sim','source');
        INSERT INTO inst_device VALUES
            ('WTG_SIM01','Modbus wind turbine','mod','farm-1',
             'modbus','127.0.0.1',15021,1,'source'),
            ('WTG_ADS_SIM','ADS wind turbine','ads','farm-1',
             'ads','127.0.0.1',18002,1,'source'),
            ('WTG_I104_SIM','IEC104 wind turbine','i104','farm-1',
             'iec104','127.0.0.1',18003,1,'source');
        INSERT INTO dev_group_member SELECT farm_id,'simulation-listen',id FROM inst_device;
        INSERT INTO task_collector SELECT model_id,model_id,'collector',1,0 FROM inst_device;
        INSERT INTO inst_dev_ext_modbus VALUES ('WTG_SIM01',1,'big_endian',0,64);
        INSERT INTO serv_commander VALUES ('commander-main','commander',53052);
        INSERT INTO serv_data_generator VALUES ('data-generator','data-generator',53061);
        INSERT INTO inst_sink VALUES
            ('meter-g1','gateway','gateway-g1',NULL,50073,1,'G1 meter');
        INSERT INTO inst_sink_ext_gateway VALUES
            ('meter-g1','gateway:gw-g1-wtg',3000,12000,100);
        """
    )
    vendor_points = ("emsPowAct", "ctrlActPow", *(f"vendor_{i}" for i in range(47)))
    for index, point in enumerate(vendor_points):
        db.execute(
            "INSERT INTO pt_business_point VALUES (?,'float32','none','vendor')",
            ("dcems_" + point,),
        )
        db.execute(
            "INSERT INTO pt_point VALUES (?,'dcems_g1','modbus','float32',"
            "?,'none',1,0,'vendor')",
            (point, "dcems_" + point),
        )
        db.execute(
            "INSERT INTO pt_point_ext_modbus VALUES (?,'dcems_g1','holding',?,2,1)",
            (point, 20000 + 2 * index),
        )
        db.execute("INSERT INTO pt_member VALUES ('modbus_wtg_sim',?,'dcems_g1')", (point,))
        db.execute("INSERT INTO pt_point_group VALUES (?,'dcems_g1','all')", (point,))
    for protocol, point_set in (("ads", "ads_points"), ("iec104", "iec104_points")):
        for point in ("active_power_setpoint", "actual_active_power"):
            business = f"{protocol}_{point}"
            db.execute(
                "INSERT INTO pt_business_point VALUES (?,'float32','W','source')",
                (business,),
            )
            db.execute(
                "INSERT INTO pt_point VALUES (?,?,?,?,?,'W',1,0,'source')",
                (point, point_set, protocol, "float32", business),
            )
            db.execute(
                "INSERT INTO pt_member VALUES (?,?,?)",
                (f"{protocol}_wtg_sim", point, point_set),
            )
            db.execute(
                "INSERT INTO pt_point_group VALUES (?,?,'all')",
                (point, point_set),
            )
    base = {
        "enabled": True,
        "target": {
            "kind": "commander",
            "endpoint": "commander:50052",
            "token_env": "WIND_HUB_COMMANDER_GATEWAY_TOKEN",
        },
        "mappings": [
            {"variable_id": "ctrlActPow", "target_point_id": "ctrlActPow"},
            {
                "variable_id": "sim_active_power_setpoint__wtg_sim",
                "target_point_id": "sim_active_power_setpoint__wtg_sim",
            },
        ],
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
    for name, device_id, port in (
        ("gateway-sim:gw-wtg-sim01", "WTG_SIM01", 15020),
        ("gateway-sim:gw-wtg-i104", "WTG_I104_SIM", 2404),
        ("gateway-sim:gw-wtg-ads", "WTG_ADS_SIM", 48898),
    ):
        db.execute(
            "INSERT INTO task_gateway VALUES (?,?,?,?,?,?,?,?)",
            (
                name,
                "gateway-g2",
                device_id,
                "127.0.0.1",
                port,
                json.dumps(
                    {
                        "enabled": False,
                        "target": {"kind": "none"},
                        "mappings": [],
                        "simulation": {
                            "endpoint": "data-generator:50061",
                            "token_env": "WIND_HUB_GATEWAY_GENERATOR_TOKEN",
                            "scenario_id": "wind-plant-modbus",
                        },
                    }
                ),
                0,
                "G2",
            ),
        )
    db.execute(
        "INSERT INTO task_delivery VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            "gateway_meter_sim-wtg_sim_physical-acq",
            "sink-main",
            "collector",
            "simulation-listen",
            "all",
            "meter-g1",
            "business",
            "realtime",
            "periodic",
            1000,
            1,
            0.0,
            0.0,
            5000,
            None,
            None,
            None,
            json.dumps(
                [
                    {
                        "source_device_id": "WTG_SIM01",
                        "source_point_id": "actual_active_power",
                        "variable_id": "emsPowAct",
                        "conversion": "w_to_kw",
                    },
                    {
                        "source_device_id": "WTG_SIM01",
                        "source_point_id": "actual_active_power",
                        "variable_id": "sim_active_power__wtg_sim",
                    },
                ]
            ),
            1,
            "G1 meter",
            "mod",
            0,
        ),
    )
    try:
        yield db
    finally:
        db.close()


def test_three_independent_g1_interfaces_and_real_feedback(
    config_db: sqlite3.Connection,
) -> None:
    provision(config_db, feedback_points=_FEEDBACK)
    rows = config_db.execute(
        "SELECT t.id,t.device_id,d.protocol,t.control FROM task_gateway t "
        "JOIN inst_device d ON d.id=t.device_id "
        "WHERE t.gateway_id='gateway-g1' ORDER BY t.id"
    ).fetchall()
    assert len(rows) == 3
    assert len({row[1] for row in rows}) == 3
    assert {row[2] for row in rows} == {"modbus"}
    assert {json.loads(row[3])["target"]["endpoint"] for row in rows} == {"commander:53052"}
    base_control = json.loads(next(row[3] for row in rows if row[0] == "gateway:gw-g1-wtg"))
    assert [item["variable_id"] for item in base_control["mappings"]] == ["ctrlActPow"]
    assert base_control["mappings"][0]["target_device_id"] == "WTG_SIM01"
    cleaned = config_db.execute(
        "SELECT target_mappings FROM task_delivery WHERE id='gateway_meter_int'"
    ).fetchone()
    assert cleaned is not None
    assert [item["variable_id"] for item in json.loads(cleaned[0])] == ["emsPowAct"]
    assert {
        json.loads(row[3])["mappings"][0]["target_device_id"]
        for row in rows
        if row[0] != "gateway:gw-g1-wtg"
    } == {"WTG_ADS_SIM", "WTG_I104_SIM"}
    assert {row[0] for row in config_db.execute("SELECT device_id FROM inst_dev_ext_modbus")} == {
        "WTG_SIM01",
        "DCEMS_G1_MODBUS",
        "DCEMS_G1_ADS",
        "DCEMS_G1_IEC104",
    }
    pad = config_db.execute(
        "SELECT e.address FROM pt_member m JOIN pt_point_ext_modbus e "
        "ON e.point_name=m.point_name AND e.point_set_id=m.point_set_id "
        "WHERE m.table_name='dcems_g1_interface_modbus' "
        "AND m.point_set_id='dcems_g1_padding' ORDER BY e.address"
    ).fetchall()
    assert [row[0] for row in pad] == list(range(12800, 12808))
    assert (
        config_db.execute(
            "SELECT COUNT(*) FROM pt_member WHERE table_name='modbus_wtg_sim'"
        ).fetchone()[0]
        == 49
    )
    assert (
        config_db.execute(
            "SELECT COUNT(*) FROM pt_member WHERE table_name='dcems_g1_interface_modbus'"
        ).fetchone()[0]
        == 57
    )
    assert config_db.execute("SELECT COUNT(*) FROM task_commander").fetchone()[0] == 2
    g2_modbus = config_db.execute(
        "SELECT control FROM task_gateway WHERE id='gateway-sim:gw-wtg-sim01'"
    ).fetchone()
    assert g2_modbus is not None
    assert json.loads(g2_modbus[0])["simulation"]["endpoint"] == "data-generator:53061"
    delivery_rows = config_db.execute(
        "SELECT d.id,d.target_mappings,e.gateway_id FROM task_delivery d "
        "JOIN inst_sink_ext_gateway e ON d.sink_id=e.sink_id "
        "WHERE d.id LIKE 'int-dcems-meter-%'"
    ).fetchall()
    assert len(delivery_rows) == 2
    assert {json.loads(row[1])[0]["source_device_id"] for row in delivery_rows} == {
        "WTG_ADS_SIM",
        "WTG_I104_SIM",
    }
    assert all(row[2].startswith("gateway:gw-g1-wtg-") for row in delivery_rows)
    provision(config_db, feedback_points=_FEEDBACK)
    assert config_db.execute("SELECT COUNT(*) FROM task_gateway").fetchone()[0] == 6
    assert config_db.execute("SELECT COUNT(*) FROM task_delivery WHERE enabled").fetchone()[0] == 3
    assert not config_db.execute("PRAGMA foreign_key_check").fetchall()


def test_conflicting_listen_port_fails_closed(config_db: sqlite3.Connection) -> None:
    config_db.execute(
        "INSERT INTO inst_device VALUES (?,?,?,?,?,?,?,?,?)",
        (
            "DCEMS_CONFLICT",
            "conflicting interface",
            "mod",
            "farm-1",
            "modbus",
            "127.0.0.1",
            15022,
            1,
            "test",
        ),
    )
    config_db.execute(
        "INSERT INTO task_gateway VALUES (?,?,?,?,?,?,?,?)",
        ("conflict", "gateway-g1", "DCEMS_CONFLICT", "127.0.0.1", 15022, "{}", 0, ""),
    )
    with pytest.raises(ValueError, match="already occupied"):
        provision(config_db)


def test_missing_feedback_point_is_rejected(config_db: sqlite3.Connection) -> None:
    with pytest.raises(ValueError, match="source point missing"):
        provision(config_db, feedback_points={"iec104": "missing", "ads": "actual_active_power"})


def test_control_setpoint_is_not_accepted_as_physical_feedback(
    config_db: sqlite3.Connection,
) -> None:
    with pytest.raises(ValueError, match="measured power"):
        provision(
            config_db,
            feedback_points={
                "iec104": "active_power_setpoint",
                "ads": "actual_active_power",
            },
        )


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
    with pytest.raises(ValueError, match="G2 simulation token reference is required"):
        provision(config_db)
    provision(
        config_db,
        generator_endpoint="data-generator:53061",
        generator_token_env="WIND_HUB_GATEWAY_GENERATOR_TOKEN",
    )
    g2 = config_db.execute(
        "SELECT control FROM task_gateway WHERE id='gateway-sim:gw-wtg-ads'"
    ).fetchone()
    assert g2 is not None
    assert json.loads(g2[0])["simulation"]["scenario_id"] == "wind-plant-ads"


@pytest.mark.parametrize("source_device_ids", ((), ("WTG_ADS_SIM",)))
def test_control_world_rejects_missing_modbus_source_without_writes(
    source_device_ids: tuple[str, ...],
) -> None:
    """源码缺少 WTG_SIM01 时在创建隔离 Generator Task 前明确拒绝。"""
    with sqlite3.connect(":memory:") as db:
        db.executescript(
            """
            CREATE TABLE meta_protocol_datatype(
                protocol TEXT, raw_dtype TEXT, size INTEGER, description TEXT
            );
            CREATE TABLE task_data_generator(
                id TEXT PRIMARY KEY, scenario TEXT, model_parameters TEXT
            );
            INSERT INTO meta_protocol_datatype
                VALUES ('ads', 'float32', 4, 'fixture');
            """
        )
        db.execute(
            "INSERT INTO task_data_generator(id,scenario,model_parameters) VALUES (?,?,?)",
            (
                "data-generator-sim:wind-plant-physical",
                json.dumps(
                    {"devices": [{"device_id": device_id} for device_id in source_device_ids]}
                ),
                json.dumps({"models": {"wtg_sim_physical": {"controller_mode": "ppc"}}}),
            ),
        )
        prior_writes = db.total_changes
        with pytest.raises(
            ValueError,
            match="WTG_SIM01 is missing from the source Generator scenario",
        ):
            supply_control_world(db)
        assert db.total_changes == prior_writes


def test_real_release_schema_on_disposable_copy(tmp_path: Path) -> None:
    """真实发行 DB 的 FK/UNIQUE/触发器不得被简化夹具的 PASS 替代。"""
    root = Path(__file__).resolve().parents[3]
    source = root / "deploy" / "windhub_configuration.sqlite3"
    vendor = root / "third_party" / "dc-ems" / "app" / "server" / "data.json"
    assert source.is_file() and vendor.is_file()
    frozen_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    copy = tmp_path / "configuration.sqlite3"
    sql = "SELECT name,sql FROM sqlite_schema WHERE type='trigger' ORDER BY name"
    with sqlite3.connect(f"file:{source}?mode=ro", uri=True) as baseline:
        triggers = baseline.execute(sql).fetchall()
    assert len(triggers) == 64
    assert all("serv_commander_nats_urls" not in name for name, _ in triggers)
    assert {"dependency_connect", "dependency_rebind", "infrastructure_bound", "server_bound"} <= {
        name for name, _ in triggers
    }
    rehearsal = rehearse(source, copy)
    assert rehearsal["sha256"] == hashlib.sha256(copy.read_bytes()).hexdigest()
    catalog = _contract(vendor)
    apply(copy, catalog)
    aligned_hash = hashlib.sha256(copy.read_bytes()).digest()
    assert apply(copy, catalog) == 0
    assert hashlib.sha256(copy.read_bytes()).digest() == aligned_hash
    with sqlite3.connect(copy) as db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE")
        # 发行 Seed 本身不含 ADS/IEC104 twin，必须明确先创建隔离世界。
        with pytest.raises(ValueError, match="missing isolated control configuration"):
            provision(db)
        db.rollback()
        db.execute("BEGIN IMMEDIATE")
        supply_control_world(db)
        local_scenario = db.execute(
            "SELECT scenario FROM task_data_generator WHERE id='wind-plant-modbus'"
        ).fetchone()
        assert local_scenario is not None
        assert [device["device_id"] for device in json.loads(local_scenario[0])["devices"]] == [
            "WTG_SIM01"
        ]
        provision(db, feedback_points={"iec104": "active_power", "ads": "active_power"})
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert [tuple(row) for row in db.execute(sql)] == triggers
        db.commit()
        db.execute("BEGIN IMMEDIATE")
        provision(db, feedback_points={"iec104": "active_power", "ads": "active_power"})
        db.commit()
    assert hashlib.sha256(source.read_bytes()).hexdigest() == frozen_hash
    reader = ConfigurationReader(copy)
    specs = (
        (config_pb.SERVICE_GATEWAY, "gateway-g1", build_gateway_runtime),
        (config_pb.SERVICE_GATEWAY, "gateway-g2", build_gateway_runtime),
        (config_pb.SERVICE_COMMANDER, "commander-main", commander_plan),
        (config_pb.SERVICE_SINK, "sink-main", sink_plan),
        (config_pb.SERVICE_DATA_GENERATOR, "data-generator", generator_plan),
    )
    for service_type, service_id, assemble in specs:
        reply = reader.get_runtime_config(service_type, service_id)
        plan = assemble(ConfigSource(config_hash=reply.config_hash, config=reply))
        assert plan is not None
    g1 = reader.get_runtime_config(config_pb.SERVICE_GATEWAY, "gateway-g1")
    active = [task for task in g1.gateway.tasks if task.effective_enabled]
    assert len(active) == 3
    assert {task.device_id for task in active} == {
        "DCEMS_G1_MODBUS",
        "DCEMS_G1_IEC104",
        "DCEMS_G1_ADS",
    }
    assert {device.protocol for device in g1.gateway.devices} == {"modbus"}
    commander = reader.get_runtime_config(config_pb.SERVICE_COMMANDER, "commander-main")
    assert not any(
        device.device_id.startswith("DCEMS_G1_") for device in commander.commander.devices
    )


def test_int_draft_rewrites_independent_gateway_tasks_without_changing_plc_identity() -> None:
    variants: dict[str, dict[str, Any]] = {}
    for protocol, device in (
        ("modbus", "WTG_SIM01"),
        ("iec104", "WTG_I104_SIM"),
        ("ads", "WTG_ADS_SIM"),
    ):
        variants[protocol] = {
            "protocol": protocol,
            "source_device_id": device,
            "source_point_id": "actual_active_power",
            "generator": {"device_id": device},
            "gateway_g1": {"gateway_id": "old-placeholder", "endpoint": "127.0.0.1:50073"},
        }
    draft = {
        "isolated": True,
        "segments": {"XMOD-TC-004-01": {"protocols": variants}},
    }
    supplied, feedback = rewrite_int_draft(draft)
    actual = supplied["segments"]["XMOD-TC-004-01"]["protocols"]
    assert actual["modbus"]["gateway_g1"]["gateway_id"] == "gateway:gw-g1-wtg"
    assert actual["ads"]["gateway_g1"]["gateway_id"] == "gateway:gw-g1-wtg-ads"
    assert actual["iec104"]["gateway_g1"]["gateway_id"] == "gateway:gw-g1-wtg-iec104"
    assert all(
        actual[name]["generator"]["device_id"] == variants[name]["generator"]["device_id"]
        for name in variants
    )
    assert all(variants[name]["gateway_g1"]["gateway_id"] == "old-placeholder" for name in variants)
    assert feedback == {"iec104": "actual_active_power", "ads": "actual_active_power"}


def test_int_draft_rejects_wrong_physical_identity() -> None:
    with pytest.raises(ValueError, match="three real PLC"):
        rewrite_int_draft({"isolated": True, "segments": {}})
