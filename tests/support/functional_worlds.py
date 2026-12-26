"""从发行种子独占创建 DCEMS 和 EM 两个三协议功能联验副本。"""

import argparse
import json
import sqlite3
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from typing import Any

from configuration_service.infrastructure.persistence.domain_policy import validate_policies
from configuration_service.infrastructure.persistence.energy_runtime import assemble_energy_manager
from configuration_service.infrastructure.persistence.evaluation_runtime import _source
from configuration_service.infrastructure.persistence.sqlite_repository import ConfigurationReader
from contracts import configuration_pb2 as pb
from contracts import energy_evaluator_config_pb2 as ee
from contracts import energy_manager_config_pb2 as em
from contracts import energy_manager_pb2 as control
from scripts.deployment.align_dcems_seed import _contract, apply
from scripts.deployment.compile_tasks import compile_tasks
from scripts.rehearse_configuration_schema import rehearse
from tests.cross_module.prepare_control_wiring import provision
from tests.cross_module.prepare_control_world import supply_control_world
from tests.e2e.provision_energy_manager import _STATUS, _install, _single_wtg_grid
from tests.support.energy_redis import bind_redis
from tests.support.joint_runtime import check_listeners, install_evaluation
from tests.support.prepare_control_e2e_supply import vendor_data

_ROOT = Path(__file__).resolve().parents[2]
_PHYSICAL = "data-generator-sim:wind-plant-physical"
_TWINS = {"ads": "WTG_ADS_SIM", "iec104": "WTG_I104_SIM"}
_MANAGER = "energy-manager-main"


def _business_delivery(db: sqlite3.Connection) -> None:
    """沿用可靠历史流的集群及确认策略，独立主题不污染 Storage。"""
    db.execute("""INSERT INTO inst_sink
        SELECT 'evaluation_kafka',target_type,hostname,ip,port,enabled,'EE'
        FROM inst_sink WHERE id='history_kafka' AND enabled=1""")
    db.execute("""INSERT INTO inst_sink_ext_kafka
        SELECT 'evaluation_kafka',bootstrap_servers,'windhub-evaluation',acks,
        enable_idempotence,write_timeout_ms,key_field,business_duplicate_policy,
        dedup_identity_fields FROM inst_sink_ext_kafka
        WHERE sink_id='history_kafka' AND acks='all' AND enable_idempotence=1""")
    db.execute("""INSERT INTO inst_dependency(infrastructure_id,sink_id)
        SELECT infrastructure_id,'evaluation_kafka' FROM inst_dependency
        WHERE sink_id='history_kafka'""")
    for delivery, target in (
        ("evaluation_sim", "evaluation_kafka"),
        ("business_history_sim", "history_kafka"),
    ):
        result = db.execute(
            """INSERT INTO task_delivery
        (id,sink_service_id,collector_id,device_group,point_group,sink_id,data_level,
        delivery_mode,retry_base_ms,retry_max_ms,dead_letter_subject,enabled)
        SELECT ?,sink_service_id,collector_id,device_group,point_group,
        ?,'business',delivery_mode,retry_base_ms,retry_max_ms,
        dead_letter_subject,enabled FROM task_delivery WHERE id='power_history_sim'
        AND enabled=1 AND delivery_mode='reliable' AND data_level='protocol'""",
            (delivery, target),
        )
        if result.rowcount != 1:
            raise ValueError("缺少可靠协议历史分发模板")


