"""常驻风场观测。严格按正式快照和显式 Redis 授权读取业务值。"""

import asyncio
import logging
import math
import tempfile
from collections import defaultdict
from contextlib import closing
from datetime import UTC, datetime
from graphlib import TopologicalSorter
from pathlib import Path
from time import time_ns
from typing import Any

from starlette.datastructures import State

from contracts.redis_frame import PointView
from web_server.application.use_cases.monitoring import gap, may_restore
from web_server.domain.exceptions import Reason, require
from web_server.domain.services.monitoring import derive
from web_server.infrastructure.adapters.outbound import observations
from web_server.infrastructure.adapters.outbound.config_codec import (
    signal_rule,
    sink_snapshot,
    state_rule,
)
from web_server.infrastructure.adapters.outbound.history import samples
from web_server.infrastructure.adapters.outbound.publication import fetch_snapshot
from web_server.infrastructure.adapters.outbound.rpc import call, message, ns
from web_server.infrastructure.persistence.command_state import observe_checks
from web_server.infrastructure.persistence.monitoring import persist
from web_server.infrastructure.persistence.store import digest, encode, now, stamp
from web_server.infrastructure.persistence.workspace import business_hash, read

LOG = logging.getLogger(__name__)


def prepare(
    state: State, farm: str, config: dict[str, Any], version: str, target: dict[str, Any]
) -> dict[str, Any]:
    from configuration_service.offline import delivery_catalog, validate_policies
    from contracts.redis_frame import reference
    from core.configuration.redis_layout import ReadLayouts
    from core.configuration.semantic_identity import point_table_identity
    from core.infrastructure.redis_reader import RedisReader

    source = state.project.backups / (
        "official-" + digest(encode([target["id"], version])) + ".sqlite3"
    )
    if not source.exists():
        with tempfile.TemporaryDirectory(dir=state.project.backups) as directory:
            candidate = Path(directory) / "snapshot.sqlite3"
            candidate.write_bytes(fetch_snapshot(target, state.config))
            state.project.validate(candidate)
            require(business_hash(candidate) == version, Reason.CONFLICT, "正式版本已变化")
            candidate.replace(source)
    require(business_hash(source) == version, Reason.CONFLICT, "正式快照校验失败")
    at = now()
    with closing(read(source)) as db:
        policies = {
            k: p for k, p in validate_policies(db).items() if p.farm_id == farm and p.enabled
        }
        expires = min(
            [x for p in policies.values() for x in (p.from_ms, p.to_ms) if x > at],
            default=at + 60000,
        )
        active = {
            k: p for k, p in policies.items() if p.from_ms <= at and (not p.to_ms or p.to_ms > at)
        }
        devices = {
            row["id"]: row
            for row in db.execute(
                "SELECT * FROM inst_device_view WHERE farm_id=? AND enabled=1", (farm,)
            )
        }
        frozen = delivery_catalog(db)
        runtime = sink_snapshot(db, list(devices.values()))
        routes = observations.subscriptions(db, farm, devices, runtime.point_tables, active, config)
        sources = {}
        alarms = []
        derived = []
        states = []
        graph = {k: set(p.inputs) | set(p.alarm_spec.children) for k, p in active.items()}
        operations: dict[str, Any] = defaultdict(dict)
        for key in TopologicalSorter(graph).static_order():
            policy = active[key]
            if policy.kind == "signal" and policy.inputs:
                derived.append(signal_rule(policy, active))
            if policy.kind == "state":
                states.append(state_rule(policy))
            if policy.kind == "alarm":
                item = message(policy)
                item["spec"] = item.pop("alarm_spec")
                recording = policy.alarm_spec.recording_id
                if recording:
                    item["recording"] = message(active[recording].recording_spec)
                alarms.append(item)
            if policy.kind == "operation":
                operations[policy.object_id][policy.operation_spec.action] = key
            if policy.kind != "binding":
                continue
            grant = policy.binding_spec
            if grant.consumer != config["consumer"] or grant.access != "read":
                continue
            resource = active[grant.resource_id].resource_spec
            if resource.kind != "redis" or not resource.delivery_id:
                continue
            delivery = db.execute(
                "SELECT t.* FROM task_delivery t JOIN serv_sink s ON s.id=t.sink_service_id "
                "JOIN inst_sink i ON i.id=t.sink_id WHERE t.id=? AND s.farm_id=? "
                "AND t.enabled=1 AND s.enabled=1 AND i.enabled=1",
                (resource.delivery_id, farm),
            ).fetchone()
            require(delivery, Reason.PRECONDITION)
            endpoint = config["redis"][resource.infrastructure_id]
            secret = None
            if grant.credential_ref:
                secret = Path(endpoint["secrets"][grant.credential_ref]).read_text().strip()
                require(secret, Reason.PRECONDITION)
            reader = RedisReader(
                endpoint["endpoint"], timeout_s=1, password=secret, db_index=resource.db_index
            )
            reader.layouts = ReadLayouts.from_frozen((frozen[resource.delivery_id],), version)
            for ident, signal in active.items():
                if signal.kind != "signal":
                    continue
                spec = signal.signal_spec
                device = devices.get(spec.device_id)
                if (
                    not device
                    or not spec.approved_digest
                    or device["group"] != delivery["device_group"]
                ):
                    continue
                for table in runtime.point_tables:
                    if (
                        table.table_name != device["point_table_name"]
                        or table.protocol != device["protocol"]
                    ):
                        continue
                    for point in table.points:
                        if (
                            point.business_point_name != spec.point
                            or "acquisition" not in point.point_groups
                            or (
                                delivery["point_group"] != "all"
                                and delivery["point_group"] not in point.point_groups
                            )
                        ):
                            continue
                        require(ident not in sources, Reason.PRECONDITION, "监控角色存在多个来源")
                        collector = delivery["collector_id"]
                        redis_key = ":".join(
                            [resource.key_prefix, farm, collector, spec.device_id, point.point_name]
                        )
                        expected = {
                            "wind_farm_id": farm,
                            "collector_id": collector,
                            "device_id": spec.device_id,
                            "point_id": point.point_name,
                            "point_table_id": point_table_identity(table),
                            "business_point_id": spec.point,
                            "unit": spec.unit,
                            "data_level": "business",
                            "quality": "good",
                        }
                        sources[ident] = (
                            reader,
                            reference(redis_key, resource.delivery_id),
                            expected,
                            spec,
                        )
    require(sources, Reason.PRECONDITION, "未配置已审核的监控角色")
    groups: dict[Any, set[str]] = defaultdict(set)
    for reader, key, _, _ in sources.values():
        groups[reader].add(key)
    batches = tuple((reader, tuple(sorted(keys))) for reader, keys in groups.items())
    for bound, refs in batches:
        bound.layouts.bind(refs)
    positions = {
        (reader, key): (i, j)
        for i, (reader, keys) in enumerate(batches)
        for j, key in enumerate(keys)
    }
    selections = tuple(
        (ident, *positions[reader, key], expected, spec)
        for ident, (reader, key, expected, spec) in sources.items()
    )
    return {
        "version": version,
        "expires": expires,
        "sources": sources,
        "batches": batches,
        "selections": selections,
        "alarms": alarms,
        "effective": {k: p.from_ms for k, p in active.items()},
        "derived": derived,
        "states": states,
        "station": config.get("station_device"),
        "operations": operations,
        "devices": devices,
        "subscriptions": routes,
    }


