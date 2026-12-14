"""Assemble the round-24 D12 draft (operator input) from live identities.

World: 10-turbine control-10 supply (WTG_CTRL001..010 / DCEMS d10001..d10010).
Known supply gap (reported, not papered over): control-10 scenario has no
grid-frequency/ROCOF injection points, so CTRL-05/06 dg_disturbance phases are
emitted with empty input_updates and will not fake PFR/INR physics.
"""
import json

RUN = "20261214rq24a"
B = f"windhub-d12-business-{RUN}"
C = f"windhub-d12-config-{RUN}"
I = f"windhub-d12-infra-{RUN}"
V = f"windhub-d12-dcems-{RUN}"
SHA = "[REDACTED-HEX]"
HASH = "[REDACTED-HEX]"
SCHEMA = "2.1.0"

DEV = "WTG_CTRL001"
PT = "sim_active_power__wtg_sim"
PT_COL = "p_sim_active_power__wtg_sim_93391d961833e080"
TB = "wh_simulation_f1f604fc141a8b4c.tb_wtg_ctrl001_092871632538d5d5"


def dcems_feedback_sql(dc: str) -> str:
    return (
        f"SELECT '{dc}' AS device_id, 'emsPowAct' AS point_id, "
        f"(tm AT TIME ZONE 'UTC') AS sample_time, ems_pow_act * 1000 AS actual_value, "
        f"'GOOD' AS quality FROM data.d_{dc} WHERE ems_pow_act IS NOT NULL"
    )


def p_measurement(dc: str, low: float, high: float, samples: int = 5) -> dict:
    return {
        "sql": dcems_feedback_sql(dc),
        "dcems_device_id": dc,
        "dcems_point_id": "emsPowAct",
        "source_device_id": f"WTG_CTRL{dc[-3:]}",
        "source_point_id": PT,
        "lower": low,
        "upper": high,
        "min_samples": samples,
    }


def q_measurement(dc: str, low: float, high: float, samples: int = 5) -> dict:
    return {
        "sql": (
            f"SELECT '{dc}' AS device_id, 'emsPowReact' AS point_id, "
            f"(tm AT TIME ZONE 'UTC') AS sample_time, ems_pow_react * 1000 AS actual_value, "
            f"'GOOD' AS quality FROM data.d_{dc} WHERE ems_pow_react IS NOT NULL"
        ),
        "dcems_device_id": dc,
        "dcems_point_id": "emsPowReact",
        "source_device_id": f"WTG_CTRL{dc[-3:]}",
        "source_point_id": "sim_reactive_power__wtg_sim",
        "lower": low,
        "upper": high,
        "min_samples": samples,
    }


def phase(kind, source, dc, point, value, measurements, direction, **extra):
    body = {
        "source": source,
        "dcems_device_id": dc,
        "control_point": point,
        "control_value": value,
        "input_updates": extra.pop("input_updates", []),
        "feedback_timeout_s": 90,
        "measurements": measurements,
        "phase_kind": kind,
        "expected_direction": direction,
    }
    body.update(extra)
    return body


TEN = [f"d100{i:02d}" for i in range(1, 11)]
P_FLAT = (-20000, 80000)
P_450 = (405000, 495000)
P_CAP = (2000000, 2500000)
Q_NEG = (-260000, -140000)
Q_POS = (140000, 260000)


def ten_p(low, high):
    return [p_measurement(dc, low, high) for dc in TEN]


def ten_q(low, high):
    return [q_measurement(dc, low, high) for dc in TEN]


