"""常驻风场观测。严格按正式快照和显式 Redis 授权读取业务值。"""

import asyncio
import json
import logging
import math
from collections import defaultdict
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from statistics import median

from fastapi import APIRouter, Request

from . import events, observations
from .history import ns
from .identity import admin, authorize
from .project import read
from .routes import Protected
from .rpc import call, message
from .runtime import business_hash
from .store import encode, now, require, stamp

LOG = logging.getLogger(__name__)
router = APIRouter(route_class=Protected)
FIELDS = ("powerKw", "reactiveKvar", "windSpeed", "pitchDeg", "yawDeg", "blade2Deg",
          "blade3Deg", "rotorRpm", "coolantC", "vibrationMs2")


def prepare(state, farm: str, config: dict, version: str) -> dict:
    from configuration_service.domain_policy import validate_policies
    from configuration_service.runtime_tables import point_tables
    from contracts.configuration_pb2 import SinkRuntimeConfig
    from core.configuration.semantic_identity import point_table_identity
    from core.infrastructure.redis_reader import RedisReader

    candidates = [state.project.path, *state.project.backups.glob("*.sqlite3")]
    source = next((path for path in candidates if business_hash(path) == version), None)
    require(source, 412, "缺少匹配正式版本的配置快照")
    at = now()
    with closing(read(source)) as db:
        policies = {k: p for k, p in validate_policies(db).items() if p.farm_id == farm and p.enabled}
        expires = min([x for p in policies.values() for x in (p.from_ms, p.to_ms) if x > at],
                      default=at + 60000)
        active = {k: p for k, p in policies.items() if p.from_ms <= at and (not p.to_ms or p.to_ms > at)}
        devices = {row["id"]: row for row in db.execute(
            "SELECT * FROM inst_device_view WHERE farm_id=? AND enabled=1", (farm,))}
        runtime = SinkRuntimeConfig()
        point_tables(db, list(devices.values()), runtime.point_tables)
        routes = observations.subscriptions(db, farm, devices, runtime.point_tables, active, config)
        sources = {}
        alarms = []
        operations = defaultdict(dict)
        for key, policy in active.items():
            if policy.kind == "alarm":
                item = message(policy)
                item["spec"] = item.pop("alarm_spec")
                recording = policy.alarm_spec.recording_id
                if recording:
                    item["recording"] = message(active[recording].recording_spec)
                alarms.append(item)
            if policy.kind == "operation":
                operations[policy.object_id][policy.operation_spec.action] = key
            if policy.kind != "binding":
                continue
            grant = policy.binding_spec
            if grant.consumer != config["consumer"] or grant.access != "read":
                continue
            resource = active[grant.resource_id].resource_spec
            if resource.kind != "redis" or not resource.delivery_id:
                continue
            delivery = db.execute(
                "SELECT t.* FROM task_delivery t JOIN serv_sink s ON s.id=t.sink_service_id "
                "JOIN inst_sink i ON i.id=t.sink_id WHERE t.id=? AND s.farm_id=? "
                "AND t.enabled=1 AND s.enabled=1 AND i.enabled=1", (resource.delivery_id, farm)).fetchone()
            require(delivery, 412)
            endpoint = config["redis"][resource.infrastructure_id]
            secret = None
            if grant.credential_ref:
                secret = Path(endpoint["secrets"][grant.credential_ref]).read_text().strip()
                require(secret, 412)
            reader = RedisReader(endpoint["endpoint"], timeout_s=1, password=secret, db_index=resource.db_index)
            for ident, signal in active.items():
                if signal.kind != "signal":
                    continue
                spec = signal.signal_spec
                device = devices.get(spec.device_id)
                if not device or not spec.approved_digest or device["group"] != delivery["device_group"]:
                    continue
                for table in runtime.point_tables:
                    if table.table_name != device["point_table_name"] or table.protocol != device["protocol"]:
                        continue
                    for point in table.points:
                        if point.business_point_name != spec.point or delivery["point_group"] not in point.point_groups:
                            continue
                        require(ident not in sources, 412, "监控角色存在多个来源")
                        collector = delivery["collector_id"]
                        redis_key = ":".join([resource.key_prefix, farm, collector, spec.device_id, point.point_name])
                        expected = dict(wind_farm_id=farm, collector_id=collector, device_id=spec.device_id,
                                        point_id=point.point_name, point_table_id=point_table_identity(table),
                                        business_point_id=spec.point, unit=spec.unit, data_level="business",
                                        quality="good")
                        sources[ident] = (reader, redis_key, expected, spec)
    require(sources, 412, "未配置已审核的监控角色")
    return dict(version=version, expires=expires, sources=sources, alarms=alarms,
                operations=operations, devices=devices, subscriptions=routes)


