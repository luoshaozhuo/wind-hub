"""分析子进程、队列及归档。"""

import asyncio
import json
import sys
from pathlib import Path
from typing import Any

from starlette.datastructures import State

from web_server.application.use_cases.exploration import completion, prepare_archive
from web_server.domain.exceptions import Reason, require
from web_server.infrastructure.persistence import archive as archive_store
from web_server.infrastructure.persistence.store import digest, encode, now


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
        require(frame["time"].n_unique() == frame.height, Reason.CONFLICT, "存在重复时标")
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
        str(Path(__file__).with_name("arrow_process.py")),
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
            require(process.returncode == 0 and len(output) <= 4194304, Reason.INTERNAL)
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
            job = json.loads(row[0])
            summary, payload = await asyncio.to_thread(
                prepare_archive, job, result, encode, archive_store.archive
            )
            async with state.lock:
                with db:
                    if db.execute(
                        "UPDATE analysis_job SET state=?,progress=1,ended_ms=? "
                        "WHERE id=? AND state='running'",
                        (completion(payload), now(), key),
                    ).rowcount:
                        file_id = None
                        if payload is not None:
                            expiry = (
                                now() + state.config.get("analysis_retention_days", 30) * 86400000
                            )
                            file_id = archive_store.save(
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