def _evaluation(db: sqlite3.Connection, manager: bool, ordered: bool) -> None:
    config = ee.EnergyEvaluatorServiceConfig(
        service_id="ee-main",
        farm_id="simulation",
        enabled=True,
        bind_host="0.0.0.0",
        port=50062,
    )
    config.options.queue_limit = 32
    config.options.result_path = "/var/lib/windhub/ee/ee.db"
    config.options.storage_id = "storage-main"
    if manager:
        config.options.energy_manager_id = _MANAGER
    config.bases.add(
        id="internal",
        farm_id="simulation",
        document_key="functional-tracking",
        version="1",
        options=ee.BasisOptions(
            title="仿真有功跟踪",
            issuer="wind-hub",
            category="internal",
            region="simulation",
            source_ref="functional-tracking/v1",
        ),
    )
    rule = config.rules.add(
        id="tracking", basis_id="internal", clause_id="step", algorithm_id="tracking"
    )
    rule.options.algorithm_version = "1"
    for unit, values in (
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
    ):
        for name, value in values.items():
            rule.options.parameters.add(name=name, unit=unit, number=value)
    limit = rule.options.thresholds.predicate
    limit.variable = "delay_s"
    limit.comparison = "LE"
    limit.threshold.number = 5
    limit.threshold.unit = "s"
    task = config.tasks.add(
        id="tracking-sim",
        service_id=config.service_id,
        rule_id=rule.id,
        kafka_delivery_id="evaluation_sim",
        enabled=True,
        start_on_boot=True,
    )
    task.options.target_scope = "device"
    for device, prefix in (("WTG_SIM01", "sim"), ("WTG_ADS_SIM", "ads"), ("WTG_I104_SIM", "i104")):
        task.options.target_ids.append(device)
        for role, point, unit in (
            (
                "target",
                prefix + "_demand_feedback",
                "watt",
            ),
            ("actual", prefix + "_active_power", "watt"),
            ("wind", "wind_speed", "meter_per_second"),
        ):
            task.options.signal_bindings.add(
                device_id=device,
                role=role,
                business_point_id=point,
                unit=unit,
                period_ms=100,
                max_gap_ms=300,
            )
    if ordered:
        template = config.tasks.pop()
        for device in template.options.target_ids:
            (delivery,) = db.execute(
                """SELECT d.id FROM task_delivery d
                JOIN task_collector a ON a.id=d.collector_task_id
                JOIN inst_device_view i ON i.model_id=a.model_id AND i."group"=a.device_group
                WHERE i.id=? AND d.sink_id='evaluation_kafka' AND d.enabled""",
                (device,),
            ).fetchall()
            item = config.tasks.add()
            item.CopyFrom(template)
            item.id = "tracking-" + device
            item.kafka_delivery_id = delivery[0]
            del item.options.target_ids[:]
            item.options.target_ids.append(device)
            del item.options.signal_bindings[:]
            item.options.signal_bindings.extend(
                b for b in template.options.signal_bindings if b.device_id == device
            )
        config.tasks.sort(key=lambda x: x.id)
    for source_task in sorted(config.tasks, key=lambda x: x.kafka_delivery_id):
        config.sources.append(_source(db, config.farm_id, source_task))
    install_evaluation(db, config.SerializeToString(deterministic=True))


def _extend_twin(db: sqlite3.Connection, protocol: str) -> dict[str, Any]:
    device = _TWINS[protocol]
    table = db.execute(
        "SELECT point_table_name FROM inst_device_view WHERE id=?", (device,)
    ).fetchone()[0]
    task = "wind-plant-" + protocol
    scenario: dict[str, Any] = json.loads(
        db.execute("SELECT scenario FROM task_data_generator WHERE id=?", (task,)).fetchone()[0]
    )
    signals = {"wind_speed": ("wind_speed", "wind_speed")}
    if protocol == "iec104":
        # C_SE_NC_1 是命令，跟踪目标必须来自模型遥测回读。
        db.execute("""INSERT INTO pt_business_point VALUES
            ('i104_demand_feedback','float32','watt','IEC104 有功目标回读')""")
        signals["demand_feedback"] = ("active_power_setpoint", "i104_demand_feedback")
    signals.update(
        reactive_power=("reactive_power", "sim_reactive_power"),
        available_power=("available_power", "sim_available_power"),
    )
    signals.update({"em_wtg_" + role: value for role, value in _STATUS.items()})
    signals["generator_speed"] = ("sim_generator_speed", "generator_speed")
    if protocol == "ads":
        db.execute("""INSERT INTO meta_protocol_datatype VALUES
            ('ads','bool',1,'ADS BOOL canonical alias')""")
    for ioa, (point, (variable, business)) in enumerate(signals.items(), 1002):
        dtype, unit = db.execute(
            "SELECT dtype,unit FROM pt_business_point WHERE name=?", (business,)
        ).fetchone()
        # 模型发电机角速度以 rad/s 输出，业务点采用 rpm，不能直接复用业务单位。
        if variable == "sim_generator_speed":
            unit = "radian_per_second"
        db.execute(
            "INSERT INTO pt_point VALUES(?,?,?,?,?,?,1,0,?)",
            (point, table, protocol, dtype, business, unit, variable),
        )
        if protocol == "ads":
            db.execute(
                "INSERT INTO pt_point_ext_ads VALUES(?,?,?,NULL,NULL)", (point, table, point)
            )
        else:
            db.execute(
                "INSERT INTO pt_point_ext_iec104 VALUES(?,?,1,?,?,NULL,NULL)",
                (point, table, ioa, "M_SP_NA_1" if dtype == "bool" else "M_ME_NC_1"),
            )
        db.execute("INSERT INTO pt_point_group VALUES(?,?,'all')", (point, table))
        db.execute("INSERT INTO pt_member VALUES(?,?,?)", (table, point, table))
        scenario["devices"][0]["points"].append({"point_id": point, "variable_id": variable})
        scenario["gateways"][0]["variable_mapping"][point] = point
    db.execute("UPDATE task_data_generator SET scenario=? WHERE id=?", (json.dumps(scenario), task))
    return scenario


