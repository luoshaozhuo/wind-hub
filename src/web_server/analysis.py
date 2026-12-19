"""从 Storage 冻结分析窗口，持久化任务及结果，隔离计算资源。"""

import asyncio
import json
import secrets
import sys
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Request
from starlette.datastructures import State

from . import artifacts
from .compute import validate_damage
from .history import samples
from .identity import authorize
from .routes import Protected
from .rpc import binding, ns
from .store import digest, encode, now, page, require, stamp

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


def lookup(r: Request, key: str, farm: str) -> dict[str, Any]:
    authorize(r, farm)
    row = r.app.state.business.execute(
        "SELECT j.*,r.summary,r.file_id FROM analysis_job j LEFT JOIN "
        "analysis_result r ON j.id=r.job_id WHERE j.id=?",
        (key,),
    ).fetchone()
    require(row, 404)
    data = json.loads(row["input"])
    require(data["actor"] == r.state.actor and data["farm_id"] == farm, 403)
    result = {
        "job_id": key,
        "farm_id": farm,
        "plan_id": row["plan_id"],
        "version": row["version"],
        "state": row["state"],
        "progress": row["progress"],
        "dataset_version": data["dataset_version"],
    }
    if row["file_id"]:
        file = r.app.state.business.execute(
            "SELECT * FROM artifact WHERE id=? AND expires_ms>?", (row["file_id"], now())
        ).fetchone()
        if file:
            result.update(
                file_id=row["file_id"], sha256=file["digest"], expires_at=stamp(file["expires_ms"])
            )
    if row["summary"]:
        result.update(json.loads(row["summary"]))
    return result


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


def columnar(data: bytes) -> bytes:
    import polars as pl
    import pyarrow as pa

    job = json.loads(data)
    series = job.pop("series")
    frames: list[pl.DataFrame] = []
    for name in ("samples", "comparison"):
        if name not in series:
            continue
        frame = pl.from_dicts(series[name], infer_schema_length=None).sort("time")
        require(frame["time"].n_unique() == frame.height, 409, "存在重复时标")
        frames.append(frame.with_columns(pl.lit(name).alias("source")))
    table = pl.concat(frames, how="vertical_relaxed").to_arrow()
    metadata = {b"parameters": encode(dict(job, source=series["source"]))}
    table = table.replace_schema_metadata(metadata)
    out = pa.BufferOutputStream()
    with pa.ipc.new_stream(out, table.schema) as writer:
        writer.write_table(table)
    return bytes(out.getvalue().to_pybytes())


async def compute(state: State, key: str, data: bytes) -> dict[str, Any] | None:
    frozen = await asyncio.to_thread(columnar, data)
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-I",
        str(Path(__file__).with_name("compute.py")),
        env={
            "POLARS_MAX_THREADS": "1",
            "OMP_NUM_THREADS": "1",
            "OPENBLAS_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
        },
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        task = asyncio.create_task(process.communicate(frozen))
        async with asyncio.timeout(state.config.get("job_timeout_s", 300)):
            while not task.done():
                await asyncio.wait([task], timeout=0.25)
                async with state.lock:
                    if (
                        state.business.execute(
                            "SELECT state FROM analysis_job WHERE id=?", (key,)
                        ).fetchone()[0]
                        != "running"
                    ):
                        return None
            output, _ = task.result()
            require(process.returncode == 0 and len(output) <= 4194304, 500)
            return dict(json.loads(output))
    finally:
        if process.returncode is None:
            process.kill()
        await process.wait()
        await asyncio.gather(task, return_exceptions=True)


async def worker(state: State) -> None:
    db = state.business
    while True:
        key = await state.queue.get()
        try:
            async with state.lock:
                with db:
                    row = db.execute(
                        "UPDATE analysis_job SET state='running',progress=0.1 WHERE id=? "
                        "AND state='pending' RETURNING input",
                        (key,),
                    ).fetchone()
            if not row:
                continue
            try:
                result = await compute(state, key, row[0])
            except TimeoutError:
                result = {"error": "计算超时"}
            except Exception:
                result = {"error": "计算进程失败，请检查算法依赖与输入"}
            if not result:
                continue
            error = result.get("error")
            summary = encode({"message": error} if error else {"result": result})
            job = json.loads(row[0])
            if not error:
                try:
                    await asyncio.to_thread(validate_damage, job, result)
                    payload = await asyncio.to_thread(artifacts.archive, summary, job)
                except Exception:
                    error = "分析结果归档失败"
                    summary = encode({"message": error})
            async with state.lock:
                with db:
                    if db.execute(
                        "UPDATE analysis_job SET state=?,progress=1,ended_ms=? "
                        "WHERE id=? AND state='running'",
                        ("failed" if error else "completed", now(), key),
                    ).rowcount:
                        file_id = None
                        if not error:
                            expiry = (
                                now() + state.config.get("analysis_retention_days", 30) * 86400000
                            )
                            file_id = artifacts.save(
                                state, db, job["farm_id"], job["actor"], "arrow", payload, expiry
                            )
                        db.execute(
                            "INSERT INTO analysis_result VALUES(?,?,?,?,?)",
                            (
                                key,
                                summary,
                                file_id,
                                "python-" + sys.version.split()[0],
                                digest(summary),
                            ),
                        )
        except Exception:
            async with state.lock:
                with db:
                    db.execute(
                        "UPDATE analysis_job SET state='failed',ended_ms=? WHERE id=? "
                        "AND state IN ('pending','running')",
                        (now(), key),
                    )
        finally:
            state.queue.task_done()
