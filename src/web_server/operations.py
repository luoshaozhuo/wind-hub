"""只读血缘、注册实例诊断、运行事件和数据质量。"""

import json
import re
import secrets
from contextlib import closing

from fastapi import APIRouter, HTTPException, Request

from .identity import authorize
from .project import read
from .routes import Protected
from .rpc import binding, call, instance_info
from .store import digest, encode, now, page, require, stamp

router = APIRouter(route_class=Protected)


@router.get("/lineage")
def lineage(r: Request, farm_id: str) -> dict:
    authorize(r, farm_id)
    path = r.app.state.project.path
    with closing(read(path)) as db:
        devices = []
        models = {}
        tables = {}
        points = {}
        units = {}
        for d in db.execute("SELECT * FROM inst_device_view WHERE farm_id=?", (farm_id,)):
            table = d["point_table_name"]
            devices.append(dict(device_id=d["id"], model=d["model_id"], device_group=d["group"],
                                host=d["ip"], port=d["port"], extensions={}, enabled=bool(d["enabled"]), online=None))
            models[d["model_id"]] = dict(id=d["model_id"], device_type=d["device_type"], manufacturer="",
                                        protocol=d["protocol"], point_table=table, properties={}, connection_defaults={})
            if table in tables:
                continue
            tables[table] = dict(id=table, protocol=d["protocol"], extends="", remove_points=[])
            points[table] = []
            for point in db.execute("SELECT * FROM pt_table_view WHERE table_name=?", (table,)):
                units[point["unit"]] = dict(symbol=point["unit_symbol"], name=point["unit"])
                address = {k: point[k] for k in ("symbol", "index_group", "index_offset", "address", "ioa")
                           if point[k] is not None}
                address["type"] = point["register_type"]
                points[table].append(dict(point_id=point["point_name"], variable_name=point["business_point_name"],
                                          point_groups=(point["point_groups"] or "").split(","), address=address,
                                          data_type=point["dtype"], scale=point["scale"], offset=point["offset"],
                                          unit=point["unit"], description=point["description"] or ""))
        sinks = {}
        links = []
        tasks = []
        for task in db.execute("SELECT t.* FROM task_collector t JOIN serv_collector c ON t.collector_id=c.id "
                               "WHERE c.farm_id=?", (farm_id,)):
            names = []
            for delivery in db.execute(
                "SELECT d.*,s.target_type,s.enabled AS active FROM task_delivery d JOIN inst_sink s "
                "ON s.id=d.sink_id WHERE d.collector_id=? AND d.device_group=? AND d.point_group=?",
                (task["collector_id"], task["device_group"], task["point_group"])):
                ident = delivery["sink_id"]
                names.append(ident)
                sinks[ident] = dict(name=ident, type=delivery["target_type"], enabled=bool(delivery["active"]))
                links.append({"from": task["collector_id"], "to": delivery["sink_service_id"],
                              "relation": delivery["id"] + " · " + delivery["data_level"],
                              "delivery_id": delivery["id"], "target": ident})
            tasks.append(dict(task_id=task["id"], device="", device_group=task["device_group"],
                              point_group=task["point_group"], interval=task["interval_ms"],
                              sinks=names, enabled=bool(task["enabled"]), runtime="unknown"))
    return dict(devices=devices, deviceModels=list(models.values()), pointTables=list(tables.values()),
                points=points, units=units, tasks=tasks, sinks=list(sinks.values()), links=links,
                base_digest=digest(path.read_bytes()))


