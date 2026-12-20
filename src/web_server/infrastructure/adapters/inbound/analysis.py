"""从 Storage 冻结分析窗口，持久化任务及结果，隔离计算资源。"""

import json
import secrets
from typing import Any

from fastapi import APIRouter, Request

from web_server.infrastructure.adapters.inbound.access import authorize
from web_server.infrastructure.adapters.inbound.history import samples
from web_server.infrastructure.adapters.inbound.jobs import lookup
from web_server.infrastructure.adapters.inbound.routes import Protected
from web_server.infrastructure.adapters.outbound.rpc import binding, ns
from web_server.infrastructure.persistence.store import digest, encode, now, page, require, stamp

router = APIRouter(route_class=Protected)
OPTIONS = {
    "time": [0],
    "spectrum": [32, 64],
    "spectrogram": [32, 64],
    "stats": [6, 10, 16, 20],
    "association": [6, 12, 24, 30],
    "cluster": [2, 3, 4],
    "anomaly": [2, 3, 4, 5],
    "fatigue": [3, 4, 5],
    "load": [0, 1, 2, 3],
    "bias": [0],
    "compare": [0],
    "identify": [0],
    "regress": [0],
    "classify": [0],
}


@router.post("/exploration/series")
def series(r: Request, body: dict[str, Any]) -> dict[str, Any]:
    farm, selection = body["farm_id"], body["selection"]
    authorize(r, farm)
    state = r.app.state
    config = state.config.get("analysis", {}).get(farm, {})
    devices = config.get("devices", {})
    key = selection["device"]
    require(key in devices, 412, "未绑定分析设备")
    start = selection["start"]
    size = selection["length"]
    require(
        start in (0, 30, 60)
        and size in (120, 180, 240)
        and selection["signal"] in ("power", "load")
    )
    first = now() // 1000 - 300 + start
    target = binding(r, farm, "storage_service")

    def load(device: dict[str, Any]) -> list[dict[str, Any]]:
        mapping = device["points"]
        require(set(mapping) == {"wind", "power", "load", "model", "regime"}, 412)
        sources = {v["id"]: k for k, v in mapping.items()}
        rows, complete = samples(
            target,
            {
                "wind_farm_id": farm,
                "device_ids": [device["id"]],
                "point_ids": list(sources),
                "data_level": "STORAGE_DATA_LEVEL_BUSINESS",
                "start_time": stamp(first * 1000),
                "end_time": stamp((first + size) * 1000),
            },
        )
        require(complete and len(rows) == size * 5, 412, "窗口覆盖不足")
        result = [{"time": first + i} for i in range(size)]
        for _, point, unit, time, value, quality, *_ in rows:
            at = ns(time)
            index = at // 1000000000 - first
            role = sources[point]
            require(
                quality == "GOOD"
                and type(value) in (float, int)
                and mapping[role]["unit"] == unit
                and 0 <= index < size
                and role not in result[index]
                and at % 1000000000 == 0,
                412,
                "时标、质量或单位不满足分析条件",
            )
            result[index][role] = value
        return result

    data = {"source": "Storage · " + devices[key]["id"], "samples": load(devices[key])}
    other = devices[key].get("comparison")
    if other:
        data["comparison"] = load(devices[other])
    version = digest(encode([farm, selection, data, config]))
    data["datasetVersion"] = version
    with state.business as db:
        db.execute(
            "INSERT OR REPLACE INTO dataset VALUES(?,?,?,?,?,?)",
            (version, r.state.actor, farm, encode(selection), encode(data), now() + 3600000),
        )
    return data


@router.get("/analysis/plans")
def plans(r: Request, farm_id: str) -> dict[str, Any]:
    authorize(r, farm_id)
    rows = r.app.state.business.execute(
        "SELECT * FROM analysis_plan WHERE farm_id=? ORDER BY id", (farm_id,)
    )
    return page(
        r,
        [
            {
                "plan_id": row["id"],
                "version": row["version"],
                "farm_id": farm_id,
                "name": row["name"],
                "params": json.loads(row["params"]),
                "method": row["method"],
            }
            for row in rows
        ],
    )


@router.post("/analysis/plans", status_code=201)
def save_plan(r: Request, body: dict[str, Any]) -> dict[str, Any]:
    farm = body["farm_id"]
    authorize(r, farm, "analysis.save")
    require(set(body) == {"name", "params", "method", "farm_id"} and body["name"].strip())
    require(
        set(body["params"]) == {"parameter"}
        and body["params"]["parameter"] in OPTIONS[body["method"]]
    )
    key = secrets.token_hex(16)
    with r.app.state.business as db:
        db.execute(
            "INSERT INTO analysis_plan VALUES(?,1,?,?,?,?,?)",
            (key, farm, r.state.actor, body["name"], body["method"], encode(body["params"])),
        )
    return dict(body, plan_id=key, version=1)


@router.post("/analysis/jobs", status_code=202)
async def submit(r: Request, body: dict[str, Any]) -> dict[str, Any]:
    farm = body["farm_id"]
    authorize(r, farm, "analysis.run")
    state = r.app.state
    require(not state.queue.full(), 429, "分析队列已满")
    key = secrets.token_hex(16)
    with state.business as db:
        plan = db.execute(
            "SELECT * FROM analysis_plan WHERE id=? AND version=? AND farm_id=?",
            (body["plan_id"], body["version"], farm),
        ).fetchone()
        item = db.execute(
            "SELECT * FROM dataset WHERE version=? AND owner=? AND farm=? AND expires>?",
            (body["dataset_version"], r.state.actor, farm, now()),
        ).fetchone()
        require(
            plan and item and item["selection"] == encode(body["selection"]), 409, "输入快照已变化"
        )
        material = state.config["analysis"][farm]["devices"][body["selection"]["device"]].get(
            "material"
        )
        data = {
            "actor": r.state.actor,
            "farm_id": farm,
            "dataset_version": item["version"],
            "selection": body["selection"],
            "series": json.loads(item["data"]),
            "material": material or {},
            "method": plan["method"],
            "parameter": json.loads(plan["params"])["parameter"],
        }
        db.execute(
            "INSERT INTO analysis_job VALUES(?,?,?,?,?,'pending',0,?,NULL)",
            (key, plan["id"], plan["version"], r.state.op, encode(data), now()),
        )
    state.queue.put_nowait(key)
    return lookup(r, key, farm)


@router.get("/analysis/jobs/{key}")
def status(r: Request, key: str, farm_id: str) -> dict[str, Any]:
    return lookup(r, key, farm_id)


@router.post("/analysis/jobs/{key}/cancel")
def cancel(r: Request, key: str, body: dict[str, Any]) -> dict[str, Any]:
    farm = body["farm_id"]
    authorize(r, farm, "analysis.run")
    require(lookup(r, key, farm)["state"] in ("pending", "running"), 409)
    with r.app.state.business as db:
        db.execute("UPDATE analysis_job SET state='cancelled',ended_ms=? WHERE id=?", (now(), key))
    return lookup(r, key, farm)
