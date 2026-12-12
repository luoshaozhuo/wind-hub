"""Provision an isolated INT test Configuration copy with real three-protocol G2 supply.

Operates only on a disposable copy of the release source Seed; never writes the
release source. Adds IEC104/ADS simulated WTG devices, G2 tasks and Generator
scenarios reusing the standard physical models and existing protocol point sets.
"""
from __future__ import annotations

import json
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

REPO = Path(sys.argv[1]).resolve()
RUN_DIR = Path(sys.argv[2]).resolve()
SOURCE = REPO / "deploy" / "windhub_configuration.sqlite3"
STAGED = RUN_DIR / "config-staged.sqlite3"
TARGET = RUN_DIR / "config.sqlite3"

G2_IP = "192.168.40.10"

# Configuration requires the migrated 2.1.0 release schema (same as B2 staging).
subprocess.run(
    [sys.executable, "-m", "scripts.rehearse_configuration_schema",
     "--source", str(SOURCE), "--output", str(STAGED)],
    cwd=REPO, check=True, capture_output=True, text=True, timeout=120,
)
shutil.copyfile(STAGED, TARGET)
STAGED.unlink()
db = sqlite3.connect(TARGET)
db.row_factory = sqlite3.Row

base = db.execute("SELECT scenario, model_parameters FROM task_data_generator").fetchone()
base_scenario = json.loads(base["scenario"])
model_parameters = json.loads(base["model_parameters"])
local_model = json.loads(json.dumps(model_parameters["models"]["wtg_sim_physical"]))
local_model["controller_mode"] = "local"
model_parameters["models"]["wtg_sim_local"] = local_model
model_parameters = json.dumps(model_parameters, ensure_ascii=False, separators=(",", ":"))
weather = base_scenario["weather"]
source_cfg = base_scenario["source"]

# --- own ADS point set with canonical dtype spellings (FIND-B: migrated
# gw2mw set + G2 ADS codec vocabulary mismatch; INSERT-only test supply) ---
# Vocabulary alias rows (test copy only): the schema enforces ADS dtype names
# via FK to meta_protocol_datatype('ads') (BOOL/REAL/INT/...), while the G2/collector
# ADS codecs accept only canonical names (float32/...). FIND-B production defect;
# the alias keeps the test copy self-consistent and the ADS chain real.
db.execute("INSERT OR IGNORE INTO meta_protocol_datatype (protocol, raw_dtype, size, description) VALUES ('ads','float32',4,'canonical float32 alias for ADS REAL (INT test supply)')")
db.execute("INSERT INTO pt_set (id, name, description) VALUES ('int_ads_local','int_ads_local','INT test supply canonical ADS set')")
db.execute(
    "INSERT INTO dev_model (id, name, device_type, point_table_name, description) VALUES ('wtg_ads_local','wtg_ads_local','turbine','int_ads_local','INT test supply ADS WTG')",
)
db.execute("INSERT INTO pt_table (name, protocol, description) VALUES ('int_ads_local','ads','INT test supply ADS table')")
for pname in (".PITCH_POSITION_BLADE_1", ".PITCH_POSITION_BLADE_2"):
    src = db.execute(
        "SELECT business_point_name, raw_unit, scale, offset FROM pt_point WHERE name=? AND set_id='gw2mw'",
        (pname,),
    ).fetchone()
    db.execute(
        "INSERT INTO pt_point (name, set_id, protocol, raw_dtype, business_point_name, raw_unit, scale, offset, description) "
        "VALUES (?,?,?,?,?,?,?,?,?)",
        (pname, "int_ads_local", "ads", "float32", src[0], src[1], src[2], src[3], "INT test supply point"),
    )
    ext = db.execute(
        "SELECT symbol, index_group, index_offset FROM pt_point_ext_ads WHERE point_name=? AND point_set_id='gw2mw'",
        (pname,),
    ).fetchone()
    db.execute(
        "INSERT INTO pt_point_ext_ads (point_name, point_set_id, symbol, index_group, index_offset) VALUES (?,?,?,?,?)",
        (pname, "int_ads_local", ext[0], ext[1], ext[2]),
    )
    db.execute(
        "INSERT INTO pt_member (table_name, point_name, point_set_id) VALUES ('int_ads_local', ?, 'int_ads_local')",
        (pname,),
    )

