"""只读血缘、注册实例诊断、运行事件和数据质量。"""

import json
import re
import secrets
from contextlib import closing
from typing import Any

from fastapi import APIRouter, Request

from web_server.domain.exceptions import Reason, RejectedError, require
from web_server.infrastructure.adapters.inbound.access import authorize
from web_server.infrastructure.adapters.inbound.pagination import page
from web_server.infrastructure.adapters.inbound.routes import Protected
from web_server.infrastructure.adapters.outbound.rpc import binding, call, instance_info
from web_server.infrastructure.persistence.store import digest, encode, now, stamp
from web_server.infrastructure.persistence.workspace import read

router = APIRouter(route_class=Protected)


@router.get("/lineage")
def lineage(r: Request, farm_id: str) -> dict[str, Any]:
    authorize(r, farm_id)
    path = r.app.state.project.path
    with closing(read(path)) as db:
        devices = []
        models = {}
        tables = {}
        points: dict[str, Any] = {}
        units = {}
        memberships: dict[str, list[str]] = {}
        graph = db.execute("SELECT 1 FROM sqlite_schema WHERE name='dev_group_member'").fetchone()
        if graph:
            for device, group in db.execute(
                "SELECT device_id,device_group FROM dev_group_member "
                "WHERE farm_id=? ORDER BY device_group",
                (farm_id,),
            ):
                memberships.setdefault(device, []).append(group)
        for d in db.execute("SELECT * FROM inst_device_view WHERE farm_id=?", (farm_id,)):
            table = d["point_table_name"]
            devices.append(
                {
                    "device_id": d["id"],
                    "model": d["model_id"],
                    "device_group": d["group"],
                    "device_groups": memberships.get(d["id"], []) if graph else [d["group"]],
                    "host": d["ip"],
                    "port": d["port"],
                    "extensions": {},
                    "enabled": bool(d["enabled"]),
                    "online": None,
                }
            )
            models[d["model_id"]] = {
                "id": d["model_id"],
                "device_type": d["device_type"],
                "manufacturer": "",
                "protocol": d["protocol"],
                "point_table": table,
                "properties": {},
                "connection_defaults": {},
            }
            if table in tables:
                continue
            tables[table] = {
                "id": table,
                "protocol": d["protocol"],
                "extends": "",
                "remove_points": [],
            }
            points[table] = []
            for point in db.execute("SELECT * FROM pt_table_view WHERE table_name=?", (table,)):
                units[point["unit"]] = {"symbol": point["unit_symbol"], "name": point["unit"]}
                address = {
                    k: point[k]
                    for k in ("symbol", "index_group", "index_offset", "address", "ioa")
                    if point[k] is not None
                }
                address["type"] = point["register_type"]
                points[table].append(
                    {
                        "point_id": point["point_name"],
                        "variable_name": point["business_point_name"],
                        "point_groups": (point["point_groups"] or "").split(","),
                        "address": address,
                        "data_type": point["dtype"],
                        "scale": point["scale"],
                        "offset": point["offset"],
                        "unit": point["unit"],
                        "description": point["description"] or "",
                    }
                )
        sinks = {}
        links = []
        tasks: list[dict[str, Any]] = []
        for task in db.execute(
            "SELECT t.* FROM task_collector t JOIN serv_collector c ON t.collector_id=c.id "
            "WHERE c.farm_id=?",
            (farm_id,),
        ):
            if "retired" in tuple(task.keys()) and task["retired"]:
                continue
            names = []
            linked = "model_id" in tuple(task.keys())
            clause = (
                "d.collector_task_id=? AND NOT d.retired"
                if linked
                else "d.collector_id=? AND d.device_group=? AND d.point_group=?"
            )
            for delivery in db.execute(
                "SELECT d.*,s.target_type,s.enabled AS active FROM "
                "task_delivery d JOIN inst_sink s "
                "ON s.id=d.sink_id WHERE " + clause,
                (task["id"],)
                if linked
                else (task["collector_id"], task["device_group"], task["point_group"]),
            ):
                ident = delivery["sink_id"]
                names.append(ident)
                sinks[ident] = {
                    "name": ident,
                    "type": delivery["target_type"],
                    "enabled": bool(delivery["active"]),
                }
                links.append(
                    {
                        "from": task["collector_id"],
                        "to": delivery["sink_service_id"],
                        "relation": delivery["id"] + " · " + delivery["data_level"],
                        "delivery_id": delivery["id"],
                        **(
                            {
                                "collector_task_id": task["id"],
                                "sampling_multiplier": delivery["sampling_multiplier"],
                                "interval_ms": delivery["sampling_multiplier"]
                                * task["interval_ms"],
                            }
                            if graph
                            else {}
                        ),
                        "target": ident,
                    }
                )
            tasks.append(
                {
                    "task_id": task["id"],
                    "model_id": task["model_id"] if linked else None,
                    "device": "",
                    "device_group": task["device_group"],
                    "point_group": task["point_group"],
                    "interval": task["interval_ms"],
                    "sinks": names,
                    "enabled": bool(task["enabled"]),
                    "runtime": "unknown",
                }
            )
    return {
        "devices": devices,
        "deviceModels": list(models.values()),
        "pointTables": list(tables.values()),
        "points": points,
        "units": units,
        "tasks": tasks,
        "sinks": list(sinks.values()),
        "links": links,
        "base_digest": digest(path.read_bytes()),
    }


