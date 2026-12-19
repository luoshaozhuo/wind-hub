"""常驻风场观测。严格按正式快照和显式 Redis 授权读取业务值。"""

import asyncio
import json
import logging
import math
import tempfile
from collections import defaultdict
from contextlib import closing
from datetime import UTC, datetime
from graphlib import TopologicalSorter
from pathlib import Path
from statistics import median
from typing import Any

from fastapi import APIRouter, Request
from starlette.datastructures import State

from . import events, observations
from .config_codec import sink_snapshot
from .history import samples
from .identity import admin, authorize
from .project import read
from .routes import Protected
from .rpc import call, message, ns
from .runtime import business_hash, fetch_snapshot
from .store import digest, encode, now, require, stamp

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


def prepare(
    state: State, farm: str, config: dict[str, Any], version: str, target: dict[str, Any]
) -> dict[str, Any]:
    from configuration_service.domain_policy import validate_policies
    from core.configuration.semantic_identity import point_table_identity
    from core.infrastructure.redis_reader import RedisReader

    source = state.project.backups / (
        "official-" + digest(encode([target["id"], version])) + ".sqlite3"
    )
    if not source.exists():
        with tempfile.TemporaryDirectory(dir=state.project.backups) as directory:
            candidate = Path(directory) / "snapshot.sqlite3"
            candidate.write_bytes(fetch_snapshot(target, state.config))
            state.project.validate(candidate)
            require(business_hash(candidate) == version, 409, "正式版本已变化")
            candidate.replace(source)
    require(business_hash(source) == version, 409, "正式快照校验失败")
    at = now()
    with closing(read(source)) as db:
        policies = {
            k: p for k, p in validate_policies(db).items() if p.farm_id == farm and p.enabled
        }
        expires = min(
            [x for p in policies.values() for x in (p.from_ms, p.to_ms) if x > at],
            default=at + 60000,
        )
        active = {
            k: p for k, p in policies.items() if p.from_ms <= at and (not p.to_ms or p.to_ms > at)
        }
        devices = {
            row["id"]: row
            for row in db.execute(
                "SELECT * FROM inst_device_view WHERE farm_id=? AND enabled=1", (farm,)
            )
        }
        runtime = sink_snapshot(db, list(devices.values()))
        routes = observations.subscriptions(db, farm, devices, runtime.point_tables, active, config)
        sources = {}
        alarms = []
        derived = []
        states = []
        graph = {k: set(p.inputs) | set(p.alarm_spec.children) for k, p in active.items()}
        operations: dict[str, Any] = defaultdict(dict)
        for key in TopologicalSorter(graph).static_order():
            policy = active[key]
            if policy.kind == "signal" and policy.inputs:
                derived.append(policy)
            if policy.kind == "state":
                states.append(policy)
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
                "AND t.enabled=1 AND s.enabled=1 AND i.enabled=1",
                (resource.delivery_id, farm),
            ).fetchone()
            require(delivery, 412)
            endpoint = config["redis"][resource.infrastructure_id]
            secret = None
            if grant.credential_ref:
                secret = Path(endpoint["secrets"][grant.credential_ref]).read_text().strip()
                require(secret, 412)
            reader = RedisReader(
                endpoint["endpoint"], timeout_s=1, password=secret, db_index=resource.db_index
            )
            for ident, signal in active.items():
                if signal.kind != "signal":
                    continue
                spec = signal.signal_spec
                device = devices.get(spec.device_id)
                if (
                    not device
                    or not spec.approved_digest
                    or device["group"] != delivery["device_group"]
                ):
                    continue
                for table in runtime.point_tables:
                    if (
                        table.table_name != device["point_table_name"]
                        or table.protocol != device["protocol"]
                    ):
                        continue
                    for point in table.points:
                        if (
                            point.business_point_name != spec.point
                            or delivery["point_group"] not in point.point_groups
                        ):
                            continue
                        require(ident not in sources, 412, "监控角色存在多个来源")
                        collector = delivery["collector_id"]
                        redis_key = ":".join(
                            [resource.key_prefix, farm, collector, spec.device_id, point.point_name]
                        )
                        expected = {
                            "wind_farm_id": farm,
                            "collector_id": collector,
                            "device_id": spec.device_id,
                            "point_id": point.point_name,
                            "point_table_id": point_table_identity(table),
                            "business_point_id": spec.point,
                            "unit": spec.unit,
                            "data_level": "business",
                            "quality": "good",
                        }
                        sources[ident] = (reader, redis_key, expected, spec)
    require(sources, 412, "未配置已审核的监控角色")
    return {
        "version": version,
        "expires": expires,
        "sources": sources,
        "alarms": alarms,
        "active": active,
        "derived": derived,
        "states": states,
        "station": config.get("station_device"),
        "operations": operations,
        "devices": devices,
        "subscriptions": routes,
    }