db.executemany(
    "INSERT OR IGNORE INTO dev_group (\"group\", description, farm_id) VALUES (?,?,?)",
    [
        ("simulation-listen", "INT test supply listen-mode devices", "simulation"),
        ("simulation-ads-parked", "INT test supply parked ADS device (FIND-B)", "simulation"),
    ],
)

db.execute(
    "INSERT INTO dev_model (id, name, device_type, point_table_name, description) "
    "VALUES (?,?,?,?,?)",
    ("wtg_iec104_sim", "wtg_iec104_sim", "turbine", "iec104", "INT test supply: IEC104 WTG"),
)

devices = [
    ("WTG_I104_SIM", "WTG_I104_SIM", "wtg_iec104_sim", "simulation", "simulation-listen",
     "iec104", G2_IP, 2404),
    ("WTG_ADS_SIM", "WTG_ADS_SIM", "wtg_ads_local", "simulation", "simulation",
     "ads", G2_IP, 48898),
]
for dev_id, name, model_id, farm, grp, proto, ip, port in devices:
    db.execute(
        "INSERT INTO inst_device (id, name, model_id, farm_id, \"group\", protocol, ip, port, enabled, description) "
        "VALUES (?,?,?,?,?,?,?,?,1,?)",
        (dev_id, name, model_id, farm, grp, proto, ip, port, "INT test supply device"),
    )

db.executescript("""
CREATE TABLE _ext_i104_new (
    device_id TEXT PRIMARY KEY, k INTEGER NOT NULL DEFAULT 12, w INTEGER NOT NULL DEFAULT 8,
    t0_ms INTEGER, t1_ms INTEGER, t2_ms INTEGER, t3_ms INTEGER);
INSERT INTO _ext_i104_new SELECT * FROM inst_dev_ext_iec104;
DROP TABLE inst_dev_ext_iec104;
ALTER TABLE _ext_i104_new RENAME TO inst_dev_ext_iec104;
CREATE TABLE _ext_ads_new (
    device_id TEXT PRIMARY KEY, target_net_id TEXT, twincat_version TEXT,
    route_auto_add INTEGER, notification_interval_ms INTEGER, notification_trigger TEXT);
INSERT INTO _ext_ads_new SELECT * FROM inst_dev_ext_ads;
DROP TABLE inst_dev_ext_ads;
ALTER TABLE _ext_ads_new RENAME TO inst_dev_ext_ads;
""")
db.execute(
    "INSERT INTO inst_dev_ext_iec104 (device_id, k, w, t0_ms, t1_ms, t2_ms, t3_ms) "
    "VALUES ('WTG_I104_SIM', 12, 8, NULL, NULL, NULL, NULL)",  # FIND-D: driver rejects *_ms names
)
db.execute(
    "INSERT INTO inst_dev_ext_ads (device_id, target_net_id, twincat_version, route_auto_add, "
    "notification_interval_ms, notification_trigger) VALUES ('WTG_ADS_SIM', '127.0.0.1.1.5', '2', NULL, NULL, NULL)",  # FIND-E: strict-bool rejects int
)


def control(_scenario_id: str) -> str:
    return json.dumps(
        {"enabled": False, "target": {"kind": "none"}, "mappings": []},
        separators=(",", ":"),
    )


tasks = [
    ("gateway-sim:gw-wtg-i104", "WTG_I104_SIM", G2_IP, 2404,
     control("data-generator-sim:wind-plant-iec104")),
    ("gateway-sim:gw-wtg-ads", "WTG_ADS_SIM", G2_IP, 48898,
     control("data-generator-sim:wind-plant-ads")),
]
for task_id, dev_id, host, port, ctrl in tasks:
    db.execute(
        "INSERT INTO task_gateway (id, gateway_id, device_id, listen_host, listen_port, control, enabled, description) "
        "VALUES (?,?,?,?,?,?,1,?)",
        (task_id, "gateway-g2", dev_id, host, port, ctrl, "INT test supply task"),
    )