def _bind_twin(db: sqlite3.Connection, device: str) -> None:
    model, table = db.execute(
        "SELECT model_id,point_table_name FROM inst_device_view WHERE id=?", (device,)
    ).fetchone()
    binding = em.EnergyDeviceBinding.FromString(
        db.execute(
            "SELECT options FROM serv_energy_manager_device WHERE device_id='WTG_SIM01'"
        ).fetchone()[0]
    )
    binding.device_id = device
    binding.model_id = model
    db.execute(
        "INSERT INTO serv_energy_manager_device(service_id,device_id,options) VALUES (?,?,?)",
        (_MANAGER, device, binding.SerializeToString()),
    )
    for row in db.execute(
        "SELECT * FROM serv_energy_manager_point WHERE device_id='WTG_SIM01'"
    ).fetchall():
        point = em.EnergyPointBinding.FromString(row["options"])
        point.device_id = device
        if point.point_role == "q_set":
            point.commander_point_id = "reactive_power_setpoint"
        elif point.point_role == "p_set":
            point.commander_point_id = "active_power_setpoint"
        else:
            name = {
                "p_meas": "active_power",
                "q_meas": "reactive_power",
                "p_avail_rep": "available_power",
            }.get(point.point_role, "em_wtg_" + point.point_role)
            point.business_point_id = db.execute(
                "SELECT business_point_name FROM pt_table_view WHERE table_name=? AND point_name=?",
                (table, name),
            ).fetchone()[0]
            point.redis_key = point.redis_key.split(":WTG_SIM01:")[0] + ":" + device + ":" + name
        db.execute(
            """INSERT INTO serv_energy_manager_point
            (id,service_id,scope,device_id,point_role,channel,options) VALUES (?,?,?,?,?,?,?)""",
            (
                row["id"] + "-" + device,
                _MANAGER,
                "DEVICE",
                device,
                point.point_role,
                row["channel"],
                point.SerializeToString(),
            ),
        )


