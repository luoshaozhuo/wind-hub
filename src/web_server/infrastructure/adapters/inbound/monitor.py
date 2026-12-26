"""常驻风场观测。严格按正式快照和显式 Redis 授权读取业务值。"""

import json
import logging
import math
from collections import defaultdict
from statistics import median
from typing import Any

from fastapi import APIRouter, Request

from web_server.domain.exceptions import Reason, require
from web_server.infrastructure.adapters.inbound.access import admin, authorize
from web_server.infrastructure.adapters.inbound.routes import Protected
from web_server.infrastructure.adapters.outbound.rpc import ns
from web_server.infrastructure.persistence import alarms as alarm_store
from web_server.infrastructure.persistence.store import now, stamp

LOG = logging.getLogger(__name__)
router = APIRouter(route_class=Protected)
FIELDS = (
    "powerKw",
    "reactiveKvar",
    "windSpeed",
    "pitchDeg",
    "yawDeg",
    "blade2Deg",
    "blade3Deg",
    "rotorRpm",
    "coolantC",
    "vibrationMs2",
)


def frame(
    at: int, rows: dict[str, Any], config: dict[str, Any], members: set[str]
) -> dict[str, Any]:
    station = rows.get(config.get("station_device", ""), {})
    rows = {device: rows.get(device, {}) for device in sorted(members)}

    def total(name: str) -> float | None:
        if station.get(name) is not None:
            total_value: float = station[name]
            return total_value
        values = [item.get(name) for item in rows.values()]
        return sum(values) if values and None not in values else None

    wind = [item["windSpeed"] for item in rows.values() if item.get("windSpeed") is not None]
    return {
        "at": at,
        "farm": [
            total("powerKw"),
            total("reactiveKvar"),
            median(wind) if wind else None,
            station.get("temperature"),
            station.get("targetKw"),
            station.get("targetKvar"),
        ],
        "units": {
            k: [
                v.get(n)
                for n in (
                    *FIELDS[:5],
                    "allocatedKw",
                    "allocatedKvar",
                    "frequencyHz",
                    "limitKw",
                    "running",
                )
            ]
            for k, v in rows.items()
        },
    }


