"""风场复制先分配主键，再按外键和消息字段重写引用。"""

import json
import secrets
import sqlite3

from .project import insert
from .store import require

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


def rewrite(message, ids: dict) -> None:
    references = dict.fromkeys(
        "inputs condition_id children recording_id maintenance_role roles conditions output_role "
        "feedback_role interlock_id permit_role resource_id".split(),
        "serv_domain_policy",
    )
    references.update(
        device_id="inst_device",
        device_ids="inst_device",
        target_ids="inst_device",
        farm_id="dev_farm",
        delivery_id="task_delivery",
        command_task_id="task_commander",
        plan_id="serv_energy_trial",
        energy_manager_id="serv_energy_manager",
    )
    if message.DESCRIPTOR.name == "TaskOptions":
        references["target_ids"] = {
            "device": "inst_device",
            "farm": "dev_farm",
            "group": "dev_group",
        }[message.target_scope]
    for field, value in message.ListFields():
        name = field.name
        if field.message_type:
            for child in value if field.is_repeated else [value]:
                rewrite(child, ids)
        elif name in references:
            links = ids[references[name]]
            if field.is_repeated:
                value[:] = [links.get(key, key) for key in value]
            else:
                setattr(message, name, links.get(value, value))


def remap_binary(table: str, row: dict, ids: dict) -> None:
    from configuration_service.evaluation_runtime import decode_options
    from contracts import configuration_pb2 as config
    from contracts import energy_evaluator_config_pb2 as ee
    from contracts import energy_manager_config_pb2 as em

    models = {
        "serv_energy_manager": em.EnergyStartupControlPolicy,
        "serv_energy_manager_mode": em.EnergyControlModeOptions,
        "serv_energy_manager_device": em.EnergyDeviceBinding,
        "serv_energy_manager_point": em.EnergyPointBinding,
        "serv_energy_manager_policy": em.EnergyAllocationPolicyOptions,
        "serv_energy_trial": em.TrialPlan,
        "serv_energy_evaluator": ee.ServiceOptions,
        "serv_evaluation_basis": ee.BasisOptions,
        "serv_evaluation_rule": ee.RuleOptions,
        "task_evaluation": ee.TaskOptions,
        "serv_domain_policy": config.DomainPolicy,
    }
    if table not in models:
        return
    key = {"serv_domain_policy": "payload", "serv_energy_manager": "startup_control_policy"}.get(
        table, "options"
    )
    model = models[table]()
    decode_options(model, row[key])
    rewrite(model, ids)
    if table == "serv_domain_policy":
        model.id = row["id"]
        model.enabled = False
        if model.scope != "model":
            role = "dev_farm" if model.scope == "farm" else "inst_device"
            model.object_id = row["object_id"] = ids[role][model.object_id]
        if model.kind == "signal":
            for field in ("approved_digest", "reviewer_id", "reviewed_ms"):
                model.signal_spec.ClearField(field)
    elif table == "serv_energy_trial":
        model.enabled = False
    row[key] = model.SerializeToString(deterministic=True)


def remap_routes(table: str, row: dict, ids: dict) -> None:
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
    selected = {}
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
                    require(row[column] in ids[parent], 409, "复制存在跨场或悬空引用")
                    row[column] = ids[parent][row[column]]
            if "enabled" in row:
                row["enabled"] = 0
            remap_routes(table, row, ids)
            remap_binary(table, row, ids)
            insert(db, table, row)
    for old, new in ids["serv_commander"].items():
        db.execute(
            "INSERT INTO inst_dependency(infrastructure_id,commander_id) "
            "SELECT infrastructure_id,? FROM inst_dependency WHERE commander_id=?",
            (new, old),
        )