def _reactive(
    db: sqlite3.Connection, plant: dict[str, Any], device: str, prefix: str
) -> pb.DomainPolicy:
    """无功指令和模型接受值独立编址。为有无功控制的场次增加 G2 写入口。"""
    table, protocol = db.execute(
        "SELECT point_table_name,protocol FROM inst_device_view WHERE id=?", (device,)
    ).fetchone()
    group = "wtg_sim" if prefix == "sim" else table
    (model,) = [d for d in plant["devices"] if d["device_id"] == device]
    (gateway,) = [g for g in plant["gateways"] if g["device_id"] == device]
    echo = prefix + "_q_feedback"
    target = (
        "sim_reactive_power_setpoint__wtg_sim" if prefix == "sim" else "reactive_power_setpoint"
    )
    for point in [echo] if prefix == "sim" else [echo, target]:
        business = echo if point == echo else prefix + "_reactive_power_setpoint"
        db.execute("INSERT INTO pt_business_point VALUES(?,'float32','var',?)", (business, point))
        db.execute(
            "INSERT INTO pt_point VALUES(?,?,?,'float32',?,'var',1,0,?)",
            (point, group, protocol, business, point),
        )
        if prefix == "sim":
            db.execute("INSERT INTO pt_point_ext_modbus VALUES(?,?,'input',58,2,1)", (point, group))
        elif prefix == "ads":
            db.execute(
                "INSERT INTO pt_point_ext_ads VALUES(?,?,?,NULL,NULL)", (point, group, point)
            )
        else:
            address, kind = (1099, "M_ME_NC_1") if point == echo else (2002, "C_SE_NC_1")
            db.execute(
                "INSERT INTO pt_point_ext_iec104 VALUES(?,?,1,?,?,NULL,NULL)",
                (point, group, address, kind),
            )
        db.execute("INSERT INTO pt_point_group VALUES(?,?,'all')", (point, group))
        db.execute("INSERT INTO pt_member VALUES(?,?,?)", (table, point, group))
        model["points"].append({"point_id": point, "variable_id": "reactive_power_setpoint"})
        gateway["variable_mapping"][point] = point
    mapping = json.dumps({"target_point_id": target, "variable_id": target})
    db.execute(
        "UPDATE task_gateway SET control=json_insert(control,'$.mappings[#]',json(?)) "
        "WHERE gateway_id='gateway-g2' AND device_id=?",
        (mapping, device),
    )
    signal = pb.DomainPolicy(
        id=echo,
        farm_id="simulation",
        scope="device",
        object_id=device,
        kind="signal",
        name=echo,
        revision=1,
    )
    spec = signal.signal_spec
    spec.role = "feedback:" + target
    spec.device_id, spec.point, spec.unit, spec.max_skew_ms = device, echo, "var", 1000
    return signal


def _feedback(db: sqlite3.Connection, plant: dict[str, Any], manager: bool, ordered: bool) -> None:
    """隔离仿真专用只读绑定，遥测由物理模型经独立地址送入 Collector。"""
    signals = []
    for device, prefix in (("WTG_SIM01", "sim"), ("WTG_ADS_SIM", "ads"), ("WTG_I104_SIM", "i104")):
        business = prefix + "_demand_feedback"
        if prefix != "i104":
            table, group, protocol = (
                ("modbus_wtg_sim", "wtg_sim", "modbus")
                if prefix == "sim"
                else ("int_ads_twin", "int_ads_twin", "ads")
            )
            db.execute(
                "INSERT INTO pt_business_point VALUES(?,'float32','watt','有功目标遥测')",
                (business,),
            )
            db.execute(
                "INSERT INTO pt_point VALUES(?,?,?,'float32',?,'watt',1,0,'有功目标遥测')",
                (business, group, protocol, business),
            )
            if prefix == "sim":
                db.execute(
                    "INSERT INTO pt_point_ext_modbus VALUES(?,?,'input',56,2,1)", (business, group)
                )
            else:
                db.execute(
                    "INSERT INTO pt_point_ext_ads VALUES(?,?,?,NULL,NULL)",
                    (business, group, business),
                )
            db.execute("INSERT INTO pt_point_group VALUES(?,?,'all')", (business, group))
            db.execute("INSERT INTO pt_member VALUES(?,?,?)", (table, business, group))
            (model,) = [d for d in plant["devices"] if d["device_id"] == device]
            (gateway,) = [g for g in plant["gateways"] if g["device_id"] == device]
            model["points"].append({"point_id": business, "variable_id": "active_power_setpoint"})
            gateway["variable_mapping"][business] = business
        signal = pb.DomainPolicy(
            id=business,
            farm_id="simulation",
            scope="device",
            object_id=device,
            kind="signal",
            name=business,
            revision=1,
        )
        point = "sim_active_power_setpoint__wtg_sim" if prefix == "sim" else "active_power_setpoint"
        spec = signal.signal_spec
        spec.role = "feedback:" + point
        spec.device_id, spec.point, spec.unit, spec.max_skew_ms = device, business, "watt", 1000
        signals.append(signal)
        if manager or ordered:
            signals.append(_reactive(db, plant, device, prefix))
    if not manager:
        bind_redis(db, None, "simulation")
    binding = pb.DomainPolicy(
        id="commander-feedback",
        farm_id="simulation",
        scope="farm",
        object_id="simulation",
        kind="binding",
        name="commander-feedback",
        revision=1,
        inputs=[s.id for s in signals],
    )
    binding.binding_spec.CopyFrom(
        pb.BindingSpec(
            resource_id="resource",
            consumer="commander-main",
            purpose="command_feedback",
            access="read",
        )
    )
    for policy in [*signals, binding]:
        db.execute(
            "INSERT INTO serv_domain_policy VALUES(?,?,?,?,?,?,1,0,NULL,0,?)",
            (
                policy.id,
                policy.farm_id,
                policy.scope,
                policy.object_id,
                policy.kind,
                policy.name,
                policy.SerializeToString(),
            ),
        )
    evidence: dict[str, dict[str, object]] = {}
    validate_policies(db, evidence=evidence)
    for signal in signals:
        proof = evidence[signal.id]
        if (
            proof["direction"] != "read"
            or proof["point"] != signal.id
            or proof["unit"] != signal.signal_spec.unit
        ):
            raise ValueError("unexpected simulation feedback mapping")
        signal.signal_spec.approved_digest = str(proof["digest"])
        signal.signal_spec.reviewer_id = "simulation-fixture-only"
        signal.signal_spec.reviewed_ms = 1
    for policy in [*signals, binding]:
        policy.enabled = True
        db.execute(
            "UPDATE serv_domain_policy SET enabled=1,payload=? WHERE id=?",
            (policy.SerializeToString(), policy.id),
        )
    validate_policies(db)


