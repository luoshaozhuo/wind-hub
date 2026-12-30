"""在 Configuration 串行管理锁内从一致的 SQLite 读事务发布记录任务。"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import stat
import time
from contextlib import closing
from pathlib import Path
from typing import Any

from configuration_service.infrastructure.persistence.view_snapshot import global_config_hash
from contracts import configuration_pb2 as pb
from core.configuration.record_catalog import MODULES, SCHEMAS, Catalog, Task, publish


def revision(catalog: Catalog) -> str:
    return hashlib.sha256(catalog.model_dump_json().encode()).hexdigest()


def status(role: str) -> list[str]:
    root = os.getenv("WIND_HUB_RECORD_STATUS")
    result: list[str] = []
    if not root:
        return result
    for instance in ("realtime", "reliable") if role == "sink" else ("main",):
        path = Path(root) / role / (instance + ".json")
        try:
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_size > 4096:
                continue
            data = json.loads(path.read_bytes())
            if not isinstance(data, dict):
                continue
            data["stale"] = not 0 <= time.time() - int(data["observed"]) <= 15
            result.append(json.dumps(data, allow_nan=False))
        except (OSError, KeyError, ValueError, TypeError, OverflowError, RecursionError):
            continue
    return result


def manage(database: Path, root: Path, req: pb.RecordTaskRequest) -> pb.RecordTaskList:
    """未发布时返回关闭的默认任务。写入要求调用方持有读到的修订摘要。"""
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        if not db.execute(
            "select id from dev_farm where id=? and enabled=1", (req.farm_id,)
        ).fetchone():
            raise ValueError("未知风场")
        devices = tuple(
            r[0]
            for r in db.execute(
                "select id from inst_device where farm_id=? and enabled=1 order by id",
                (req.farm_id,),
            )
        )
        fingerprint = global_config_hash(db)
        roles = {
            "p_meas",
            "q_meas",
            "p_fb",
            "q_fb",
            "p_filt",
            "q_filt",
            "p_th",
            "p_avail",
            "u_meas",
            "i_meas",
            "s_meas",
            "power_factor_meas",
            "p_avail_rep",
            "p_min_rep",
            "p_max_rep",
            "q_min_rep",
            "q_max_rep",
            "gamma",
            "gamma_p",
            "wind_speed",
            "pitch_angle",
            "rotor_speed",
            "irradiance",
            "module_temperature",
            "soc",
            "soh",
            "p_ch_max",
            "p_dis_max",
            "is_standby",
            "is_fault",
            "is_maintenance",
            "is_grid_connected",
            "local_state_rep",
            "p_enabled",
            "q_enabled",
            "p_external",
            "q_external",
            "is_derated",
            "is_test",
            "comm_state_rep",
            "grid_frequency",
            "grid_voltage",
            "frequency",
            "voltage",
            "f_meas",
            "p_target",
            "q_target",
        }
        roles.update(
            x[0] for x in db.execute("select distinct point_role from serv_energy_manager_point")
        )
        points = {
            "active_power_setpoint",
            "agc_enable",
            "agc_power_setpoint",
            "ambient_temperature_input",
            "avc_enable",
            "avc_reactive_setpoint",
            "avc_voltage_setpoint",
            "control_mode",
            "ffr_enable",
            "grid_connected",
            "grid_frequency_input",
            "grid_voltage_source",
            "inertia_mode",
            "inertia_target",
            "irradiance_input",
            "maintenance_mode",
            "power_limit_setpoint",
            "reactive_blocked",
            "reactive_power_setpoint",
            "remote_control_enabled",
            "soc_target",
            "start_pulse",
            "stop_pulse",
            "test_mode",
            "turbulence_intensity",
            "wind_direction",
            "wind_speed_mean",
        }
        points.update(
            x[0]
            for x in db.execute(
                "select name from pt_point union select name from pt_business_point"
            )
        )
        dictionaries = {
            "energy-manager": tuple(sorted(roles)),
            "data-generator": tuple(sorted(points)),
        }
    if (root / "tasks.json").exists():
        catalog = Catalog.load(root)
        if catalog.farm != req.farm_id:
            raise ValueError("记录风场不匹配")
    else:
        catalog = Catalog(
            farm=req.farm_id,
            tasks=tuple(
                Task(
                    role=role,
                    task=index,
                    revision=fingerprint,
                    devices=devices,
                    points=dictionaries.get(role, ()),
                )
                for role, index in MODULES.items()
            ),
        )
    catalog.validate_tasks()
    if req.role:
        if req.role not in MODULES or req.expected_revision != revision(catalog):
            raise ValueError("请刷新任务配置后再修改")
        change: dict[str, Any] = {
            "devices": devices,
            "revision": fingerprint,
            "points": dictionaries.get(req.role, ()),
        }
        for name, field in (
            ("enabled", "enabled"),
            ("store", "store"),
            ("keep_days", "keep_days"),
            ("queue_limit", "limit"),
            ("capacity_bytes", "capacity"),
            ("ttl_seconds", "ttl"),
        ):
            if name in {descriptor.name for descriptor, _ in req.ListFields()}:
                change[field] = getattr(req, name)
        if req.axes:
            change["axes"] = dict(req.axes)
        catalog = Catalog(
            farm=catalog.farm,
            tasks=tuple(
                Task.model_validate({**t.model_dump(), **change}) if t.role == req.role else t
                for t in catalog.tasks
            ),
        )
        publish(root, catalog)
    elif len(req.ListFields()) != 1:
        raise ValueError("缺少任务角色")
    result = pb.RecordTaskList(revision=revision(catalog))
    for t in catalog.tasks:
        layout = t.layout()
        result.tasks.add(
            settings=pb.RecordTaskRequest(
                farm_id=catalog.farm,
                role=t.role,
                enabled=t.enabled,
                store=t.store,
                keep_days=t.keep_days,
                queue_limit=t.limit,
                capacity_bytes=t.capacity,
                ttl_seconds=t.ttl,
                axes=t.axes,
            ),
            schema_id=layout.key[2],
            config_id=layout.key[3],
            devices=t.devices,
            points=t.points,
            status_json=status(t.role),
            fields=SCHEMAS[t.role].split(),
        )
    return result