@router.get("/assets")
def assets(r: Request, farm_id: str) -> dict:
    data = lineage(r, farm_id)
    target = binding(r, farm_id, "storage_service")
    end = now()
    start = end//86400000*86400000 - 6*86400000
    days = {stamp(start+i*86400000)[:10]: dict(date=stamp(start+i*86400000)[:10], records=0, bytes=None)
            for i in range(7)}
    models = {model["id"]: model for model in data["deviceModels"]}
    devices = {}
    for device in data["devices"]:
        model = models[device["model"]]
        key = device["device_id"]
        devices[key] = dict(id=key, type=model["device_type"], typeName=model["device_type"],
                            fields=len(data["points"][model["point_table"]]), records=0, bytes=None,
                            start=None, end=None)
    layers = []
    for level, label in enumerate(("原始层", "协议层", "业务层"), 1):
        query = dict(filter=dict(wind_farm_id=farm_id, start_time=stamp(start), end_time=stamp(end),
                                 data_level=level), aggregation="STORAGE_AGGREGATION_COUNT",
                     window_ms=86400000, page_size=500)
        total = 0
        seen = set()
        while True:
            result = call(target, "QueryAggregates", query)
            for item in result.items:
                require(item.wind_farm_id == farm_id and item.data_level == level, 502)
                date = item.window_start.ToJsonString()[:10]
                count = item.valid_count
                if not count:
                    continue
                require(date in days, 502)
                days[date]["records"] += count
                total += count
                device = devices.setdefault(item.device_id, dict(id=item.device_id, type="archived",
                    typeName="历史设备", fields=None, records=0, bytes=None, start=None, end=None))
                device["records"] += count
                device["start"] = min(device["start"] or date, date)
                device["end"] = max(device["end"] or date, date)
            token = result.next_page_token
            if not token:
                require(result.complete, 502)
                break
            require(token not in seen and len(seen) < 100, 413)
            seen.add(token)
            query["page_token"] = token
        layers.append(dict(label=label, records=total, bytes=None))
    counts = {}
    for item in devices.values():
        if item["records"]:
            name = item["typeName"]
            counts[name] = counts.get(name, 0)+1
    return dict(totals=dict(records=sum(v["records"] for v in days.values()), bytes=None),
                start=min(days), end=max(days), assetDevices=sum(counts.values()), inventory=list(devices.values()),
                daily=list(days.values()), latest=days[max(days)], dataTypes=layers, links=data["links"],
                deviceTypes=[dict(label=k, count=v) for k, v in counts.items()])


@router.get("/diagnostics/catalog")
def catalog(r: Request, farm_id: str) -> dict:
    data = lineage(r, farm_id)
    settings = r.app.state.config
    instances = [dict(id=t["id"], address=t["endpoint"].rsplit(":", 1)[0])
                 for t in settings["bindings"].get(farm_id, [])]
    return dict(devices=data["devices"], networks=list(settings.get("networks", {}).get(farm_id, {})),
                instances=instances, writable={}, operations={}, config_hash=data["base_digest"])


def observe(target: dict) -> dict:
    host, port = target["endpoint"].rsplit(":", 1)
    try:
        instance_info(target)
        state = "responded"
    except HTTPException:
        state = "no-response"
    return dict(ip=host, hostname=None, instanceId=target["id"], state=state,
                ports=[dict(port=int(port), description=target["service"],
                            state="open" if state == "responded" else "not-checked")])


@router.post("/diagnostics", status_code=201)
def diagnose(r: Request, body: dict) -> dict:
    farm, kind, target = body["farm_id"], body["kind"], body["target"]
    authorize(r, farm, "diagnostics")
    config = r.app.state.config
    endpoints = {item["id"]: item for item in config["bindings"][farm]}
    if kind == "port":
        result = observe(endpoints[target["instanceId"]])
    elif kind == "host":
        network = target["network"]
        members = config["networks"][farm][network]
        reports = [observe(endpoints[key]) for key in members]
        result = dict(network=network, hasSamples=bool(reports),
                      hosts=[dict(ip=item["ip"], hostname=item["hostname"]) for item in reports
                             if item["state"] == "responded"])
    else:
        require(kind == "protocol")
        data = lineage(r, farm)
        ident, table = target["deviceId"], target["tableId"]
        require(any(d["device_id"] == ident and any(m["id"] == d["model"] and m["point_table"] == table
                    for m in data["deviceModels"]) for d in data["devices"]), 403)
        selected = {p["point_id"]: p for p in data["points"][table]}
        source = binding(r, farm, "collector", config.get("diagnostic_collectors", {}).get(ident, ""))
        reply = call(source, "ReadPoints", dict(device_id=ident, point_ids=list(selected), timeout_ms=3000))
        require(reply.device_id == ident, 502)
        result = []
        for item in reply.samples:
            point = selected[item.point_id]
            field = item.value.WhichOneof("kind")
            value = getattr(item.value, field) if field else None
            if not isinstance(value, (bool, int, float)):
                value = None
            result.append(dict(point=item.point_id, dataType=point["data_type"], raw=None,
                               decoded=value, business=None, unit=point["unit"], error=item.error_code))
    key = secrets.token_hex(16)
    record = dict(farm_id=farm, kind=kind, diagnostic_id=key, observed_at=stamp(now()), result=result)
    r.app.state.db.execute("INSERT INTO diagnostic VALUES(?,?,?,?,?)",
                           (key, farm, r.state.actor, now()+600000, encode(record)))
    return dict(diagnostic_id=key)