def scenario(dev_id: str, model_ref: str, points: list[dict], gw_id: str, mapping: dict) -> str:
    return json.dumps(
        {
            "description": f"INT isolated supply for {dev_id}",
            "source": source_cfg,
            "weather": weather,
            "devices": [
                {
                    "device_id": dev_id,
                    "weather_ref": "site-a",
                    "model_ref": model_ref,
                    "points": points,
                }
            ],
            "gateways": (
                [{"device_id": dev_id, "gateway_id": gw_id, "variable_mapping": mapping}]
                if gw_id
                else []
            ),
            "version": "1.0.0",
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )


scenarios = [
    (
        "data-generator-sim:wind-plant-iec104",
        scenario(
            "WTG_I104_SIM",
            "wtg_sim_local",
            [
                {"point_id": "active_power", "variable_id": "active_power"},
                {"point_id": "active_power_setpoint", "variable_id": "active_power_setpoint"},
                {"point_id": "device_running", "variable_id": "running_status"},
            ],
            "gateway-sim:gw-wtg-i104",
            {
                "active_power": "active_power",
                "active_power_setpoint": "active_power_setpoint",
                "device_running": "device_running",
            },
        ),
    ),
    (
        "data-generator-sim:wind-plant-ads",
        scenario(
            "WTG_ADS_SIM",
            "wtg_sim_local",
            [
                {"point_id": ".PITCH_POSITION_BLADE_1", "variable_id": "pitch_angle_1"},
                {"point_id": ".PITCH_POSITION_BLADE_2", "variable_id": "pitch_angle_2"},
            ],
            "gateway-sim:gw-wtg-ads",
            {
                ".PITCH_POSITION_BLADE_1": ".PITCH_POSITION_BLADE_1",
                ".PITCH_POSITION_BLADE_2": ".PITCH_POSITION_BLADE_2",
            },
        ),
    ),
]
for task_id, sc in scenarios:
    db.execute(
        "INSERT INTO task_data_generator (id, generator_id, scenario, model_parameters, enabled, description) "
        "VALUES (?,?,?,?,1,?)",
        (task_id, "data-generator", sc, model_parameters, "INT test supply scenario"),
    )

db.execute(
    "INSERT INTO task_collector (id, collector_id, device_group, point_group, interval_ms, enabled, description) "
    "VALUES ('collector-sim:listen_all', 'collector-realtime', 'simulation-listen', 'all', 1000, 1, 'INT test supply listen task')",
)
db.execute(
    "INSERT INTO task_delivery (id, sink_service_id, collector_id, device_group, point_group, sink_id, data_level, "
    "delivery_mode, policy, period_ms, absolute_threshold, relative_threshold, max_age_ms, retry_base_ms, retry_max_ms, "
    "dead_letter_subject, target_mappings, enabled, description) "
    "VALUES ('ems_power_sim_x104', 'sink-main', 'collector-realtime', 'simulation-listen', 'all', 'ems_redis', 'protocol', "
    "'realtime', 'change_with_heartbeat', 100, 1.0, 0.01, 3000, NULL, NULL, NULL, NULL, 1, 'INT test supply realtime outlet')",
)

members = [
    (".PITCH_POSITION_BLADE_1", "int_ads_local"),
    (".PITCH_POSITION_BLADE_2", "int_ads_local"),
    ("active_power", "iec104_wtg"),
    ("active_power_setpoint", "iec104_wtg"),
    ("device_running", "iec104_wtg"),
    (".PITCH_POSITION_BLADE_1", "gw2mw"),
    (".PITCH_POSITION_BLADE_2", "gw2mw"),
]
for point, set_id in members:
    db.execute(
        "INSERT OR IGNORE INTO pt_point_group (point_name, point_set_id, \"group\") VALUES (?,?, 'all')",
        (point, set_id),
    )

db.commit()
rows = db.execute("SELECT COUNT(*) FROM inst_device").fetchone()[0]
tasks_n = db.execute("SELECT COUNT(*) FROM task_gateway").fetchone()[0]
gens = [g[0] for g in db.execute("SELECT id FROM task_data_generator")]
db.close()
print(f"PROVISIONED devices={rows} gateway_tasks={tasks_n}")
print("GEN_TASKS:", gens)
print(f"CONFIG_COPY={TARGET}")