@router.get("/assets")
def assets(r: Request, farm_id: str) -> dict[str, Any]:
    data = lineage(r, farm_id)
    target = binding(r, farm_id, "storage_service")
    end = now()
    start = end // 86400000 * 86400000 - 6 * 86400000
    days = {
        stamp(start + i * 86400000)[:10]: {
            "date": stamp(start + i * 86400000)[:10],
            "records": 0,
            "bytes": None,
        }
        for i in range(7)
    }
    models = {model["id"]: model for model in data["deviceModels"]}
    devices = {}
    for device in data["devices"]:
        model = models[device["model"]]
        key = device["device_id"]
        devices[key] = {
            "id": key,
            "type": model["device_type"],
            "typeName": model["device_type"],
            "fields": len(data["points"][model["point_table"]]),
            "records": 0,
            "bytes": None,
            "start": None,
            "end": None,
        }
    layers = []
    for level, label in enumerate(("原始层", "协议层", "业务层"), 1):
        query = {
            "filter": {
                "wind_farm_id": farm_id,
                "start_time": stamp(start),
                "end_time": stamp(end),
                "data_level": level,
            },
            "aggregation": "STORAGE_AGGREGATION_COUNT",
            "window_ms": 86400000,
            "page_size": 500,
        }
        total = 0
        seen: set[str] = set()
        while True:
            result = call(target, "QueryAggregates", query)
            for item in result.items:
                require(
                    item.wind_farm_id == farm_id and item.data_level == level,
                    Reason.INVALID_RECEIPT,
                )
                date = item.window_start.ToJsonString()[:10]
                count = item.valid_count
                if not count:
                    continue
                require(date in days, Reason.INVALID_RECEIPT)
                days[date]["records"] += count
                total += count
                device = devices.setdefault(
                    item.device_id,
                    {
                        "id": item.device_id,
                        "type": "archived",
                        "typeName": "历史设备",
                        "fields": None,
                        "records": 0,
                        "bytes": None,
                        "start": None,
                        "end": None,
                    },
                )
                device["records"] += count
                device["start"] = min(device["start"] or date, date)
                device["end"] = max(device["end"] or date, date)
            token = result.next_page_token
            if not token:
                require(result.complete, Reason.INVALID_RECEIPT)
                break
            require(token not in seen and len(seen) < 100, Reason.TOO_LARGE)
            seen.add(token)
            query["page_token"] = token
        layers.append({"label": label, "records": total, "bytes": None})
    counts: dict[str, int] = {}
    for item in devices.values():
        if item["records"]:
            name = item["typeName"]
            counts[name] = counts.get(name, 0) + 1
    return {
        "totals": {"records": sum(v["records"] for v in days.values()), "bytes": None},
        "start": min(days),
        "end": max(days),
        "assetDevices": sum(counts.values()),
        "inventory": list(devices.values()),
        "daily": list(days.values()),
        "latest": days[max(days)],
        "dataTypes": layers,
        "links": data["links"],
        "deviceTypes": [{"label": k, "count": v} for k, v in counts.items()],
    }


