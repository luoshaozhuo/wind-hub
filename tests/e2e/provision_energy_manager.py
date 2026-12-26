"""从隔离仿真库生成带单机 AGC 的新副本。点映射取自已核实的 Sink 和 Commander 契约。"""

from __future__ import annotations

import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

from configuration_service.infrastructure.persistence.energy_runtime import assemble_energy_manager
from contracts import energy_manager_config_pb2 as cfg
from contracts import energy_manager_pb2 as em
from energy_manager.infrastructure.business_units import control_unit
from tests.support.energy_redis import bind_redis

_SERVICE = "energy-manager-main"
_UNITS = {
    "p_meas": "kW",
    "q_meas": "kvar",
    "p_avail_rep": "kW",
    "is_fault": "1",
    "is_maintenance": "1",
    "is_grid_connected": "1",
    "is_test": "1",
    "local_state_rep": "1",
    "p_enabled": "1",
    "p_external": "1",
    "q_enabled": "1",
    "q_external": "1",
}


_STATUS = {
    "is_fault": ("fault_active", "device_fault_active"),
    "is_maintenance": ("maintenance_mode", "device_maintenance_mode"),
    "is_grid_connected": ("grid_connected", "sim_wtg_grid_connected"),
    "is_test": ("test_mode", "sim_wtg_test_mode"),
    "local_state_rep": ("remote_control_enabled", "device_remote_control_enabled"),
    "p_enabled": ("active_control_enabled", "sim_wtg_active_control_enabled"),
    "q_enabled": ("reactive_control_enabled", "sim_wtg_reactive_control_enabled"),
    "q_external": ("external_reactive_control", "sim_wtg_external_reactive_control"),
    "p_external": ("external_active_control", "sim_wtg_external_active_control"),
}


