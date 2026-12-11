"""Extend the disposable INT config copy with per-protocol G1/Commander control wiring.

INSERT/UPDATE only on the test-owned config.sqlite3 copy (never the release seed).
Mirrors the existing D10 supply pattern (gateway:gw-g1-wtg / commander-sim:WTG_SIM01).
"""
from __future__ import annotations

import json
import sqlite3
import sys

DB = sys.argv[1] if len(sys.argv) > 1 else "/tmp/fe/config.sqlite3"
db = sqlite3.connect(DB)

G1_COMMON = {
    "enabled": True,
    "target": {
        "kind": "commander",
        "endpoint": "commander:50052",
        "token_env": "WIND_HUB_GATEWAY_COMMANDER_TOKEN",
        "request_timeout_ms": 2000,
        "queue_capacity": 1024,
        "max_inflight": 1,
    },
    "simulation": {
        "endpoint": "data-generator:50061",
        "token_env": "WIND_HUB_GATEWAY_GENERATOR_TOKEN",
    },
}


def g1_control(scenario: str, mappings: list[dict]) -> str:
    c = json.loads(json.dumps(G1_COMMON))
    c["simulation"]["scenario_id"] = scenario
    c["mappings"] = mappings
    return json.dumps(c, ensure_ascii=False, separators=(",", ":"))


rows = [
    # G1 DCEMS-facing Modbus tasks (same 49-var register contract per turbine endpoint)
    (
        "gateway:gw-g1-wtg-i104", "gateway-g1", "WTG_I104_SIM", "192.168.50.10", 15022,
        g1_control("wind-plant-iec104", [
            {"variable_id": "sim_active_power_setpoint__wtg_sim", "target_point_id": "active_power_setpoint"},
            {"variable_id": "ctrlActPow", "target_point_id": "active_power_setpoint", "value_scale": 1000.0},
        ]),
        1, "E2E supply: G1 DCEMS outlet+control (iec104 PLC)",
    ),
    (
        "gateway:gw-g1-wtg-ads", "gateway-g1", "WTG_ADS_SIM", "192.168.50.10", 15023,
        g1_control("wind-plant-ads", [
            {"variable_id": "sim_active_power_setpoint__wtg_sim", "target_point_id": "active_power_setpoint"},
            {"variable_id": "ctrlActPow", "target_point_id": "active_power_setpoint", "value_scale": 1000.0},
        ]),
        1, "E2E supply: G1 DCEMS outlet+control (ads PLC)",
    ),
]
db.executemany(
    "INSERT OR REPLACE INTO task_gateway (id, gateway_id, device_id, listen_host, listen_port, control, enabled, description) "
    "VALUES (?,?,?,?,?,?,?,?)",
    rows,
)

# G2 command targets for the iec104/ads protocol servers (were target=none)
for task_id, device, scenario in (
    ("gateway-sim:gw-wtg-i104", "WTG_I104_SIM", "wind-plant-iec104"),
    ("gateway-sim:gw-wtg-ads", "WTG_ADS_SIM", "wind-plant-ads"),
):
    control = g1_control(scenario, [
        {"variable_id": "active_power_setpoint", "target_point_id": "active_power_setpoint"},
    ])
    db.execute("UPDATE task_gateway SET control=? WHERE id=?", (control, task_id))

# Commander routing for the two new control chains
db.executemany(
    "INSERT OR REPLACE INTO task_commander (id, commander_id, device_id, gateway_task_id, enabled, description) "
    "VALUES (?,?,?,?,?,?)",
    [
        ("commander-sim:WTG_I104_SIM", "commander-main", "WTG_I104_SIM", "gateway-sim:gw-wtg-i104", 1, "E2E supply: G1 control routing (iec104)"),
        ("commander-sim:WTG_ADS_SIM", "commander-main", "WTG_ADS_SIM", "gateway-sim:gw-wtg-ads", 1, "E2E supply: G1 control routing (ads)"),
    ],
)
db.commit()
for r in db.execute("SELECT id, gateway_id, device_id, listen_port FROM task_gateway WHERE gateway_id='gateway-g1'"):
    print("G1_TASK", r)
for r in db.execute("SELECT id, device_id, gateway_task_id, enabled FROM task_commander"):
    print("CMD_ROUTE", r)
db.close()
print("CONTROL_WIRING_EXTENDED", DB)
