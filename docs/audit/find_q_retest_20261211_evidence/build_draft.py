"""Compose the INT manifest draft for run 20261211-fq01 (FIND-Q round).

IEC104 variant uses the reliable history subject (owned by collector-reliable)
and a quality-slot-scoped readback SQL (target slot GOOD, per test contract).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

RUN = "20261211-fq01"
BIZ = f"windhub-int-business-{RUN}"
CFG = f"windhub-int-config-{RUN}"
INFRA = f"windhub-int-infra-{RUN}"
C = lambda svc, proj=BIZ: f"{proj}-{svc}-1"  # noqa: E731

QUAL = (
    " AND quality IN ('\\x01','\\x05','\\x09','\\x0d','\\x11','\\x15','\\x19','\\x1d',"
    "'\\x21','\\x25','\\x29','\\x2d','\\x31','\\x35','\\x39','\\x3d')"
)

td_sql = json.loads(Path(sys.argv[1]).read_text())  # {variant: {"sql", "quality_point_index"}}
out = Path(sys.argv[2])

COMMON = {
    "generator": {
        "endpoint": "127.0.0.1:53061",
        "token_env": "WIND_HUB_INT_GENERATOR_TOKEN",
        "inject_token_env": "WIND_HUB_INT_GENERATOR_INJECT_TOKEN",
        "recording_dir": f"/tmp/windhub-int-recordings-{RUN}",
    },
    "tolerance": {"seconds": 1, "value_relative": 0.005},
    "settle_seconds": 120,
    "storage": {
        "endpoint": "127.0.0.1:51110",
        "wind_farm_id": "simulation",
        "token_env": "WIND_HUB_INT_STORAGE_TOKEN",
    },
    "tdengine": {
        "url_env": "WIND_HUB_INT_TDENGINE_URL",
        "auth_env": "WIND_HUB_INT_TDENGINE_BASIC",
    },
    "nats": {"url_env": "WIND_HUB_INT_NATS_URL", "stream": "WH_HISTORY"},
    "redis": {"url_env": "WIND_HUB_INT_REDIS_URL"},
    "gateway_g2": {"gateway_id": "gateway-g2"},
    "recovery": {"fault_seconds": 5, "settle_seconds": 180, "minimum_storage_fraction": "0.9"},
}


def variant(proto: str, scenario: str, device: str, point: str, collector: str, farm: str) -> dict:
    seg = json.loads(json.dumps(COMMON))
    seg["protocol"] = proto
    seg["generator"].update({"scenario_id": scenario, "device_id": device, "point_id": point})
    seg["source_device_id"] = device
    seg["source_point_id"] = point
    seg["storage"].update({"device_id": device, "point_id": point})
    seg["tdengine"].update(td_sql[proto])
    if proto == "iec104" and "quality IN" not in seg["tdengine"]["sql"]:
        seg["tdengine"]["sql"] += QUAL
    seg["nats"]["subject"] = f"wh.hist.batch.{farm}.{collector}.{device}"
    seg["redis"].update({
        "key": f"windhub:simulation:collector-realtime:{device}:{point}",
        "device_id": device,
        "point_id": point,
    })
    seg["gateway_g2"]["device_id"] = device
    return seg


IEC104 = ("data-generator-sim:wind-plant-iec104", "WTG_I104_SIM", "active_power",
          "collector-reliable", "simulation")

draft = {
    "isolated": True,
    "run_id": f"int-{RUN}",
    "project": BIZ,
    "roles": {
        "configuration": {
            "container": C("configuration", CFG), "project": CFG,
            "endpoint": "127.0.0.1:50051", "token_env": "WIND_HUB_INT_CONFIGURATION_TOKEN",
            "service_id": "configuration", "auth_required": True, "reload_authorized": True,
        },
        "generator": {
            "container": C("data-generator"), "endpoint": "127.0.0.1:53061",
            "service_id": "data-generator", "token_env": "WIND_HUB_INT_GENERATOR_TOKEN", "auth_required": True, "reload_authorized": True,
        },
        "gateway_g2": {"container": C("gateway-g2"), "endpoint": "127.0.0.1:53073", "service_id": "gateway-g2", "token_env": "WIND_HUB_INT_GENERATOR_INJECT_TOKEN", "auth_required": True, "reload_authorized": True},
        "gateway_g1": {"container": C("gateway-g1"), "endpoint": "127.0.0.1:50073", "service_id": "gateway-g1", "token_env": "WIND_HUB_INT_GATEWAY_G1_TOKEN", "auth_required": True, "reload_authorized": True},
        "commander": {"container": C("commander"), "endpoint": "127.0.0.1:53052", "service_id": "commander-main", "token_env": "WIND_HUB_INT_COMMANDER_TOKEN", "auth_required": True, "reload_authorized": True},
        "collector": {"container": C("collector-reliable"), "endpoint": "127.0.0.1:50054", "service_id": "collector-reliable", "token_env": "WIND_HUB_INT_COLLECTOR_TOKEN", "auth_required": True, "reload_authorized": True},
        "nats": {"container": C("nats", INFRA), "project": INFRA},
        "sink": {"container": C("sink"), "endpoint": "127.0.0.1:50053", "service_id": "sink-main", "token_env": "WIND_HUB_INT_SINK_TOKEN", "auth_required": True, "reload_authorized": True},
        "redis": {"container": C("redis", INFRA), "project": INFRA},
        "kafka": {"container": C("kafka", INFRA), "project": INFRA},
        "storage": {"container": C("storage"), "endpoint": "127.0.0.1:51110", "service_id": "storage-main", "token_env": "WIND_HUB_INT_STORAGE_TOKEN", "auth_required": True, "reload_authorized": True},
        "tdengine": {"container": C("tdengine", INFRA), "project": INFRA},
    },
    "segments": {
        "XMOD-TC-001-01": {
            "protocols": {
                "modbus": variant("modbus", "data-generator-sim:wind-plant-physical", "WTG_SIM01", "sim_active_power__wtg_sim", "collector-reliable", "simulation"),
                "iec104": variant("iec104", *IEC104),
                "ads": variant("ads", "data-generator-sim:wind-plant-ads", "WTG_ADS_SIM", ".PITCH_POSITION_BLADE_1", "collector-reliable", "simulation"),
            }
        },
        "XMOD-TC-003-01": {
            "protocols": {
                "modbus": variant("modbus", "data-generator-sim:wind-plant-physical", "WTG_SIM01", "sim_active_power__wtg_sim", "collector-reliable", "simulation"),
                "iec104": variant("iec104", *IEC104),
                "ads": variant("ads", "data-generator-sim:wind-plant-ads", "WTG_ADS_SIM", ".PITCH_POSITION_BLADE_1", "collector-reliable", "simulation"),
            }
        },
    },
}
out.write_text(json.dumps(draft, ensure_ascii=False, indent=2) + "\n")
print("DRAFT_WRITTEN", out)
print("IEC104_SUBJECT", draft["segments"]["XMOD-TC-001-01"]["protocols"]["iec104"]["nats"]["subject"])
