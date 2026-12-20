"""本地分析与治理快照的受限导出和过期清理。"""

import io
import secrets
from typing import Any

from fastapi import Request

from web_server.domain.exceptions import Reason, require
from web_server.infrastructure.persistence.archive import save
from web_server.infrastructure.persistence.store import digest, encode, now, stamp

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def export(r: Request, body: dict[str, Any]) -> dict[str, str]:
    import xlsxwriter

    from web_server.infrastructure.adapters.inbound.jobs import lookup
    from web_server.infrastructure.adapters.inbound.operations import lineage

    state = r.app.state
    farm = body["farm_id"]
    snapshot = body["snapshot"]
    require(body["format"] == "xlsx")
    if body["kind"] == "analysis":
        job = lookup(r, body["job_id"], farm)
        require(job["state"] == "completed" and job["dataset_version"] == snapshot, Reason.CONFLICT)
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
        require(snapshot == data["base_digest"], Reason.CONFLICT)
        sheets = {}
        for key in ("devices", "tasks", "links", "sinks"):
            rows = data[key]
            if rows:
                sheets[key] = [list(rows[0])] + [[str(row[k]) for k in rows[0]] for row in rows]
        require(sheets, Reason.PRECONDITION, "没有可导出的血缘记录")
    buf = io.BytesIO()
    with xlsxwriter.Workbook(
        buf, {"in_memory": True, "strings_to_formulas": False, "strings_to_urls": False}
    ) as workbook:
        for name, rows in sheets.items():
            sheet = workbook.add_worksheet(name)
            for index, row in enumerate(rows):
                require(sheet.write_row(index, 0, row) == 0, Reason.TOO_LARGE)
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
