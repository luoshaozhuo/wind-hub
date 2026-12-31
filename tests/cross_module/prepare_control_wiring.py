"""Provision the real DCEMS control routes in an isolated INT SQLite copy only.

The G1 industrial listener remains Modbus for every PLC protocol. Commander
targets are the physical G2 devices; no test directly writes PLC registers.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path
from typing import Any

_G1_TEMPLATE = "gateway:gw-g1-wtg"
_G1_SERVICE = "gateway-g1"
_COMMANDER_SERVICE = "commander-main"
_G2 = (
    ("iec104", "WTG_I104_SIM", "gateway-sim:gw-wtg-i104", 15022, "wind-plant-iec104"),
    ("ads", "WTG_ADS_SIM", "gateway-sim:gw-wtg-ads", 15023, "wind-plant-ads"),
)


def _row(db: sqlite3.Connection, statement: str, *values: object) -> sqlite3.Row:
    row = db.execute(statement, values).fetchone()
    if not isinstance(row, sqlite3.Row):
        raise ValueError(f"missing isolated control configuration: {values!r}")
    return row


def _protocol(db: sqlite3.Connection, device_id: str) -> str:
    row = _row(db, "SELECT protocol FROM inst_device WHERE id=?", device_id)
    return str(row["protocol"])


def _has_point(db: sqlite3.Connection, device_id: str, point_id: str) -> bool:
    row = db.execute(
        "SELECT 1 FROM inst_device d "
        "JOIN dev_model m ON m.id=d.model_id "
        "JOIN pt_member pm ON pm.table_name=m.point_table_name "
        "WHERE d.id=? AND pm.point_name=?",
        (device_id, point_id),
    ).fetchone()
    return row is not None


def _ensure_point_member(
    db: sqlite3.Connection, table: str, point_name: str, point_set: str
) -> None:
    """冻结触发器的 RAISE(ABORT) 不受 INSERT OR IGNORE 抑制，须先只读查重。"""
    existing = db.execute(
        "SELECT 1 FROM pt_member WHERE table_name=? AND point_name=? AND point_set_id=?",
        (table, point_name, point_set),
    ).fetchone()
    if existing is None:
        db.execute(
            "INSERT INTO pt_member(table_name,point_name,point_set_id) VALUES (?,?,?)",
            (table, point_name, point_set),
        )


_G1_MODEL = "dcems_g1_interface_model"
_G1_TABLE = "dcems_g1_interface_modbus"
_G1_PAD_SET = "dcems_g1_padding"


def _prepare_g1_point_table(db: sqlite3.Connection, physical_template: str) -> set[str]:
    """仅在隔离库建立 DCEMS 49 点和只读块读补位点，不污染 G2 点表。"""
    physical = _row(
        db,
        "SELECT model_id FROM inst_device WHERE id=? AND protocol='modbus'",
        physical_template,
    )
    model = _row(db, "SELECT * FROM dev_model WHERE id=?", physical["model_id"])
    vendor = db.execute(
        "SELECT point_name,point_set_id FROM pt_member "
        "WHERE table_name=? AND point_set_id='dcems_g1' ORDER BY point_name",
        (model["point_table_name"],),
    ).fetchall()
    if len(vendor) != 49:
        raise ValueError("G1 requires the aligned 49-point immutable DCEMS catalog")
    known = {str(point["point_name"]) for point in vendor}
    if not {"emsPowAct", "ctrlActPow"} <= known:
        raise ValueError("DCEMS active-power read/write contract is incomplete")
    table = db.execute("SELECT protocol FROM pt_table WHERE name=?", (_G1_TABLE,)).fetchone()
    if table is None:
        db.execute(
            "INSERT INTO pt_table(name,protocol,description) VALUES (?,'modbus',?)",
            (_G1_TABLE, "isolated DCEMS industrial Modbus interface"),
        )
    elif table["protocol"] != "modbus":
        raise ValueError("DCEMS interface PointTable protocol drift")
    existing_model = db.execute(
        "SELECT device_type,point_table_name FROM dev_model WHERE id=?", (_G1_MODEL,)
    ).fetchone()
    if existing_model is None:
        db.execute(
            "INSERT INTO dev_model(id,name,device_type,point_table_name,description) "
            "VALUES (?,?,?,?,?)",
            (
                _G1_MODEL,
                "DCEMS industrial interface",
                model["device_type"],
                _G1_TABLE,
                "isolated logical Modbus interface",
            ),
        )
    elif tuple(existing_model) != (model["device_type"], _G1_TABLE):
        raise ValueError("DCEMS interface DeviceModel drift")
    for point in vendor:
        _ensure_point_member(db, _G1_TABLE, point["point_name"], point["point_set_id"])
    # Vendor 读取 FC1 的 12800..12807 块；正式控制线圈位于 12808 起。
    # 只将缺少的线圈补位加入独立接口 PointTable，不赋予工业写权限。
    pad = db.execute("SELECT 1 FROM pt_set WHERE id=?", (_G1_PAD_SET,)).fetchone()
    if pad is None:
        db.execute(
            "INSERT INTO pt_set(id,name,description) VALUES (?,?,?)",
            (_G1_PAD_SET, _G1_PAD_SET, "DCEMS read-only FC1 block padding"),
        )
    slaves = db.execute(
        "SELECT DISTINCT e.slave_id FROM pt_member m JOIN pt_point_ext_modbus e "
        "ON e.point_name=m.point_name AND e.point_set_id=m.point_set_id "
        "WHERE m.table_name=? AND m.point_set_id='dcems_g1'",
        (model["point_table_name"],),
    ).fetchall()
    if len(slaves) != 1 or type(slaves[0]["slave_id"]) is not int:
        raise ValueError("DCEMS Vendor points require one explicit Modbus Unit ID")
    slave_id = slaves[0]["slave_id"]
    if not 1 <= slave_id <= 247:
        raise ValueError("DCEMS Vendor Modbus Unit ID is outside supported range")
    for address in range(12800, 12808):
        name = f"dcems_padding_coil_{address}"
        current = db.execute(
            "SELECT p.protocol,p.raw_dtype,e.register_type,e.address,e.count,e.slave_id "
            "FROM pt_point p JOIN pt_point_ext_modbus e "
            "ON e.point_name=p.name AND e.point_set_id=p.set_id "
            "WHERE p.name=? AND p.set_id=?",
            (name, _G1_PAD_SET),
        ).fetchone()
        if current is not None:
            if tuple(current) != ("modbus", "bool", "coil", address, 1, slave_id):
                raise ValueError(f"DCEMS padding coil {address} is inconsistent")
        else:
            db.execute(
                "INSERT INTO pt_business_point(name,dtype,unit,description) "
                "VALUES (?,'bool','none',?)",
                (name, "isolated DCEMS read-only coil padding"),
            )
            db.execute(
                "INSERT INTO pt_point "
                "(name,set_id,protocol,raw_dtype,business_point_name,raw_unit,"
                "scale,offset,description) VALUES (?,?,'modbus','bool',?,'none',1,0,?)",
                (name, _G1_PAD_SET, name, "DCEMS FC1 block-read padding"),
            )
            db.execute(
                "INSERT INTO pt_point_ext_modbus "
                "(point_name,point_set_id,register_type,address,count,slave_id) "
                "VALUES (?,?,'coil',?,1,?)",
                (name, _G1_PAD_SET, address, slave_id),
            )
            db.execute(
                'INSERT INTO pt_point_group(point_name,point_set_id,"group") ' "VALUES (?,?,'all')",
                (name, _G1_PAD_SET),
            )
        _ensure_point_member(db, _G1_TABLE, name, _G1_PAD_SET)
    entries = db.execute(
        "SELECT point_name,point_set_id FROM pt_member WHERE table_name=?",
        (_G1_TABLE,),
    ).fetchall()
    if len(entries) != 57 or len({tuple(row) for row in entries}) != 57:
        raise ValueError("isolated DCEMS interface must contain 49 Vendor + 8 padding points")
    return known


def _clone_modbus_interface(
    db: sqlite3.Connection, template_device: str, protocol: str, host: str, port: int
) -> str:
    """用独立接口设备满足冻结的 UNIQUE(gateway_id,device_id)，不复制物理 PLC。"""
    source = _row(db, "SELECT * FROM inst_device WHERE id=?", template_device)
    if source["protocol"] != "modbus":
        raise ValueError("G1 interface template must be Modbus")
    interface_id = f"DCEMS_G1_{protocol.upper()}"
    group = "dcems-g1-interface"
    exists = db.execute(
        'SELECT 1 FROM dev_group WHERE "group"=? AND farm_id=?',
        (group, source["farm_id"]),
    ).fetchone()
    if exists is None:
        db.execute(
            'INSERT INTO dev_group("group",farm_id,description) VALUES (?,?,?)',
            (group, source["farm_id"], "isolated DCEMS industrial interface identities"),
        )
    expected = (
        interface_id,
        f"DCEMS G1 {protocol.upper()} interface",
        _G1_MODEL,
        source["farm_id"],
        group,
        "modbus",
        host,
        port,
        1,
    )
    existing = db.execute(
        "SELECT d.id,d.name,d.model_id,d.farm_id,g.device_group,d.protocol,d.ip,d.port,d.enabled "
        "FROM inst_device d JOIN dev_group_member g ON g.device_id=d.id AND g.farm_id=d.farm_id "
        "WHERE d.id=? AND g.device_group=?",
        (interface_id, group),
    ).fetchone()
    if existing is None:
        db.execute(
            "INSERT INTO inst_device(id,name,model_id,farm_id,protocol,ip,port,"
            "enabled,description) VALUES (?,?,?,?,?,?,?,?,?)",
            (*expected[:4], *expected[5:], "isolated DCEMS Modbus interface (not a simulated PLC)"),
        )
        db.execute(
            "INSERT INTO dev_group_member VALUES (?,?,?)", (source["farm_id"], group, interface_id)
        )
    elif tuple(existing) != expected:
        raise ValueError(f"conflicting DCEMS G1 interface device: {interface_id}")
    template_ext = _row(db, "SELECT * FROM inst_dev_ext_modbus WHERE device_id=?", template_device)
    vendor_slaves = db.execute(
        "SELECT DISTINCT e.slave_id FROM pt_member m JOIN pt_point_ext_modbus e "
        "ON e.point_name=m.point_name AND e.point_set_id=m.point_set_id "
        "WHERE m.table_name=? AND m.point_set_id='dcems_g1'",
        (_G1_TABLE,),
    ).fetchall()
    if len(vendor_slaves) != 1 or type(vendor_slaves[0]["slave_id"]) is not int:
        raise ValueError("G1 Modbus interface has no unique Vendor Unit ID")
    ext = (
        interface_id,
        vendor_slaves[0]["slave_id"],
        "big_endian",
        template_ext["read_merge_max_gap"],
        template_ext["read_plan_cache_size"],
    )
    present = db.execute(
        "SELECT device_id,slave_id,word_order,read_merge_max_gap,read_plan_cache_size "
        "FROM inst_dev_ext_modbus WHERE device_id=?",
        (interface_id,),
    ).fetchone()
    if present is None:
        db.execute(
            "INSERT INTO inst_dev_ext_modbus "
            "(device_id,slave_id,word_order,read_merge_max_gap,read_plan_cache_size) "
            "VALUES (?,?,?,?,?)",
            ext,
        )
    elif tuple(present) != ext:
        raise ValueError(f"conflicting DCEMS G1 Modbus extension: {interface_id}")
    return interface_id


def _clone_feedback_delivery(
    db: sqlite3.Connection,
    *,
    protocol: str,
    device_id: str,
    source_point: str,
    gateway_task_id: str,
) -> None:
    """通过真实 Sink→G1 路径向对应 DCEMS 接口写入测量值，禁止直接注入。"""
    template = _row(
        db,
        "SELECT * FROM task_delivery WHERE id IN "
        "('gateway_meter_sim-wtg_sim_physical-acq','gateway_meter_int') AND enabled "
        "AND NOT retired",
    )
    target = _row(db, "SELECT * FROM inst_sink WHERE id=?", template["sink_id"])
    if (
        target["target_type"] != "gateway"
        or not target["enabled"]
        or template["delivery_mode"] != "realtime"
    ):
        raise ValueError("DCEMS feedback requires an enabled realtime Gateway Delivery")
    physical = _row(db, 'SELECT "group" FROM inst_device_view WHERE id=?', device_id)
    if physical["group"] != template["device_group"]:
        raise ValueError("DCEMS feedback source lies outside template Collector group")
    if source_point in {"active_power_setpoint", "sim_active_power_setpoint__wtg_sim"}:
        raise ValueError("DCEMS feedback must originate from measured power, not a setpoint")
    if not _has_point(db, device_id, source_point):
        raise ValueError(f"DCEMS feedback source point missing: {device_id}:{source_point}")
    point_group = template["point_group"]
    member = db.execute(
        "SELECT 1 FROM inst_device d JOIN dev_model m ON m.id=d.model_id "
        "JOIN pt_member pm ON pm.table_name=m.point_table_name "
        "JOIN pt_point_group pg ON pg.point_name=pm.point_name "
        "AND pg.point_set_id=pm.point_set_id "
        'WHERE d.id=? AND pm.point_name=? AND pg."group"=?',
        (device_id, source_point, point_group),
    ).fetchone()
    if member is None:
        raise ValueError("DCEMS feedback point is not in Delivery point group")
    sink_id = f"int-dcems-g1-{protocol}"
    task_id = f"int-dcems-meter-{protocol}"
    sink = db.execute(
        "SELECT target_type,hostname,ip,port,enabled FROM inst_sink WHERE id=?",
        (sink_id,),
    ).fetchone()
    desired_sink = tuple(
        target[key] for key in ("target_type", "hostname", "ip", "port", "enabled")
    )
    if sink is None:
        db.execute(
            "INSERT INTO inst_sink(id,target_type,hostname,ip,port,enabled,description) "
            "SELECT ?,target_type,hostname,ip,port,enabled,? FROM inst_sink WHERE id=?",
            (sink_id, f"isolated DCEMS {protocol} measurement outlet", target["id"]),
        )
    elif tuple(sink) != desired_sink:
        raise ValueError(f"conflicting G1 Sink target: {sink_id}")
    original = _row(db, "SELECT * FROM inst_sink_ext_gateway WHERE sink_id=?", target["id"])
    expected_ext = (
        sink_id,
        gateway_task_id,
        original["write_timeout_ms"],
        original["lease_ms"],
        original["max_batch_size"],
    )
    ext = db.execute(
        "SELECT sink_id,gateway_id,write_timeout_ms,lease_ms,max_batch_size "
        "FROM inst_sink_ext_gateway WHERE sink_id=?",
        (sink_id,),
    ).fetchone()
    if ext is None:
        db.execute(
            "INSERT INTO inst_sink_ext_gateway "
            "(sink_id,gateway_id,write_timeout_ms,lease_ms,max_batch_size) "
            "VALUES (?,?,?,?,?)",
            expected_ext,
        )
    elif tuple(ext) != expected_ext:
        raise ValueError(f"conflicting G1 Sink gateway binding: {sink_id}")
    mapping = json.dumps(
        [
            {
                "source_device_id": device_id,
                "source_point_id": source_point,
                "variable_id": "emsPowAct",
                "conversion": "w_to_kw",
            }
        ],
        separators=(",", ":"),
        sort_keys=True,
    )
    previous = db.execute(
        "SELECT sink_id,target_mappings FROM task_delivery WHERE id=?", (task_id,)
    ).fetchone()
    if previous is None:
        db.execute(
            "INSERT INTO task_delivery "
            "(id,sink_service_id,collector_id,device_group,point_group,sink_id,"
            "data_level,delivery_mode,policy,heartbeat_ms,sampling_multiplier,absolute_threshold,"
            "relative_threshold,max_age_ms,retry_base_ms,retry_max_ms,"
            "dead_letter_subject,target_mappings,enabled,description,collector_task_id) "
            "SELECT ?,sink_service_id,collector_id,device_group,point_group,?,"
            "data_level,delivery_mode,policy,heartbeat_ms,sampling_multiplier,absolute_threshold,"
            "relative_threshold,max_age_ms,retry_base_ms,retry_max_ms,"
            "dead_letter_subject,?,enabled,?,(SELECT t.id FROM task_collector t JOIN "
            "inst_device d ON t.model_id=d.model_id WHERE d.id=? AND t.enabled AND NOT "
            "t.retired AND collector_id='collector') FROM task_delivery WHERE id=?",
            (
                task_id,
                sink_id,
                mapping,
                f"isolated DCEMS {protocol} true measurement",
                device_id,
                template["id"],
            ),
        )
    elif previous["sink_id"] != sink_id or json.loads(previous["target_mappings"]) != json.loads(
        mapping
    ):
        raise ValueError(f"conflicting G1 feedback Delivery: {task_id}")


def _put_gateway(
    db: sqlite3.Connection,
    *,
    name: str,
    interface_device: str,
    host: str,
    port: int,
    control: dict[str, Any],
) -> None:
    payload = json.dumps(control, separators=(",", ":"), sort_keys=True)
    wanted = (_G1_SERVICE, interface_device, host, port, payload, 1)
    existing = db.execute(
        "SELECT gateway_id, device_id, listen_host, listen_port, control, enabled "
        "FROM task_gateway WHERE id=?",
        (name,),
    ).fetchone()
    if existing is not None:
        actual = tuple(existing)
        assert (
            actual[:4] == wanted[:4] and actual[-1] == wanted[-1]
        ), f"conflicting existing G1 task: {name}"
        assert json.loads(actual[4]) == control, f"conflicting G1 control mapping: {name}"
        return
    db.execute(
        "INSERT INTO task_gateway "
        "(id,gateway_id,device_id,listen_host,listen_port,control,enabled,description) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (name, *wanted, "isolated E2E: invariant DCEMS Modbus G1 control"),
    )


def _put_commander(db: sqlite3.Connection, *, device_id: str) -> None:
    identity = f"commander-sim:{device_id}"
    wanted = (_COMMANDER_SERVICE, device_id, json.dumps({"active_power_setpoint": "continuous"}), 1)
    existing = db.execute(
        "SELECT commander_id,device_id,control_points,enabled " "FROM task_commander WHERE id=?",
        (identity,),
    ).fetchone()
    if existing is not None:
        if tuple(existing) != wanted:
            raise ValueError(f"conflicting Commander route: {identity}")
        return
    db.execute(
        "INSERT INTO task_commander "
        "(id,commander_id,device_id,control_points,enabled,description) "
        "VALUES (?,?,?,?,?,?)",
        (identity, *wanted, "isolated E2E: physical G2 route"),
    )


def provision(
    db: sqlite3.Connection,
    *,
    generator_endpoint: str | None = None,
    generator_token_env: str | None = None,
    feedback_points: dict[str, str] | None = None,
) -> None:
    """Install and validate fixed DCEMS G1 and per-protocol G2 command routes."""
    db.row_factory = sqlite3.Row
    source = _row(
        db,
        "SELECT * FROM task_gateway WHERE id=? AND gateway_id=?",
        _G1_TEMPLATE,
        _G1_SERVICE,
    )
    physical_template = "WTG_SIM01"
    if source["device_id"] not in {physical_template, "DCEMS_G1_MODBUS"}:
        raise ValueError("G1 base device is neither the original nor its isolated interface")
    known = _prepare_g1_point_table(db, physical_template)
    base_interface = _clone_modbus_interface(
        db, physical_template, "modbus", str(source["listen_host"]), int(source["listen_port"])
    )
    control = json.loads(source["control"])
    if not control["enabled"] or control["target"]["kind"] != "commander":
        raise ValueError("G1 base command forwarding is not enabled")
    generator = _row(db, "SELECT hostname,port FROM serv_data_generator WHERE id='data-generator'")
    if (
        not isinstance(generator["hostname"], str)
        or not generator["hostname"].strip()
        or type(generator["port"]) is not int
        or not 1 <= generator["port"] <= 65535
    ):
        raise ValueError("isolated Data Generator management endpoint is invalid")
    authoritative_generator = f"{generator['hostname']}:{generator['port']}"
    if generator_endpoint is not None and generator_endpoint != authoritative_generator:
        raise ValueError("DG endpoint differs from active Configuration authority")
    commander = _row(db, "SELECT hostname,port FROM serv_commander WHERE id=?", _COMMANDER_SERVICE)
    if not commander["hostname"] or not 1 <= commander["port"] <= 65535:
        raise ValueError("isolated Commander management endpoint is invalid")
    # 在签发 Manifest 与启动服务前统一所有 G1 出站目标；不得继承旧端口。
    control["target"]["endpoint"] = f"{commander['hostname']}:{commander['port']}"
    control["target"]["token_env"] = "WIND_HUB_COMMANDER_GATEWAY_TOKEN"
    base_simulation = control.get("simulation")
    if base_simulation is not None:
        if not isinstance(base_simulation, dict):
            raise ValueError("G1 simulation configuration must be an object")
        base_simulation["endpoint"] = authoritative_generator
    control["mappings"] = [
        {**mapping, "target_device_id": physical_template}
        for mapping in control["mappings"]
        if mapping["variable_id"] in known
    ]
    if not any(mapping["variable_id"] == "ctrlActPow" for mapping in control["mappings"]):
        raise ValueError("DCEMS G1 base control does not bind ctrlActPow")
    if source["device_id"] != base_interface or json.loads(source["control"]) != control:
        db.execute(
            "UPDATE task_gateway SET device_id=?, control=? WHERE id=?",
            (
                base_interface,
                json.dumps(control, separators=(",", ":"), sort_keys=True),
                _G1_TEMPLATE,
            ),
        )
    base_meter = _row(
        db,
        "SELECT target_mappings FROM task_delivery WHERE id IN "
        "('gateway_meter_sim-wtg_sim_physical-acq','gateway_meter_int') AND enabled=1",
    )
    mappings = json.loads(base_meter["target_mappings"])
    mapped = [mapping for mapping in mappings if mapping["variable_id"] in known]
    if not any(mapping["variable_id"] == "emsPowAct" for mapping in mapped):
        raise ValueError("DCEMS G1 source power measurement mapping is missing")
    if mappings != mapped:
        route = dict(
            _row(
                db,
                "SELECT * FROM task_delivery WHERE id='gateway_meter_sim-wtg_sim_physical-acq' "
                "AND enabled=1",
            )
        )
        db.execute("UPDATE task_delivery SET enabled=0,retired=1 WHERE id=?", (route["id"],))
        route.update(
            id="gateway_meter_int",
            target_mappings=json.dumps(mapped, separators=(",", ":"), sort_keys=True),
        )
        db.execute(
            f"INSERT INTO task_delivery VALUES ({','.join('?' for _ in route)})",
            tuple(route.values()),
        )
    for protocol, device_id, g2_task, port, scenario in _G2:
        if _protocol(db, device_id) != protocol:
            raise ValueError(f"physical {device_id} does not have {protocol} protocol")
        if not _has_point(db, device_id, "active_power_setpoint"):
            raise ValueError(f"{device_id} has no physical active-power control point")
        if (
            db.execute(
                "SELECT 1 FROM task_gateway WHERE gateway_id=? AND listen_port=? " "AND id!=?",
                (_G1_SERVICE, port, f"gateway:gw-g1-wtg-{protocol}"),
            ).fetchone()
            is not None
        ):
            raise ValueError(f"G1 port {port} is already occupied")
        incoming = json.loads(json.dumps(control))
        incoming.pop("simulation", None)
        incoming["mappings"] = [
            {
                "variable_id": "ctrlActPow",
                "target_device_id": device_id,
                "target_point_id": "active_power_setpoint",
                "value_scale": 1000.0,
            }
        ]
        gateway_task_id = f"gateway:gw-g1-wtg-{protocol}"
        inlet_device = _clone_modbus_interface(
            db, physical_template, protocol, str(source["listen_host"]), port
        )
        _put_gateway(
            db,
            name=gateway_task_id,
            interface_device=inlet_device,
            host=str(source["listen_host"]),
            port=port,
            control=incoming,
        )
        if feedback_points is not None:
            source_point = feedback_points.get(protocol)
            if not source_point:
                raise ValueError(f"missing explicit {protocol} physical feedback point")
            _clone_feedback_delivery(
                db,
                protocol=protocol,
                device_id=device_id,
                source_point=source_point,
                gateway_task_id=gateway_task_id,
            )
        g2 = _row(db, "SELECT * FROM task_gateway WHERE id=?", g2_task)
        if g2["device_id"] != device_id or g2["gateway_id"] != "gateway-g2":
            raise ValueError("G2 task does not own its physical device")
        outbound = json.loads(g2["control"])
        outbound["enabled"] = True
        outbound["target"] = control["target"]
        outbound["mappings"] = [
            {
                "variable_id": "active_power_setpoint",
                "target_point_id": "active_power_setpoint",
            }
        ]
        simulation = json.loads(json.dumps(control.get("simulation")))
        if not isinstance(simulation, dict):
            if not generator_token_env:
                raise ValueError("G2 simulation token reference is required")
            simulation = {"token_env": generator_token_env}
        simulation["endpoint"] = authoritative_generator
        simulation["scenario_id"] = scenario
        outbound["simulation"] = simulation
        if not g2["enabled"] or json.loads(g2["control"]) != outbound:
            db.execute(
                "UPDATE task_gateway SET control=?, enabled=1 WHERE id=?",
                (json.dumps(outbound, separators=(",", ":"), sort_keys=True), g2_task),
            )
        _put_commander(db, device_id=device_id)
    modbus_task = "gateway-sim:gw-wtg-sim01"
    existing = db.execute(
        "SELECT control,enabled FROM task_gateway "
        "WHERE id=? AND gateway_id='gateway-g2' AND device_id='WTG_SIM01'",
        (modbus_task,),
    ).fetchone()
    if existing is None:
        raise ValueError("physical Modbus Gateway G2 task is missing")
    modbus_control = json.loads(existing["control"])
    configured_sim = modbus_control.get("simulation")
    if not isinstance(configured_sim, dict):
        raise ValueError("Modbus G2 simulation binding is required")
    configured_sim["endpoint"] = authoritative_generator
    if modbus_control != json.loads(existing["control"]):
        db.execute(
            "UPDATE task_gateway SET control=? WHERE id=?",
            (json.dumps(modbus_control, separators=(",", ":"), sort_keys=True), modbus_task),
        )
    if db.execute("SELECT 1 FROM sqlite_schema WHERE name='delivery_catalog'").fetchone():
        from configuration_service.infrastructure.persistence.delivery_catalog import catalog

        catalog(db, register=True)
    if db.execute("PRAGMA foreign_key_check").fetchall():
        raise ValueError("E2E control configuration has invalid foreign keys")
    if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        raise ValueError("E2E control configuration failed SQLite integrity check")


def rewrite_int_draft(draft: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str]]:
    """同步三个真实协议段的 G1 Task 身份与各自物理反馈测点。"""
    if draft.get("isolated") is not True:
        raise ValueError("only isolated INT drafts may be modified")
    result = json.loads(json.dumps(draft))
    segments = result.get("segments")
    control = segments.get("XMOD-TC-004-01") if isinstance(segments, dict) else None
    variants = control.get("protocols") if isinstance(control, dict) else None
    if not isinstance(variants, dict) or not {"modbus", "iec104", "ads"} <= set(variants):
        raise ValueError("control draft must contain all three real PLC protocol segments")
    devices = {"modbus": "WTG_SIM01", "iec104": "WTG_I104_SIM", "ads": "WTG_ADS_SIM"}
    feedback: dict[str, str] = {}
    for protocol, device_id in devices.items():
        variant = variants[protocol]
        generator = variant.get("generator") if isinstance(variant, dict) else None
        ingress = variant.get("gateway_g1") if isinstance(variant, dict) else None
        if (
            not isinstance(generator, dict)
            or not isinstance(ingress, dict)
            or generator.get("device_id") != device_id
            or variant.get("source_device_id") != device_id
            or variant.get("protocol") != protocol
        ):
            raise ValueError(f"control draft {protocol} physical device identity is invalid")
        ingress["gateway_id"] = (
            _G1_TEMPLATE if protocol == "modbus" else f"gateway:gw-g1-wtg-{protocol}"
        )
        if protocol != "modbus":
            point = variant.get("source_point_id")
            if not isinstance(point, str) or not point.strip():
                raise ValueError(f"control draft {protocol} has no source feedback point")
            feedback[protocol] = point
    return result, feedback


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--isolated-db", type=Path, required=True)
    parser.add_argument("--generator-endpoint")
    parser.add_argument("--generator-token-env")
    parser.add_argument("--iec104-feedback-point")
    parser.add_argument("--ads-feedback-point")
    parser.add_argument("--int-draft", type=Path)
    parser.add_argument("--output-draft", type=Path)
    args = parser.parse_args()
    if (args.int_draft is None) != (args.output_draft is None):
        raise ValueError("--int-draft and --output-draft must be supplied together")
    updated_draft: dict[str, Any] | None = None
    if args.int_draft is not None:
        if not args.int_draft.is_file() or args.int_draft.is_symlink():
            raise ValueError("INT input draft must be a regular file")
        if args.output_draft.exists() or args.output_draft.is_symlink():
            raise FileExistsError("refusing to overwrite a previous signed/draft manifest")
        if not args.output_draft.parent.resolve().is_relative_to(Path("/tmp")):
            raise ValueError("INT output draft must stay inside isolated /tmp")
        updated_draft, feedback = rewrite_int_draft(
            json.loads(args.int_draft.read_text(encoding="utf-8"))
        )
        if args.iec104_feedback_point not in (
            None,
            feedback["iec104"],
        ) or args.ads_feedback_point not in (None, feedback["ads"]):
            raise ValueError("explicit feedback points disagree with the INT draft")
    else:
        if not args.iec104_feedback_point or not args.ads_feedback_point:
            raise ValueError("both physical feedback points are required")
        feedback = {
            "iec104": args.iec104_feedback_point,
            "ads": args.ads_feedback_point,
        }
    path = args.isolated_db
    if path.is_symlink() or not path.is_file():
        raise ValueError("isolated SQLite must be an existing regular file")
    resolved = path.resolve(strict=True)
    if not resolved.is_relative_to(Path("/tmp")):
        raise ValueError("control supply may only update a test-owned /tmp SQLite copy")
    with sqlite3.connect(resolved) as db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE")
        try:
            provision(
                db,
                generator_endpoint=args.generator_endpoint,
                generator_token_env=args.generator_token_env,
                feedback_points=feedback,
            )
            db.commit()
        except BaseException:
            db.rollback()
            raise
    if updated_draft is not None and args.output_draft is not None:
        with args.output_draft.open("x", encoding="utf-8") as output:
            output.write(json.dumps(updated_draft, ensure_ascii=False, indent=2) + "\n")
    print(f"ISOLATED_CONTROL_WIRING_READY={resolved}")


if __name__ == "__main__":
    main()
