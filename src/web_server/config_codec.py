"""配置快照解包、测点身份和工作库二进制字段转换边界。"""

import sqlite3
from collections.abc import Iterator
from typing import Any

from contracts.configuration_pb2 import RuntimeDevice, SinkRuntimeConfig
from contracts.energy_evaluator_config_pb2 import (
    EnergyEvaluatorServiceConfig as EnergyEvaluatorServiceConfig,
)
from contracts.energy_manager_config_pb2 import EnergyManagerRuntimeConfig

from .rpc import call, instance_info
from .store import require


def sink_snapshot(db: sqlite3.Connection, devices: list[sqlite3.Row]) -> SinkRuntimeConfig:
    from configuration_service.runtime_tables import point_tables

    runtime = SinkRuntimeConfig()
    point_tables(db, devices, runtime.point_tables)
    return runtime


def device_identity(db: sqlite3.Connection, row: sqlite3.Row, table: Any) -> str:
    from configuration_service.sqlite_repository import _device
    from core.configuration.semantic_identity import device_config_identity

    runtime = RuntimeDevice()
    _device(db, row, runtime)
    return device_config_identity(runtime, table)


def effective(target: dict[str, Any], farm: str) -> tuple[EnergyManagerRuntimeConfig, str, str]:
    info = instance_info(target)
    config = call(target, "GetConfig", common=True)
    model = EnergyManagerRuntimeConfig()
    require(
        config.applied_config.Unpack(model)
        and model.farm_id == farm
        and model.service_id == target["id"]
        and config.config_hash,
        412,
        "无有效控制快照",
    )
    return model, config.config_hash, info.runtime_instance_id


def evaluation_config(
    target: dict[str, Any], farm_id: str
) -> tuple[dict[str, Any], EnergyEvaluatorServiceConfig, str]:
    applied = call(target, "GetConfig", common=True)
    config = EnergyEvaluatorServiceConfig()
    require(
        applied.applied_config.Unpack(config)
        and config.farm_id == farm_id
        and config.service_id == target["id"]
        and applied.config_hash,
        412,
        "评价配置范围不匹配",
    )
    return target, config, applied.config_hash


def rewrite(message: Any, ids: dict[str, Any]) -> None:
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


def remap_binary(table: str, row: dict[str, Any], ids: dict[str, Any]) -> None:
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


EXTRA = {
    "basis": ("serv_evaluation_basis", "BasisOptions", ("document_key", "version")),
    "rule": ("serv_evaluation_rule", "RuleOptions", ("basis_id", "clause_id", "algorithm_id")),
    "evaluator": (
        "serv_energy_evaluator",
        "ServiceOptions",
        ("configuration_id", "hostname", "bind_host", "port"),
    ),
    "evaluation": (
        "task_evaluation",
        "TaskOptions",
        ("service_id", "rule_id", "kafka_delivery_id", "start_on_boot"),
    ),
}


def evaluation_items(db: sqlite3.Connection, farm: str) -> Iterator[dict[str, Any]]:
    from google.protobuf.json_format import MessageToDict

    from contracts import energy_evaluator_config_pb2 as ee

    for kind, (table, model, fields) in EXTRA.items():
        scope = {
            "rule": "basis_id IN (SELECT id FROM serv_evaluation_basis WHERE farm_id=?)",
            "evaluation": "service_id IN (SELECT id FROM serv_energy_evaluator WHERE farm_id=?)",
        }
        for record in db.execute(
            f"SELECT * FROM {table} WHERE " + scope.get(kind, "farm_id=?"), (farm,)
        ):
            row = dict(record)
            spec = MessageToDict(
                getattr(ee, model).FromString(row["options"]), preserving_proto_field_name=True
            )
            for name in fields:
                spec[name] = bool(row[name]) if name == "start_on_boot" else row[name]
            yield {
                "id": row["id"],
                "farm_id": farm,
                "object_id": farm,
                "kind": kind,
                "scope": "farm",
                "name": row.get("document_key")
                or row.get("clause_id")
                or row.get("hostname")
                or row["id"],
                "revision": 1,
                "enabled": bool(row.get("enabled")),
                "inputs": [],
                "spec": spec,
                "from_ms": row.get("effective_from_ms", 0),
                "to_ms": row.get("effective_to_ms"),
            }


def policy_row(data: dict[str, Any]) -> dict[str, Any]:
    from google.protobuf.json_format import ParseDict

    from contracts import configuration_pb2
    from contracts import energy_evaluator_config_pb2 as ee

    meta = dict(data)
    kind = meta["kind"]
    spec = dict(meta.pop("spec"))
    if kind not in EXTRA:
        value = ParseDict({**meta, kind + "_spec": spec}, configuration_pb2.DomainPolicy())
        meta.pop("inputs", None)
        return dict(
            meta, to_ms=data.get("to_ms"), payload=value.SerializeToString(deterministic=True)
        )
    _, model, fields = EXTRA[kind]
    row = {name: spec.pop(name) for name in fields}
    if kind in ("basis", "evaluator"):
        row["farm_id"] = data["farm_id"]
    if kind == "basis":
        row.update(effective_from_ms=data["from_ms"], effective_to_ms=data.get("to_ms"))
    if kind in ("evaluation", "evaluator"):
        row["enabled"] = data["enabled"]
    value = ParseDict(spec, getattr(ee, model)())
    return dict(row, id=data["id"], options=value.SerializeToString(deterministic=True))