def _plant(db: sqlite3.Connection, manager: bool, ordered: bool) -> None:
    plan = json.loads(
        (_ROOT / "tests/e2e/energy_manager_plan.example.json").read_text(encoding="utf-8")
    )
    if manager:
        _install(db, plan, avc=True)
        db.execute(
            "UPDATE task_delivery SET enabled=0 WHERE sink_id IN "
            "(SELECT id FROM inst_sink WHERE target_type='gateway')"
        )
        db.execute("UPDATE task_gateway SET enabled=0 WHERE gateway_id='gateway-g1'")
        db.execute("UPDATE serv_gateway SET enabled=0 WHERE id='gateway-g1'")
    else:
        # 仅共用物理拓扑，A 场保留 G1 和厂商独占控制，不装配 EM。
        _single_wtg_grid(db, plan)
    db.execute("UPDATE task_data_generator SET enabled=0 WHERE id<>?", (_PHYSICAL,))
    plant = json.loads(
        db.execute("SELECT scenario FROM task_data_generator WHERE id=?", (_PHYSICAL,)).fetchone()[
            0
        ]
    )
    for protocol, device in _TWINS.items():
        twin = _extend_twin(db, protocol)
        turbine = twin["devices"][0]
        turbine.update(model_ref="wtg_sim_physical", controller_mode="local")
        plant["devices"].append(turbine)
        plant["gateways"].extend(twin["gateways"])
        db.execute(
            """UPDATE task_gateway SET control=json_set(control,'$.simulation.scenario_id',?)
                    WHERE device_id=? AND gateway_id='gateway-g2'""",
            (_PHYSICAL, device),
        )
        if manager:
            _bind_twin(db, device)
    _feedback(db, plant, manager, ordered)
    db.execute(
        "UPDATE task_data_generator SET scenario=? WHERE id=?", (json.dumps(plant), _PHYSICAL)
    )
    if manager:
        assemble_energy_manager(db, _MANAGER)


