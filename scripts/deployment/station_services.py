"""为隔离场站配置 EM 控制目标和 EE 实际测量评价。"""

from __future__ import annotations

import sqlite3

from google.protobuf.message import Message

from configuration_service.infrastructure.persistence.energy_runtime import assemble_energy_manager
from configuration_service.infrastructure.persistence.evaluation_runtime import assemble_evaluator
from contracts import configuration_pb2 as co
from contracts import energy_evaluator_config_pb2 as ee
from contracts import energy_manager_config_pb2 as cfg
from contracts import energy_manager_pb2 as em
from scripts.deployment.station_sources import GRID, group, owner

EM = "energy-manager-main"
MODES = {
    "AGC": ("P", "absolute", "p_agc", "agc_target"),
    "AVC": ("Q", "reactive", "q_avc", "avc_reactive_target"),
    "PFR": ("P", "absolute", "p_pfr", "pfr_target"),
    "INR": ("P", "absolute", "p_inr", "inr_target"),
    "PVR": ("Q", "reactive", "q_pvr", "pvr_reactive_target"),
}
STATUS = {
    "is_fault": "fault_active",
    "is_maintenance": "maintenance_mode",
    "is_grid_connected": "grid_connected",
    "is_test": "test_mode",
    "local_state_rep": "remote_control_enabled",
    "p_enabled": "active_control_enabled",
    "p_external": "external_active_control",
    "q_enabled": "reactive_control_enabled",
    "q_external": "external_reactive_control",
}


def encode(value: Message) -> bytes:
    return value.SerializeToString(deterministic=True)


