"""风场复制先分配主键，再按外键和消息字段重写引用。"""

import json
import secrets
import sqlite3
from typing import Any

from web_server.domain.exceptions import Reason, require
from web_server.infrastructure.adapters.outbound.config_codec import remap_binary
from web_server.infrastructure.persistence.workspace import insert

OWNERS = {
    "dev_group": ("farm_id", "dev_farm"),
    "inst_device": ("farm_id", "dev_farm"),
    "inst_dev_ext_ads": ("device_id", "inst_device"),
    "inst_dev_ext_iec104": ("device_id", "inst_device"),
    "inst_dev_ext_modbus": ("device_id", "inst_device"),
    "inst_server_farm": ("farm_id", "dev_farm"),
    "serv_storage_farm": ("farm_id", "dev_farm"),
    **{
        "serv_" + k: ("farm_id", "dev_farm")
        for k in (
            "collector",
            "commander",
            "gateway",
            "sink",
            "data_generator",
            "energy_manager",
            "energy_evaluator",
            "evaluation_basis",
            "domain_policy",
        )
    },
    **{
        "serv_energy_manager_" + k: ("service_id", "serv_energy_manager")
        for k in ("device", "mode", "point", "policy")
    },
    "serv_energy_trial": ("service_id", "serv_energy_manager"),
    "serv_evaluation_rule": ("basis_id", "serv_evaluation_basis"),
    "task_gateway": ("gateway_id", "serv_gateway"),
    "task_commander": ("commander_id", "serv_commander"),
    "task_collector": ("collector_id", "serv_collector"),
    "task_delivery": ("sink_service_id", "serv_sink"),
    "task_data_generator": ("generator_id", "serv_data_generator"),
    "task_evaluation": ("service_id", "serv_energy_evaluator"),
}


def remap_routes(table: str, row: dict[str, Any], ids: dict[str, Any]) -> None:
    if table == "task_data_generator":
        scenario = json.loads(row["scenario"])
        if "scenario_id" in scenario:
            scenario["scenario_id"] = row["id"]
        for device in scenario.get("devices", []):
            device["device_id"] = ids["inst_device"][device["device_id"]]
        for route in scenario.get("gateways", []):
            route["gateway_id"] = ids["task_gateway"][route["gateway_id"]]
            route.pop("endpoint", None)
        row["scenario"] = json.dumps(scenario, ensure_ascii=False, allow_nan=False)
    elif table == "task_delivery" and row.get("target_mappings"):
        mappings = json.loads(row["target_mappings"])
        for item in mappings:
            item["source_device_id"] = ids["inst_device"][item["source_device_id"]]
        row["target_mappings"] = json.dumps(mappings, ensure_ascii=False, allow_nan=False)


def copy_farm(db: sqlite3.Connection, source: str, dest: str) -> None:
    ids = {"dev_farm": {source: dest}}
    selected: dict[str, Any] = {}
    for table, (owner, parent) in OWNERS.items():
        ids[table] = {}
        selected[table] = []
        for record in db.execute(f"SELECT * FROM {table}"):
            row = dict(record)
            if row[owner] not in ids[parent] or row.get("kind") == "binding":
                continue
            key = "group" if table == "dev_group" else "id"
            if key in row:
                ids[table][row[key]] = secrets.token_hex(16)
            selected[table].append(row)
    # gateway_id 指向网关任务，扩展表没有声明这条外键。其他出口仍复用共享实例。
    gateway_sinks: dict[str, str] = {}
    for ext in db.execute("SELECT * FROM inst_sink_ext_gateway"):
        task = ext["gateway_id"]
        if task not in ids["task_gateway"]:
            continue
        old = ext["sink_id"]
        sink = db.execute(
            "SELECT * FROM inst_sink WHERE id=? AND target_type='gateway'", (old,)
        ).fetchone()
        require(sink, Reason.CONFLICT, "网关出口配置不完整")
        new = secrets.token_hex(16)
        gateway_sinks[old] = new
        insert(db, "inst_sink", dict(sink, id=new, enabled=0))
        insert(
            db,
            "inst_sink_ext_gateway",
            dict(ext, sink_id=new, gateway_id=ids["task_gateway"][task]),
        )
        db.execute(
            "INSERT INTO inst_dependency(infrastructure_id,sink_id) "
            "SELECT infrastructure_id,? FROM inst_dependency WHERE sink_id=?",
            (new, old),
        )
    for table, rows in selected.items():
        links = {
            fk[3]: fk[2]
            for fk in db.execute(f"PRAGMA foreign_key_list({table})")
            if fk[2] in ids and fk[4] in {"id", "group"}
        }
        links[OWNERS[table][0]] = OWNERS[table][1]
        links["group" if table == "dev_group" else "id"] = table
        links["device_group"] = "dev_group"
        for row in rows:
            for column, parent in links.items():
                if row.get(column) is not None:
                    require(row[column] in ids[parent], Reason.CONFLICT, "复制存在跨场或悬空引用")
                    row[column] = ids[parent][row[column]]
            if "enabled" in row:
                row["enabled"] = 0
            if table == "task_delivery" and row["sink_id"] in gateway_sinks:
                row["sink_id"] = gateway_sinks[row["sink_id"]]
            remap_routes(table, row, ids)
            remap_binary(table, row, ids)
            insert(db, table, row)
    for old, new in ids["serv_commander"].items():
        db.execute(
            "INSERT INTO inst_dependency(infrastructure_id,commander_id) "
            "SELECT infrastructure_id,? FROM inst_dependency WHERE commander_id=?",
            (new, old),
        )