control_cases = {
    "CTRL-01": {
        "id": "CTRL-01",
        "description": "device P/Q positive-negative-zero limits (10-unit control world)",
        "phases": [
            phase("p_positive", "dcems_web", "d10001", "ctrlActPow", 450,
                  [p_measurement("d10001", *P_450), q_measurement("d10001", -50000, 50000)],
                  "BASELINE"),
            phase("p_zero", "dcems_web", "d10001", "ctrlActPow", 0,
                  [p_measurement("d10001", *P_FLAT)],
                  "DOWN", minimum_delta=150000, maximum_recovery_error=60000),
            phase("q_negative", "dcems_web", "d10001", "ctrlReactPow", -200,
                  [p_measurement("d10001", *P_FLAT), q_measurement("d10001", *Q_NEG)],
                  "DOWN", minimum_delta=150000, maximum_recovery_error=60000),
            phase("limit", "dcems_web", "d10001", "ctrlActPow", 4500,
                  [p_measurement("d10001", *P_CAP)],
                  "LIMITED", maximum_delta=2600000),
        ],
    },
    "CTRL-02": {
        "id": "CTRL-02",
        "description": "start stop mode ramp inertia configuration",
        "phases": [
            phase("start_stop", "dcems_web", "d10001", "ctrlStart", 1,
                  [p_measurement("d10001", -20000, 2500000)],
                  "BASELINE"),
            phase("mode_change", "dcems_web", "d10001", "emsActCtrlMode", 1,
                  [p_measurement("d10001", -20000, 2500000)],
                  "LIMITED", maximum_delta=2500000),
            phase("rate_limit", "dcems_web", "d10001", "emsActPowerChangeRate", 10,
                  [p_measurement("d10001", -20000, 2500000)],
                  "LIMITED", maximum_delta=2500000),
            phase("inertia_setting", "dcems_web", "d10001", "emsActPowerSetInertia", 1,
                  [p_measurement("d10001", -20000, 2500000)],
                  "LIMITED", maximum_delta=2500000),
        ],
    },
    "CTRL-03": {
        "id": "CTRL-03",
        "description": "AGC whole-farm power allocation and constraints",
        "phases": [
            phase("nominal_agc", "dcems_web", "d10001", "ctrlActPow", 450,
                  ten_p(*P_450),
                  "BASELINE",
                  total_bounds=(3645000, 5355000)),
            phase("unreachable_target", "dcems_web", "d10001", "ctrlActPow", 9000,
                  ten_p(*P_CAP),
                  "UP",
                  minimum_delta=1000000, maximum_recovery_error=2000000,
                  total_bounds=(15000000, 26000000)),
            phase("disabled_unit", "dcems_web", "d10010", "ctrlActPow", 0,
                  [p_measurement(dc, *P_FLAT) for dc in TEN[:9]] + [p_measurement("d10010", *P_FLAT)],
                  "DOWN",
                  minimum_delta=500000, maximum_recovery_error=1500000,
                  total_bounds=(-200000, 2200000)),
        ],
    },
    "CTRL-04": {
        "id": "CTRL-04",
        "description": "AVC Q and voltage mode response",
        "phases": [
            phase("q_positive", "dcems_web", "d10001", "ctrlReactPow", 200,
                  ten_q(*Q_POS),
                  "BASELINE",
                  total_bounds=(1400000, 2600000)),
            phase("q_negative", "dcems_web", "d10001", "ctrlReactPow", -200,
                  ten_q(*Q_NEG),
                  "DOWN",
                  minimum_delta=150000, maximum_recovery_error=200000,
                  total_bounds=(-2600000, -1400000)),
            phase("voltage_mode", "dcems_web", "d10001", "emsActCtrlMode", 2,
                  ten_q(-300000, 300000),
                  "RECOVER",
                  maximum_recovery_error=350000,
                  total_bounds=(-3000000, 3000000)),
        ],
    },
    "CTRL-05": {
        "id": "CTRL-05",
        "description": (
            "PFR frequency deadband high low and recovery "
            "(SUPPLY GAP: control-10 scenario exposes no grid-frequency/ROCOF "
            "injection point; input_updates intentionally empty — do not treat "
            "as a physical PFR pass)"
        ),
        "phases": [
            phase("deadband", "dg_disturbance", "d10001", "ctrlActPow", 450,
                  [p_measurement("d10001", *P_450)], "BASELINE"),
            phase("high", "dg_disturbance", "d10001", "ctrlActPow", 450,
                  [p_measurement("d10001", *P_450)], "LIMITED", maximum_delta=200000),
            phase("recovery", "dg_disturbance", "d10001", "ctrlActPow", 450,
                  [p_measurement("d10001", *P_450)], "RECOVER",
                  maximum_recovery_error=200000),
        ],
    },
    "CTRL-06": {
        "id": "CTRL-06",
        "description": (
            "inertia ROCOF positive negative threshold recovery "
            "(SUPPLY GAP: control-10 scenario exposes no ROCOF injection point)"
        ),
        "phases": [
            phase("rising_rocof", "dg_disturbance", "d10001", "ctrlActPow", 450,
                  [p_measurement("d10001", *P_450)], "BASELINE"),
            phase("falling_rocof", "dg_disturbance", "d10001", "ctrlActPow", 450,
                  [p_measurement("d10001", *P_450)], "LIMITED", maximum_delta=200000),
            phase("recovery", "dg_disturbance", "d10001", "ctrlActPow", 450,
                  [p_measurement("d10001", *P_450)], "RECOVER",
                  maximum_recovery_error=200000),
        ],
    },
}