@router.get("/diagnostics/{key}")
def report(r: Request, key: str, farm_id: str) -> dict:
    authorize(r, farm_id, "diagnostics")
    row = r.app.state.db.execute("SELECT data FROM diagnostic WHERE id=? AND farm=? AND owner=? AND expires>?",
                                 (key, farm_id, r.state.actor, now())).fetchone()
    require(row, 410)
    return json.loads(row[0])


def log_rows(r: Request, farm: str, key: str = "") -> list:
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
        seen = set()
        while True:
            query = dict(page_size=500, page_token=token)
            for name, field in (("start", "from_time"), ("end", "to_time")):
                if q.get(name):
                    query[field] = q[name]
            response = call(target, "GetEvents", query, common=True)
            for event in response.events:
                text = re.sub(r"(?i)(bearer|secret|password|token|authorization)[ :=]+\S+", "[已隐藏]", event.message)
                if q.get("level") and q["level"] != event.severity or q.get("keyword", "") not in text:
                    continue
                data.append(dict(id=event.event_id, time=event.timestamp.ToJsonString(), level=event.severity,
                                 message=text, module=target["id"], host=host))
            token = response.next_page_token
            if not token:
                break
            require(token not in seen and len(seen) < 20, 413, "日志过多，请缩短范围")
            seen.add(token)
    return sorted(data, key=lambda row: row["time"], reverse=True)


@router.get("/logs")
def logs(r: Request, farm_id: str) -> dict:
    return page(r, log_rows(r, farm_id))


@router.get("/admin/runtime/overview/instance-logs/{key}")
@router.get("/admin/runtime/overview/logs/{key}")
def recent(r: Request, key: str, farm: str = "") -> list:
    return log_rows(r, farm, key)


def quality_snapshot(r: Request, farm: str, window: str) -> dict:
    authorize(r, farm)
    end = now()
    start = end - {"1h": 1, "24h": 24, "7d": 168}[window]*3600000
    issues = []
    for row in r.app.state.business.execute("SELECT * FROM quality_event WHERE farm_id=? AND start_ms<? "
                                            "AND (end_ms IS NULL OR end_ms>=?)", (farm, end, start)):
        issues.append(dict(dimension="时效性", issue=row["reason"], kind="gap", level="warning",
                           object=row["device_id"], duration_seconds=((row["end_ms"] or end)-row["start_ms"])/1000))
    channels = {"collector": [], "sink_service": []}
    for target in r.app.state.config["bindings"].get(farm, []):
        if target["service"] not in channels:
            continue
        status = call(target, "GetServiceStatus", common=True)
        for dependency in status.dependencies:
            channels[target["service"]].append(
                dict(object=dependency.name, source=target["id"], target=dependency.name,
                     state=dependency.health, protocol=dependency.dependency_type,
                     reconnects=None, timeouts=None, issue=dependency.detail))
    metrics = [dict(key="gaps", label="记录的观测缺口", value=len(issues),
                    status="warning" if issues else "unknown", hint="按质量事件统计")]
    return dict(window=window, sampled_from=stamp(start), sampled_to=stamp(end), issues=issues,
                events=[], data_metrics=metrics, channel_summary=[], dimensions=[],
                acquisition_channels=channels["collector"], delivery_channels=channels["sink_service"])


@router.get("/quality")
def quality(r: Request, farm_id: str, window: str) -> dict:
    return quality_snapshot(r, farm_id, window)


@router.post("/quality/check")
def check(r: Request, body: dict) -> dict:
    return quality_snapshot(r, body["farm_id"], body["window"])