@router.get("/monitor")
@router.get("/energy")
@router.get("/devices/{device}")
def snapshot(r: Request, farm_id: str, device: str = "") -> dict[str, Any]:
    authorize(r, farm_id)
    require(not device or r.url.path.endswith("/devices/" + device))
    state = r.app.state
    require(farm_id in state.monitors, Reason.UNAVAILABLE, "监控来源不可用")
    plan, observations, at = state.monitors[farm_id]
    require(now() - at <= 5000, Reason.UNAVAILABLE, "监控数据已过期")
    end = ns(r.query_params["to"]) // 1000000 if "to" in r.query_params else now() + 1
    start = ns(r.query_params["from"]) // 1000000 if "from" in r.query_params else end - 600000
    require(0 < end - start <= 86400000)
    config = state.config["monitoring"][farm_id]
    roles = {
        key: {role: v for role, v, _ in observations.get(key, {}).values()}
        for key in plan["devices"]
    }
    readings = {k: {field: v.get(field) for field in FIELDS} for k, v in roles.items()}
    samples = state.business.execute(
        "SELECT device,at,roles FROM monitor_sample WHERE farm=? "
        "AND at>=? AND at<? AND version=? AND (?='' OR device=?) ORDER BY at",
        (farm_id, start, end, plan["version"], device, device),
    )
    grants = state.config.get("permissions", {}).get(r.state.user["role"], [])
    writable = admin(r) or r.state.user["role"] == "管理员" or "commands" in grants
    if device:
        require(device in readings, Reason.MISSING)
        detail = [
            dict(at=row[1], **{k: v for k, v in json.loads(row[2]).items() if k in FIELDS})
            for row in samples
        ]
        return {
            "farm_id": farm_id,
            "device_id": device,
            "config_hash": plan["version"],
            "role_values": readings[device],
            "detail": detail,
            "writable": writable and bool(roles[device]),
            "operations": plan["operations"].get(device, {}),
        }
    history: dict[int, Any] = defaultdict(dict)
    for key, timestamp, raw in samples:
        history[timestamp // 1000 * 1000][key] = json.loads(raw)
    members = {
        spec.device_id
        for _, _, _, spec in plan["sources"].values()
        if spec.role in {"powerKw", "reactiveKvar"}
        and spec.device_id != config.get("station_device")
    }
    frames = [frame(t, data, config, members) for t, data in history.items()]
    devices = []
    sources = {}
    for key, values in roles.items():
        facts = plan["devices"][key]
        timestamps = [v[2] for v in observations.get(key, {}).values()]
        quality = "GOOD" if timestamps else "NOT_COLLECTED"
        sources[key] = {
            "quality": quality,
            "timestamp": stamp(max(timestamps)) if timestamps else None,
        }
        alarms = [
            {
                "id": item["id"],
                "message": item["message"],
                "at": ns(item["occurred_at"]) // 1000000,
                "level": "error" if item["vendor_code"] else "warning",
                "version": item["version"],
                "acknowledgedAt": ns(item["acknowledged_at"]) // 1000000
                if item["acknowledged_at"]
                else None,
                "recoveredAt": ns(item["recovered_at"]) // 1000000
                if item["recovered_at"]
                else None,
                "recording_id": item["recording_id"],
            }
            for item in alarm_store.rows(state.business, farm_id, key)
            if not item["close_reason"] or not item["acknowledged_at"]
        ]
        monitor_data = {
            k: values.get(k)
            for k in (
                "localControl",
                "gridConnected",
                "running",
                "limitKw",
                "yawDeg",
                "pitchDeg",
                "resumeKw",
                "resumeKvar",
            )
        }
        devices.append(
            {
                "id": key,
                "group": facts["group"],
                "model": facts["model_id"],
                "communicating": bool(values),
                "ratedKw": config.get("rated_kw", {}).get(key),
                "ready": values.get("ready"),
                "monitor": dict(monitor_data, alarms=alarms),
                "quality": quality,
                "reason": "" if values else "缺少有效样本",
                "generationMode": values.get("generationMode"),
                "authorized": {k: values.get("authorized" + k) is True for k in ("P", "Q")},
                "nacelleWindSpeed": values.get("windSpeed"),
                "measuredKw": values.get("powerKw"),
                "measuredKvar": values.get("reactiveKvar"),
                "allocatedKw": values.get("allocatedKw"),
                "allocatedKvar": values.get("allocatedKvar"),
            }
        )
    current = frame(at, roles, config, members)
    if r.url.path.endswith("/energy"):
        require(frames, Reason.PRECONDITION, "无能量管理实测值")
    station = config.get("station_device")
    system = roles.get(station, {})
    feedback: dict[str, Any] = {}
    for key, role_values in roles.items():
        for channel, suffix in (("P", "Kw"), ("Q", "Kvar")):
            target = role_values.get("target" + suffix)
            confirmed = role_values.get("confirmed" + suffix)
            issued = role_values.get("dispatchMs" + channel)
            result = role_values.get("feedbackCode" + channel)
            status = (
                config.get("feedback_codes", {}).get(str(result)) if result is not None else None
            )
            if (
                status not in {"applied", "limited", "blocked"}
                or target is None
                or confirmed is None
                or type(issued) not in (int, float)
                or issued is None
                or not start <= issued <= at
                or issued <= feedback.get(key, {}).get("at", 0)
            ):
                continue
            count = role_values.get("confirmedUnits" + channel) if key == station else 1
            if type(count) is int and count >= 0:
                feedback[key] = {
                    "status": status,
                    "channel": channel,
                    "target": target,
                    "actual": confirmed,
                    "units": count,
                    "at": issued,
                }
    source = (
        "Sink Redis + EM Watch"
        if any(k.startswith("watch:") for k in observations.get(station, {}))
        else "Sink Redis"
    )
    return {
        "farm": farm_id,
        "minutes": (end - start) // 60000,
        "at": at,
        "frame": current,
        "frames": frames,
        "trend": [{"at": f["at"], "farm": f["farm"]} for f in frames],
        "readings": readings,
        "devices": devices,
        "config_hash": plan["version"],
        "sources": sources,
        "source": source,
        "writable": writable
        if r.url.path.endswith("/monitor")
        else (r.state.user["role"] == "管理员" or "energy.target" in grants),
        "strategies": {k: system.get(k) for k in ("agc", "avc", "inr", "pfr", "pvr")},
        "enabled": system.get("enabled"),
        "automatic": system.get("automatic"),
        "feedback": feedback.get(station),
        "response": response(history, station, feedback.get(station)),
        "unitResponses": {
            k: {"feedback": v, "response": response(history, k, v)}
            for k, v in feedback.items()
            if k != station
        },
        "controlDevices": [d["id"] for d in devices if any(d["authorized"].values())],
        "measuredKw": current["farm"][0],
        "measuredKvar": current["farm"][1],
        "targetKw": system.get("targetKw"),
        "targetKvar": system.get("targetKvar"),
        "frequencyHz": system.get("frequencyHz"),
        "history": [
            {"time": stamp(f["at"]), "targetKw": f["farm"][4], "measuredKw": f["farm"][0]}
            for f in frames
        ],
        "metMast": {k: system.get(k) for k in ("windSpeed", "direction", "temperature")},
    }


@router.post("/exploration/live")
def wave(r: Request, body: dict[str, Any]) -> dict[str, Any]:
    farm = body["farm"]
    authorize(r, farm)
    devices = body["devices"]
    points = body["points"]
    minutes = body["minutes"]
    require(devices and points and minutes in (10, 30, 60) and len(devices) * len(points) <= 64)
    aliases = {
        "active_power": "powerKw",
        "reactive_power": "reactiveKvar",
        "grid_frequency": "frequencyHz",
    }
    state = r.app.state
    require(farm in state.monitors, Reason.UNAVAILABLE)
    plan, _, last = state.monitors[farm]
    require(
        set(devices) <= plan["devices"].keys() and set(points) <= aliases.keys(), Reason.FORBIDDEN
    )
    frames: dict[int, Any] = defaultdict(dict)
    for row in state.business.execute(
        "SELECT at,device,roles FROM monitor_sample WHERE farm=? AND at>=? "
        "AND version=? ORDER BY at",
        (farm, last - minutes * 60000, plan["version"]),
    ):
        if row["device"] in devices:
            frames[row["at"]][row["device"]] = json.loads(row["roles"])
    data = []
    for at, entries in frames.items():
        values = [
            entries.get(device, {}).get(aliases[point]) for device in devices for point in points
        ]
        if None not in values:
            data.append({"at": at, "values": values})
    return {"frames": data, "source": "Sink Redis · " + plan["version"]}


def response(
    history: dict[int, Any], device: str, feedback: dict[str, Any] | None
) -> dict[str, Any] | None:
    """仅用同一发令时标下的连续实测序列计算响应。"""
    if not feedback:
        return None
    if feedback["status"] == "blocked":
        return {"state": "blocked"}
    channel = feedback["channel"]
    role = "powerKw" if channel == "P" else "reactiveKvar"
    issued = feedback["at"]
    first = math.ceil(issued / 1000) * 1000
    start = history.get((issued // 1000 - 1) * 1000, {}).get(device, {}).get(role)
    if start is None or first not in history:
        return {"state": "not-available"}
    endpoint = feedback["actual"] if feedback["status"] == "limited" else feedback["target"]
    step = endpoint - start
    samples = []
    settled = None
    for at in range(first, min(first + 20000, max(history)) + 1, 1000):
        values = history.get(at, {}).get(device, {})
        if values.get("dispatchMs" + channel) != issued or values.get(role) is None:
            return {"state": "not-available"}
        samples.append(values[role])
        if len(samples) >= 4 and all(abs(x - endpoint) <= abs(step) * 0.02 for x in samples[-4:]):
            settled = len(samples) - 1
            break
    error = feedback["target"] - samples[-1]
    if abs(step) < 0.1:
        return {"state": "no-step", "steadyError": error}
    fractions = [(x - start) / step for x in samples]
    low, high = [
        next((i for i, value in enumerate(fractions) if value >= level), None)
        for level in (0.1, 0.9)
    ]
    elapsed = len(samples) - 1
    return {
        "state": "steady" if settled is not None else "timed-out" if elapsed >= 20 else "sampling",
        "rise": high - low if high is not None and low is not None else None,
        "riseElapsed": None if low is None else (elapsed if high is None else high) - low,
        "overshoot": max(0, max(fractions) - 1) * 100,
        "steadyError": error,
        "elapsed": elapsed,
        "settling": settled,
    }