async def collect(plan: dict[str, Any]) -> dict[str, Any]:
    groups = defaultdict(set)
    for reader, key, _, _ in plan["sources"].values():
        groups[reader].add(key)
    blobs: dict[tuple[Any, str], bytes | None] = {}
    for reader, keys in groups.items():
        batch = tuple(sorted(keys))
        blobs.update(zip(((reader, key) for key in batch), await reader.mget(batch), strict=True))
    values: dict[str, Any] = defaultdict(dict)
    for ident, (reader, key, expected, spec) in plan["sources"].items():
        try:
            row = json.loads(blobs[reader, key] or b"{}")
            if not row.get("sample_id") or any(row.get(k) != v for k, v in expected.items()):
                continue
            ts = datetime.fromisoformat(row["sample_time"])
            value = row["value"]
            age = (datetime.now(UTC) - ts).total_seconds() * 1000
            if (
                not 0 <= age <= spec.max_skew_ms
                or type(value) not in (float, int, bool)
                or not math.isfinite(value)
            ):
                continue
            instant = int(ts.timestamp() * 1000)
            if instant >= plan["active"][ident].from_ms:
                values[spec.device_id][ident] = (spec.role, value, instant)
        except (TypeError, ValueError, KeyError):
            continue
    return values


def derive(plan: dict[str, Any], values: dict[str, Any]) -> None:
    signals = {k: v for data in values.values() for k, v in data.items()}
    for policy in plan["derived"]:
        spec = policy.signal_spec
        if any(k not in signals for k in policy.inputs):
            continue
        inputs = [signals[k][1] for k in policy.inputs]
        times = [signals[k][2] for k in policy.inputs]
        if min(times) < policy.from_ms or max(times) - min(times) > spec.max_skew_ms:
            continue
        if spec.operator == "ratio":
            if not inputs[1]:
                continue
            result = inputs[0] / inputs[1]
        else:
            refs = [plan["active"][k].signal_spec for k in policy.inputs]
            if any(x.unit != spec.unit for x in refs):
                continue
            if spec.operator == "available_power" and not all(
                x.approved_digest and x.role.endswith("available_power") for x in refs
            ):
                continue
            result = sum(inputs)
            if spec.operator == "difference":
                result = inputs[0] - inputs[1]
            elif spec.operator == "mean":
                result /= len(inputs)
        if not math.isfinite(result):
            continue
        signals[policy.id] = (spec.role, result, min(times))
        dest = policy.object_id if policy.scope == "device" else plan["station"]
        if policy.scope == "model":
            candidates = {
                k
                for k, data in values.items()
                if set(policy.inputs).intersection(data)
                and plan["devices"][k]["model_id"] == policy.object_id
            }
            dest = next(iter(candidates)) if len(candidates) == 1 else None
        if dest in plan["devices"]:
            values[dest][policy.id] = signals[policy.id]


def recovery_frames(
    target: dict[str, Any],
    farm: str,
    plan: dict[str, Any],
    gaps: dict[str, Any],
    schema: dict[str, str],
) -> dict[int, Any]:
    frames: dict[int, Any] = defaultdict(lambda: defaultdict(dict))
    for device, (start, end) in gaps.items():
        sources = defaultdict(list)
        for key, (_, _, expected, spec) in plan["sources"].items():
            if spec.device_id == device:
                sources[expected["point_id"]].append((key, expected, spec))
        if not sources or device not in schema:
            continue
        point_table = next(iter(sources.values()))[0][1]["point_table_id"]
        query = {
            "wind_farm_id": farm,
            "data_level": "STORAGE_DATA_LEVEL_BUSINESS",
            "device_ids": [device],
            "point_table_id": point_table,
            "point_ids": list(sources),
            "schema_fingerprint": schema[device],
            "start_time": stamp(start + 1),
            "end_time": stamp(end),
        }
        rows, complete = samples(target, query)
        if not complete:
            continue
        for _, point, unit, time, value, quality, fingerprint, _ in rows:
            instant = ns(time) // 1000000
            require(start < instant < end and fingerprint == schema[device], 409)
            if (
                quality != "GOOD"
                or type(value) not in (bool, float, int)
                or not math.isfinite(value)
            ):
                continue
            for key, expected, spec in sources[point]:
                require(unit == expected["unit"] and key not in frames[instant][device], 409)
                if instant >= plan["active"][key].from_ms:
                    frames[instant][device][key] = (spec.role, value, instant)
        require(len(frames) <= 3600, 413)
    return frames


