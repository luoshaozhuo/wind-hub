"""分析任务所有权及归档查询。"""

import json
from typing import Any

from fastapi import Request

from web_server.domain.exceptions import Reason, require
from web_server.infrastructure.adapters.inbound.access import authorize
from web_server.infrastructure.persistence.store import now, stamp


def lookup(r: Request, key: str, farm: str) -> dict[str, Any]:
    authorize(r, farm)
    row = r.app.state.business.execute(
        "SELECT j.*,r.summary,r.file_id FROM analysis_job j LEFT JOIN "
        "analysis_result r ON j.id=r.job_id WHERE j.id=?",
        (key,),
    ).fetchone()
    require(row, Reason.MISSING)
    data = json.loads(row["input"])
    require(data["actor"] == r.state.actor and data["farm_id"] == farm, Reason.FORBIDDEN)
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