@router.get("/diagnostics/catalog")
def catalog(r: Request, farm_id: str) -> dict[str, Any]:
    data = lineage(r, farm_id)
    settings = r.app.state.config
    instances = [
        {"id": t["id"], "address": t["endpoint"].rsplit(":", 1)[0]}
        for t in settings["bindings"].get(farm_id, [])
    ]
    from configuration_service.offline import validate_policies
    from web_server.infrastructure.persistence.workspace import business_hash

    path = r.app.state.project.path
    version = business_hash(path)
    candidates: dict[tuple[str, str], list[str]] = {}
    role = r.state.user["role"]
    if role == "管理员" or "commands" in settings.get("permissions", {}).get(role, []):
        with closing(read(path)) as db:
            at = now()
            active = {
                k: p
                for k, p in validate_policies(db).items()
                if p.farm_id == farm_id
                and p.enabled
                and p.from_ms <= at
                and (not p.to_ms or p.to_ms > at)
            }
            for key, policy in active.items():
                if policy.kind != "operation":
                    continue
                output = active.get(policy.operation_spec.output_role)
                if not output or not output.signal_spec.approved_digest:
                    continue
                signal = output.signal_spec
                points = db.execute(
                    "SELECT t.point_name FROM inst_device_view d JOIN pt_table_view t "
                    "ON t.table_name=d.point_table_name AND t.protocol=d.protocol "
                    "WHERE d.id=? AND d.farm_id=? AND d.enabled=1 AND t.business_point_name=?",
                    (signal.device_id, farm_id, signal.point),
                ).fetchall()
                if len(points) == 1:
                    candidates.setdefault((signal.device_id, points[0][0]), []).append(key)
    operations: dict[str, Any] = {}
    for (device, point), keys in candidates.items():
        if len(keys) == 1:
            operations.setdefault(device, {})[point] = keys[0]
    return {
        "devices": data["devices"],
        "networks": list(settings.get("networks", {}).get(farm_id, {})),
        "instances": instances,
        "writable": {k: sorted(v) for k, v in operations.items()},
        "operations": operations,
        "config_hash": version,
    }


def observe(target: dict[str, Any]) -> dict[str, Any]:
    host, port = target["endpoint"].rsplit(":", 1)
    try:
        instance_info(target)
        state = "responded"
    except RejectedError:
        state = "no-response"
    return {
        "ip": host,
        "hostname": None,
        "instanceId": target["id"],
        "state": state,
        "ports": [
            {
                "port": int(port),
                "description": target["service"],
                "state": "open" if state == "responded" else "not-checked",
            }
        ],
    }