def _frequency_modes(db: sqlite3.Connection, internal: str) -> None:
    """隔离仿真使用显式试验参数。未选择扰动时沿用外部绝对功率目标。"""
    if internal:
        binding = em.EnergyPointBinding.FromString(
            db.execute(
                "SELECT options FROM serv_energy_manager_point WHERE id='em-farm_p_meas'"
            ).fetchone()[0]
        )
        binding.point_role = "f_meas"
        binding.unit = "hertz"
        binding.business_point_id = "grid_frequency"
        binding.redis_key = binding.redis_key.rsplit(":", 1)[0] + ":grid_frequency_2"
        db.execute(
            "INSERT INTO serv_energy_manager_point "
            "VALUES('em-farm_f_meas',?,'FARM',NULL,'f_meas','P',?)",
            (_MANAGER, binding.SerializeToString()),
        )
    (raw,) = db.execute(
        "SELECT options FROM serv_energy_manager_mode WHERE service_id=? AND control_mode='AGC'",
        (_MANAGER,),
    ).fetchone()
    policies = db.execute(
        "SELECT direction,options FROM serv_energy_manager_policy "
        "WHERE service_id=? AND control_mode='AGC' AND channel='P'",
        (_MANAGER,),
    ).fetchall()
    if sorted(row[0] for row in policies) != ["DOWN", "UP"]:
        raise ValueError("incomplete frequency allocation policies")
    for name, code in (("PFR", control.CONTROL_MODE_PFR), ("INR", control.CONTROL_MODE_INR)):
        mode = em.EnergyControlModeOptions.FromString(raw)
        mode.mode = code
        if name.lower() == internal:
            mode.target_source = em.ENERGY_TARGET_SOURCE_INTERNAL
            mode.filter.activation_threshold = 0.1
            mode.filter.release_threshold = 0.04
            mode.cycle_s = 0.1
            if name == "PFR":
                mode.target_kind = "increment"
                mode.internal_reference_frequency_hz = 50.0
                mode.internal_droop_kw_per_hz = 1000.0
                mode.filter.deadband = 0.02
                mode.pfr_target_mode = 1
            else:
                mode.target_kind = "rocof"
                mode.inr_baseline_mode = "event_locked"
                mode.k_j = 500.0
        db.execute(
            "INSERT INTO serv_energy_manager_mode VALUES(?,?,?)",
            (_MANAGER, name, mode.SerializeToString()),
        )
        for direction, payload in policies:
            policy = em.EnergyAllocationPolicyOptions.FromString(payload)
            policy.control_mode = code
            db.execute(
                "INSERT INTO serv_energy_manager_policy VALUES(?,?,'P',?,?)",
                (_MANAGER, name, direction, policy.SerializeToString()),
            )
    assemble_energy_manager(db, _MANAGER)


def _ordered_world(db: sqlite3.Connection, manager: bool) -> None:
    """在独立场景中先配置网关，再按型号冻结采集、分发和评价来源。"""
    if not manager:
        for delivery, raw in db.execute(
            "SELECT id,target_mappings FROM task_delivery "
            "WHERE enabled AND target_mappings IS NOT NULL"
        ).fetchall():
            mappings = json.loads(raw)
            device = mappings[0]["source_device_id"]
            sim = device == "WTG_SIM01"
            prefix = {"WTG_SIM01": "sim", "WTG_I104_SIM": "i104", "WTG_ADS_SIM": "ads"}[device]
            for name, point, conversion in [
                (
                    "emsActPowerMaxSetFeedback",
                    "demand_feedback" if prefix == "i104" else prefix + "_demand_feedback",
                    "w_to_kw",
                ),
                ("emsReactPowerMaxSetFeedback", prefix + "_q_feedback", "var_to_kvar"),
                (
                    "emsPowReact",
                    "sim_reactive_power__wtg_sim" if sim else "reactive_power",
                    "var_to_kvar",
                ),
                ("emsWinSpd", "wind_speed", ""),
                ("emsGenRotateSpd", "generator_speed", "rad_s_to_rpm"),
                ("emsFaultState", "em_wtg_is_fault", ""),
                ("emsReactCanCtrl", "em_wtg_q_enabled", ""),
                ("emsLocalActPowerEnableState", "em_wtg_p_enabled", ""),
            ]:
                mapping = {
                    "source_device_id": device,
                    "source_point_id": point,
                    "variable_id": name,
                }
                if conversion:
                    mapping["conversion"] = conversion
                mappings.append(mapping)
            db.execute(
                "UPDATE task_delivery SET target_mappings=? WHERE id=?",
                (json.dumps(mappings), delivery),
            )
        for name, raw in db.execute(
            "SELECT id,control FROM task_gateway WHERE gateway_id='gateway-g1' AND enabled"
        ).fetchall():
            control = json.loads(raw)
            active = next(x for x in control["mappings"] if x["variable_id"] == "ctrlActPow")
            target = (
                "sim_reactive_power_setpoint__wtg_sim"
                if active["target_device_id"] == "WTG_SIM01"
                else "reactive_power_setpoint"
            )
            control["mappings"].append(
                dict(active, variable_id="ctrlReActPow", target_point_id=target)
            )
            db.execute("UPDATE task_gateway SET control=? WHERE id=?", (json.dumps(control), name))
    db.commit()
    compile_tasks(db)
    db.execute("BEGIN IMMEDIATE")
    db.execute("""UPDATE task_delivery SET enabled=0 WHERE sink_id='evaluation_kafka'
        AND collector_task_id NOT IN (SELECT a.id FROM task_collector a JOIN inst_device_view i
        ON i.model_id=a.model_id AND i."group"=a.device_group
        WHERE i.id IN ('WTG_SIM01','WTG_ADS_SIM','WTG_I104_SIM'))""")
    redis = db.execute("""SELECT d.id,d.collector_id FROM task_delivery d
        JOIN task_collector a ON d.collector_task_id=a.id
        JOIN inst_device_view i ON i.model_id=a.model_id AND i."group"=a.device_group
        WHERE i.id='WTG_SIM01' AND d.sink_id='ems_redis' AND d.enabled""").fetchone()
    policy = pb.DomainPolicy.FromString(
        db.execute("SELECT payload FROM serv_domain_policy WHERE id='resource'").fetchone()[0]
    )
    policy.resource_spec.delivery_id = redis[0]
    db.execute(
        "UPDATE serv_domain_policy SET payload=? WHERE id='resource'", (policy.SerializeToString(),)
    )
    for ident, raw in db.execute("SELECT id,options FROM serv_energy_manager_point").fetchall():
        binding = em.EnergyPointBinding.FromString(raw)
        if binding.redis_key:
            binding.redis_key = binding.redis_key.replace(
                ":collector-realtime:", ":" + redis[1] + ":"
            )
            db.execute(
                "UPDATE serv_energy_manager_point SET options=? WHERE id=?",
                (binding.SerializeToString(), ident),
            )
    validate_policies(db)


