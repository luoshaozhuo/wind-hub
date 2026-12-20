"""归档编码与过期清理。"""

import asyncio
import json
import logging
import re
import secrets
import sqlite3
from pathlib import Path
from typing import Any

from starlette.datastructures import State

from web_server.domain.exceptions import require
from web_server.infrastructure.persistence.store import digest, encode, now

LOG = logging.getLogger(__name__)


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
