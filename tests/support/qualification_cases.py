"""根据实际冻结任务解析观察点，禁止从示例清单填充虚假设备或观测结果。"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

from contracts import configuration_pb2 as cfg
from contracts.acquisition_frame import subject
from core.domain.kafka_wire import WideDataLevel
from storage_service.application.config import TypeMapping
from storage_service.infrastructure.schema_resolver import CurrentStorageResolver
from tests.cross_module.requirements import DATA_SEGMENTS

DEVICES = {
    "ads": ("WTG_ADS_SIM", "active_power"),
    "iec104": ("WTG_I104_SIM", "active_power"),
    "modbus": ("WTG_SIM01", "sim_active_power__wtg_sim"),
}


def cases(
    world: Path, recordings: Path, entries: dict[str, Any], prefix: str, profile: str
) -> dict[str, Any]:
    if profile == "common":
        return {"segments": {}}
    with closing(sqlite3.connect(f"file:{world}/configuration.sqlite3?mode=ro", uri=True)) as db:
        redis_routes = db.execute("""
            SELECT t.collector_task_id,t.id,r.key_prefix,r.db_index,c.definition
            FROM task_delivery_view t JOIN inst_sink_ext_redis r ON r.sink_id=t.sink_id
            JOIN delivery_catalog c ON c.id=t.id
            WHERE t.effective_enabled AND NOT t.retired AND t.delivery_mode='realtime'
            """).fetchall()
        fleet = profile in {"capacity", "soak"}
        ((scenario,),) = db.execute(
            "SELECT id FROM task_data_generator WHERE enabled=1 AND id LIKE ?",
            ("data-generator:capacity-%" if fleet else "%",),
        )
        ((stream,),) = db.execute("SELECT reliable_stream FROM serv_sink WHERE enabled=1")
        ((types, backup),) = db.execute(
            "SELECT type_mapping,backup_enabled FROM serv_storage WHERE enabled=1"
        )
        rows = db.execute(
            "SELECT id,point_snapshot FROM task_collector "
            "WHERE collector_id='collector' AND enabled=1 AND retired=0"
        ).fetchall()
    variants = {}
    levels = {}
    devices = {"modbus": ("WTG_CAP001", "cap_sensor_001")} if fleet else DEVICES
    for protocol, (device, point) in devices.items():
        if profile in {"energy_manager_loop", "control_matrix"} and protocol != "modbus":
            continue
        ((task, table),) = (
            (task, t)
            for task, blob in rows
            if (t := cfg.RuntimePointTable.FromString(blob)).protocol == protocol
            and any(p.point_name == point for p in t.points)
        )
        schema = CurrentStorageResolver.physical_schema(
            table, WideDataLevel.PROTOCOL, TypeMapping.model_validate_json(types), 65536
        )
        ((idx, column),) = (
            (i, c.column_name) for i, c in enumerate(schema.columns) if c.point_id == point
        )
        sql = f"SELECT device_id,'{point}',ts,{column},quality "
        sql += f"FROM {schema.database_name('simulation')}.{schema.supertable_name()} "
        sql += f"WHERE device_id='{device}' ORDER BY ts DESC LIMIT 2048"
        if protocol == "modbus" and profile == "storage_levels":
            for level in WideDataLevel:
                physical = CurrentStorageResolver.physical_schema(
                    table, level, TypeMapping.model_validate_json(types), 65536
                )
                ((level_index, level_column),) = (
                    (i, c.column_name)
                    for i, c in enumerate(physical.columns)
                    if c.point_id == point
                )
                # REST 会把 FLOAT 输出为最短十进制。查询时无损提升以和 RPC 的
                # 二进制浮点展开值严格比较，RAW 仍按原寄存器字节解码。
                value_column = (
                    level_column
                    if level is WideDataLevel.RAW
                    else f"CAST({level_column} AS DOUBLE)"
                )
                levels[level.name] = {
                    "level": level.name,
                    "source_device_id": device,
                    "storage_device_id": device,
                    "source_point_id": point,
                    "storage_point_id": point,
                    "scale": 1.0,
                    "offset": 0.0,
                    "min_coverage": 1.0,
                    "quality_point_index": level_index,
                    "tdengine_sql": (
                        f"SELECT device_id,'{point}',ts,{value_column},quality "
                        f"FROM {physical.database_name('simulation')}.{physical.supertable_name()} "
                        f"WHERE device_id='{device}' ORDER BY ts DESC LIMIT 2048"
                    ),
                }
        candidates = [
            (ident, ns, index)
            for source, ident, ns, index, blob in redis_routes
            if source == task
            and any(v.device_id == device for v in cfg.FrozenDelivery.FromString(blob).devices)
        ]
        if len(candidates) > 1:
            raise ValueError("探针需要唯一明确的实时分发任务")
        target = {"device_id": device, "point_id": point}
        variants[protocol] = {
            "protocol": protocol,
            "source_device_id": device,
            "source_point_id": point,
            "generator": dict(
                entries["generator"],
                **target,
                scenario_id=scenario,
                recording_dir=str(recordings),
                inject_token_env=prefix + "GENERATOR_INJECT_TOKEN",
            ),
            "gateway_g2": dict(entries["gateway_g2"], gateway_id="gateway-g2", device_id=device),
            "nats": dict(
                entries["nats"],
                url_env=prefix + "NATS_URL",
                stream=stream,
                subject=subject("simulation", "collector", task, device),
            ),
            "redis": dict(
                entries["redis"],
                **target,
                url_env=prefix + "REDIS_URL",
                key=f"{candidates[0][1]}:simulation:collector:{device}:{point}"
                if candidates
                else "",
                database=str(world / "configuration.sqlite3"),
                delivery_id=candidates[0][0] if candidates else "",
                db_index=candidates[0][2] if candidates else 0,
            ),
            "storage": dict(
                entries["storage"], **target, wind_farm_id="simulation", backup_enabled=bool(backup)
            ),
            "tdengine": dict(
                entries["tdengine"],
                url_env=prefix + "TDENGINE_URL",
                auth_env=prefix + "TDENGINE_BASIC",
                sql=sql,
                quality_point_index=idx,
            ),
            "tolerance": {
                "seconds": 1 if protocol == "ads" else 3,
                "value_relative": 0.005,
                "storage_seconds": 0.02,
            },
            "settle_seconds": 120,
            "storage_time_tolerance_seconds": 0.02,
            "recovery": {
                "fault_seconds": 5,
                "settle_seconds": 180,
                "minimum_storage_fraction": 1.0,
            },
        }
    if profile in {"data", "control"}:
        return {"segments": {tc: {"protocols": variants} for tc in DATA_SEGMENTS}}
    result: dict[str, Any] = dict(
        entries,
        **variants["iec104" if profile == "storage_quality" else "modbus"],
        services={r: entries[r] for r in ("collector", "sink", "storage")},
    )
    if profile == "capacity":
        result["capacity_binding"] = {
            "database": str(world / "configuration.sqlite3"),
            "table": f"{schema.database_name('simulation')}.{schema.supertable_name()}",
            "columns": [c.point_id for c in schema.columns],
        }
    if profile == "storage_levels":
        result["storage_levels"] = levels
        result["acquisition_database"] = str(world / "configuration.sqlite3")
    if profile == "energy_manager_loop":
        em = entries["energy_manager"]
        result["services"]["energy-manager"] = dict(
            em,
            exclusive_simulation=True,
            farm_id="simulation",
            command_point_id="sim_active_power_setpoint__wtg_sim",
            control_token_env=prefix + "ENERGY_MANAGER_CONTROL_TOKEN",
            query_token_env=em["token_env"],
            commander_query_token_env=prefix + "COMMANDER_ENERGY_MANAGER_TOKEN",
            target_kw=450,
            power=dict(result["redis"], business_point_id="sim_active_power", unit="kW"),
        )
    if profile == "storage_quality":
        result["storage_quality_cases"] = {
            name: {"expected_quality": name, "fault_role": "quality_source", "hold_seconds": 10}
            for name in ("BAD", "UNCERTAIN", "NOT_COLLECTED")
        }
    return result