def prepare(output: Path, *, manager: bool, ordered: bool = False, internal: str = "") -> None:
    """只创建一个新场景。部署前检查各服务能读取同一配置快照。"""
    if internal and (not manager or not ordered or internal not in {"pfr", "inr"}):
        raise ValueError("频率扰动需要独立的有序 EM 场景")
    output.mkdir(mode=0o700)
    target = output / "configuration.sqlite3"
    vendor = _ROOT / "third_party/dc-ems/app/server/data.json"
    rehearse(_ROOT / "deploy/windhub_configuration.sqlite3", target)
    apply(target, _contract(vendor))
    target.chmod(0o600)
    with closing(sqlite3.connect(target)) as db, db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE")
        supply_control_world(db)
        provision(db, feedback_points={"iec104": "active_power", "ads": "active_power"})
        _plant(db, manager, ordered)
        # 出站身份由接收服务校验，不能复用 Gateway 自己的入站凭据。
        for field, receiver in (("target", "COMMANDER"), ("simulation", "GENERATOR")):
            path = f"$.{field}.token_env"
            db.execute(
                """UPDATE task_gateway SET control=json_set(control, ?, ?)
                   WHERE enabled=1 AND json_extract(control, ?) = ?""",
                (
                    path,
                    f"WIND_HUB_{receiver}_GATEWAY_TOKEN",
                    path,
                    f"WIND_HUB_GATEWAY_{receiver}_TOKEN",
                ),
            )
        _business_delivery(db)
        if (
            db.execute("""UPDATE task_collector SET interval_ms=100 WHERE enabled=1
             AND device_group='simulation'
             AND collector_id IN ('collector-realtime','collector-reliable')""").rowcount
            != 2
        ):
            raise ValueError("expected both simulation collectors")
        if ordered:
            _ordered_world(db, manager)
            if manager:
                _frequency_modes(db, internal)
        _evaluation(db, manager, ordered)
        if len(check_listeners(db, "gateway-g2", ["192.168.40.10"])) != 7:
            raise ValueError("invalid G2 supply")
        if not manager:
            catalog = vendor_data(vendor, count=3)
            check_listeners(db, "gateway-g1", ["192.168.50.10"])
            inventory = []
            for index, (name, server, device) in enumerate(
                zip(
                    ("MODBUS", "IEC104", "ADS"),
                    catalog["edgeServers"],
                    catalog["devices"],
                    strict=True,
                ),
                1,
            ):
                if (
                    server["serverIp1"] != "gateway-g1"
                    or server["serverIp2"] is not None
                    or server["port2"] is not None
                    or device["serverId"] != index
                    or device["deviceId"] != f"d{10000+index}"
                ):
                    raise ValueError("DCEMS simulation identity mismatch")
                endpoint = db.execute(
                    """SELECT listen_port FROM task_gateway WHERE enabled=1
                    AND gateway_id='gateway-g1' AND device_id=?""",
                    ("DCEMS_G1_" + name,),
                ).fetchone()
                if not endpoint or server["port1"] != endpoint[0]:
                    raise ValueError("DCEMS endpoint mismatch")
                inventory.append(
                    {
                        "vendor_device": device["deviceId"],
                        "gateway": "gateway-g1",
                        "port": server["port1"],
                        "gateway_device": "DCEMS_G1_" + name,
                        "simulated_device": "WTG_SIM01"
                        if name == "MODBUS"
                        else _TWINS[name.lower()],
                    }
                )
            (output / "data.json").write_text(
                json.dumps(catalog, ensure_ascii=False), encoding="utf-8"
            )
        if (
            db.execute("PRAGMA foreign_key_check").fetchone()
            or db.execute("PRAGMA integrity_check").fetchone()[0] != "ok"
        ):
            raise ValueError("invalid functional configuration")
    reader = ConfigurationReader(target)
    services = [
        (pb.SERVICE_COLLECTOR, "collector-realtime"),
        (pb.SERVICE_COLLECTOR, "collector-reliable"),
        (pb.SERVICE_GATEWAY, "gateway-g2"),
        (pb.SERVICE_COMMANDER, "commander-main"),
        (pb.SERVICE_DATA_GENERATOR, "data-generator"),
        (pb.SERVICE_STORAGE, "storage-main"),
        (pb.SERVICE_SINK, "sink-main"),
        (pb.SERVICE_ENERGY_EVALUATOR, "ee-main"),
        (pb.SERVICE_ENERGY_MANAGER, _MANAGER) if manager else (pb.SERVICE_GATEWAY, "gateway-g1"),
    ]
    if ordered:
        services.remove((pb.SERVICE_COLLECTOR, "collector-realtime"))
    hashes = {reader.get_runtime_config(kind, name).config_hash for kind, name in services}
    if len(hashes) != 1 or not all(hashes):
        raise ValueError("mixed runtime snapshots")
    # 仅输出路径模板。以独立只读挂载供给，禁止把 Token 写进测试目录或报告。
    roles = {
        "query": (
            "GetServiceInfo",
            "GetCapabilities",
            "GetServiceStatus",
            "GetTaskState",
            "GetStatistics",
            "ListEvents",
            "GetEvent",
            "GetOperation",
            "ListOperations",
        ),
        "config": ("GetConfig",),
        "task": ("SetTaskState",),
        "replay": ("StartReplay",),
        "delete": ("DeleteResults",),
    }
    binding = {
        "id": "ee-main",
        "service": "energy_evaluator",
        "endpoint": "energy-evaluator:50062",
        "private_network": True,
        "credentials": {
            method: f"/run/windhub/ee-{role}"
            for role, methods in roles.items()
            for method in methods
        },
    }
    (output / "web-ee-binding.json").write_text(
        json.dumps(binding, indent=2) + "\n", encoding="utf-8"
    )
    version = hashes.pop()
    (output / "config_hash.txt").write_text(version + "\n", encoding="ascii")
    if not manager:
        # 只声明模拟目标及输入摘要，不代替管理员授权或实际设备核实。
        scope = {
            "farm": "simulation",
            "simulation_only": True,
            "config_hash": version,
            "catalog_sha256": sha256((output / "data.json").read_bytes()).hexdigest(),
            "targets": inventory,
        }
        (output / "dcems-scope.json").write_text(
            json.dumps(scope, indent=2) + "\n", encoding="utf-8"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", choices=("dcems", "em"))
    parser.add_argument("output", type=Path)
    parser.add_argument("--ordered", action="store_true")
    parser.add_argument("--internal-frequency", choices=("pfr", "inr"), default="")
    args = parser.parse_args()
    prepare(
        args.output,
        manager=args.scenario == "em",
        ordered=args.ordered,
        internal=args.internal_frequency,
    )
