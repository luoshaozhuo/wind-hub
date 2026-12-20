"""Storage 分组历史、证据、覆盖率与受限下载。"""

import base64
import csv
import io
import json
import secrets
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Request, Response

from web_server.infrastructure.adapters.inbound import artifacts
from web_server.infrastructure.adapters.inbound.access import authorize
from web_server.infrastructure.adapters.inbound.routes import Protected
from web_server.infrastructure.adapters.outbound.rpc import (
    binding,
    call,
    connection,
    cursor,
    message,
    ns,
    revision,
)
from web_server.infrastructure.persistence.store import digest, encode, now, require, stamp

router = APIRouter(route_class=Protected)


def scalar(value: Any) -> Any:
    field = value.WhichOneof("value")
    if not field:
        return None
    if field == "payload_bytes":
        return value.payload_bytes.hex()
    return display_value(getattr(value, field))


def display_value(result: Any) -> Any:
    if isinstance(result, dict):
        require(set(result) == {"base64"}, 502)
        return base64.b64decode(result["base64"], validate=True).hex()
    if isinstance(result, int) and abs(result) > 2**53 - 1:
        return str(result)
    return result


@router.get("/control/history")
@router.get("/coverage")
def records(r: Request, farm_id: str, device_ids: str, page_size: int = 100) -> dict[str, Any]:
    authorize(r, farm_id)
    require(1 <= page_size <= 500 and device_ids)
    target = binding(r, farm_id, "storage_service")
    version = revision(r, target)
    q = r.query_params
    query = {
        "farm_id": farm_id,
        "device_id": device_ids,
        "limit": page_size,
        "from_ns": ns(q["from"]),
        "to_ns": ns(q["to"]),
        "cursor": cursor(r, version),
    }
    for field in ("trial_id", "signal_id"):
        if field in q:
            query[field] = q[field]
    coverage = r.url.path.endswith("coverage")
    response = call(target, "QueryCoverage" if coverage else "QueryControl", query)
    result = {
        "snapshot": version,
        "next_cursor": cursor(r, version, response.next_cursor) or None,
        "total": None,
    }
    if coverage:
        return dict(result, items=[message(row) for row in response.items])
    items = []
    for row in response.records:
        require(row.farm_id == farm_id and row.device_id == device_ids, 502)
        data = message(row)
        data.setdefault("source_ns", None)
        data["value"] = scalar(row.value)
        items.append(data)
    return dict(
        result,
        items=items,
        complete=not response.next_cursor and not response.gaps,
        gaps=[message(gap) for gap in response.gaps],
    )


def selector(scope: dict[str, Any]) -> dict[str, Any]:
    devices = scope["device_ids"]
    points = scope["point_ids"]
    require(
        isinstance(devices, list)
        and isinstance(points, list)
        and 0 < len(devices) * len(points) <= 500
        and all(devices)
        and all(points)
    )
    require(ns(scope["from"]) < ns(scope["to"]))
    filters = {k: scope[k] for k in ("point_table_id", "schema_fingerprint") if scope.get(k)}
    return dict(
        wind_farm_id=scope["farm_id"],
        device_ids=devices,
        point_ids=points,
        **filters,
        data_level="STORAGE_DATA_LEVEL_BUSINESS",
        start_time=scope["from"],
        end_time=scope["to"],
    )