def _single_wtg_grid(db: sqlite3.Connection, plan: dict[str, Any]) -> None:
    """仅改隔离副本。保留电网独立计量，移除会覆盖 EM 设定值的 PPC。"""
    device = plan["device_id"]
    if device != "WTG_SIM01":
        raise ValueError("single_wtg_grid requires WTG_SIM01")
    delivery = db.execute(
        "SELECT d.collector_id,x.key_prefix FROM task_delivery d "
        "JOIN inst_sink_ext_redis x ON x.sink_id=d.sink_id "
        "WHERE d.id='ems_power_sim-wtg_sim_physical' AND d.enabled=1 AND d.data_level='business' "
        "AND d.device_group='simulation' AND d.point_group='all'"
    ).fetchone()
    if not delivery:
        raise ValueError("missing business Redis delivery for simulation")
    prefix = f"{delivery['key_prefix']}:simulation:{delivery['collector_id']}"
    task = "data-generator-sim:wind-plant-physical"
    row = db.execute(
        "SELECT scenario,model_parameters FROM task_data_generator WHERE id=? AND enabled=1",
        (task,),
    ).fetchone()
    if not row:
        raise ValueError("missing physical generator task")
    scenario, params = map(json.loads, row)
    pair = {device, "GRID_SIM01"}
    for section in ("devices", "gateways"):
        selected = [x for x in scenario[section] if x["device_id"] in pair]
        if len(selected) != 2 or {x["device_id"] for x in selected} != pair:
            raise ValueError(f"missing or duplicate {section} in physical scenario")
        scenario[section] = selected
    (turbine,) = [x for x in scenario["devices"] if x["device_id"] == device]
    (route,) = [x for x in scenario["gateways"] if x["device_id"] == device]
    # G2 必须查找实际启动的任务 ID，发行种子中的短名称不对应此独占场景。
    gateway = db.execute(
        "SELECT g.id,g.control FROM task_gateway g JOIN task_commander c "
        "ON c.gateway_task_id=g.id AND c.device_id=g.device_id "
        "WHERE g.gateway_id='gateway-g2' AND g.device_id=? AND g.enabled=1 "
        "AND c.commander_id='commander-main' AND c.enabled=1",
        (device,),
    ).fetchall()
    if len(gateway) != 1 or gateway[0]["id"] != route["gateway_id"]:
        raise ValueError("EM requires one matching Commander and G2 route")
    control = json.loads(gateway[0]["control"])
    if not control["enabled"] or not any(
        item["variable_id"] == plan["points"]["p_set"]["point_id"] for item in control["mappings"]
    ):
        raise ValueError("EM setpoint missing from active G2 mappings")
    control["simulation"]["scenario_id"] = task
    db.execute(
        "UPDATE task_gateway SET control=? WHERE id=?", (json.dumps(control), route["gateway_id"])
    )
    models = params["models"]
    params["models"] = {x["model_ref"]: models[x["model_ref"]] for x in scenario["devices"]}
    model = models[turbine["model_ref"]]
    if (
        model["device_kind"] != "wtg"
        or model["parameters"]["rated_power_w"] != plan["rated_kw"] * 1000
    ):
        raise ValueError("turbine rating mismatch")
    model["controller_mode"] = turbine["controller_mode"] = "local"
    for address, (role, (variable, business)) in enumerate(_STATUS.items()):
        name = "em_wtg_" + role
        entry = plan["points"][role]
        if (
            entry["business_point_id"] != business
            or entry["redis_key"] != f"{prefix}:{device}:{name}"
        ):
            raise ValueError(f"{role}: invalid simulator status binding")
        if business.startswith("sim_wtg_"):
            db.execute(
                "INSERT INTO pt_business_point(name,dtype,unit,description) "
                "VALUES (?,'bool','none',?)",
                (business, variable),
            )
        db.execute(
            "INSERT INTO pt_point(name,set_id,protocol,raw_dtype,"
            "business_point_name,raw_unit,scale,offset,description) "
            "VALUES (?,'wtg_sim','modbus','bool',?,'none',1,0,?)",
            (name, business, variable),
        )
        db.execute(
            "INSERT INTO pt_point_ext_modbus(point_name,point_set_id,"
            "register_type,address,count,slave_id) "
            "VALUES (?,'wtg_sim','discrete_input',?,1,1)",
            (name, address),
        )
        db.execute(
            "INSERT INTO pt_point_group(point_name,point_set_id,[group]) "
            "VALUES (?,'wtg_sim','all')",
            (name,),
        )
        db.execute(
            "INSERT INTO pt_member(table_name,point_name,point_set_id) "
            "VALUES ('modbus_wtg_sim',?,'wtg_sim')",
            (name,),
        )
        turbine["points"].append({"point_id": name, "variable_id": variable})
        route["variable_mapping"][name] = name
    db.execute(
        "UPDATE task_data_generator SET scenario=?, model_parameters=? WHERE id=?",
        (json.dumps(scenario), json.dumps(params), task),
    )


