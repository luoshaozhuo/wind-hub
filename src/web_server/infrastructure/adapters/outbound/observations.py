"""独立订阅获准的实时主题。只记录质量和源时标，不把原始值作为业务量。"""

import asyncio
import logging
import sqlite3
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from nats.aio.msg import Msg
from starlette.datastructures import State

from contracts import acquisition_frame as frame
from contracts.sample_batch import SampleBatch
from core.configuration.iec104_history import historical_point_readable
from web_server.domain.exceptions import Reason, require
from web_server.infrastructure.adapters.outbound.config_codec import device_identity
from web_server.infrastructure.persistence.store import encode, now

LOG = logging.getLogger(__name__)


def subscriptions(
    db: sqlite3.Connection,
    farm: str,
    devices: dict[str, sqlite3.Row],
    tables: Iterable[Any],
    active: dict[str, Any],
    settings: dict[str, Any],
) -> dict[tuple[str, str | None], dict[str, Any]]:
    from core.configuration.semantic_identity import point_table_identity

    routes: dict[tuple[str, str | None], dict[str, Any]] = {}
    for policy in active.values():
        if policy.kind != "binding":
            continue
        grant = policy.binding_spec
        if grant.consumer != settings["consumer"] or grant.access != "subscribe":
            continue
        resource = active[grant.resource_id].resource_spec
        if resource.kind != "nats":
            continue
        infra = resource.infrastructure_id
        endpoint = settings["nats"][infra]
        require(
            resource.namespace and endpoint["namespace"] == resource.namespace,
            Reason.PRECONDITION,
            "NATS 账号不匹配",
        )
        token = endpoint["secrets"][grant.credential_ref] if grant.credential_ref else None
        for task in db.execute(
            "SELECT t.* FROM task_collector t JOIN serv_collector c ON c.id=t.collector_id "
            "JOIN inst_dependency i ON i.broker_id=c.broker_id WHERE i.infrastructure_id=? "
            "AND c.farm_id=? AND t.enabled=1 AND c.enabled=1",
            (infra, farm),
        ):
            for device, row in devices.items():
                ordered = "model_id" in tuple(task.keys())
                if row["group"] != task["device_group"] or (
                    ordered and task["model_id"] != row["model_id"]
                ):
                    continue
                subject = f"wh.rt.batch.{farm}.{task['collector_id']}.{device}"
                if ordered:
                    subject = frame.subject(farm, task["collector_id"], task["id"], device)
                require(not set(subject).intersection("*> \t\n"), Reason.PRECONDITION)
                table = next(
                    t
                    for t in tables
                    if t.protocol == row["protocol"] and t.table_name == row["point_table_name"]
                )
                points = {
                    p.point_name
                    for p in table.points
                    if (task["point_group"] in p.point_groups or task["point_group"] == "all")
                    and historical_point_readable(table.protocol, p)
                }
                if ordered:
                    kind = db.execute(
                        "SELECT device_type FROM dev_model WHERE id=?", (task["model_id"],)
                    ).fetchone()[0]
                    routes.setdefault((endpoint["endpoint"], token), {})[subject] = frame.Layout(
                        kind,
                        device_identity(db, row, table),
                        point_table_identity(table),
                        tuple(sorted(points, key=str.encode)),
                    )
                    continue
                routes.setdefault((endpoint["endpoint"], token), {}).setdefault(subject, {})[
                    task["id"]
                ] = (device_identity(db, row, table), point_table_identity(table), points)
    return routes


def record(
    db: sqlite3.Connection, farm: str, batch: SampleBatch, points: set[str], version: str
) -> None:
    at = int(batch.sample_time.timestamp() * 1000)
    received = now()
    if at > received or not points or any(s.point_id not in points for s in batch.samples):
        return
    key = (farm, batch.device_id, batch.task_id)
    last = db.execute(
        "SELECT watermark_ms FROM monitor_cursor WHERE farm_id=? AND source='nats' "
        "AND device_id=? AND rule_id=?",
        key,
    ).fetchone()
    if last and last[0] >= at:
        return
    bad = sum(
        s.quality != "good" or s.max_staleness_ms is None or received - at > s.max_staleness_ms
        for s in batch.samples
    )
    reason = (
        "采集质量异常或超时" if bad else "采集点缺失" if len(batch.samples) < len(points) else ""
    )
    evidence = encode(
        {
            "batch": batch.batch_id,
            "received_ms": received,
            "version": version,
            "invalid": bad,
            "expected": len(points),
            "actual": len(batch.samples),
        }
    )
    with db:
        db.execute(
            "INSERT OR REPLACE INTO monitor_cursor VALUES(?,'nats',?,?,?,?)", (*key, at, evidence)
        )
        current = db.execute(
            "SELECT id,reason FROM quality_event WHERE farm_id=? AND device_id=? "
            "AND point_id=? AND end_ms IS NULL",
            key,
        ).fetchone()
        if current and current[1] == reason:
            return
        if current:
            db.execute("UPDATE quality_event SET end_ms=? WHERE id=?", (at, current[0]))
        if reason:
            db.execute(
                "INSERT INTO quality_event VALUES(hex(randomblob(16)),?,?,?,?,NULL,?,?)",
                (*key, at, reason, evidence),
            )


async def listen(
    state: State, farm: str, version: str, server: tuple[str, str | None], routes: dict[str, Any]
) -> None:
    import nats

    async def receive(msg: Msg) -> None:
        try:
            layout = routes[msg.subject]
            if isinstance(layout, frame.Layout):
                batch = frame.decode(
                    msg.subject,
                    msg.data,
                    layout,
                    mode="realtime",
                    max_samples=100000,
                    max_bytes=1048576,
                )
                device, table, points = (
                    layout.device_config_id,
                    layout.point_table_id,
                    set(layout.names),
                )
            else:
                batch = SampleBatch.decode(msg.data, mode="realtime", subject=msg.subject)
                device, table, points = routes[msg.subject][batch.task_id]
            if (batch.device_config_id, batch.point_table_id) != (
                device,
                table,
            ) or batch.wind_farm_id != farm:
                return
            async with state.lock:
                current = state.monitors.get(farm)
                if current and current[0]["version"] == version and current[0]["expires"] > now():
                    record(state.business, farm, batch, points, version)
        except (KeyError, ValueError):
            LOG.warning("invalid collector batch farm=%s", farm)

    address, ref = server
    while True:
        client = None
        try:
            client = await nats.connect(
                address,
                token=Path(ref).read_text().strip() if ref else None,
                connect_timeout=3,
                max_reconnect_attempts=3,
            )
            for subject in routes:
                await client.subscribe(
                    subject, cb=receive, pending_msgs_limit=64, pending_bytes_limit=4194304
                )
            while not client.is_closed:
                await asyncio.sleep(1)
        except Exception as exc:
            LOG.warning("collector subscription farm=%s error=%s", farm, type(exc).__name__)
        finally:
            if client:
                await client.close()
        await asyncio.sleep(3)


async def watch(state: State, farm: str) -> None:
    tasks: list[asyncio.Task[None]] = []
    previous = None
    try:
        while True:
            current = state.monitors.get(farm)
            plan = current[0] if current else None
            desired = (
                (plan["version"], plan["subscriptions"])
                if plan and plan["expires"] > now()
                else None
            )
            if desired != previous or any(task.done() for task in tasks):
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
                tasks = (
                    [
                        asyncio.create_task(listen(state, farm, desired[0], server, routes))
                        for server, routes in desired[1].items()
                    ]
                    if desired
                    else []
                )
                previous = desired
            await asyncio.sleep(1)
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