def samples(
    target: dict[str, Any], selection: dict[str, Any], limit: int = 50000
) -> tuple[list[Any], bool]:
    from storage_service import unpack_quality_bitmap

    token = ""
    seen: set[str] = set()
    rows = []
    while True:
        result = call(
            target, "QuerySamples", {"filter": selection, "page_size": 500, "page_token": token}
        )
        for group in result.groups:
            require(
                group.wind_farm_id == selection["wind_farm_id"]
                and group.device_id in selection["device_ids"]
                and group.data_level == 3
                and all(
                    getattr(group, k) == selection[k]
                    for k in ("point_table_id", "schema_fingerprint")
                    if k in selection
                ),
                502,
            )
            for record in group.rows:
                quality = unpack_quality_bitmap(record.quality, len(group.columns))
                for col, value, flag in zip(group.columns, record.values, quality, strict=True):
                    ident = col.point_id
                    require(ident in selection["point_ids"], 502)
                    rows.append(
                        [
                            group.device_id,
                            ident,
                            col.unit,
                            record.sample_time.ToJsonString(),
                            scalar(value),
                            flag.name,
                            group.schema_fingerprint,
                            col.physical_name,
                        ]
                    )
                    require(len(rows) <= limit, 413, "样本过多，请缩短窗口")
        token = result.next_page_token
        if not token:
            return rows, result.complete
        require(token not in seen and not result.complete and len(seen) < 500, 502)
        seen.add(token)


def snapshot(r: Request, selection: dict[str, Any], rows: list[Any], complete: bool) -> str:
    return digest(encode([r.state.actor, selection, rows, complete]))


@router.get("/samples")
def query(r: Request, farm_id: str, page_size: int = 100) -> dict[str, Any]:
    authorize(r, farm_id)
    require(1 <= page_size <= 500)
    q = r.query_params
    selection = selector(
        {**q, "device_ids": q.getlist("device_ids"), "point_ids": q.getlist("point_ids")}
    )
    state = r.app.state
    cache_key = digest(encode([r.state.sid, selection]))
    cached = state.history.get(cache_key)
    if q.get("cursor"):
        require(cached and cached[0] > now(), 409, "查询快照已过期")
        _, rows, complete, version = cached
    else:
        rows, complete = samples(binding(r, farm_id, "storage_service"), selection)
        version = snapshot(r, selection, rows, complete)
        if len(state.history) >= 8:
            del state.history[next(iter(state.history))]
        state.history[cache_key] = (now() + 120000, rows, complete, version)
    offset = int(cursor(r, version) or 0)
    end = offset + page_size
    groups: dict[Any, Any] = {}
    remaining = {(row[0], row[1]) for row in rows[end:]}
    for device, point, unit, time, value, quality, fingerprint, _ in rows[offset:end]:
        key = (device, point, fingerprint)
        group = groups.setdefault(
            key,
            {
                "deviceId": device,
                "pointId": point,
                "unit": unit,
                "schema_fingerprint": fingerprint,
                "rows": [],
                "complete": complete and key[:2] not in remaining,
            },
        )
        group["rows"].append({"time": time, "value": value, "quality": quality})
    return {
        "farm_id": farm_id,
        "snapshot": version,
        "groups": list(groups.values()),
        "next_cursor": cursor(r, version, str(end)) if end < len(rows) else None,
        "total": len(rows) if complete else None,
        "complete": complete and end >= len(rows),
    }


@router.post("/exports", status_code=202)
def create_export(r: Request, body: dict[str, Any]) -> dict[str, Any]:
    farm = body["farm_id"]
    authorize(r, farm, "exports")
    if body["kind"] in {"analysis", "governance"}:
        return artifacts.export(r, body)
    require(body["kind"] == "history" and body["format"] == "csv")
    selection = selector(body)
    cached = r.app.state.history.get(digest(encode([r.state.sid, selection])))
    require(cached and cached[0] > now() and cached[2] and cached[3] == body["snapshot"], 409)
    result = call(
        binding(r, farm, "storage_service"),
        "CreateExport",
        {"filter": selection, "export_format": "json", "request_id": r.state.op},
    )
    require(result.task_id, 502)
    with r.app.state.business as db:
        db.execute(
            "INSERT INTO history_export VALUES(?,?,?,?,?,?,NULL)",
            (result.task_id, farm, r.state.actor, cached[3], encode(cached[1]), now()),
        )
    return {"id": result.task_id}