def _install(db: sqlite3.Connection, plan: dict[str, Any], *, avc: bool = False) -> None:
    device = plan["device_id"]
    if any("REPLACE" in str(value) for value in plan.values()):
        raise ValueError("unresolved simulation plan")
    if not (plan["rated_kw"] > 0 and plan["q_limit_kvar"] > 0):
        raise ValueError("positive rated power and reactive capability required")
    row = db.execute(
        "SELECT d.farm_id,d.model_id,c.hostname,c.port FROM inst_device_view d "
        "JOIN serv_commander c ON c.farm_id=d.farm_id "
        "JOIN task_commander t ON t.device_id=d.id AND t.commander_id=c.id "
        "WHERE d.id=? AND d.enabled=1 AND c.enabled=1 AND t.enabled=1 "
        "AND c.id='commander-main' AND d.model_id='wtg_sim_physical'",
        (device,),
    ).fetchone()
    if not row or db.execute("SELECT 1 FROM serv_energy_manager").fetchone():
        raise ValueError("requires an unconfigured EM and an enabled Commander simulation device")
    if plan.get("scenario") == "single_wtg_grid":
        _single_wtg_grid(db, plan)
    elif "scenario" in plan:
        raise ValueError("unsupported simulation scenario")
    farm, model, host, port = row
    db.execute(
        "INSERT INTO serv_energy_manager "
        "(id,name,configuration_id,farm_id,hostname,bind_host,port,enabled,redis_endpoint,"
        "commander_endpoint,t_config_rpc_s,t_send_s,t_rpc_s,t_query_s,t_state_s,batch_size,"
        "stream_buffer_size,max_subscriptions,startup_control_policy) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            _SERVICE,
            "D12 AGC",
            "configuration",
            farm,
            "energy-manager",
            "0.0.0.0",
            50061,
            1,
            "redis:6379",
            f"{host}:{port}",
            10,
            1,
            5,
            2,
            0.2,
            64,
            256,
            8,
            b"",
        ),
    )
    agc = em.CONTROL_MODE_AGC
    p = em.CONTROL_CHANNEL_P
    mode = cfg.EnergyControlModeOptions(
        mode=agc,
        channel=p,
        enabled=True,
        target_source=cfg.ENERGY_TARGET_SOURCE_GRPC,
        control_law=cfg.ENERGY_CONTROL_LAW_PI,
        cycle_s=1,
        input_validity_s=5,
        target_max_age_s=10,
        target_kind="absolute",
    )
    mode.law_params.kp = 1
    db.execute(
        "INSERT INTO serv_energy_manager_mode(service_id,control_mode,options) VALUES (?,?,?)",
        (_SERVICE, "AGC", mode.SerializeToString()),
    )
    if avc:
        mode.mode = em.CONTROL_MODE_AVC
        mode.channel = em.CONTROL_CHANNEL_Q
        mode.target_kind = "reactive"
        db.execute(
            "INSERT INTO serv_energy_manager_mode(service_id,control_mode,options) VALUES (?,?,?)",
            (_SERVICE, "AVC", mode.SerializeToString()),
        )
    for name, direction in (("UP", cfg.ENERGY_DIRECTION_UP), ("DOWN", cfg.ENERGY_DIRECTION_DOWN)):
        policy = cfg.EnergyAllocationPolicyOptions(
            control_mode=agc,
            channel=p,
            direction=direction,
            strategy=cfg.ENERGY_ALLOCATION_EQUAL,
            cycle_s=2,
            tolerance=0.5,
            baseline_source="measured",
            equal_mode="equal_power",
            event_triggers=[
                cfg.ENERGY_ALLOCATION_EVENT_PERMISSION_CHANGED,
                cfg.ENERGY_ALLOCATION_EVENT_TARGET_UPDATED,
            ],
        )
        db.execute(
            "INSERT INTO serv_energy_manager_policy "
            "(service_id,control_mode,channel,direction,options) VALUES (?,?,?,?,?)",
            (_SERVICE, "AGC", "P", name, policy.SerializeToString()),
        )
        if avc:
            policy.control_mode = em.CONTROL_MODE_AVC
            policy.channel = em.CONTROL_CHANNEL_Q
            db.execute(
                "INSERT INTO serv_energy_manager_policy "
                "(service_id,control_mode,channel,direction,options) VALUES (?,?,?,?,?)",
                (_SERVICE, "AVC", "Q", name, policy.SerializeToString()),
            )
    binding = cfg.EnergyDeviceBinding(
        device_id=device,
        model_id=model,
        farm_id=farm,
        dispatch_policy_p="participate",
        dispatch_policy_q="read_only",
        capability=cfg.EnergyDeviceCapabilityOptions(
            kind=cfg.ENERGY_CAPABILITY_GUARANTEED_RECTANGLE,
            policy=cfg.ENERGY_CAPABILITY_POLICY_GUARANTEED_RECTANGLE,
            p_min_kw=0,
            p_max_kw=plan["rated_kw"],
            q_min_kvar=-plan["q_limit_kvar"],
            q_max_kvar=plan["q_limit_kvar"],
            filter_p_s=1,
            filter_q_s=1,
        ),
        command_p=cfg.EnergyCommandChannelOptions(
            semantic=cfg.ENERGY_COMMAND_POWER_TRACKING,
            measurement_location=cfg.ENERGY_MEASUREMENT_DEVICE_TERMINAL,
            measurement_scale=1,
            measurement_offset=0,
        ),
    )
    if avc:
        binding.dispatch_policy_q = "participate"
        binding.command_q.CopyFrom(binding.command_p)
    db.execute(
        "INSERT INTO serv_energy_manager_device(service_id,device_id,options) VALUES (?,?,?)",
        (_SERVICE, device, binding.SerializeToString()),
    )
    keys: set[str] = set()
    keys_to_bind = ["farm_p_meas", *_UNITS, "p_set"]
    if avc:
        keys_to_bind.extend(["farm_q_meas", "q_set"])
    for key in keys_to_bind:
        scope = "FARM" if key.startswith("farm_") else "DEVICE"
        role = key.removeprefix("farm_")
        channel = "Q" if role.startswith("q_") else "P"
        point = cfg.EnergyPointBinding(
            device_id=device if scope == "DEVICE" else "",
            point_role=role,
            scope=scope,
            channel=p if channel == "P" else em.CONTROL_CHANNEL_Q,
            unit="kW" if role == "p_set" else "kvar" if role == "q_set" else _UNITS[role],
        )
        entry = plan["points"][key]
        if entry["unit"] != point.unit:
            raise ValueError(f"{key}: unit mismatch, provision the actual engineering unit")
        if role in {"p_set", "q_set"}:
            point.commander_point_id = entry["point_id"]
            point.expected_commander_revision = entry["revision"]
        else:
            point.valid_for_s = 5
            point.redis_key = entry["redis_key"]
            point.business_point_id = entry["business_point_id"]
            if not point.business_point_id.strip():
                raise ValueError(f"{key}: missing business point identity")
            source = db.execute(
                "SELECT dtype, unit FROM pt_business_point WHERE name=?",
                (point.business_point_id,),
            ).fetchone()
            if not source or control_unit(source["unit"]) != point.unit:
                raise ValueError(f"{key}: unknown business point or unit mismatch")
            if role in _STATUS and source["dtype"] != "bool":
                raise ValueError(f"{key}: expected a boolean simulator state")
            point.unit = source["unit"]
            point.data_type = source["dtype"]
            if point.redis_key in keys:
                raise ValueError(f"{key}: duplicate Sink Redis key")
            keys.add(point.redis_key)
            if not point.redis_key.strip():
                raise ValueError(f"{key}: missing Sink Redis key")
        db.execute(
            "INSERT INTO serv_energy_manager_point "
            "(id,service_id,scope,device_id,point_role,channel,options) VALUES (?,?,?,?,?,?,?)",
            (
                "em-" + key,
                _SERVICE,
                scope,
                point.device_id or None,
                role,
                channel,
                point.SerializeToString(),
            ),
        )
    bind_redis(db, _SERVICE, farm)
    runtime = assemble_energy_manager(db, _SERVICE)
    if not runtime.enabled or db.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError("disabled farm or invalid foreign key")


def provision(source: Path, output: Path, plan: dict[str, Any]) -> None:
    """只读打开原库，独占创建副本，校验失败删除本次副本。"""
    if source.is_symlink() or not source.is_file():
        raise ValueError("regular isolated simulation source required")
    with output.open("xb"):
        pass
    try:
        output.chmod(0o600)
        with (
            closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as src,
            closing(sqlite3.connect(output)) as db,
        ):
            src.backup(db)
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            with db:
                _install(db, plan)
                from tests.support.simulation_tasks import publish_simulation

                publish_simulation(db)
    except BaseException:
        output.unlink(missing_ok=True)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "output", "plan"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    provision(args.source, args.output, json.loads(args.plan.read_text(encoding="utf-8")))