def manager(
    db: sqlite3.Connection, devices: list[str], redis_delivery: str, internal: frozenset[str]
) -> None:
    """生成仿真型号的设备能力和五模式工业目标，初始控制许可为空。"""
    db.execute(
        "INSERT INTO serv_energy_manager VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            EM,
            "场站工业控制",
            "configuration",
            "simulation",
            "energy-manager",
            "0.0.0.0",
            50061,
            1,
            "redis:6379",
            "commander:53052",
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
    for kind in ("resource", "binding"):
        item = co.DomainPolicy(
            id=kind,
            farm_id="simulation",
            scope="farm",
            object_id="simulation",
            kind=kind,
            name=kind,
            revision=1,
            enabled=True,
        )
        if kind == "resource":
            r = item.resource_spec
            r.infrastructure_id = "redis"
            r.kind = "redis"
            r.db_index = 0
            r.key_prefix = "windhub"
            r.sink_id = "ems_redis"
            r.delivery_id = redis_delivery
        else:
            b = item.binding_spec
            b.resource_id = "resource"
            b.consumer = EM
            b.purpose = "realtime"
            b.access = "read"
        db.execute(
            "INSERT INTO serv_domain_policy VALUES (?,?,?,?,?,?,1,0,NULL,1,?)",
            (kind, "simulation", "farm", "simulation", kind, kind, encode(item)),
        )

    def point(device: str, role: str, name: str, ch: str, *, write: bool = False) -> None:
        farm = device == GRID
        if farm:
            device = owner(name)
        opt = cfg.EnergyPointBinding(
            point_role=role,
            device_id="" if farm else device,
            scope="FARM" if farm else "DEVICE",
            channel=em.CONTROL_CHANNEL_P if ch == "P" else em.CONTROL_CHANNEL_Q,
        )
        if write:
            opt.commander_point_id = name
            opt.expected_commander_revision = "@config_hash"
            opt.unit = "kW" if ch == "P" else "kvar"
        else:
            row = db.execute(
                "SELECT b.name,b.dtype,b.unit FROM pt_point p JOIN pt_business_point b ON "
                "p.business_point_name=b.name WHERE p.name=? AND p.set_id=?",
                (name, group(device) if farm else "wtg_sim"),
            ).fetchone()
            if row is None:
                raise ValueError("missing source " + name)
            opt.business_point_id, opt.data_type, opt.unit = row
            opt.redis_key = f"windhub:simulation:collector:{device}:{name}"
            opt.valid_for_s = 1
        db.execute(
            "INSERT INTO serv_energy_manager_point VALUES (?,?,?,?,?,?,?)",
            (f"em-{device}-{role}", EM, opt.scope, opt.device_id or None, role, ch, encode(opt)),
        )

    if internal - {"PFR", "PVR", "INR"}:
        raise ValueError("invalid internal mode")
    for name, (channel, kind, role, target) in MODES.items():
        mode = em.ControlMode.Value("CONTROL_MODE_" + name)
        channel_id = em.CONTROL_CHANNEL_P if channel == "P" else em.CONTROL_CHANNEL_Q
        options = cfg.EnergyControlModeOptions(
            mode=mode,
            channel=channel_id,
            enabled=True,
            target_source=cfg.ENERGY_TARGET_SOURCE_REDIS,
            control_law=cfg.ENERGY_CONTROL_LAW_DIRECT,
            input_validity_s=1,
            target_max_age_s=1,
            cycle_s=0.2,
            target_kind=kind,
        )
        options.law_params.kp = 1
        if name in internal:
            # 仅供隔离调试。现场标定按独立项目审批。
            options.target_source = cfg.ENERGY_TARGET_SOURCE_INTERNAL
            options.target_kind = {"PFR": "increment", "INR": "rocof", "PVR": "voltage"}[name]
            options.filter.activation_threshold = 2 if name == "PVR" else 0.1
            options.filter.release_threshold = 1 if name == "PVR" else 0.04
            if name == "PFR":
                options.internal_reference_frequency_hz = 50
                options.internal_droop_kw_per_hz = 1000
                options.filter.deadband = 0.02
            elif name == "PVR":
                options.internal_reference_voltage_v = 690
        db.execute(
            "INSERT INTO serv_energy_manager_mode VALUES(?,?,?)", (EM, name, encode(options))
        )
        for direction in ("UP", "DOWN"):
            policy = cfg.EnergyAllocationPolicyOptions(
                channel=channel_id,
                direction=cfg.ENERGY_DIRECTION_UP
                if direction == "UP"
                else cfg.ENERGY_DIRECTION_DOWN,
                strategy=cfg.ENERGY_ALLOCATION_EQUAL,
                baseline_source="measured",
                equal_mode="equal_power",
                tolerance=0.5,
                control_mode=mode,
                cycle_s=0.2,
                event_triggers=[
                    cfg.ENERGY_ALLOCATION_EVENT_PERMISSION_CHANGED,
                    cfg.ENERGY_ALLOCATION_EVENT_TARGET_UPDATED,
                ],
            )
            db.execute(
                "INSERT INTO serv_energy_manager_policy VALUES(?,?,?,?,?)",
                (EM, name, channel, direction, encode(policy)),
            )
        if name in internal:
            continue
        point(GRID, role, target, channel)
        for suffix in (
            ["permit", "active", "event_id"] if name in ("PFR", "INR", "PVR") else ["permit"]
        ):
            key = name.lower() + "_" + suffix
            point(GRID, key, key, channel)
    for role, name, ch in [
        ("p_meas", "sim_active_power__grid_sim", "P"),
        ("q_meas", "sim_reactive_power__grid_sim", "Q"),
        ("f_meas", "grid_frequency_2", "P"),
        ("u_meas", "grid_voltage", "Q"),
        ("rocof", "frequency_rocof", "P"),
        ("central_active_target", "central_active_target", "P"),
        ("central_reactive_target", "central_reactive_target", "Q"),
        ("storage_single_enabled", "storage_single_enabled", "P"),
        ("power_factor_ref", "avc_power_factor_target", "Q"),
        ("u_ref", "avc_voltage_target", "Q"),
    ]:
        point(GRID, role, name, ch)
    if "PFR" not in internal:
        point(GRID, "delta_p_pfr", "pfr_increment", "P")
    for device in devices:
        binding = cfg.EnergyDeviceBinding(
            device_id=device,
            model_id="wtg_sim_physical",
            farm_id="simulation",
            dispatch_policy_p="participate",
            dispatch_policy_q="participate",
        )
        cap = binding.capability
        cap.kind = cfg.ENERGY_CAPABILITY_GUARANTEED_RECTANGLE
        cap.policy = cfg.ENERGY_CAPABILITY_POLICY_GUARANTEED_RECTANGLE
        cap.p_max_kw = 2000
        cap.q_min_kvar = -500
        cap.q_max_kvar = 500
        cap.filter_p_s = cap.filter_q_s = 1
        for cmd in (binding.command_p, binding.command_q):
            cmd.semantic = cfg.ENERGY_COMMAND_POWER_TRACKING
            cmd.measurement_location = cfg.ENERGY_MEASUREMENT_DEVICE_TERMINAL
            cmd.measurement_scale = 1
            cmd.measurement_offset = 0
        db.execute(
            "INSERT INTO serv_energy_manager_device VALUES(?,?,?)", (EM, device, encode(binding))
        )
        for role in STATUS:
            point(device, role, "wtg_" + role, "Q" if role.startswith("q_") else "P")
        for ch, typ in (("P", "active"), ("Q", "reactive")):
            point(device, ch.lower() + "_meas", f"sim_{typ}_power__wtg_sim", ch)
            point(device, ch.lower() + "_set", f"sim_{typ}_power_setpoint__wtg_sim", ch, write=True)
        point(device, "p_fb", "sim_demand_feedback", "P")
        point(device, "q_fb", "sim_q_feedback", "Q")
        point(device, "p_avail_rep", "sim_available_power", "P")
    assemble_energy_manager(db, EM)


def evaluator(db: sqlite3.Connection, devices: list[str], *, managed: bool) -> None:
    """订阅业务记录，依据风机回读、独立实测和风速进行功能评价。"""
    service = ee.ServiceOptions(
        queue_limit=32, result_path="/var/lib/windhub/ee/ee.db", storage_id="storage-main"
    )
    if managed:
        service.energy_manager_id = EM
    db.execute(
        "INSERT INTO serv_energy_evaluator VALUES('ee-main','configuration',"
        "'simulation','energy-evaluator','0.0.0.0',50062,1,?)",
        (encode(service),),
    )
    basis = ee.BasisOptions(
        title="仿真有功跟踪",
        issuer="wind-hub",
        category="internal",
        region="simulation",
        source_ref="functional-tracking",
    )
    db.execute(
        "INSERT INTO serv_evaluation_basis VALUES('internal','simulation',"
        "'functional-tracking','1',0,NULL,?)",
        (encode(basis),),
    )
    rule = ee.RuleOptions(algorithm_version="1")
    parameters: list[tuple[str, dict[str, float]]] = [
        (
            "ms",
            {
                "pre_ms": 1000,
                "observe_ms": 21000,
                "hold_ms": 20000,
                "stable_ms": 20000,
                "settling_ms": 500,
                "tail_ms": 500,
            },
        ),
        (
            "watt",
            {"step_min": 100000, "hold_band": 1000, "noise_band": 1000, "settling_band": 2000},
        ),
        ("meter_per_second", {"wind_min": 5, "wind_max": 15}),
        ("1", {"ti_max": 0.1}),
        ("m/s²", {"trend_max": 0.1}),
    ]
    for unit, values in parameters:
        for key, val in values.items():
            rule.parameters.add(name=key, unit=unit, number=val)
    pred = rule.thresholds.predicate
    pred.variable = "delay_s"
    pred.comparison = "LE"
    pred.threshold.unit = "s"
    pred.threshold.number = 5
    db.execute(
        "INSERT INTO serv_evaluation_rule VALUES('tracking','internal','step','tracking',?)",
        (encode(rule),),
    )
    for dev in devices:
        task = ee.TaskOptions(target_scope="device", target_ids=[dev])
        for role, business, unit in [
            ("target", "sim_demand_feedback", "watt"),
            ("actual", "sim_active_power", "watt"),
            ("wind", "wind_speed", "meter_per_second"),
        ]:
            task.signal_bindings.add(
                role=role,
                business_point_id=business,
                unit=unit,
                period_ms=100,
                max_gap_ms=300,
                device_id=dev,
            )
        db.execute(
            "INSERT INTO task_evaluation VALUES(?,'ee-main','tracking','station-evaluation',1,1,?)",
            ("tracking-" + dev, encode(task)),
        )
    assemble_evaluator(db, "ee-main")
