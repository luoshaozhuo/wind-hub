"""由随包种子生成隔离调试场站。只生成新目录，绝不在线替换或授权现场写。"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import tempfile
from contextlib import closing
from copy import deepcopy
from pathlib import Path
from typing import Any

from configuration_service.infrastructure.persistence.task_revision import (
    check_history,
    snapshot,
    validate_bindings,
)
from configuration_service.offline import check_database
from scripts.deployment.station_controls import check_seed
from scripts.deployment.station_plan import POWER_WRITES, REMOTE_WRITES
from scripts.deployment.station_plan import wiring as station_wiring
from scripts.deployment.station_services import (
    MODES,
    STATUS,
    evaluator,
    manager,
    simulation_feedback,
    station_grants,
)
from scripts.deployment.station_sources import (
    GRID,
    SOURCES,
    owner,
    split_sources,
)
from scripts.deployment.station_sources import (
    group as source_group,
)

_ROOT = Path(__file__).resolve().parents[2]
_WTG = "WTG_SIM01"
_DG = "data-generator-sim:wind-plant-physical"
_MODEL = "wtg_sim_physical"
_GRID_MODEL = "grid_sim_physical"
Json = dict[str, Any]


def schedule(count: int, *, functional_steps: bool = False) -> list[Json]:
    """工业调度仿真基准，功率量在场站接口以 kW 和 kvar 表达。"""
    initial: Json = {
        "agc_target": 400.0 * count,
        "avc_reactive_target": 0.0,
        "central_active_target": 450.0 * count,
        "central_reactive_target": 40.0 * count,
        "pfr_target": 550.0 * count,
        "pfr_increment": 50.0 * count,
        "inr_target": 650.0 * count,
        "pvr_reactive_target": -80.0 * count,
        "avc_voltage_target": 690.0,
        "avc_power_factor_target": 0.98,
        "grid_frequency_input": 50.0,
        "grid_voltage_source": 690.0,
        "storage_single_enabled": False,
    }
    initial.update({m + "_permit": True for m in ("agc", "avc", "pfr", "inr", "pvr")})
    if functional_steps:
        # 独立仿真工况。先使三个升压站输入分别变化并恢复，再留足完整阶跃观察段。
        return [
            {"at_s": 0, "values": initial},
            {"at_s": 5, "values": {"central_active_target": 475.0 * count}},
            {"at_s": 7, "values": {"central_active_target": 450.0 * count}},
            {"at_s": 9, "values": {"central_reactive_target": 50.0 * count}},
            {"at_s": 11, "values": {"central_reactive_target": 40.0 * count}},
            {"at_s": 13, "values": {"storage_single_enabled": True}},
            {"at_s": 15, "values": {"storage_single_enabled": False}},
            {"at_s": 25, "values": {"agc_target": 600.0 * count}},
            {"at_s": 50, "values": {"agc_target": 400.0 * count}},
        ]
    return [
        {"at_s": t, "values": row}
        for t, row in [
            (0, initial),
            (30, {"agc_target": 600.0 * count, "avc_reactive_target": 100.0 * count}),
            (60, {"pfr_active": True, "grid_frequency_input": 49.8}),
            (65, {"inr_active": True, "grid_frequency_input": 49.6}),
            (68, {"pvr_active": True, "grid_voltage_source": 700.0}),
            (71, {"inr_active": False}),
            (75, {"pvr_active": False, "grid_voltage_source": 690.0}),
            (80, {"pfr_active": False, "grid_frequency_input": 50.0}),
            (100, {"avc_reactive_target": -100.0 * count}),
            (140, {"agc_target": 350.0 * count, "avc_reactive_target": 0.0}),
            (180, {"pfr_active": True}),
            (185, {"pfr_active": False}),
            # 后半场单因素切换，识别厂商实际采用的来源、倍率和退出后的继承。
            (210, {"central_active_target": 475.0 * count}),
            (230, {"agc_target": 500.0 * count}),
            (255, {"avc_reactive_target": 60.0 * count}),
            (275, {"pfr_active": True, "grid_frequency_input": 49.75}),
            (295, {"pfr_active": False, "grid_frequency_input": 50.0}),
            (320, {"inr_active": True, "inr_target": 600.0 * count}),
            (330, {"inr_active": False}),
            (350, {"pvr_active": True, "grid_voltage_source": 680.0}),
            (370, {"pvr_active": False, "grid_voltage_source": 690.0}),
            (390, {"grid_frequency_input": 50.25}),
            (410, {"grid_frequency_input": 50.0}),
            (430, {"avc_reactive_target": -60.0 * count}),
            (455, {"agc_target": 400.0 * count}),
            (480, {"avc_reactive_target": 0.0}),
        ]
    ]


def _copy(db: sqlite3.Connection, table: str, identity: str, **changes: Any) -> None:
    row = dict(db.execute(f"SELECT * FROM {table} WHERE id=?", (identity,)).fetchone())
    row.update(changes)
    marks = ",".join("?" for _ in row)
    db.execute(f"INSERT INTO {table} VALUES ({marks})", tuple(row.values()))


def _point(
    db: sqlite3.Connection,
    group: str,
    key: str,
    dtype: str,
    unit: str,
    offset: int,
    *,
    area: str = "",
    business: str = "",
) -> None:
    biz = business or key
    db.execute("INSERT OR IGNORE INTO pt_business_point VALUES(?,?,?,?)", (biz, dtype, unit, key))
    if not db.execute(
        "SELECT 1 FROM pt_business_point WHERE name=? AND dtype=? AND unit=?", (biz, dtype, unit)
    ).fetchone():
        raise ValueError("business point conflict " + biz)
    db.execute(
        "INSERT INTO pt_point VALUES(?,?,'modbus',?,?,?,1,0,?)", (key, group, dtype, biz, unit, key)
    )
    db.execute(
        "INSERT INTO pt_point_ext_modbus VALUES(?,?,?,?,?,1)",
        (
            key,
            group,
            area or ("discrete_input" if dtype == "bool" else "input"),
            offset,
            1 if dtype == "bool" else 2,
        ),
    )
    db.execute("INSERT INTO pt_point_group VALUES(?,?,'all')", (key, group))
    db.execute("INSERT INTO pt_point_group VALUES(?,?,'acquisition')", (key, group))
    for table in ("modbus", "modbus_" + group):
        db.execute("INSERT INTO pt_member VALUES(?,?,?)", (table, key, group))


def _prepare_points(db: sqlite3.Connection, scene: Json, steps: list[Json]) -> None:
    db.execute("INSERT INTO meta_quantity VALUES('active_power_rate','kilowatt_per_minute')")
    db.execute(
        "INSERT INTO meta_unit VALUES('kilowatt_per_minute','kW/min','active_power_rate',?,0)",
        (1,),
    )
    units_by_label = {
        "bool": "none",
        "enum": "none",
        "kW": "kilowatt",
        "kvar": "kilovar",
        "m/s": "meter_per_second",
        "°": "degree",
        "Nm": "newton_meter_torque",
        "rpm": "revolution_per_minute",
        "℃": "celsius",
        "kWh": "kilowatt_hour",
        "A": "ampere",
        "V": "volt",
        "kW/min": "kilowatt_per_minute",
    }
    db.execute("INSERT INTO pt_set VALUES('station_g1','station_g1','场站上行')")
    for group in ("station_g1", "dcems_g1"):
        db.execute("INSERT INTO pt_table VALUES(?,'modbus','只供 G1')", ("modbus_" + group,))
        db.execute(
            "INSERT INTO dev_model VALUES(?,?,?,?,'G1 Modbus TCP')",
            (group, group, "grid" if group == "station_g1" else "turbine", "modbus_" + group),
        )
    for table in ("pt_member", "pt_point_group", "pt_point_ext_modbus"):
        db.execute(f"DELETE FROM {table} WHERE point_set_id='dcems_g1'")
    db.execute("DELETE FROM pt_point WHERE set_id='dcems_g1'")
    for point in _catalog():
        edge = point["edge"]
        if edge["setId"] != 1:
            continue
        unit = units_by_label[point["unit"]]
        key = edge["varPath"]
        _, area, addr = edge["addr"].split(".")
        biz = "dcems_" + key
        db.execute("UPDATE pt_business_point SET unit=? WHERE name=?", (unit, biz))
        _point(
            db,
            "dcems_g1",
            key,
            point["dtype"],
            unit,
            int(addr),
            business=biz,
            area={"4": "holding", "1": "discrete_input", "0": "coil"}[area],
        )
    devices = {d["device_id"]: d for d in scene["devices"]}
    routes = {d["device_id"]: d for d in scene["gateways"]}

    def expose(
        dev: str,
        key: str,
        var: str,
        dtype: str,
        unit: str,
        offset: int,
        business: str = "",
        *,
        area: str = "",
    ) -> None:
        _point(
            db,
            "grid_sim" if dev == GRID else "wtg_sim",
            key,
            dtype,
            unit,
            offset,
            business=business,
            area=area,
        )
        devices[dev]["points"].append({"point_id": key, "variable_id": var})
        routes[dev]["variable_mapping"][key] = key

    for i, (role, var) in enumerate(STATUS.items()):
        expose(
            _WTG,
            "wtg_" + role,
            var,
            "bool",
            "none",
            600 + i,
            {
                "local_state_rep": "device_remote_control_enabled",
                "is_fault": "device_fault_active",
            }.get(role, ""),
        )
    expose(_WTG, "sim_demand_feedback", "active_power_setpoint", "float32", "watt", 62)
    expose(_WTG, "sim_q_feedback", "reactive_power_setpoint", "float32", "var", 64)
    expose(_WTG, "wtg_work_mode", "dcems_work_mode", "int32", "none", 66)
    for i, (var, unit) in enumerate(
        (
            ("wind_speed_avg_10s", "meter_per_second"),
            ("wind_speed_avg_60s", "meter_per_second"),
            ("active_power_avg_10s", "watt"),
            ("active_power_avg_60s", "watt"),
            ("reactive_power_avg_10s", "var"),
            ("reactive_power_avg_60s", "var"),
            ("minimum_pitch", "degree"),
            ("gear_oil_temperature", "celsius"),
            ("energy_total", "kilowatt_hour"),
            ("automatic_limit", "watt"),
            ("converter_voltage", "volt"),
            ("nacelle_temperature", "celsius"),
            ("ambient_temperature", "celsius"),
            ("inertia_limit", "watt"),
            ("active_ramp", "kilowatt_per_minute"),
        )
    ):
        expose(_WTG, "wtg_" + var, var, "float32", unit, 70 + 2 * i)
    for i, var in enumerate(
        (
            "local_control",
            "self_limited",
            "local_limited",
            "remote_limited",
            "limit_stop",
            "start_pulse",
            "stop_pulse",
            "reset_pulse",
            "local_active_enabled",
        )
    ):
        expose(
            _WTG,
            "wtg_" + var,
            var,
            "bool",
            "none",
            620 + i,
            area="coil" if var in ("start_pulse", "stop_pulse") else "discrete_input",
        )
    for i, (var, dtype, unit) in enumerate(
        (
            ("inertia_target", "float32", "watt"),
            ("inertia_mode", "int32", "none"),
            ("reactive_blocked", "int32", "none"),
        )
    ):
        key = "wtg_" + var
        _point(db, "wtg_sim", key, dtype, unit, 8 + 2 * i, area="holding")
        devices[_WTG]["points"].append({"point_id": key, "variable_id": var})
        routes[_WTG]["variable_mapping"][key] = key
    for i, (name, var, dtype, unit) in enumerate(
        (
            ("active", "active_request", "float32", "watt"),
            ("reactive", "reactive_request", "float32", "var"),
            ("inertia_target", "inertia_target", "float32", "watt"),
            ("inertia_mode", "inertia_mode", "int32", "none"),
            ("reactive_blocked", "reactive_blocked", "int32", "none"),
        )
    ):
        expose(_WTG, "readback_" + name, var, dtype, unit, 100 + 2 * i)
    fields = {
        k: ("bool" if isinstance(v, bool) else "float32")
        for k, v in steps[0]["values"].items()
        if k not in ("grid_frequency_input", "grid_voltage_source")
    }
    for mode in ("pfr", "inr", "pvr"):
        fields[mode + "_active"] = "bool"
        fields[mode + "_event_id"] = "int32"
    catalog = json.loads(
        Path(__file__).with_name("station_points.json").read_text(encoding="utf-8")
    )
    units = {
        "none": "none",
        "bool": "none",
        "pu": "none",
        "V": "volt",
        "A": "ampere",
        "Hz": "hertz",
        "Hz/s": "hertz_per_second",
        "W": "watt",
        "var": "var",
        "kW": "kilowatt",
        "kvar": "kilovar",
    }
    seen: set[str] = set()
    for row in catalog["points"] + catalog["station_only"]:
        if "edge" in row and row["edge"]["setId"] != 2:
            continue
        g2 = row["g2"]
        key = g2["point"]
        if key in seen:
            raise ValueError("duplicate station source " + key)
        seen.add(key)
        if key in fields:
            expose(GRID, key, key, fields.pop(key), units[g2["unit"]], g2["address"])
        actual = db.execute(
            "SELECT p.raw_dtype,p.raw_unit,m.register_type,m.address,m.count,m.slave_id "
            "FROM pt_point p JOIN pt_point_ext_modbus m "
            "ON p.name=m.point_name AND p.set_id=m.point_set_id "
            "WHERE p.set_id='grid_sim' AND p.name=?",
            (key,),
        ).fetchone()
        if actual is None or tuple(actual) != (
            g2["dtype"],
            units[g2["unit"]],
            g2["area"],
            g2["address"],
            1 if g2["dtype"] == "bool" else 2,
            1,
        ):
            raise ValueError("station source mismatch " + key)
    if fields:
        raise ValueError("unmapped station sources " + str(sorted(fields)))
    occupied: set[tuple[str, int]] = set()
    for area, start, size in db.execute(
        "SELECT register_type,address,count FROM pt_point_ext_modbus WHERE point_set_id='grid_sim'"
    ):
        for offset in range(start, start + size):
            if not 0 <= offset <= 65535 or (area, offset) in occupied:
                raise ValueError("invalid or overlapping station register")
            occupied.add((area, offset))
    for p in _catalog():
        e = p["edge"]
        if e["setId"] != 2:
            continue
        area = "discrete_input" if p["dtype"] == "bool" else "holding"
        unit = (
            "none" if area == "discrete_input" else "kilowatt" if p["unit"] == "kW" else "kilovar"
        )
        _point(
            db,
            "station_g1",
            e["varPath"],
            p["dtype"],
            unit,
            int(e["addr"].split(".")[-1]),
            area=area,
            business="station_" + p["code"],
        )


def _catalog() -> list[Json]:
    data: Json = json.loads(
        Path(__file__).with_name("station_points.json").read_text(encoding="utf-8")
    )
    return list(data["points"])


def _tasks(db: sqlite3.Connection) -> None:
    # 每一代采集定义与分发同时退役，历史快照仍可读取。
    for row in db.execute("SELECT * FROM task_collector WHERE enabled AND NOT retired").fetchall():
        old = row["id"]
        model = row["model_id"]
        db.execute("UPDATE task_delivery SET enabled=0,retired=1 WHERE collector_task_id=?", (old,))
        db.execute("UPDATE task_collector SET enabled=0,retired=1 WHERE id=?", (old,))
        if model == "plant_controller_sim_physical":
            continue
        task = "station-" + model
        _copy(
            db,
            "task_collector",
            old,
            id=task,
            interval_ms=100,
            enabled=1,
            retired=0,
            point_snapshot=snapshot(db, model),
            description="场站同步采集",
        )
        for source, sink in (("ems_power_sim-", "redis"), ("power_history_sim-", "history")):
            options: Json = (
                {
                    "policy": "periodic",
                    "heartbeat_ms": None,
                    "absolute_threshold": None,
                    "relative_threshold": None,
                }
                if sink == "redis"
                else {}
            )
            _copy(
                db,
                "task_delivery",
                source + model + "-acq",
                id=task + "-" + sink,
                collector_task_id=task,
                enabled=1,
                retired=0,
                description="场站" + sink,
                **options,
            )
        # 评价读取业务历史，不再创建单独的评价出口。
        _copy(
            db,
            "task_delivery",
            task + "-history",
            id=task + "-business-history",
            data_level="business",
            description="场站业务历史",
        )
    for device in SOURCES:
        model = source_group(device)
        task = "station-" + model
        _copy(
            db,
            "task_collector",
            "station-" + _GRID_MODEL,
            id=task,
            model_id=model,
            point_snapshot=snapshot(db, model),
        )
        for suffix in ("-redis", "-history", "-business-history"):
            _copy(
                db,
                "task_delivery",
                "station-" + _GRID_MODEL + suffix,
                id=task + suffix,
                collector_task_id=task,
            )


def _gateway(db: sqlite3.Connection, device: str, index: int, *, simulate_remote: bool) -> None:
    station = device == GRID
    task = "g1-" + device
    port = 15020 + index
    model = "station_g1" if station else "dcems_g1"
    db.execute(
        "INSERT INTO inst_device VALUES(?,?,?,'simulation','modbus','192.168.50.10',?,1,'G1')",
        (task, task, model, port),
    )
    db.execute("INSERT INTO inst_dev_ext_modbus VALUES(?,1,'big_endian',0,32)", (task,))
    db.execute("INSERT INTO dev_group_member VALUES('simulation','simulation',?)", (task,))
    control: Json = {"enabled": False, "target": {"kind": "none"}, "mappings": []}
    if station:
        control["read_stale_after_ms"] = 1000
        bindings = [
            (p["code"], p["edge"]["varPath"], "")
            for p in _catalog()
            if p["edge"]["setId"] == 2 and not p["code"].startswith("pcc_")
        ]
        bindings.extend(
            [
                ("sim_active_power__grid_sim", "emsSyzAct", "w_to_kw"),
                ("sim_reactive_power__grid_sim", "emsSyzReact", "var_to_kvar"),
            ]
        )
    else:
        control = json.loads(
            db.execute("SELECT control FROM task_gateway WHERE id='gateway:gw-g1-wtg'").fetchone()[
                0
            ]
        )
        control.pop("simulation", None)
        control["read_stale_after_ms"] = 1000
        control["target"]["token_env"] = "WIND_HUB_COMMANDER_GATEWAY_TOKEN"
        control["mappings"] = [
            {
                "variable_id": v,
                "target_point_id": f"sim_{kind}_power_setpoint__wtg_sim",
                "target_device_id": device,
                "value_scale": 1000.0,
            }
            for v, kind in (("ctrlActPow", "active"), ("ctrlReActPow", "reactive"))
        ]
        bindings = [
            ("sim_active_power__wtg_sim", "emsPowAct", "w_to_kw"),
            ("sim_reactive_power__wtg_sim", "emsPowReact", "var_to_kvar"),
            ("sim_demand_feedback", "emsActPowerMaxSetFeedback", "w_to_kw"),
            ("sim_q_feedback", "emsReactPowerMaxSetFeedback", "var_to_kvar"),
            ("wind_speed", "emsWinSpd", ""),
            ("blade_1_pitch_angle", "emsBladeAngle1", ""),
            ("blade_2_pitch_angle", "emsBladeAngle2", ""),
            ("blade_3_pitch_angle", "emsBladeAngle3", ""),
            ("generator_torque", "emsGenTorque", ""),
            ("generator_speed", "emsGenRotateSpd", "rad_s_to_rpm"),
            ("wtg_is_fault", "emsFaultState", ""),
            ("wtg_q_enabled", "emsReactCanCtrl", ""),
            ("wtg_local_active_enabled", "emsLocalActPowerEnableState", ""),
            ("wtg_work_mode", "emsWorkMode", ""),
        ]
        # 厂商也轮询写寄存器。读回来自模拟设备实际状态，写入仍按授权白名单转发。
        bindings.extend(
            [
                ("wtg_wind_speed_avg_10s", "emsWinSpdAvg10Sec", ""),
                ("wtg_wind_speed_avg_60s", "emsWinSpdAvg60Sec", ""),
                ("sim_active_power__wtg_sim", "emsPowActCvt", "w_to_kw"),
                ("wtg_active_power_avg_10s", "emsPowActAvg10Sec", "w_to_kw"),
                ("wtg_active_power_avg_60s", "emsPowActAvg60Sec", "w_to_kw"),
                ("sim_reactive_power__wtg_sim", "emsPowReactCvt", "var_to_kvar"),
                ("wtg_reactive_power_avg_10s", "emsPowReact10", "var_to_kvar"),
                ("wtg_reactive_power_avg_60s", "emsPowReact60", "var_to_kvar"),
                ("wtg_minimum_pitch", "emsMinBladeAngle", ""),
                ("wtg_gear_oil_temperature", "emsOilTemp", ""),
                ("wtg_energy_total", "emsTotalEnergy", ""),
                ("wtg_automatic_limit", "emsAutoLimitSetFeedback", "w_to_kw"),
                ("sim_converter_current", "emsGridPhaseCurrentA", ""),
                ("wtg_converter_voltage", "emsConvertVol", ""),
                ("wtg_nacelle_temperature", "emsCabinTemp", ""),
                ("wtg_ambient_temperature", "emsEnvTemp", ""),
                ("sim_reactive_power_setpoint__wtg_sim", "emsReactPowerSet", "var_to_kvar"),
                ("sim_active_power_setpoint__wtg_sim", "emsActPowerSet", "w_to_kw"),
                ("sim_demand_feedback", "emsActPowerRead", "w_to_kw"),
                ("sim_demand_feedback", "ctrlActPow", "w_to_kw"),
                ("sim_q_feedback", "ctrlReActPow", "var_to_kvar"),
                ("wtg_inertia_target", "emsActPowerSetInertia", "w_to_kw"),
                ("wtg_reactive_blocked", "emsReactPowerSetStatus", ""),
                ("wtg_reactive_blocked", "emsReactPowerSetStatusWrite", ""),
                ("wtg_active_ramp", "emsActPowerChangeRate", ""),
                ("wtg_inertia_mode", "emsActCtrlMode", ""),
                ("wtg_inertia_limit", "inertiaLimitValue", "w_to_kw"),
                ("wtg_local_control", "emsLocalOnOff", ""),
                ("wtg_self_limited", "emsAutoLimitState", ""),
                ("wtg_local_limited", "emsLocalLimitState", ""),
                ("wtg_remote_limited", "emsRemoteLimitState", ""),
                ("wtg_limit_stop", "emsLimitStop", ""),
                ("wtg_start_pulse", "ctrlStart", ""),
                ("wtg_stop_pulse", "ctrlStop", ""),
                ("wtg_reset_pulse", "ctrlReset", ""),
            ]
        )
        for variable, point, scale in (
            ("ctrlStart", "wtg_start_pulse", 1.0),
            ("ctrlStop", "wtg_stop_pulse", 1.0),
            ("emsActPowerSetInertia", "wtg_inertia_target", 1000.0),
            ("emsActCtrlMode", "wtg_inertia_mode", 1.0),
            ("emsReactPowerSetStatusWrite", "wtg_reactive_blocked", 1.0),
        ):
            if not simulate_remote:
                continue
            control["mappings"].append(
                {
                    "variable_id": variable,
                    "target_point_id": point,
                    "target_device_id": device,
                    "value_scale": scale,
                }
            )
    if index == 1:
        db.execute(
            "UPDATE task_gateway SET device_id=?,control=?,enabled=1 WHERE id='gateway:gw-g1-wtg'",
            (task, json.dumps(control)),
        )
    else:
        db.execute(
            "INSERT INTO task_gateway VALUES(?,'gateway-g1',?,'192.168.50.10',?,?,1,'场站接口')",
            (task, task, port, json.dumps(control)),
        )
    _copy(db, "inst_sink", "gateway_view", id=task, description="G1 " + device)
    db.execute(
        "INSERT INTO inst_sink_ext_gateway(sink_id,gateway_id) VALUES(?,?)",
        (task, "gateway:gw-g1-wtg" if index == 1 else task),
    )
    mapping = [
        {
            "source_device_id": owner(k) if station else device,
            "source_point_id": k,
            "variable_id": v,
            **({"conversion": c} if c else {}),
        }
        for k, v, c in bindings
    ]
    for src in [GRID, *SOURCES] if station else [device]:
        subset = [m for m in mapping if m["source_device_id"] == src]
        if not subset:
            continue
        _copy(
            db,
            "task_delivery",
            "gateway_meter_sim-wtg_sim_physical-acq",
            id=task if src == device else task + "-" + src,
            collector_task_id="station-"
            + (source_group(src) if src in SOURCES else _GRID_MODEL if station else _MODEL),
            sink_id=task,
            target_mappings=json.dumps(subset),
            enabled=1,
            retired=0,
            policy="periodic",
            heartbeat_ms=None,
            absolute_threshold=None,
            relative_threshold=None,
            description="G1 " + device,
        )


def _control_capacity(db: sqlite3.Connection, devices: list[str]) -> dict[str, int]:
    """按本次场站装配实际启用的控制通道核算单批需求，保留更大额度。"""
    routes = db.execute(
        "SELECT t.device_id,c.id,c.max_batch_size,c.max_pending_global,c.max_pending_per_device "
        "FROM task_commander t JOIN serv_commander c ON c.id=t.commander_id "
        "WHERE c.enabled AND t.enabled AND t.device_id IN (" + ",".join("?" for _ in devices) + ")",
        devices,
    ).fetchall()
    if (
        len(routes) != len(devices)
        or {r[0] for r in routes} != set(devices)
        or len({r[1] for r in routes}) != 1
    ):
        raise ValueError("station requires one active Commander route per turbine")
    _, service, current, pending, per_device = routes[0]
    channels = {channel for channel, *_ in MODES.values()}
    required = len(devices) * len(channels)
    if not 1 <= per_device <= pending:
        raise ValueError("invalid Commander pending batch capacity")
    limit = max(current, required)
    db.execute(
        "UPDATE serv_commander SET max_batch_size=?, "
        "max_concurrency=max(max_concurrency,?) WHERE id=?",
        (limit, len(devices), service),
    )
    return {"required_points": required, "max_batch_size": limit}


def configure(
    db: sqlite3.Connection,
    count: int,
    managed: bool,
    *,
    simulate_remote: bool = False,
    ads_substation: bool = False,
    functional_steps: bool = False,
    internal: frozenset[str] = frozenset(),
    review: str | None = None,
) -> tuple[dict[str, object] | None, dict[str, int]]:
    """在未发布的数据库副本中生成互斥控制拓扑。"""
    db.row_factory = sqlite3.Row
    scene, params = map(
        json.loads,
        db.execute(
            "SELECT scenario,model_parameters FROM task_data_generator WHERE id=?", (_DG,)
        ).fetchone(),
    )
    devices = [f"WTG_SIM{i:02d}" for i in range(1, count + 1)]
    if functional_steps and (not simulate_remote or not ads_substation or internal):
        raise ValueError("独立功能工况要求远方模拟、ADS 升压站且不混入内部动作")
    steps = schedule(count, functional_steps=functional_steps)
    _prepare_points(db, scene, steps)
    db.execute(
        "UPDATE task_gateway SET enabled=0 WHERE gateway_id='gateway-g1' OR device_id='PPC_SIM01'"
    )
    db.execute("UPDATE serv_gateway SET enabled=? WHERE id='gateway-g1'", (int(not managed),))
    db.execute("UPDATE inst_device SET enabled=0 WHERE id='PPC_SIM01'")
    scene["description"] = "场站工业上游与独立风机"
    for section in ("devices", "gateways"):
        scene[section] = [r for r in scene[section] if r["device_id"] != "PPC_SIM01"]
        for row in scene[section]:
            if "controller_mode" in row:
                row["controller_mode"] = "local"
    models = params["models"]
    models.pop("plant_controller_sim_physical")
    for row in models.values():
        if "controller_mode" in row:
            row["controller_mode"] = "local"
    models[_MODEL]["parameters"]["simulate_remote"] = simulate_remote
    models[_GRID_MODEL]["parameters"]["dispatch_steps"] = steps
    if managed and "PVR" in internal:
        # 内部动作专项用刚性电源，独立施加电压阶跃，避免负载压升遮蔽退出。
        models[_GRID_MODEL]["parameters"].update(grid_r_ohm=0.0, grid_x_ohm=0.0)
    split_sources(db, scene, models, ads_substation=ads_substation)
    first = "gateway-sim:gw-wtg-sim01"
    ctrl = json.loads(
        db.execute("SELECT control FROM task_gateway WHERE id=?", (first,)).fetchone()[0]
    )
    ctrl["simulation"].update(scenario_id=_DG, token_env="WIND_HUB_GENERATOR_GATEWAY_TOKEN")
    ctrl["target"]["token_env"] = "WIND_HUB_COMMANDER_GATEWAY_TOKEN"
    points = {
        "sim_active_power_setpoint__wtg_sim": "continuous",
        "sim_reactive_power_setpoint__wtg_sim": "continuous",
    }
    if simulate_remote:
        # G1 的惯量目标是绝对有功设定。模式、闭锁和脉冲仍需写前持久防重。
        points.update(
            wtg_start_pulse="discrete",
            wtg_stop_pulse="discrete",
            wtg_inertia_target="discrete" if managed else "continuous",
            wtg_inertia_mode="discrete",
            wtg_reactive_blocked="discrete",
        )
    ctrl["mappings"] = [{"target_point_id": key, "variable_id": key} for key in points]
    db.execute("UPDATE task_gateway SET control=? WHERE id=?", (json.dumps(ctrl), first))
    db.execute(
        "UPDATE task_commander SET control_points=? WHERE id='commander-sim:WTG_SIM01'",
        (json.dumps(points),),
    )
    for i, device in enumerate(devices[1:], 2):
        port = 15400 + i
        _copy(
            db, "inst_device", _WTG, id=device, name=device, port=port, description="标准调试风机"
        )
        db.execute("INSERT INTO dev_group_member VALUES('simulation','simulation',?)", (device,))
        db.execute("INSERT INTO inst_dev_ext_modbus VALUES(?,1,'big_endian',8,32)", (device,))
        gateway = "g2-" + device
        _copy(db, "task_gateway", first, id=gateway, device_id=device, listen_port=port)
        _copy(
            db,
            "task_commander",
            "commander-sim:WTG_SIM01",
            id="command-" + device,
            device_id=device,
            description="风机执行",
        )
        for section in ("devices", "gateways"):
            entry = deepcopy(next(r for r in scene[section] if r["device_id"] == _WTG))
            entry["device_id"] = device
            if section == "gateways":
                entry["gateway_id"] = gateway
            else:
                # 机组独立积分。WeatherModel 以气象源名称区分可复现的随机序列。
                reference = f"{_MODEL}_{device}"
                weather = f"wind-{device}"
                model = deepcopy(models[_MODEL])
                scene["weather"][weather] = deepcopy(scene["weather"][model["weather_ref"]])
                model["weather_ref"] = weather
                models[reference] = model
                entry["model_ref"] = reference
            scene[section].append(entry)
    db.execute(
        "UPDATE task_data_generator SET scenario=?,model_parameters=? WHERE id=?",
        (json.dumps(scene), json.dumps(params), _DG),
    )
    _tasks(db)
    station_grants(db, managed)
    # 调试站的两级网关均按源更新计时，不能靠协议轮询续鲜。
    db.execute(
        "UPDATE task_gateway SET control=json_set(control,'$.read_stale_after_ms',1000) "
        "WHERE gateway_id='gateway-g2' AND enabled=1 "
        "AND json_extract(control,'$.read_stale_after_ms') IS NULL"
    )
    capacity = _control_capacity(db, devices)
    if managed:
        manager(db, devices, internal)
    else:
        for i, device in enumerate([GRID, *devices]):
            _gateway(db, device, i, simulate_remote=simulate_remote)
    report = None
    if simulate_remote:
        report = simulation_feedback(db, devices, managed=managed, review=review)
    evaluator(db, devices, managed=managed)
    from configuration_service.infrastructure.persistence.delivery_catalog import catalog

    validate_bindings(db)
    catalog(db, register=True)
    if (
        db.execute("PRAGMA foreign_key_check").fetchone()
        or db.execute("PRAGMA integrity_check").fetchone()[0] != "ok"
    ):
        raise ValueError("inconsistent station configuration")
    return report, capacity


def _vendor(root: Path, count: int, *, simulate_remote: bool) -> Json:
    """只派生运行副本。厂商程序、原始模板、许可和用户表不作原地修改。"""
    seed: Json = json.loads(
        (root / "third_party/dc-ems/app/server/data.json").read_text(encoding="utf-8")
    )
    wiring = station_wiring(range(1, count + 1), root, simulate_remote=simulate_remote)[
        "vendor_fragment"
    ]
    template = seed["devices"][0]
    for i, identity in enumerate(wiring["devices"]):
        if i:
            wiring["devices"][i] = {**template, **identity}
    seed.update(wiring)
    for section in ("emsPoint", "pagepoints"):
        targets = [row for row in seed[section] if row.get("varPath") == "freReactDst"]
        if not targets:
            raise ValueError("missing PVR metadata: " + section)
        for row in targets:
            row["unit"] = "kVar"
    # 外部调度从电网读，启动时调节退出。经许可后才能单独投入。
    values = {
        "iWTUnits": str(count),
        "fWFContractCapacity": str(sum(d["capacity"] for d in wiring["devices"][1:])),
        "dispatchTypeAct": "1",
        "dispatchTypeReAct": "1",
        "emsActPowerEnable": "false",
        "emsReactPowerEnable": "false",
        "bFreCtrlEnableFlag": "false",
        "actInertiaModeEnable": "false",
        "freReactModEnable": "false",
        "enableEs": "false",
        "iCtrlFrePoint": "0",
        "iInertiaDstModel": "0",
        "fcWTIneriaWType": "0",
        "actInertiaCoe": "1",
    }
    for item in seed["emsConfig"]:
        name = item["varPath"]
        if name in values:
            item["initVal"] = item["val"] = values.pop(name)
    if values:
        raise ValueError("missing vendor options " + str(sorted(values)))
    if count == 10:
        check_seed(seed)
    return seed


def _validate_g1(db: sqlite3.Connection, vendor: Json) -> list[str]:
    """按端口和设备逐个核实读写方向。原始模板中有意禁用的写入口另列。"""
    rows = db.execute(
        "SELECT d.id,d.port,g.listen_port,g.control,"
        "json_group_array(json(t.target_mappings)) FROM inst_device d "
        "JOIN task_gateway g ON d.id=g.device_id JOIN task_delivery t ON t.sink_id=d.id "
        "WHERE g.gateway_id='gateway-g1' AND d.enabled AND g.enabled AND t.enabled "
        "GROUP BY d.id ORDER BY d.port"
    ).fetchall()
    local_sources = {
        "emsLocalOnOff": "wtg_local_control",
        "emsLocalActPowerEnableState": "wtg_local_active_enabled",
    }
    missing: set[str] = set()
    if not rows or len(rows) != len(vendor["devices"]):
        raise ValueError("G1 device count mismatch")
    for i, (row, server, device) in enumerate(
        zip(rows, vendor["edgeServers"], vendor["devices"], strict=True)
    ):
        target, port, listener, control, mappings = row
        source = GRID if i == 0 else f"WTG_SIM{i:02d}"
        if (target, port, listener, device["serverId"], device["addrSet"], device["deviceId"]) != (
            "g1-" + source,
            server["port1"],
            server["port1"],
            i + 1,
            2 if i == 0 else 1,
            "fp" if i == 0 else f"d{10000 + i}",
        ):
            raise ValueError("G1 endpoint mismatch")
        names = {
            item["edge"]["addr"]: item["edge"]["varPath"]
            for item in _catalog()
            if item["edge"]["setId"] == device["addrSet"]
        }
        expected = {
            names[r["addr"]] for r in vendor["edgeaddrset"] if r["setId"] == device["addrSet"]
        }
        writable = {
            names[r["addr"]]
            for r in vendor["edgeaddrset"]
            if r["setId"] == device["addrSet"] and r["isCtrl"]
        }
        for entry in (e for batch in json.loads(mappings) for e in batch):
            if (
                entry["source_device_id"] != (owner(entry["source_point_id"]) if i == 0 else source)
                or entry["variable_id"] not in expected
                or (
                    entry["variable_id"] in local_sources
                    and entry["source_point_id"] != local_sources[entry["variable_id"]]
                )
            ):
                raise ValueError("invalid G1 input")
            expected.remove(entry["variable_id"])
        if expected:
            raise ValueError("incomplete G1 poll coverage")
        route = json.loads(control)
        if i and (not route["enabled"] or route["target"]["kind"] != "commander"):
            raise ValueError("G1 双轴未交给 Commander " + source)
        axes = {"ctrlActPow": "active", "ctrlReActPow": "reactive"}
        for entry in route["mappings"]:
            axis = axes.pop(entry["variable_id"], None)
            if axis and (
                entry["value_scale"] != 1000
                or entry["target_point_id"] != f"sim_{axis}_power_setpoint__wtg_sim"
            ):
                raise ValueError("G1 控制轴或单位错误 " + source)
            if entry["target_device_id"] != source or entry["variable_id"] not in writable:
                raise ValueError("invalid G1 command")
            writable.remove(entry["variable_id"])
        if writable or (i and axes):
            raise ValueError("vendor writable point without a G1 command")
        if i:
            missing.update(
                (POWER_WRITES | REMOTE_WRITES | {"ctrlReset", "emsActPowerChangeRate"})
                - {m["variable_id"] for m in route["mappings"]}
            )
    return sorted(missing)


def build(
    output: Path,
    *,
    count: int,
    root: Path = _ROOT,
    simulate_remote: bool = False,
    ads_substation: bool = False,
    functional_steps: bool = False,
    internal: frozenset[str] = frozenset(),
    feedback_reviews: dict[str, str] | None = None,
) -> None:
    """构建两套互斥、独立的调试配置，缺项回滚整个输出。"""
    if feedback_reviews is not None and (
        not simulate_remote
        or set(feedback_reviews) != {"dcems", "em"}
        or not all(isinstance(v, str) and v for v in feedback_reviews.values())
    ):
        raise ValueError("both simulation feedback reviews required")
    if type(simulate_remote) is not bool:
        raise ValueError("invalid simulated remote selection")
    if type(count) is not int or not 1 <= count <= 254:
        raise ValueError("isolated scenario supports 1 to 254 units")
    source = root / "deploy/windhub_configuration.sqlite3"
    vendor = _vendor(root, count, simulate_remote=simulate_remote)
    output = output.absolute()
    output.mkdir(mode=0o700)
    try:
        with tempfile.TemporaryDirectory(dir=output) as temp:
            stage = Path(temp)
            for mode in ("em", "dcems"):
                folder = stage / mode
                folder.mkdir(mode=0o700)
                path = folder / "configuration.sqlite3"
                with (
                    closing(
                        sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)
                    ) as seed,
                    closing(sqlite3.connect(path)) as db,
                ):
                    seed.backup(db)
                    db.execute("PRAGMA foreign_keys=ON")
                    with db:
                        feedback, capacity = configure(
                            db,
                            count,
                            mode == "em",
                            simulate_remote=simulate_remote,
                            ads_substation=ads_substation,
                            functional_steps=functional_steps,
                            internal=internal,
                            review=feedback_reviews[mode] if feedback_reviews else None,
                        )
                        check_history(seed, db)
                        if mode == "dcems":
                            disabled_writes = _validate_g1(db, vendor)
                check_database(path)
                path.chmod(0o600)
                if mode == "dcems":
                    config = folder / "data.json"
                    config.write_text(
                        json.dumps(vendor, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
                    )
                    config.chmod(0o600)
                info = {
                    "scenario": mode,
                    "feedback": feedback,
                    "internal_modes": sorted(internal) if mode == "em" else [],
                    "turbines": count,
                    "commander_capacity": capacity,
                    "production_ready": False,
                    "initial_control": False,
                    "disabled_wind_writes": disabled_writes if mode == "dcems" else [],
                    "simulate_remote": simulate_remote,
                    "ads_substation": ads_substation,
                    "functional_steps": functional_steps,
                    "sha256": {
                        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                        for p in sorted(folder.iterdir())
                    },
                }
                (folder / "manifest.json").write_text(
                    json.dumps(info, indent=2) + "\n", encoding="utf-8"
                )
            os.rename(stage, output / "candidate")
    except BaseException:
        if not any(output.iterdir()):
            output.rmdir()
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--count", type=int, default=3)
    parser.add_argument(
        "--simulate-remote",
        action="store_true",
        help="仅将隔离模拟风机置于远方恒功率模式，不投入控制服务",
    )
    parser.add_argument("--ads-substation", action="store_true", help="仅在仿真场用 ADS 接入升压站")
    parser.add_argument(
        "--functional-steps", action="store_true", help="仅隔离场使用升压站变化及稳定阶跃"
    )
    parser.add_argument("--internal", choices=("PFR", "INR", "PVR"), nargs="+", default=[])
    parser.add_argument(
        "--review-feedback",
        nargs=2,
        metavar=("DCEMS_SHA256", "EM_SHA256"),
        help="仅限隔离仿真，逐点核实两份 manifest.json 后显式确认反馈摘要",
    )
    args = parser.parse_args()
    build(
        args.output,
        count=args.count,
        simulate_remote=args.simulate_remote,
        ads_substation=args.ads_substation,
        functional_steps=args.functional_steps,
        internal=frozenset(args.internal),
        feedback_reviews=dict(zip(("dcems", "em"), args.review_feedback, strict=True))
        if args.review_feedback
        else None,
    )


if __name__ == "__main__":
    main()