async def collect(plan: dict) -> dict:
    groups = defaultdict(set)
    for reader, key, _, _ in plan["sources"].values():
        groups[reader].add(key)
    blobs = {}
    for reader, keys in groups.items():
        batch = tuple(sorted(keys))
        blobs.update(zip(((reader, key) for key in batch), await reader.mget(batch), strict=True))
    values = defaultdict(dict)
    for ident, (reader, key, expected, spec) in plan["sources"].items():
        try:
            row = json.loads(blobs[reader, key] or b"{}")
            if not row.get("sample_id") or any(row.get(k) != v for k, v in expected.items()):
                continue
            ts = datetime.fromisoformat(row["sample_time"])
            value = row["value"]
            age = (datetime.now(UTC)-ts).total_seconds()*1000
            if not 0 <= age <= spec.max_skew_ms or type(value) not in (float, int, bool) or not math.isfinite(value):
                continue
            values[spec.device_id][ident] = (spec.role, value, int(ts.timestamp()*1000))
        except (TypeError, ValueError, KeyError):
            continue
    return values


def persist(state, farm: str, plan: dict, observations: dict, config: dict) -> None:
    at = now()
    with state.business as db:
        live = {item["id"] for item in plan["alarms"]}
        for alarm in db.execute("SELECT id,rule_id FROM alarm WHERE farm_id=? AND end_ms IS NULL", (farm,)):
            if alarm["rule_id"] not in live:
                db.execute("UPDATE alarm SET end_ms=?,close_reason='retired',version=version+1 WHERE id=?",
                           (at, alarm["id"]))
        for device, data in observations.items():
            source = max(t for _, _, t in data.values())
            signals = {k: v for k, (_, v, _) in data.items()}
            values = {role: v for role, v, _ in data.values()}
            db.execute("INSERT OR IGNORE INTO monitor_sample VALUES(?,?,?,?,?,?)",
                       (farm, device, source, plan["version"], encode(signals), encode(values)))
            for rule in plan["alarms"]:
                if rule["scope"] == "device" and rule["object_id"] != device:
                    continue
                if not set(rule["inputs"]).intersection(data):
                    continue
                instant = min(data[k][2] for k in rule["inputs"] if k in data)
                events.evaluate(db, farm, device, rule, instant, signals, config.get("max_gap_ms", 3000))
            for axis in ("running", "gridConnected", "localControl", "ready"):
                if axis not in values:
                    continue
                previous = db.execute("SELECT * FROM device_interval WHERE farm_id=? AND device_id=? "
                                      "AND axis=? AND end_ms IS NULL", (farm, device, axis)).fetchone()
                current = str(values[axis])
                if previous and (previous["state"] == current or source <= previous["start_ms"]):
                    continue
                db.execute("UPDATE device_interval SET end_ms=? WHERE farm_id=? AND device_id=? "
                           "AND axis=? AND end_ms IS NULL", (source, farm, device, axis))
                db.execute("INSERT INTO device_interval VALUES(?,?,?,?,?,NULL,?)",
                           (farm, device, axis, source, current, plan["version"]))
                if axis == "running":
                    db.execute("UPDATE downtime SET end_ms=? WHERE farm_id=? AND device_id=? AND end_ms IS NULL",
                               (source, farm, device))
                    if not values[axis]:
                        db.execute("INSERT INTO downtime VALUES(hex(randomblob(16)),?,?,?,NULL,NULL,?)",
                                   (farm, device, source, "running=false"))
        events.freeze(db, Path(state.config["artifact_dir"]), farm, at)
        db.execute("DELETE FROM monitor_sample WHERE farm=? AND at<?", (farm, at-86400000))
    state.monitors[farm] = plan, observations, at


