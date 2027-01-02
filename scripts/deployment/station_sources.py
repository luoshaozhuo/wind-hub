"""独立工业装置的协议端点及采集归属。"""

from __future__ import annotations

import sqlite3
from typing import Any

GRID = "GRID_SIM01"
SOURCES = {"AGC01": "iec104", "AVC01": "iec104", "SUB01": "iec104", "FAST01": "modbus"}


def owner(key: str) -> str:
    """同机快速控制功能共享一个采集任务。"""
    return {
        "agc": "AGC01",
        "avc": "AVC01",
        "central": "SUB01",
        "storage": "SUB01",
        "pfr": "FAST01",
        "pvr": "FAST01",
        "inr": "FAST01",
    }.get(key.partition("_")[0], GRID)


def group(device: str) -> str:
    return "station_" + device.lower() if device in SOURCES else "grid_sim"


def split_sources(
    db: sqlite3.Connection,
    scene: dict[str, Any],
    models: dict[str, Any],
    *,
    ads_substation: bool = False,
) -> None:
    """从调度时序生成独立装置，保留原并网点的物理模型。"""
    grid = next(x for x in scene["devices"] if x["device_id"] == GRID)
    route = next(x for x in scene["gateways"] if x["device_id"] == GRID)
    db.execute("UPDATE inst_device SET name='并网点测量' WHERE id=?", (GRID,))
    for index, (device, protocol) in enumerate(SOURCES.items(), 1):
        if ads_substation and device == "SUB01":
            protocol = "ads"
        model = group(device)
        table = protocol + "_" + model
        gateway = "gateway-sim:" + device.lower()
        port = 48898 if protocol == "ads" else 15700 + index
        db.execute("INSERT INTO pt_set VALUES(?,?,?)", (model, model, device))
        db.execute("INSERT INTO pt_table VALUES(?,?,?)", (table, protocol, device))
        db.execute(
            "INSERT INTO dev_model VALUES(?,?,?,?,?)",
            (model, model, device[:-2].lower(), table, device),
        )
        db.execute(
            "INSERT INTO inst_device VALUES(?,?,?,'simulation',?,'192.168.40.10',?,1,?)",
            (device, device, model, protocol, 851 if protocol == "ads" else port, device),
        )
        db.execute("INSERT INTO dev_group_member VALUES('simulation','simulation',?)", (device,))
        if protocol == "ads":
            db.execute(
                "INSERT INTO inst_dev_ext_ads VALUES(?,'192.168.40.10.1.1','3',0,NULL,NULL)",
                (device,),
            )
            for dtype, width, label in (("bool", 1, "BOOL"), ("float32", 4, "REAL")):
                db.execute(
                    "INSERT OR IGNORE INTO meta_protocol_datatype VALUES('ads',?,?,?)",
                    (dtype, width, label),
                )
        elif protocol == "modbus":
            db.execute(
                "INSERT INTO inst_dev_ext_modbus VALUES(?,1,'little_endian',8,32)", (device,)
            )
        else:
            db.execute(
                "INSERT INTO inst_dev_ext_iec104 VALUES(?,12,8,30000,15000,10000,20000)", (device,)
            )
        db.execute(
            "INSERT INTO task_gateway SELECT ?,'gateway-g2',?,listen_host,?,control,1,? "
            "FROM task_gateway WHERE device_id=? AND gateway_id='gateway-g2'",
            (gateway, device, port, device, GRID),
        )
        points = [x for x in grid["points"] if owner(x["point_id"]) == device]
        if not points:
            raise ValueError("empty station source " + device)
        mapping = {}
        for item in points:
            key = item["point_id"]
            mapping[key] = route["variable_mapping"].pop(key)
            grid["points"].remove(item)
            reg, addr, width, slave = db.execute(
                "SELECT register_type,address,count,slave_id FROM "
                "pt_point_ext_modbus WHERE point_name=? AND point_set_id='grid_sim'",
                (key,),
            ).fetchone()
            db.execute(
                "INSERT INTO pt_point SELECT name,?,?,raw_dtype,business_point_name,"
                "raw_unit,scale,offset,description FROM pt_point "
                "WHERE name=? AND set_id='grid_sim'",
                (model, protocol, key),
            )
            if protocol == "ads":
                db.execute(
                    "INSERT INTO pt_point_ext_ads VALUES(?,?,?,NULL,NULL)",
                    (key, model, "MAIN." + key),
                )
            elif protocol == "modbus":
                db.execute(
                    "INSERT INTO pt_point_ext_modbus VALUES(?,?,?,?,?,?)",
                    (key, model, reg, addr, width, slave),
                )
            else:
                flag = reg == "discrete_input"
                db.execute(
                    "INSERT INTO pt_point_ext_iec104 VALUES(?,?,1,?,?,NULL,NULL)",
                    (
                        key,
                        model,
                        (1000 if flag else 4000) + addr,
                        "M_SP_NA_1" if flag else "M_ME_NC_1",
                    ),
                )
            db.execute("INSERT INTO pt_member VALUES(?,?,?)", (table, key, model))
            db.execute("INSERT INTO pt_point_group VALUES(?,?,'all')", (key, model))
            db.execute("INSERT INTO pt_point_group VALUES(?,?,'acquisition')", (key, model))
            for relation in ("pt_member", "pt_point_group", "pt_point_ext_modbus"):
                db.execute(
                    f"DELETE FROM {relation} WHERE point_name=? AND point_set_id='grid_sim'", (key,)
                )
            db.execute("DELETE FROM pt_point WHERE name=? AND set_id='grid_sim'", (key,))
        models[model] = {"kind": "physical", "device_kind": "dispatch", "parameters": {}}
        scene["devices"].append({"device_id": device, "model_ref": model, "points": points})
        scene["gateways"].append(
            {"device_id": device, "gateway_id": gateway, "variable_mapping": mapping}
        )