@router.post("/diagnostics", status_code=201)
def diagnose(r: Request, body: dict[str, Any]) -> dict[str, Any]:
    farm, kind, target = body["farm_id"], body["kind"], body["target"]
    authorize(r, farm, "diagnostics")
    config = r.app.state.config
    endpoints = {item["id"]: item for item in config["bindings"][farm]}
    result: dict[str, Any] | list[dict[str, Any]]
    if kind == "port":
        result = observe(endpoints[target["instanceId"]])
    elif kind == "host":
        network = target["network"]
        members = config["networks"][farm][network]
        reports = [observe(endpoints[key]) for key in members]
        result = {
            "network": network,
            "hasSamples": bool(reports),
            "hosts": [
                {"ip": item["ip"], "hostname": item["hostname"]}
                for item in reports
                if item["state"] == "responded"
            ],
        }
    else:
        require(kind == "protocol")
        data = lineage(r, farm)
        ident, table = target["deviceId"], target["tableId"]
        require(
            any(
                d["device_id"] == ident
                and any(
                    m["id"] == d["model"] and m["point_table"] == table
                    for m in data["deviceModels"]
                )
                for d in data["devices"]
            ),
            Reason.FORBIDDEN,
        )
        selected = {p["point_id"]: p for p in data["points"][table]}
        source = binding(
            r, farm, "collector", config.get("diagnostic_collectors", {}).get(ident, "")
        )
        reply = call(
            source,
            "ReadPoints",
            {"device_id": ident, "point_ids": list(selected), "timeout_ms": 3000},
        )
        require(reply.device_id == ident, Reason.INVALID_RECEIPT)
        result = []
        for item in reply.samples:
            point = selected[item.point_id]
            field = item.value.WhichOneof("kind")
            value = getattr(item.value, field) if field else None
            if not isinstance(value, bool | int | float):
                value = None
            result.append(
                {
                    "point": item.point_id,
                    "dataType": point["data_type"],
                    "raw": None,
                    "decoded": value,
                    "business": None,
                    "unit": point["unit"],
                    "error": item.error_code,
                }
            )
    key = secrets.token_hex(16)
    record = {
        "farm_id": farm,
        "kind": kind,
        "diagnostic_id": key,
        "observed_at": stamp(now()),
        "result": result,
    }
    r.app.state.db.execute(
        "INSERT INTO diagnostic VALUES(?,?,?,?,?)",
        (key, farm, r.state.actor, now() + 600000, encode(record)),
    )
    return {"diagnostic_id": key}


@router.get("/diagnostics/{key}")
def report(r: Request, key: str, farm_id: str) -> dict[str, Any]:
    authorize(r, farm_id, "diagnostics")
    row = r.app.state.db.execute(
        "SELECT data FROM diagnostic WHERE id=? AND farm=? AND owner=? AND expires>?",
        (key, farm_id, r.state.actor, now()),
    ).fetchone()
    require(row, Reason.EXPIRED)
    return dict(json.loads(row[0]))


def log_rows(r: Request, farm: str, key: str = "") -> list[Any]:
    authorize(r, farm, "logs")
    q = r.query_params
    data = []
    for target in r.app.state.config["bindings"][farm]:
        if key and key != target["id"] or q.get("unit") and q["unit"] != target["id"]:
            continue
        host = target["endpoint"].rsplit(":", 1)[0]
        if q.get("host") and q["host"] != host:
            continue
        token = ""
        seen: set[str] = set()
        while True:
            query = {"page_size": 500, "page_token": token}
            for name, field in (("start", "from_time"), ("end", "to_time")):
                if q.get(name):
                    query[field] = q[name]
            response = call(target, "GetEvents", query, common=True)
            for event in response.events:
                text = re.sub(
                    r"(?i)(bearer|secret|password|token|authorization)[ :=]+\S+",
                    "[已隐藏]",
                    event.message,
                )
                if (
                    q.get("level")
                    and q["level"] != event.severity
                    or q.get("keyword", "") not in text
                ):
                    continue
                data.append(
                    {
                        "id": event.event_id,
                        "time": event.timestamp.ToJsonString(),
                        "level": event.severity,
                        "message": text,
                        "module": target["id"],
                        "host": host,
                    }
                )
            token = response.next_page_token
            if not token:
                break
            require(token not in seen and len(seen) < 20, Reason.TOO_LARGE, "日志过多，请缩短范围")
            seen.add(token)
    return sorted(data, key=lambda row: row["time"], reverse=True)


@router.get("/logs")
def logs(r: Request, farm_id: str) -> dict[str, Any]:
    return page(r, log_rows(r, farm_id))


@router.get("/admin/runtime/overview/instance-logs/{key}")
@router.get("/admin/runtime/overview/logs/{key}")
def recent(r: Request, key: str, farm: str = "") -> list[Any]:
    return log_rows(r, farm, key)