async def monitor(state, farm: str, config: dict) -> None:
    plan = None
    while True:
        try:
            targets = [b for b in state.config["bindings"][farm] if b["service"] == "configuration"]
            require(len(targets) == 1, 412)
            version = (await asyncio.to_thread(call, targets[0], "GetDatabaseInfo")).config_hash
            if not plan or version != plan["version"] or now() >= plan["expires"]:
                plan = await asyncio.to_thread(prepare, state, farm, config, version)
            observations = await collect(plan)
            async with state.lock:
                persist(state, farm, plan, observations, config)
        except Exception as exc:
            state.monitors.pop(farm, None)
            LOG.warning("monitor farm=%s error=%s", farm, type(exc).__name__)
            await asyncio.sleep(4)
        await asyncio.sleep(1)


def frame(at: int, rows: dict, config: dict, members: set) -> dict:
    station = rows.get(config.get("station_device"), {})
    rows = {device: rows.get(device, {}) for device in members}


    def total(name):
        if station.get(name) is not None:
            return station[name]
        values = [item.get(name) for item in rows.values()]
        return sum(values) if values and None not in values else None

    wind = [item["windSpeed"] for item in rows.values() if item.get("windSpeed") is not None]
    return dict(at=at, farm=[total("powerKw"), total("reactiveKvar"), median(wind) if wind else None,
                             station.get("temperature"), station.get("targetKw"), station.get("targetKvar")],
                units={k: [v.get(n) for n in (*FIELDS[:5], "allocatedKw", "allocatedKvar", "frequencyHz", "limitKw", "running")]
                       for k, v in rows.items()})