async def recover(
    state: State, farm: str, plan: dict[str, Any], live: dict[str, Any], config: dict[str, Any]
) -> None:
    schema = config.get("recovery_schemas", {}).get(plan["version"])
    targets = [b for b in state.config["bindings"][farm] if b["service"] == "storage_service"]
    if not schema or len(targets) != 1:
        return
    gaps = {}
    async with state.lock:
        for device, data in live.items():
            end = min(t for _, _, t in data.values())
            row = state.business.execute(
                "SELECT at,version FROM monitor_sample WHERE farm=? AND device=? "
                "ORDER BY at DESC LIMIT 1",
                (farm, device),
            ).fetchone()
            if (
                row
                and row[1] == plan["version"]
                and config.get("max_gap_ms", 3000) < end - row[0] <= 3600000
            ):
                gaps[device] = (row[0], end)
    if not gaps:
        return
    try:
        frames = await asyncio.to_thread(recovery_frames, targets[0], farm, plan, gaps, schema)
    except Exception as exc:
        LOG.warning("history unavailable farm=%s error=%s", farm, type(exc).__name__)
        return
    for instant in sorted(frames):
        data = frames[instant]
        derive(plan, data)
        async with state.lock:
            persist(state, farm, plan, data, config, replay=True)
        await asyncio.sleep(0)


def persist(
    state: State,
    farm: str,
    plan: dict[str, Any],
    observations: dict[str, Any],
    config: dict[str, Any],
    *,
    replay: bool = False,
) -> None:
    at = now()
    with state.business as db:
        live = {item["id"]: item for item in plan["alarms"]}
        for alarm in db.execute(
            "SELECT * FROM alarm WHERE farm_id=? AND end_ms IS NULL", (farm,)
        ).fetchall():
            old = json.loads(alarm["rule_snapshot"])
            rule = live.get(alarm["rule_id"])
            if not rule or old["revision"] != rule["revision"]:
                boundary = int(old.get("to_ms") or at)
                retired = max(alarm["start_ms"], min(at, boundary))
                db.execute(
                    "UPDATE alarm SET end_ms=?,close_reason='retired',version=version+1 WHERE id=?",
                    (retired, alarm["id"]),
                )
                db.execute("UPDATE fault SET end_ms=? WHERE alarm_id=?", (retired, alarm["id"]))
                db.execute(
                    "INSERT INTO transition VALUES(?,2,?,'retire',?,?)",
                    (alarm["id"], retired, str(retired), encode({"version": plan["version"]})),
                )
                db.execute(
                    "DELETE FROM monitor_cursor WHERE source='alarm' AND farm_id=? "
                    "AND device_id=? AND rule_id=?",
                    (farm, alarm["device_id"], alarm["rule_id"]),
                )
        for device, data in observations.items():
            source = max(t for _, _, t in data.values())
            signals = {k: v for k, (_, v, _) in data.items()}
            values = {role: v for role, v, _ in data.values()}
            db.execute(
                "INSERT OR IGNORE INTO monitor_sample VALUES(?,?,?,?,?,?)",
                (farm, device, source, plan["version"], encode(signals), encode(values)),
            )
            stamps = {k: t for k, (_, _, t) in data.items()}
            model = plan["devices"][device]["model_id"]
            for rule in plan["alarms"]:
                if rule["scope"] == "device" and rule["object_id"] != device:
                    continue
                if rule["scope"] == "model" and rule["object_id"] != model:
                    continue
                inputs = [*rule["inputs"], *rule["spec"]["children"]]
                if not inputs or not all(k in stamps for k in inputs):
                    continue
                instant = min(stamps[k] for k in inputs)
                if instant < int(rule["from_ms"]) or (
                    rule.get("to_ms") and instant >= int(rule["to_ms"])
                ):
                    continue
                events.evaluate(
                    db,
                    farm,
                    device,
                    rule,
                    instant,
                    signals,
                    config.get("max_gap_ms", 3000),
                    replay=replay,
                )
                if (
                    rule["spec"]["maintenance_role"]
                    and signals.get(rule["spec"]["maintenance_role"]) != 0
                ):
                    continue
                signals[rule["id"]] = bool(
                    db.execute(
                        "SELECT 1 FROM alarm WHERE farm_id=? AND "
                        "device_id=? AND rule_id=? AND end_ms IS NULL",
                        (farm, device, rule["id"]),
                    ).fetchone()
                )
                stamps[rule["id"]] = instant
            axes = {
                k: values[k]
                for k in ("running", "gridConnected", "localControl", "ready")
                if k in values
            }
            selected: dict[str, Any] = {}
            for policy in plan["states"]:
                spec = policy.state_spec
                if policy.scope == "device" and policy.object_id != device:
                    continue
                if policy.scope == "model" and policy.object_id != model:
                    continue
                if not spec.conditions or any(
                    k not in data or stamps[k] < policy.from_ms for k in spec.conditions
                ):
                    continue
                conditions = [bool(signals[k]) for k in spec.conditions]
                logic = spec.logic.lower()
                require(logic in {"all", "and", "any", "or", "not", ""}, 412)
                match = any(conditions) if logic in {"any", "or"} else all(conditions)
                if logic == "not":
                    require(len(conditions) == 1, 412)
                    match = not match
                priority = ({"device": 3, "model": 2, "farm": 1}[policy.scope], spec.priority)
                if match and (spec.axis not in selected or selected[spec.axis] < priority):
                    selected[spec.axis] = priority
                    axes[spec.axis] = spec.state
            for axis in axes:
                previous = db.execute(
                    "SELECT * FROM device_interval WHERE farm_id=? AND device_id=? "
                    "AND axis=? AND end_ms IS NULL",
                    (farm, device, axis),
                ).fetchone()
                current = str(axes[axis])
                if previous and (previous["state"] == current or source <= previous["start_ms"]):
                    continue
                db.execute(
                    "UPDATE device_interval SET end_ms=? WHERE farm_id=? AND device_id=? "
                    "AND axis=? AND end_ms IS NULL",
                    (source, farm, device, axis),
                )
                db.execute(
                    "INSERT INTO device_interval VALUES(?,?,?,?,?,NULL,?)",
                    (farm, device, axis, source, current, plan["version"]),
                )
                if axis == "running" and axis in values:
                    db.execute(
                        "UPDATE downtime SET end_ms=? WHERE farm_id=? "
                        "AND device_id=? AND end_ms IS NULL",
                        (source, farm, device),
                    )
                    if not values[axis]:
                        fault = db.execute(
                            "SELECT id,vendor_code FROM fault WHERE farm_id=? AND device_id=? "
                            "AND end_ms IS NULL AND start_ms<=? ORDER BY start_ms DESC,id LIMIT 1",
                            (farm, device, source),
                        ).fetchone()
                        db.execute(
                            "INSERT INTO downtime VALUES(hex(randomblob(16)),?,?,?,NULL,?,?)",
                            (farm, device, source, *(fault or (None, "running=false"))),
                        )
        if not replay:
            events.freeze(db, Path(state.config["artifact_dir"]), farm, at)
            db.execute("DELETE FROM monitor_sample WHERE farm=? AND at<?", (farm, at - 86400000))
    if not replay:
        state.monitors[farm] = plan, observations, at


