"""Assemble the TC-004 INT draft (operator input) from live run identities."""
import json

B = "windhub-int-business-20261212-wx01"
C = "windhub-int-config-20261212-wx01"
I = "windhub-int-infra-20261212-wx01"
V = "windhub-int-dcems-20261212-wx01"
RUN = "20261212-wx01"

def role(container, project, endpoint=None, service_id=None, token_env=None, **extra):
    entry = {"container": container, "project": project}
    if endpoint:
        entry["endpoint"] = endpoint
        entry["auth_required"] = True
        entry["reload_authorized"] = False
    if service_id:
        entry["service_id"] = service_id
    if token_env:
        entry["token_env"] = token_env
    entry.update(extra)
    return entry

roles = {
    "configuration": role(f"{C}-configuration-1", C, "127.0.0.1:50051", "configuration", "WIND_HUB_INT_CONFIGURATION_TOKEN"),
    "generator": role(f"{B}-data-generator-1", B, "127.0.0.1:53061", "data-generator", "WIND_HUB_INT_GENERATOR_TOKEN"),
    "gateway_g2": role(f"{B}-gateway-g2-1", B, "127.0.0.1:53073", "gateway-g2", "WIND_HUB_INT_GENERATOR_INJECT_TOKEN"),
    "gateway_g1": role(f"{B}-gateway-g1-1", B, "127.0.0.1:50073", "gateway-g1", "WIND_HUB_INT_GATEWAY_G1_TOKEN"),
    "commander": role(f"{B}-commander-1", B, "127.0.0.1:53052", "commander-main", "WIND_HUB_INT_COMMANDER_TOKEN",
                      gateway_query_token_env="WIND_HUB_INT_COMMANDER_GATEWAY_TOKEN"),
    "collector": role(f"{B}-collector-reliable-1", B, "127.0.0.1:50054", "collector-reliable", "WIND_HUB_INT_COLLECTOR_TOKEN"),
    "nats": role(f"{I}-nats-1", I),
    "sink": role(f"{B}-sink-1", B, "127.0.0.1:50053", "sink-main", "WIND_HUB_INT_SINK_TOKEN"),
    "redis": role(f"{I}-redis-1", I),
    "kafka": role(f"{I}-kafka-1", I),
    "storage": role(f"{B}-storage-1", B, "127.0.0.1:51110", "storage-main", "WIND_HUB_INT_STORAGE_TOKEN"),
    "tdengine": role(f"{I}-tdengine-1", I),
    "dcems": role(f"{V}-dc-ems-server-1", V),
}

LEG = {
    "modbus": dict(dev="WTG_SIM01", pt="sim_active_power__wtg_sim",
                   scenario="wind-plant-modbus", g1="gateway:gw-g1-wtg",
                   g2="gateway-sim:gw-wtg-sim01", dc="d10001"),
    "iec104": dict(dev="WTG_I104_SIM", pt="active_power",
                   scenario="wind-plant-iec104", g1="gateway:gw-g1-wtg-iec104",
                   g2="gateway-sim:gw-wtg-i104", dc="d10002"),
    "ads": dict(dev="WTG_ADS_SIM", pt="active_power",
                scenario="wind-plant-ads", g1="gateway:gw-g1-wtg-ads",
                g2="gateway-sim:gw-wtg-ads", dc="d10003"),
}

def feedback_sql(dc):
    return (
        f"SELECT '{dc}' AS device_id, 'emsPowAct' AS point_id, (tm AT TIME ZONE 'UTC') AS sample_time, "
        f"ems_pow_act * 1000 AS actual_value, 'GOOD' AS quality "
        f"FROM data.d_{dc} WHERE ems_pow_act IS NOT NULL"
    )