scenarios = {}
for i in range(1, 7):
    updates = []
    if i <= 4:
        updates = [{"device_id": DEV, "point_id": "wind_speed", "value": 12.0 + i}]
    scenarios[f"E2E-{i:02d}"] = {
        "scenario_id": "data-generator:control-10",
        "source": {"device_id": DEV, "point_id": PT},
        "input_updates": updates,
        "endpoints": {},
    }

manifest = {
    "isolated": True,
    "run_id": f"d10-{RUN}",
    "business_project": B,
    "configuration_project": C,
    "infrastructure_project": I,
    "generator": {
        "endpoint": "127.0.0.1:53061",
        "scenario_id": "data-generator:control-10",
        "device_id": DEV,
        "point_id": PT,
        "token_env": "WIND_HUB_D12_GENERATOR_TOKEN",
        "inject_token_env": "WIND_HUB_D12_GENERATOR_INJECT_TOKEN",
        "recording_dir": f"/tmp/windhub-d12-recordings-{RUN}",
        "container": f"{B}-data-generator-1",
    },
    "redis": {
        "url_env": "WIND_HUB_D12_REDIS_URL",
        "key": f"windhub:simulation:collector-realtime:{DEV}:{PT}",
        "container": f"{I}-redis-1",
        "device_id": DEV,
        "point_id": PT,
    },
    "storage": {
        "endpoint": "127.0.0.1:51110",
        "wind_farm_id": "simulation",
        "device_id": DEV,
        "point_id": PT,
        "token_env": "WIND_HUB_D12_STORAGE_TOKEN",
        "container": f"{B}-storage-1",
        "backup_enabled": False,
        "export_token_env": "WIND_HUB_D12_STORAGE_EXPORT_TOKEN",
        "backup_token_env": "WIND_HUB_D12_STORAGE_BACKUP_TOKEN",
    },
    "tdengine": {
        "url_env": "WIND_HUB_D12_TDENGINE_URL",
        "auth_env": "WIND_HUB_D12_TDENGINE_BASIC",
        "sql": (
            f"SELECT device_id, '{PT}' AS point_id, ts, {PT_COL} AS sample_value, quality "
            f"FROM {TB} WHERE device_id = '{DEV}' AND {PT_COL} IS NOT NULL"
        ),
        "quality_point_index": 57,
        "container": f"{I}-tdengine-1",
    },
    "dcems": {
        "db_container": f"{V}-dc-ems-db-1",
        "db_password_env": "WIND_HUB_D12_DCEMS_DB_PASSWORD",
        "compose_project": V,
        "database": "ems",
        "user_env": "WIND_HUB_D12_DCEMS_DB_USER",
        "sql": dcems_feedback_sql("d10001"),
        "url_env": "WIND_HUB_D12_DCEMS_URL",
        "username_env": "WIND_HUB_D12_DCEMS_WEB_USER",
        "password_env": "WIND_HUB_D12_DCEMS_WEB_PASSWORD",
        "device_id": "d10001",
        "control_point": "ctrlActPow",
        "command_value_kw": 450,
        "expected_feedback_w": 450000,
        "feedback_point": "emsPowAct",
        "feedback_sql": dcems_feedback_sql("d10001"),
        "source_device_id": DEV,
        "source_point_id": PT,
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
        "gateway_id": "gateway:control-g1:001",
    },
    "gateway_g2": {
        "endpoint": "127.0.0.1:53073",
        "container": f"{B}-gateway-g2-1",
        "token_env": "WIND_HUB_D12_GATEWAY2_TOKEN",
        "gateway_id": "gateway:control-g2:001",
    },
    "configuration": {
        "endpoint": "127.0.0.1:50051",
        "container": f"{C}-configuration-1",
        "schema_version": SCHEMA,
        "token_env": "WIND_HUB_D12_CONFIGURATION_TOKEN",
    },
    "nats": {"container": f"{I}-nats-1"},
    "kafka": {"container": f"{I}-kafka-1"},
    "recovery": {
        "settle_seconds": 30,
        "max_dataloss": 0,
        "fault_hold_seconds": 7,
        "min_source_persisted_fraction": {
            "nats": "0.9",
            "kafka": "0.9",
            "redis": "0.9",
            "tdengine": "0.9",
        },
    },
    "services": {
        "collector-realtime": {
            "endpoint": "127.0.0.1:53051",
            "container": f"{B}-collector-realtime-1",
            "token_env": "WIND_HUB_D12_COLLECTOR_TOKEN",
        },
        "collector-reliable": {
            "endpoint": "127.0.0.1:50054",
            "container": f"{B}-collector-reliable-1",
            "token_env": "WIND_HUB_D12_COLLECTOR_RELIABLE_TOKEN",
        },
        "storage": {
            "endpoint": "127.0.0.1:51110",
            "container": f"{B}-storage-1",
            "token_env": "WIND_HUB_D12_STORAGE_TOKEN",
        },
        "sink": {
            "endpoint": "127.0.0.1:50053",
            "container": f"{B}-sink-1",
            "token_env": "WIND_HUB_D12_SINK_TOKEN",
        },
    },
    "scenarios": scenarios,
    "control_cases": control_cases,
    "control_safety": {
        "CTRL-07": {
            "commands": [
                {"point": "ctrlActPow", "value": 100},
                {"point": "ctrlActPow", "value": 250},
            ],
            "max_applied": 1,
            "feedback": {
                "sql": dcems_feedback_sql("d10001"),
                "dcems_device_id": "d10001",
                "dcems_point_id": "emsPowAct",
                "source_device_id": DEV,
                "source_point_id": PT,
            },
            "expected_lower": 50000,
            "expected_upper": 350000,
        },
        "CTRL-08": {
            "point": "ctrlActPow",
            "value": 450,
            "outage_hold_seconds": 7,
            "stale_expiration_seconds": 30,
        },
        "CTRL-09": {"point": "ctrlActPow", "value": 450},
        "CTRL-10": {
            "license_sql": (
                "SELECT 'VALID' AS license_state FROM ems_config "
                "WHERE var_path = 'license' AND length(val) > 0"
            ),
            "expected_license_state": "VALID",
        },
    },
    "reload_case": {
        "business_service": "collector-realtime",
        "resource_type": "RESOURCE_TASK_COLLECTOR",
        "key_fields": {"id": "collector-sim:simulation_all"},
        "original_enabled": True,
    },
}

out = f"/home/luosh/wind-hub-evidence/rq24-ba2c440/work/d12-draft-{RUN}.json"
with open(out, "w", encoding="utf-8") as fh:
    json.dump(manifest, fh, ensure_ascii=False, indent=2)
    fh.write("\n")
print("draft written:", out)