def export_rows(target: dict[str, Any], farm: str, task: Any, rows: list[Any]) -> bytes:
    require(0 < task.size_bytes <= 64 * 1024**2 and task.integrity_verified, 502)
    with connection(target, "ReadExport") as (rpc, factory, metadata):
        data = bytearray()
        request = factory(task_id=task.task_id, artifact_id=task.artifact_id, wind_farm_id=farm)
        for block in rpc(request, timeout=30, metadata=metadata):
            require(
                block.offset == len(data) and len(data) + len(block.data) <= task.size_bytes, 502
            )
            data.extend(block.data)
    require(len(data) == task.size_bytes and digest(data) == task.sha256, 502)
    expected = {
        (d, sig, point, col, ns(t) // 1000): (v, q) for d, point, _, t, v, q, sig, col in rows
    }
    require(len(expected) == len(rows), 409)
    from storage_service import PointQuality

    for group in json.loads(data)["groups"]:
        require(group["wind_farm_id"] == farm and group["data_level"] == "business", 502)
        columns = {c["point_id"]: c["physical_name"] for c in group["columns"]}
        for sample in group["rows"]:
            for point, (value, quality) in sample["points"].items():
                key = (
                    group["device_id"],
                    group["schema_fingerprint"],
                    point,
                    columns[point],
                    sample["sample_time_us"],
                )
                require(
                    expected.pop(key, None) == (display_value(value), PointQuality(quality).name),
                    409,
                    "导出内容发生变化",
                )
    require(not expected, 409)
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow(["device", "point", "unit", "time", "value", "quality"])
    for row in rows:
        writer.writerow(
            [
                "'" + v if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@")) else v
                for v in row[:6]
            ]
        )
    return buffer.getvalue().encode("utf-8-sig")


@router.get("/exports/{key}")
def export_status(r: Request, key: str, farm_id: str) -> dict[str, Any]:
    authorize(r, farm_id, "exports")
    db = r.app.state.business
    row = db.execute(
        "SELECT * FROM history_export WHERE id=? AND farm=? AND owner=?",
        (key, farm_id, r.state.actor),
    ).fetchone()
    require(row, 404)
    if row["report"]:
        return dict(json.loads(row["report"]))
    target = binding(r, farm_id, "storage_service")
    task = call(target, "GetExportTask", {"task_id": key})
    report = {"id": key, "farm_id": farm_id, "snapshot": row["snapshot"]}
    if task.state != 3:
        return dict(report, state={1: "pending", 2: "running"}.get(task.state, "failed"))
    rows = json.loads(row["samples"])
    data = export_rows(target, farm_id, task, rows)
    file_id = secrets.token_hex(16)
    path = Path(r.app.state.config["artifact_dir"]) / (file_id + ".csv")
    path.write_bytes(data)
    expiry = now() + r.app.state.config.get("export_ttl_min", 10) * 60000
    report.update(
        state="completed",
        size_bytes=len(data),
        file_id=file_id,
        count=len(rows),
        sha256=digest(data),
        expires_at=stamp(expiry),
    )
    with db:
        db.execute(
            "INSERT INTO artifact VALUES(?,?,?,?,?,?,?,'history')",
            (file_id, farm_id, r.state.actor, path.name, digest(data), len(data), expiry),
        )
        db.execute(
            "UPDATE history_export SET report=?,samples=NULL WHERE id=?", (encode(report), key)
        )
    return report


@router.get("/files/{key}")
def download(r: Request, key: str, farm_id: str) -> Response:
    authorize(r, farm_id, "exports")
    row = r.app.state.business.execute(
        "SELECT * FROM artifact WHERE id=? AND farm_id=? AND (owner=? "
        "OR state='recording') AND expires_ms>? AND state!='audit'",
        (key, farm_id, r.state.actor, now()),
    ).fetchone()
    require(row, 410)
    data = (Path(r.app.state.config["artifact_dir"]) / row["path"]).read_bytes()
    require(digest(data) == row["digest"], 409)
    mime = {"xlsx": artifacts.XLSX, "arrow": "application/vnd.apache.arrow.file"}.get(
        row["state"], "text/csv"
    )
    return Response(
        data,
        media_type=mime,
        headers={"Content-Disposition": "attachment", "Cache-Control": "no-store"},
    )