def protocol_variant(name):
    x = LEG[name]
    return {
        "protocol": name,
        "source_device_id": x["dev"],
        "source_point_id": x["pt"],
        "tolerance": {"seconds": 3, "value_relative": 0.005},
        "settle_seconds": 120,
        "generator": {
            "endpoint": "127.0.0.1:53061",
            "scenario_id": x["scenario"],
            "device_id": x["dev"],
            "point_id": x["pt"],
            "recording_dir": f"/tmp/windhub-int-recordings-{RUN}",
            "token_env": "WIND_HUB_INT_GENERATOR_TOKEN",
            "inject_token_env": "WIND_HUB_INT_GENERATOR_INJECT_TOKEN",
        },
        "gateway_g1": {
            "endpoint": "127.0.0.1:50073",
            "gateway_id": x["g1"],
            "token_env": "WIND_HUB_INT_G1_TOKEN",
        },
        "commander": {
            "endpoint": "127.0.0.1:53052",
            "token_env": "WIND_HUB_INT_COMMANDER_TOKEN",
            "gateway_query_token_env": "WIND_HUB_INT_COMMANDER_GATEWAY_TOKEN",
        },
        "dcems": {
            "db_container": f"{V}-dc-ems-db-1",
            "compose_project": V,
            "db_password_env": "WIND_HUB_INT_DCEMS_DB_PASSWORD",
            "database": "ems",
            "user_env": "WIND_HUB_INT_DCEMS_DB_USER",
            "sql": feedback_sql(x["dc"]),
            "url_env": "WIND_HUB_INT_DCEMS_URL",
            "username_env": "WIND_HUB_INT_DCEMS_USER",
            "password_env": "WIND_HUB_INT_DCEMS_PASSWORD",
            "device_id": x["dc"],
            "control_point": "ctrlActPow",
            "command_value_kw": 450,
            "expected_feedback_w": 450000,
            "feedback_sql": feedback_sql(x["dc"]),
            "source_device_id": x["dev"],
            "source_point_id": x["pt"],
            "measurement_point_id": "emsPowAct",
        },
        "feedback_timeout_s": 90,
        "gateway_g2": {"gateway_id": "gateway-g2", "device_id": x["dev"]},
    }

draft = {
    "isolated": True,
    "run_id": f"int-{RUN}",
    "project": f"windhub-int-business-{RUN}",
    "roles": roles,
    "segments": {
        "XMOD-TC-004-01": {
            "protocols": {p: protocol_variant(p) for p in ("modbus", "iec104", "ads")}
        }
    },
}
out = f"/tmp/wx2-rc01/evidence/int-draft-tc004.json"
with open(out, "w") as f:
    f.write(json.dumps(draft, ensure_ascii=False, indent=2) + "\n")
print("draft:", out)


# --- extended segments for INT-001/INT-003 batteries ---
TD = {
    "modbus": (
        "st_pt_cda67bc42e290435060928529a7f990af_3faadcef0b20e2be",
        "p_sim_active_power__wtg_sim_93391d961833e080",
        57,
    ),
    "iec104": (
        "st_pt_30e924dee0bfe5883dd62a6ef0634ccd9_0319ee0828d3b17f",
        "p_active_power_64f73af782085d44",
        0,
    ),
    "ads": (
        "st_pt_79a8cc95261cb58e694d9b9374bd69d50_8e9f0d7eef6fc776",
        "p_active_power_735d0ac9113ea53b",
        0,
    ),
}

def data_variant(name):
    x = LEG[name]
    v = protocol_variant(name)
    table, col, qidx = TD[name]
    v["redis"] = {
        "url_env": "WIND_HUB_INT_REDIS_URL",
        "key": f"windhub:simulation:collector-realtime:{x['dev']}:{x['pt']}",
        "device_id": x["dev"],
        "point_id": x["pt"],
    }
    v["nats"] = {
        "url_env": "WIND_HUB_INT_NATS_URL",
        "stream": "WH_HISTORY",
        "subject": f"wh.hist.batch.simulation.collector-reliable.{x['dev']}",
    }
    v["recovery"] = {"fault_seconds": 5, "settle_seconds": 180}
    v["storage"] = {
        "endpoint": "127.0.0.1:51110",
        "wind_farm_id": "simulation",
        "device_id": x["dev"],
        "point_id": x["pt"],
        "token_env": "WIND_HUB_INT_STORAGE_TOKEN",
    }
    v["tdengine"] = {
        "url_env": "WIND_HUB_INT_TDENGINE_URL",
        "auth_env": "WIND_HUB_INT_TDENGINE_BASIC",
        "sql": (
            f"SELECT device_id, '{x['pt']}' AS point_id, ts, {col} AS sample_value, quality "
            f"FROM wh_simulation_f1f604fc141a8b4c.{table} "
            f"WHERE device_id = '{x['dev']}' AND {col} IS NOT NULL"
        ),
        "quality_point_index": qidx,
    }
    v["recovery"]["minimum_storage_fraction"] = "0.9"
    return v

draft["segments"]["XMOD-TC-001-01"] = {"protocols": {p: data_variant(p) for p in ("modbus", "iec104", "ads")}}
draft["segments"]["XMOD-TC-003-01"] = {"protocols": {p: data_variant(p) for p in ("modbus", "iec104", "ads")}}
with open(out, "w") as f:
    f.write(json.dumps(draft, ensure_ascii=False, indent=2) + "\n")
print("extended draft:", out)