async def monitor(state: State, farm: str, config: dict[str, Any]) -> None:
    plan = None
    while True:
        try:
            targets = [b for b in state.config["bindings"][farm] if b["service"] == "configuration"]
            require(len(targets) == 1, 412)
            info = await asyncio.to_thread(call, targets[0], "GetDatabaseInfo")
            require(info.ready and info.config_hash, 412)
            version = info.config_hash
            if not plan or version != plan["version"] or now() >= plan["expires"]:
                plan = await asyncio.to_thread(prepare, state, farm, config, version, targets[0])
            observations = await collect(plan)
            if farm not in state.monitors:
                await recover(state, farm, plan, observations, config)
                if now() >= plan["expires"]:
                    continue
                observations = await collect(plan)
            feed = state.energy_feeds.get(farm)
            station = config.get("station_device")
            if feed and feed[0] == version and station is not None and station in plan["devices"]:
                for role, binding in config["farm_statistics"].items():
                    field = feed[2].get(binding["field"])
                    if (
                        field
                        and field[2] == binding["unit"]
                        and 0 <= now() - field[1] <= binding["max_age_ms"]
                    ):
                        require(
                            role not in {item[0] for item in observations[station].values()},
                            412,
                            "场级角色来源冲突",
                        )
                        observations[station]["watch:" + role] = (role, field[0], field[1])
            derive(plan, observations)
            async with state.lock:
                persist(state, farm, plan, observations, config)
        except Exception as exc:
            state.monitors.pop(farm, None)
            LOG.warning("monitor farm=%s error=%s", farm, type(exc).__name__)
            await asyncio.sleep(4)
        await asyncio.sleep(1)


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
    require(farm_id in state.monitors, 503, "监控来源不可用")
    plan, observations, at = state.monitors[farm_id]
    require(now() - at <= 5000, 503, "监控数据已过期")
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
        require(device in readings, 404)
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
            for item in events.rows(state.business, farm_id, key)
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
        require(frames, 412, "无能量管理实测值")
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
        "strategies": {k: system.get(k) for k in ("agc", "avc", "inr", "pfr")},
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
    require(farm in state.monitors, 503)
    plan, _, last = state.monitors[farm]
    require(set(devices) <= plan["devices"].keys() and set(points) <= aliases.keys(), 403)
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
