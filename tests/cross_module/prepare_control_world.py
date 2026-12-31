"""为真实发行库迁移后的隔离副本建立三协议 PLC/DG 测试世界。

测试供给不包含真实 DCEMS 或控制结果替身；所有写入仅作用于传入 SQLite
事务，调用方负责提交或回滚，正式 release Seed 保持只读。
"""

from __future__ import annotations

import json
import sqlite3


def supply_control_world(db: sqlite3.Connection, *, gateway_ip: str = "192.168.40.10") -> None:
    """准备独立 G2/ADS/IEC104 Twin、local 模式 DG Task 和完整测点集合。"""
    db.row_factory = sqlite3.Row
    # FIND-B residual workaround (established pattern): the schema enforces ADS
    # dtype spellings via meta_protocol_datatype while the G2/collector ADS codecs
    # accept only canonical names; a copy-local alias row keeps both consistent.
    if (
        db.execute(
            "SELECT 1 FROM meta_protocol_datatype WHERE protocol='ads' AND raw_dtype='float32'"
        ).fetchone()
        is None
    ):
        db.execute(
            "INSERT INTO meta_protocol_datatype (protocol, raw_dtype, size, description) "
            "VALUES ('ads','float32',4,'canonical float32 alias for ADS REAL (INT test supply)')"
        )

    base = db.execute(
        "SELECT scenario, model_parameters FROM task_data_generator "
        "WHERE id='data-generator-sim:wind-plant-physical'"
    ).fetchone()
    assert base is not None, "release DG base task missing"
    base_scenario = json.loads(base["scenario"])
    model_parameters = json.loads(base["model_parameters"])
    local_model = json.loads(json.dumps(model_parameters["models"]["wtg_sim_physical"]))
    local_model["controller_mode"] = "local"
    model_parameters["models"]["wtg_sim_local"] = local_model
    model_parameters_json = json.dumps(model_parameters, ensure_ascii=False, separators=(",", ":"))
    if not any(item["device_id"] == "WTG_SIM01" for item in base_scenario["devices"]):
        raise ValueError("WTG_SIM01 is missing from the source Generator scenario")

    # The D10 release task keeps its PPC-mode plant-controller world untouched.
    # TC-004 needs a dedicated local-mode (constant-demand) turbine scenario per
    # fixture contract ("wind-plant-modbus"), because a PPC-owned setpoint rejects
    # direct input ("PPC owns this device setpoint"). The base G1/G2 modbus controls
    # rebind to it; provision() preserves the base simulation dict.
    db.execute(
        "INSERT INTO task_data_generator (id,generator_id,scenario,model_parameters,"
        "enabled,description) VALUES ('wind-plant-modbus','data-generator',?,? ,1,"
        "'INT test supply TC-004 local-mode modbus scenario')",
        (
            json.dumps(
                {
                    "description": "INT isolated TC-004 supply for WTG_SIM01 (local mode)",
                    "source": base_scenario["source"],
                    "weather": base_scenario["weather"],
                    "devices": [
                        {
                            "device_id": "WTG_SIM01",
                            "weather_ref": "site-a",
                            "model_ref": "wtg_sim_local",
                            "points": [
                                {
                                    "point_id": "sim_active_power__wtg_sim",
                                    "variable_id": "active_power",
                                },
                                {
                                    "point_id": "sim_active_power_setpoint__wtg_sim",
                                    "variable_id": "active_power_setpoint",
                                },
                            ],
                        }
                    ],
                    "gateways": [
                        {
                            "device_id": "WTG_SIM01",
                            "gateway_id": "gateway-sim:gw-wtg-sim01",
                            "variable_mapping": {
                                "sim_active_power__wtg_sim": "sim_active_power__wtg_sim",
                                "sim_active_power_setpoint__wtg_sim": (
                                    "sim_active_power_setpoint__wtg_sim"
                                ),
                            },
                        }
                    ],
                    "version": "1.0.0",
                },
                ensure_ascii=False,
                separators=(",", ":"),
            ),
            model_parameters_json,
        ),
    )
    for task_id in ("gateway:gw-g1-wtg", "gateway-sim:gw-wtg-sim01"):
        row = db.execute("SELECT control FROM task_gateway WHERE id=?", (task_id,)).fetchone()
        assert row is not None, task_id
        control = json.loads(row[0])
        sim = control.setdefault("simulation", {})
        sim["scenario_id"] = "wind-plant-modbus"
        # Endpoint is pinned later by provision() from serv_data_generator.
        db.execute(
            "UPDATE task_gateway SET control=? WHERE id=?",
            (json.dumps(control, separators=(",", ":"), sort_keys=True), task_id),
        )

    # --- twin point sets (float32 / watt; w_to_kw feedback contract requires W) ---
    # ADS keeps canonical float32 spellings (codec vocabulary) and symbol
    # addressing; IEC104 uses M_ME_NC_1/C_SE_NC_1 command semantics. Each twin gets
    # its OWN business points so no release int32/kilowatt business identity can
    # shadow the twin's type contract.
    for prefix, protocol, table, model, ext_kind in (
        ("ads", "ads", "int_ads_twin", "wtg_ads_twin", "ads"),
        ("i104", "iec104", "int_i104_twin", "wtg_i104_twin", "iec104"),
    ):
        db.execute(
            "INSERT INTO pt_set (id,name,description) VALUES (?,?,?)",
            (table, table, "INT test supply PLC twin"),
        )
        db.execute(
            "INSERT INTO pt_table (name,protocol,description) VALUES (?,?,?)",
            (table, protocol, "INT test supply PLC twin table"),
        )
        db.execute(
            "INSERT INTO dev_model (id,name,device_type,point_table_name,description) "
            "VALUES (?,?, 'turbine', ?, 'INT test supply WTG twin')",
            (model, model, table),
        )
        for name, ioa, ctype in (
            ("active_power", 1001, "M_ME_NC_1"),
            ("active_power_setpoint", 2001, "C_SE_NC_1"),
        ):
            business = f"{prefix}_{name}"
            db.execute(
                "INSERT INTO pt_business_point (name,dtype,unit,description) VALUES (?,?,?,?)",
                (business, "float32", "watt", "INT test supply twin point"),
            )
            db.execute(
                "INSERT INTO pt_point (name,set_id,protocol,raw_dtype,business_point_name,"
                "raw_unit,scale,offset,description) VALUES (?,?,?, 'float32', ?, 'watt', 1, 0, "
                "'INT test supply twin point')",
                (name, table, protocol, business),
            )
            if ext_kind == "ads":
                db.execute(
                    "INSERT INTO pt_point_ext_ads (point_name,point_set_id,symbol,"
                    "index_group,index_offset) VALUES (?,?,?,NULL,NULL)",
                    (name, table, name),
                )
            else:
                db.execute(
                    "INSERT INTO pt_point_ext_iec104 (point_name,point_set_id,ca,ioa,type,"
                    "command_mode,confirmation) VALUES (?,?,1,?,?,?,?)",
                    (
                        name,
                        table,
                        ioa,
                        ctype,
                        "select_execute" if name.endswith("setpoint") else None,
                        "act_term" if name.endswith("setpoint") else None,
                    ),
                )
            db.execute(
                'INSERT INTO pt_point_group (point_name,point_set_id,"group") VALUES (?,?,?)',
                (name, table, "all"),
            )
            if ext_kind == "ads" or not ctype.startswith("C_"):
                db.execute("INSERT INTO pt_point_group VALUES (?,?,'acquisition')", (name, table))
            db.execute(
                "INSERT INTO pt_member (table_name,point_name,point_set_id) VALUES (?,?,?)",
                (table, name, table),
            )

    # --- physical PLC twin devices ---
    for dev_id, model_id, proto, port in (
        ("WTG_I104_SIM", "wtg_i104_twin", "iec104", 2404),
        ("WTG_ADS_SIM", "wtg_ads_twin", "ads", 48898),
    ):
        db.execute(
            "INSERT INTO inst_device (id,name,model_id,farm_id,protocol,ip,port,"
            "enabled,description) VALUES (?,?,?,'simulation',?,?,?,1,"
            "'INT test supply physical PLC twin')",
            (dev_id, dev_id, model_id, proto, gateway_ip, port),
        )
        db.execute("INSERT INTO dev_group_member VALUES ('simulation','simulation',?)", (dev_id,))
    db.execute("INSERT INTO inst_dev_ext_iec104 (device_id) VALUES ('WTG_I104_SIM')")
    db.execute(
        "INSERT INTO inst_dev_ext_ads (device_id,target_net_id,twincat_version) "
        "VALUES ('WTG_ADS_SIM','127.0.0.1.1.5','2')"
    )

    # --- G2 tasks (provision() rewrites their control) ---
    for task_id, dev_id, port in (
        ("gateway-sim:gw-wtg-i104", "WTG_I104_SIM", 2404),
        ("gateway-sim:gw-wtg-ads", "WTG_ADS_SIM", 48898),
    ):
        db.execute(
            "INSERT INTO task_gateway (id,gateway_id,device_id,listen_host,listen_port,"
            "control,enabled,description) VALUES (?, 'gateway-g2', ?, ?, ?, ?, 1, "
            "'INT test supply G2 execution task')",
            (
                task_id,
                dev_id,
                gateway_ip,
                port,
                json.dumps({"enabled": False, "target": {"kind": "none"}, "mappings": []}),
            ),
        )

    # --- DG scenarios (IDs match provision()'s simulation scenario contract) ---
    def scenario(dev_id: str, gw_id: str) -> str:
        points = [
            {"point_id": "active_power", "variable_id": "active_power"},
            {"point_id": "active_power_setpoint", "variable_id": "active_power_setpoint"},
        ]
        return json.dumps(
            {
                "description": f"INT isolated TC-004 supply for {dev_id}",
                "source": base_scenario["source"],
                "weather": base_scenario["weather"],
                "devices": [
                    {
                        "device_id": dev_id,
                        "weather_ref": "site-a",
                        "model_ref": "wtg_sim_local",
                        "points": points,
                    }
                ],
                "gateways": [
                    {
                        "device_id": dev_id,
                        "gateway_id": gw_id,
                        "variable_mapping": {
                            "active_power": "active_power",
                            "active_power_setpoint": "active_power_setpoint",
                        },
                    }
                ],
                "version": "1.0.0",
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )

    for task_id, dev_id, gw_id in (
        ("wind-plant-iec104", "WTG_I104_SIM", "gateway-sim:gw-wtg-i104"),
        ("wind-plant-ads", "WTG_ADS_SIM", "gateway-sim:gw-wtg-ads"),
    ):
        db.execute(
            "INSERT INTO task_data_generator (id,generator_id,scenario,model_parameters,"
            "enabled,description) VALUES (?, 'data-generator', ?, ?, 1, "
            "'INT test supply TC-004 scenario')",
            (task_id, scenario(dev_id, gw_id), model_parameters_json),
        )

    if db.execute("PRAGMA foreign_key_check").fetchall():
        raise ValueError("isolated real PLC world has foreign-key violations")
    if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        raise ValueError("isolated real PLC world failed integrity_check")
    from tests.support.simulation_tasks import publish_simulation

    publish_simulation(db)
