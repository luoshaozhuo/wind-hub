"""Assemble the formal D12 E2E manifest (operator draft, live identities)."""
import json

B = "windhub-int-business-20261212-wx01"
C = "windhub-int-config-20261212-wx01"
I = "windhub-int-infra-20261212-wx01"
V = "windhub-int-dcems-20261212-wx01"
FP = "sha256:e20f6147b77e56651e79a2a5deab3dc6213b13a00bf7f6e4a8f485ec0ce0efae"
VEND = "sha256:30779cafbfc62090718db55e93c9bb857b2f7e831dad4ccc927cd8a137fe4e4e"
HASH = "effef634b87deb94516c6d46463529d81165b366ddfec641f7952ff8fea80506"
SQL = (
    "SELECT 'd10001' AS device_id, 'emsPowAct' AS point_id, "
    "(tm AT TIME ZONE 'UTC') AS sample_time, ems_pow_act * 1000 AS actual_value, "
    "'GOOD' AS quality FROM data.d_d10001 WHERE ems_pow_act IS NOT NULL"
)

manifest = {
    "isolated": True,
    "run_id": "d12-20261212-wx01",
    "source_sha": "cf39a4d5b351b6d7ebb5d61b21368ae0e9d882c7",
    "first_party_image_id": FP,
    "vendor_image_id": VEND,
    "business_project": B,
    "configuration_project": C,
    "infrastructure_project": I,
    "scenarios": {f"E2E-0{i}": f"isolated closed-loop scenario {i} (wx01 run)" for i in range(1, 7)},
    "control_cases": {f"CTRL-{i:02d}": f"authorized single-point control case {i}" for i in range(1, 7)},
    "control_safety": {f"CTRL-{i:02d}": f"fail-closed control safety case {i}" for i in range(7, 11)},
    "generator": {
        "endpoint": "127.0.0.1:53061",
        "scenario_id": "wind-plant-modbus",
        "device_id": "WTG_SIM01",
        "point_id": "sim_active_power__wtg_sim",
        "token_env": "WIND_HUB_D12_GENERATOR_TOKEN",
        "inject_token_env": "WIND_HUB_D12_GENERATOR_INJECT_TOKEN",
        "recording_dir": "/tmp/windhub-int-recordings-20261212-wx01",
        "container": f"{B}-data-generator-1",
    },
    "redis": {
        "url_env": "WIND_HUB_D12_REDIS_URL",
        "key": "windhub:simulation:collector-realtime:WTG_SIM01:sim_active_power__wtg_sim",
        "container": f"{I}-redis-1",
        "device_id": "WTG_SIM01",
        "point_id": "sim_active_power__wtg_sim",
    },
    "storage": {
        "endpoint": "127.0.0.1:51110",
        "wind_farm_id": "simulation",
        "device_id": "WTG_SIM01",
        "point_id": "sim_active_power__wtg_sim",
        "token_env": "WIND_HUB_D12_STORAGE_TOKEN",
        "container": f"{B}-storage-1",
        "backup_enabled": False,
        "export_token_env": "WIND_HUB_D12_STORAGE_EXPORT_TOKEN",
        "backup_token_env": "WIND_HUB_D12_STORAGE_BACKUP_TOKEN",
    },
    "tdengine": {
        "url_env": "WIND_HUB_D12_TDENGINE_URL",
        "auth_env": "WIND_HUB_D12_TDENGINE_BASIC",
        "sql": "SELECT device_id, 'sim_active_power__wtg_sim' AS point_id, ts, p_sim_active_power__wtg_sim_93391d961833e080 AS sample_value, quality FROM wh_simulation_f1f604fc141a8b4c.st_pt_cda67bc42e290435060928529a7f990af_3faadcef0b20e2be WHERE device_id = 'WTG_SIM01' AND p_sim_active_power__wtg_sim_93391d961833e080 IS NOT NULL",
        "container": f"{I}-tdengine-1",
    },
    "dcems": {
        "db_container": f"{V}-dc-ems-db-1",
        "db_password_env": "WIND_HUB_D12_DCEMS_DB_PASSWORD",
        "compose_project": V,
        "database": "ems",
        "user_env": "WIND_HUB_D12_DCEMS_DB_USER",
        "sql": SQL,
        "url_env": "WIND_HUB_D12_DCEMS_URL",
        "username_env": "WIND_HUB_D12_DCEMS_WEB_USER",
        "password_env": "WIND_HUB_D12_DCEMS_WEB_PASSWORD",
        "device_id": "d10001",
        "control_point": "ctrlActPow",
        "command_value_kw": 450,
        "expected_feedback_w": 450000,
        "feedback_point": "emsPowAct",
        "feedback_sql": SQL,
        "source_device_id": "WTG_SIM01",
        "source_point_id": "sim_active_power__wtg_sim",
        "measurement_point_id": "emsPowAct",
        "server_container": f"{V}-dc-ems-server-1",
    },
    "tolerance": {"seconds": 3, "value_relative": 0.005, "storage_seconds": 0.02},
    "commander": {
        "endpoint": "127.0.0.1:53052",
        "container": f"{B}-commander-1",
        "token_env": "WIND_HUB_D12_COMMANDER_TOKEN",
        "gateway_query_token_env": "WIND_HUB_D12_COMMANDER_GATEWAY_TOKEN",
    },
    "gateway_g1": {
        "endpoint": "127.0.0.1:50073",
        "container": f"{B}-gateway-g1-1",
        "token_env": "WIND_HUB_D12_GATEWAY_TOKEN",
        "gateway_id": "gateway:gw-g1-wtg",
    },
    "gateway_g2": {
        "endpoint": "127.0.0.1:53073",
        "container": f"{B}-gateway-g2-1",
        "token_env": "WIND_HUB_D12_GATEWAY2_TOKEN",
        "gateway_id": "gateway-g2",
    },
    "configuration": {
        "endpoint": "127.0.0.1:50051",
        "container": f"{C}-configuration-1",
        "schema_version": "2.1.0",
        "token_env": "WIND_HUB_D12_CONFIGURATION_TOKEN",
        "expected_config_hash": HASH,
    },
    "nats": {"container": f"{I}-nats-1"},
    "kafka": {"container": f"{I}-kafka-1"},
    "recovery": {
        "settle_seconds": 30,
        "max_dataloss": 0,
        "fault_hold_seconds": 7,
        "min_source_persisted_fraction": {"nats": "0.9", "kafka": "0.9", "redis": "0.9", "tdengine": "0.9"},
    },
    "services": {
        "collector-realtime": {"container": f"{B}-collector-realtime-1", "endpoint": "127.0.0.1:53051"},
        "collector-reliable": {"container": f"{B}-collector-reliable-1", "endpoint": "127.0.0.1:50054"},
        "sink": {"container": f"{B}-sink-1", "endpoint": "127.0.0.1:50053"},
        "storage": {"container": f"{B}-storage-1", "endpoint": "127.0.0.1:51110"},
    },
    "config_hash": HASH,
}
out = "/tmp/wx2-rc01/evidence/d12-manifest.json"
with open(out, "w") as f:
    f.write(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
print("d12 manifest:", out)