def quality_snapshot(r: Request, farm: str, window: str) -> dict[str, Any]:
    authorize(r, farm)
    end = now()
    start = end - {"1h": 1, "24h": 24, "7d": 168}[window] * 3600000
    issues = []
    events = []
    db = r.app.state.business
    spans = db.execute(
        "SELECT * FROM quality_event WHERE farm_id=? AND start_ms<? "
        "AND (end_ms IS NULL OR end_ms>=?) ORDER BY start_ms DESC LIMIT 1001",
        (farm, end, start),
    ).fetchall()
    for row in spans[:1000]:
        reason = row["reason"]
        obj = row["device_id"] + " / " + (row["point_id"] or "")
        duration = (min(row["end_ms"] or end, end) - max(start, row["start_ms"])) / 1000
        dim = "completeness" if reason == "采集点缺失" else "timeliness"
        issues.append(
            {
                "dimension": dim,
                "issue": reason,
                "kind": "Device",
                "level": "warning",
                "object": obj,
                "error": reason,
                "duration_seconds": duration,
            }
        )
        events.append(
            {
                "timestamp": stamp(row["start_ms"]),
                "object": obj,
                "event": reason,
                "state": "ok" if row["end_ms"] else "failed",
                "evidence": f"持续 {duration:.3f} 秒（窗口内）",
            }
        )
    channels: dict[str, list[dict[str, Any]]] = {"collector": [], "sink_service": []}
    for target in r.app.state.config["bindings"].get(farm, []):
        service = target["service"]
        if service not in channels:
            continue
        try:
            status = call(target, "GetServiceStatus", common=True)
            rows = [
                (item.name, item.health, item.dependency_type, item.detail)
                for item in status.dependencies
            ] or [(target["id"], status.health, service, "")]
        except RejectedError as exc:
            rows = [(target["id"], "unknown", service, str(exc.detail))]
        for name, health, protocol, detail in rows:
            value = health.lower()
            tone = (
                "ok"
                if value in {"ok", "healthy", "ready"}
                else "failed"
                if value in {"failed", "unhealthy", "down"}
                else "warning"
            )
            channels[service].append(
                {
                    "object": name,
                    "source": "Device" if service == "collector" else "Sink",
                    "target": target["id"],
                    "state": tone,
                    "protocol": protocol,
                    "reconnects": None,
                    "timeouts": None,
                    "issue": detail or health,
                }
            )
    summary = []
    for kind, channel_rows in channels.items():
        count = sum(item["state"] != "ok" for item in channel_rows)
        summary.append(
            {
                "key": kind,
                "label": kind + " 异常或未知",
                "value": count,
                "status": "warning" if count or not channel_rows else "ok",
                "hint": f"当前依赖数 {len(channel_rows)}",
            }
        )
    dimensions = []
    metrics = []
    for key, name in (("timeliness", "时效或质量异常"), ("completeness", "点位缺失")):
        count = sum(issue["dimension"] == key for issue in issues)
        tone = "warning" if count or not r.app.state.monitors.get(farm) else "ok"
        hint = (
            "仅最近 1000 条异常，未观测时不推算覆盖率"
            if len(spans) > 1000
            else "已记录事件数，未观测时不推算覆盖率"
        )
        dimensions.append(
            {"key": key, "dimension": name, "metric": f"{count} 次", "status": tone, "detail": hint}
        )
        metrics.append({"key": key, "label": name, "value": count, "status": tone, "hint": hint})
    return {
        "window": window,
        "sampled_from": stamp(start),
        "sampled_to": stamp(end),
        "issues": issues,
        "events": events,
        "data_metrics": metrics,
        "channel_summary": summary,
        "dimensions": dimensions,
        "acquisition_channels": channels["collector"],
        "delivery_channels": channels["sink_service"],
    }


@router.get("/quality")
def quality(r: Request, farm_id: str, window: str) -> dict[str, Any]:
    return quality_snapshot(r, farm_id, window)


@router.post("/quality/check")
def check(r: Request, body: dict[str, Any]) -> dict[str, Any]:
    return quality_snapshot(r, body["farm_id"], body["window"])