async def collect(plan: dict[str, Any]) -> dict[str, Any]:
    responses = []
    for reader, keys in plan["batches"]:
        rows = await reader.read_points(keys)
        if len(rows) != len(keys):
            raise ValueError("Redis 监控响应与请求键数量不符")
        responses.append(rows)
    values: dict[str, Any] = defaultdict(dict)
    for ident, group, offset, expected, spec in plan["selections"]:
        try:
            row = responses[group][offset] or {}
            if not row.get("sample_id") or any(row.get(k) != v for k, v in expected.items()):
                continue
            if isinstance(row, PointView):
                instant = row.at // 1000
                age = (time_ns() // 1000 - row.at) / 1000
                value: Any = row.value
            else:
                ts = datetime.fromisoformat(row["sample_time"])
                instant = int(ts.timestamp() * 1000)
                age = (datetime.now(UTC) - ts).total_seconds() * 1000
                value = row["value"]
            if (
                not 0 <= age <= spec.max_skew_ms
                or type(value) not in (float, int, bool)
                or not math.isfinite(value)
            ):
                continue
            if instant >= plan["effective"][ident]:
                values[spec.device_id][ident] = (spec.role, value, instant)
        except (TypeError, ValueError, KeyError):
            continue
    return values


def recovery_frames(
    target: dict[str, Any],
    farm: str,
    plan: dict[str, Any],
    gaps: dict[str, Any],
    schema: dict[str, str],
) -> dict[int, Any]:
    frames: dict[int, Any] = defaultdict(lambda: defaultdict(dict))
    for device, (start, end) in gaps.items():
        sources = defaultdict(list)
        for key, (_, _, expected, spec) in plan["sources"].items():
            if spec.device_id == device:
                sources[expected["point_id"]].append((key, expected, spec))
        if not sources or device not in schema:
            continue
        point_table = next(iter(sources.values()))[0][1]["point_table_id"]
        query = {
            "wind_farm_id": farm,
            "data_level": "STORAGE_DATA_LEVEL_BUSINESS",
            "device_ids": [device],
            "point_table_id": point_table,
            "point_ids": list(sources),
            "schema_fingerprint": schema[device],
            "start_time": stamp(start + 1),
            "end_time": stamp(end),
        }
        rows, complete = samples(target, query)
        if not complete:
            continue
        for _, point, unit, time, value, quality, fingerprint, _ in rows:
            instant = ns(time) // 1000000
            require(start < instant < end and fingerprint == schema[device], Reason.CONFLICT)
            if (
                quality != "GOOD"
                or type(value) not in (bool, float, int)
                or not math.isfinite(value)
            ):
                continue
            for key, expected, spec in sources[point]:
                require(
                    unit == expected["unit"] and key not in frames[instant][device], Reason.CONFLICT
                )
                if instant >= plan["effective"][key]:
                    frames[instant][device][key] = (spec.role, value, instant)
        require(len(frames) <= 3600, Reason.TOO_LARGE)
    return frames


async def recover(
    state: State, farm: str, plan: dict[str, Any], live: dict[str, Any], config: dict[str, Any]
) -> None:
    schema = config.get("recovery_schemas", {}).get(plan["version"])
    targets = [b for b in state.config["bindings"][farm] if b["service"] == "storage_service"]
    if not schema or len(targets) != 1:
        return
    gaps = {}
    async with state.lock:
        for device, data in live.items():
            end = min(t for _, _, t in data.values())
            row = state.business.execute(
                "SELECT at,version FROM monitor_sample WHERE farm=? AND device=? "
                "ORDER BY at DESC LIMIT 1",
                (farm, device),
            ).fetchone()
            if row and gap(row[0], row[1], plan["version"], end, config.get("max_gap_ms", 3000)):
                gaps[device] = (row[0], end)
    if not gaps:
        return
    try:
        frames = await asyncio.to_thread(recovery_frames, targets[0], farm, plan, gaps, schema)
    except Exception as exc:
        LOG.warning("history unavailable farm=%s error=%s", farm, type(exc).__name__)
        return
    sources = [b for b in state.config["bindings"].get(farm, []) if b["service"] == "configuration"]
    if not frames or len(sources) != 1:
        return
    info = await asyncio.to_thread(call, sources[0], "GetDatabaseInfo")
    for instant in sorted(frames):
        data = frames[instant]
        derive(plan, data)
        async with state.lock:
            bindings = state.config["bindings"].get(farm, [])
            if not may_restore(
                info.ready,
                info.config_hash,
                plan["version"],
                plan["expires"],
                now(),
                farm not in state.monitors
                and sources[0] in bindings
                and targets[0] in bindings
                and config.get("recovery_schemas", {}).get(plan["version"]) == schema,
            ):
                return
            persist(
                state.business,
                Path(state.config["artifact_dir"]),
                farm,
                plan,
                data,
                config,
                replay=True,
            )
        await asyncio.sleep(0)


async def observe_pending(
    state: State, farm: str, plan: dict[str, Any], target: dict[str, Any]
) -> None:
    """保持常规监控周期，仅在人工操作窗口内加采审核过的状态点。"""
    version = plan["version"]
    loop = asyncio.get_running_loop()
    end = loop.time() + 1
    while loop.time() < end:
        await asyncio.sleep(0.05)
        if now() >= plan["expires"]:
            return
        async with state.lock:
            signals = state.business.execute(
                "SELECT DISTINCT signal FROM command_check WHERE farm=? AND version=? "
                "AND deadline>=?",
                (farm, version, now()),
            ).fetchall()
        if not signals:
            continue
        sources = {k: plan["sources"][k] for (k,) in signals if k in plan["sources"]}
        rows = await collect(dict(plan, sources=sources))
        info = await asyncio.to_thread(call, target, "GetDatabaseInfo")
        if not info.ready or info.config_hash != version:
            state.monitors.pop(farm, None)
            return
        async with state.lock:
            with state.business:
                observe_checks(state.business, farm, version, rows, now())


async def monitor(state: State, farm: str, config: dict[str, Any]) -> None:
    plan = None
    try:
        while True:
            try:
                targets = [
                    b for b in state.config["bindings"][farm] if b["service"] == "configuration"
                ]
                require(len(targets) == 1, Reason.PRECONDITION)
                info = await asyncio.to_thread(call, targets[0], "GetDatabaseInfo")
                require(info.ready and info.config_hash, Reason.PRECONDITION)
                version = info.config_hash
                if not plan or version != plan["version"] or now() >= plan["expires"]:
                    replacement = await asyncio.to_thread(
                        prepare, state, farm, config, version, targets[0]
                    )
                    if plan:
                        for reader, _ in plan["batches"]:
                            reader.close()
                    plan = replacement
                observations = await collect(plan)
                if farm not in state.monitors:
                    await recover(state, farm, plan, observations, config)
                    if now() >= plan["expires"]:
                        continue
                    observations = await collect(plan)
                feed = state.energy_feeds.get(farm)
                station = config.get("station_device")
                if (
                    feed
                    and feed[0] == version
                    and station is not None
                    and station in plan["devices"]
                ):
                    for role, binding in config["farm_statistics"].items():
                        field = feed[2].get(binding["field"])
                        if (
                            field
                            and field[2] == binding["unit"]
                            and 0 <= now() - field[1] <= binding["max_age_ms"]
                        ):
                            require(
                                role not in {item[0] for item in observations[station].values()},
                                Reason.PRECONDITION,
                                "场级角色来源冲突",
                            )
                            observations[station]["watch:" + role] = (role, field[0], field[1])
                derive(plan, observations)
                async with state.lock:
                    at = persist(
                        state.business,
                        Path(state.config["artifact_dir"]),
                        farm,
                        plan,
                        observations,
                        config,
                    )
                    with state.business:
                        observe_checks(state.business, farm, version, observations, at)
                    state.monitors[farm] = plan, observations, at
                await observe_pending(state, farm, plan, targets[0])
            except Exception as exc:
                state.monitors.pop(farm, None)
                LOG.warning("monitor farm=%s error=%s", farm, type(exc).__name__)
                await asyncio.sleep(4)
    finally:
        if plan:
            for reader, _ in plan["batches"]:
                reader.close()