@router.get("/monitor")
@router.get("/energy")
@router.get("/devices/{device}")
def snapshot(r: Request, farm_id: str, device: str = "") -> dict:
    authorize(r, farm_id)
    require(not device or r.url.path.endswith("/devices/" + device))
    state = r.app.state
    require(farm_id in state.monitors, 503, "监控来源不可用")
    plan, observations, at = state.monitors[farm_id]
    require(now()-at <= 5000, 503, "监控数据已过期")
    end = ns(r.query_params["to"])//1000000 if "to" in r.query_params else now()+1
    start = ns(r.query_params["from"])//1000000 if "from" in r.query_params else end-600000
    require(0 < end-start <= 86400000)
    config = state.config["monitoring"][farm_id]
    roles = {key: {role: v for role, v, _ in observations.get(key, {}).values()}
             for key in plan["devices"]}
    readings = {k: {field: v.get(field) for field in FIELDS} for k, v in roles.items()}
    samples = state.business.execute("SELECT device,at,roles FROM monitor_sample WHERE farm=? "
                                     "AND at>=? AND at<? AND version=? AND (?='' OR device=?) ORDER BY at",
                                     (farm_id, start, end, plan["version"], device, device))
    grants = state.config.get("permissions", {}).get(r.state.user["role"], [])
    writable = admin(r) or r.state.user["role"] == "管理员" or "commands" in grants
    if device:
        require(device in readings, 404)
        detail = [dict(at=row[1], **{k: v for k, v in json.loads(row[2]).items() if k in FIELDS})
                  for row in samples]
        return dict(farm_id=farm_id, device_id=device, config_hash=plan["version"],
                    role_values=readings[device], detail=detail, writable=writable and bool(roles[device]),
                    operations=plan["operations"].get(device, {}))
    history = defaultdict(dict)
    for key, timestamp, raw in samples:
        history[timestamp//1000*1000][key] = json.loads(raw)
    members = {spec.device_id for _, _, _, spec in plan["sources"].values()
               if spec.role in {"powerKw", "reactiveKvar"} and spec.device_id != config.get("station_device")}
    frames = [frame(t, data, config, members) for t, data in history.items()]
    devices = []
    sources = {}
    for key, values in roles.items():
        facts = plan["devices"][key]
        timestamps = [v[2] for v in observations.get(key, {}).values()]
        quality = "GOOD" if timestamps else "NOT_COLLECTED"
        sources[key] = dict(quality=quality, timestamp=stamp(max(timestamps)) if timestamps else None)
        alarms = [dict(id=item["id"], message=item["message"], at=ns(item["occurred_at"])//1000000,
                       level="error" if item["vendor_code"] else "warning", version=item["version"],
                       acknowledgedAt=ns(item["acknowledged_at"])//1000000 if item["acknowledged_at"] else None,
                       recoveredAt=ns(item["recovered_at"])//1000000 if item["recovered_at"] else None,
                       recording_id=item["recording_id"]) for item in events.rows(state.business, farm_id, key)
                  if not item["close_reason"] or not item["acknowledged_at"]]
        monitor_data = {k: values.get(k) for k in ("localControl", "gridConnected", "running", "limitKw",
                                                    "yawDeg", "pitchDeg", "resumeKw", "resumeKvar")}
        devices.append(dict(id=key, group=facts["group"], model=facts["model_id"], communicating=bool(values),
                            ratedKw=config.get("rated_kw", {}).get(key), ready=values.get("ready"),
                            monitor=dict(monitor_data, alarms=alarms), quality=quality,
                            reason="" if values else "缺少有效样本", generationMode=values.get("generationMode"),
                            authorized={k: values.get("authorized"+k) is True for k in ("P", "Q")},
                            nacelleWindSpeed=values.get("windSpeed"), measuredKw=values.get("powerKw"),
                            measuredKvar=values.get("reactiveKvar"), allocatedKw=values.get("allocatedKw"),
                            allocatedKvar=values.get("allocatedKvar")))
    current = frame(at, roles, config, members)
    if r.url.path.endswith("/energy"):
        require(frames, 412, "无能量管理实测值")
    system = roles.get(config.get("station_device"), {})
    return dict(farm=farm_id, minutes=(end-start)//60000, at=at, frame=current, frames=frames,
                trend=[dict(at=f["at"], farm=f["farm"]) for f in frames], readings=readings,
                devices=devices, config_hash=plan["version"], sources=sources, source="Sink Redis",
                writable=writable if r.url.path.endswith("/monitor") else
                (r.state.user["role"] == "管理员" or "energy.target" in grants),
                strategies={k: system.get(k) for k in ("agc", "avc", "inr", "pfr")},
                enabled=system.get("enabled"), automatic=system.get("automatic"), feedback=None,
                unitResponses={}, controlDevices=[d["id"] for d in devices if any(d["authorized"].values())],
                measuredKw=current["farm"][0], measuredKvar=current["farm"][1],
                targetKw=system.get("targetKw"), targetKvar=system.get("targetKvar"),
                frequencyHz=system.get("frequencyHz"), history=[dict(time=stamp(f["at"]),
                targetKw=f["farm"][4], measuredKw=f["farm"][0]) for f in frames],
                metMast={k: system.get(k) for k in ("windSpeed", "direction", "temperature")})


@router.post("/exploration/live")
def wave(r: Request, body: dict) -> dict:
    farm = body["farm"]
    authorize(r, farm)
    devices = body["devices"]
    points = body["points"]
    minutes = body["minutes"]
    require(devices and points and minutes in (10, 30, 60) and len(devices)*len(points) <= 64)
    aliases = {"active_power": "powerKw", "reactive_power": "reactiveKvar", "grid_frequency": "frequencyHz"}
    state = r.app.state
    require(farm in state.monitors, 503)
    plan, _, last = state.monitors[farm]
    require(set(devices) <= plan["devices"].keys() and set(points) <= aliases.keys(), 403)
    frames = defaultdict(dict)
    for row in state.business.execute("SELECT at,device,roles FROM monitor_sample WHERE farm=? AND at>=? "
                                      "AND version=? ORDER BY at",
                                      (farm, last-minutes*60000, plan["version"])):
        if row["device"] in devices:
            frames[row["at"]][row["device"]] = json.loads(row["roles"])
    data = []
    for at, entries in frames.items():
        values = [entries.get(device, {}).get(aliases[point]) for device in devices for point in points]
        if None not in values:
            data.append(dict(at=at, values=values))
    return dict(frames=data, source="Sink Redis · "+plan["version"])
