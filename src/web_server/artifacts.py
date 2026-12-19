"""本地分析与治理快照的受限导出和过期清理。"""

import asyncio
import io
import json
import logging
import re
import secrets
import sqlite3
from pathlib import Path
from typing import Any

from fastapi import Request
from starlette.datastructures import State

from .store import digest, encode, now, require, stamp

LOG = logging.getLogger(__name__)
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def archive(summary: bytes, job: dict[str, Any]) -> bytes:
    from importlib.metadata import version

    import pyarrow as pa

    result = json.loads(summary)["result"]
    rows = [
        {"series": s["name"], "kind": s["kind"], "x": float(x), "y": float(y)}
        for s in result["series"]
        for x, y in s["data"]
    ]
    if heat := result.get("heat"):
        rows.extend(
            {"series": "PSD", "kind": "heat", "x": heat["x"][i], "y": heat["y"][j], "value": z}
            for i, j, z in heat["points"]
        )
    table = pa.Table.from_pylist(rows)
    libraries = {
        name: version(name)
        for name in (
            "numpy",
            "scipy",
            "rainflow",
            "polars",
            "pyarrow",
            "scikit-learn",
            "statsmodels",
        )
    }
    metadata = {
        "job": job["dataset_version"],
        "method": job["method"],
        "parameter": job["parameter"],
        "selection": job["selection"],
        "seed": 0,
        "versions": libraries,
        "metrics": result["metrics"],
        "caption": result["caption"],
        "x": result["x"],
        "y": result["y"],
    }
    table = table.replace_schema_metadata({b"windhub": encode(metadata)})
    buf = pa.BufferOutputStream()
    with pa.ipc.new_file(buf, table.schema) as writer:
        writer.write_table(table)
    return bytes(buf.getvalue().to_pybytes())


def save(
    state: State,
    db: sqlite3.Connection,
    farm: str,
    owner: str,
    kind: str,
    data: bytes,
    expires: int,
) -> str:
    key = secrets.token_hex(16)
    path = Path(state.config["artifact_dir"]) / (key + "." + kind)
    with path.open("xb") as handle:
        handle.write(data)
    db.execute(
        "INSERT INTO artifact VALUES(?,?,?,?,?,?,?,?)",
        (key, farm, owner, path.name, digest(data), len(data), expires, kind),
    )
    return key


def export(r: Request, body: dict[str, Any]) -> dict[str, str]:
    import xlsxwriter

    from .analysis import lookup
    from .operations import lineage

    state = r.app.state
    farm = body["farm_id"]
    snapshot = body["snapshot"]
    require(body["format"] == "xlsx")
    if body["kind"] == "analysis":
        job = lookup(r, body["job_id"], farm)
        require(job["state"] == "completed" and job["dataset_version"] == snapshot, 409)
        result = job["result"]
        sheets = {
            "指标": [
                ["任务", job["job_id"]],
                ["数据版本", snapshot],
                ["说明", result["caption"]],
                *result["metrics"],
            ],
            "序列": [["名称", result["x"], result["y"]]]
            + [[s["name"], *point] for s in result["series"] for point in s["data"]],
        }
        if heat := result.get("heat"):
            sheets["时频谱"] = [["UTC 秒", "Hz", "功率谱密度"]] + [
                [heat["x"][i], heat["y"][j], z] for i, j, z in heat["points"]
            ]
    else:
        data = lineage(r, farm)
        require(snapshot == data["base_digest"], 409)
        sheets = {}
        for key in ("devices", "tasks", "links", "sinks"):
            rows = data[key]
            if rows:
                sheets[key] = [list(rows[0])] + [[str(row[k]) for k in rows[0]] for row in rows]
        require(sheets, 412, "没有可导出的血缘记录")
    buf = io.BytesIO()
    with xlsxwriter.Workbook(
        buf, {"in_memory": True, "strings_to_formulas": False, "strings_to_urls": False}
    ) as workbook:
        for name, rows in sheets.items():
            sheet = workbook.add_worksheet(name)
            for index, row in enumerate(rows):
                require(sheet.write_row(index, 0, row) == 0, 413)
    content = buf.getvalue()
    task = secrets.token_hex(16)
    expires = now() + state.config.get("export_ttl_min", 10) * 60000
    with state.business as db:
        file_id = save(state, db, farm, r.state.actor, "xlsx", content, expires)
        report = {
            "id": task,
            "snapshot": snapshot,
            "file_id": file_id,
            "state": "completed",
            "farm_id": farm,
            "count": sum(len(rows) - 1 for rows in sheets.values()),
            "size_bytes": len(content),
            "sha256": digest(content),
            "expires_at": stamp(expires),
        }
        db.execute(
            "INSERT INTO history_export VALUES(?,?,?,?,NULL,?,?)",
            (task, farm, r.state.actor, snapshot, now(), encode(report)),
        )
    return {"id": task}


def expire(state: State) -> None:
    at = now()
    directory = Path(state.config["artifact_dir"])
    with state.business as db:
        for row in db.execute(
            "SELECT id,path FROM artifact WHERE expires_ms<=? AND state!='expired' LIMIT 100", (at,)
        ).fetchall():
            require(Path(row["path"]).name == row["path"])
            (directory / row["path"]).unlink(missing_ok=True)
            db.execute("UPDATE artifact SET state='expired' WHERE id=?", (row["id"],))
        db.execute("DELETE FROM dataset WHERE expires<=?", (at,))
        db.execute("DELETE FROM history_export WHERE created<?", (at - 86400000,))
    with state.db as db:
        db.execute("DELETE FROM diagnostic WHERE expires<=?", (at,))
        db.execute("DELETE FROM confirmation WHERE expires_ms<=?", (at,))
    for meta in state.project.staging.glob("*.json"):
        if re.fullmatch("[0-9a-f]{32}", meta.stem) and json.loads(meta.read_bytes())[1] <= at:
            meta.with_suffix("").unlink(missing_ok=True)
            meta.unlink()


async def cleanup(state: State) -> None:
    while True:
        try:
            async with state.lock:
                expire(state)
        except Exception as exc:
            LOG.warning("cleanup failed error=%s", type(exc).__name__)
        await asyncio.sleep(60)
