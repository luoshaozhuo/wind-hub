"""配置快照解包、测点身份和工作库二进制字段转换边界。"""

import sqlite3
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

from contracts.configuration_pb2 import DomainPolicy, RuntimeDevice, SinkRuntimeConfig
from contracts.energy_evaluator_config_pb2 import (
    EnergyEvaluatorServiceConfig as _Evaluator,
)
from contracts.energy_manager_config_pb2 import EnergyManagerRuntimeConfig
from web_server.application.use_cases.approval import Approval
from web_server.domain.exceptions import Reason, require
from web_server.domain.services.monitoring import SignalRule, Source, StateRule
from web_server.infrastructure.adapters.outbound.rpc import call, instance_info, message
from web_server.infrastructure.persistence.workspace import evaluation_rows


def sink_snapshot(db: sqlite3.Connection, devices: list[sqlite3.Row]) -> SinkRuntimeConfig:
    from configuration_service.offline import point_tables

    runtime = SinkRuntimeConfig()
    point_tables(db, devices, runtime.point_tables)
    return runtime


def device_identity(db: sqlite3.Connection, row: sqlite3.Row, table: Any) -> str:
    from configuration_service.offline import populate_device
    from core.configuration.semantic_identity import device_config_identity

    runtime = RuntimeDevice()
    populate_device(db, row, runtime)
    return device_config_identity(runtime, table)


@dataclass(frozen=True, slots=True)
class ControlConfig:
    enabled: bool
    trial_plans: list[dict[str, Any]]
    device_ids: frozenset[str]


@dataclass(frozen=True, slots=True)
class EvaluationConfig:
    rules: list[dict[str, Any]]
    groups: dict[str, set[str]]
    tasks: list[dict[str, Any]]


def effective(target: dict[str, Any], farm: str) -> tuple[ControlConfig, str, str]:
    info = instance_info(target)
    config = call(target, "GetConfig", common=True)
    model = EnergyManagerRuntimeConfig()
    require(
        config.applied_config.Unpack(model)
        and model.farm_id == farm
        and model.service_id == target["id"]
        and config.config_hash,
        Reason.PRECONDITION,
        "无有效控制快照",
    )
    return (
        ControlConfig(
            model.enabled,
            [message(item) for item in model.trial_plans],
            frozenset(item.device_id for item in model.device_bindings),
        ),
        config.config_hash,
        info.runtime_instance_id,
    )


def evaluation_config(
    target: dict[str, Any], farm_id: str
) -> tuple[dict[str, Any], EvaluationConfig, str]:
    applied = call(target, "GetConfig", common=True)
    config = _Evaluator()
    require(
        applied.applied_config.Unpack(config)
        and config.farm_id == farm_id
        and config.service_id == target["id"]
        and applied.config_hash,
        Reason.PRECONDITION,
        "评价配置范围不匹配",
    )
    return target, project_evaluation(config, farm_id), applied.config_hash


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
    from configuration_service.offline import decode_options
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
        for record in evaluation_rows(db, farm, kind, table):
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


def condition_text(condition: Any) -> str:
    if condition.HasField("predicate"):
        predicate = condition.predicate
        threshold = predicate.threshold
        field = threshold.WhichOneof("value")
        require(field, Reason.INVALID_RECEIPT, "评价阈值缺少参数值")
        return (
            f"{predicate.variable} {predicate.comparison} "
            f"{getattr(threshold, field)} {threshold.unit}"
        ).strip()
    if condition.HasField("group"):
        separator = f" {condition.group.mode} "
        return "(" + separator.join(condition_text(term) for term in condition.group.terms) + ")"
    return ""


def project_evaluation(config: _Evaluator, farm_id: str) -> EvaluationConfig:
    bases = {basis.id: basis for basis in config.bases if basis.farm_id == farm_id}
    enabled = {task.rule_id for task in config.tasks if task.enabled}
    rows = []
    for rule in config.rules:
        require(rule.basis_id in bases, Reason.INVALID_RECEIPT)
        basis = bases[rule.basis_id]
        options = rule.options
        parameters = [
            f"{p.name}={getattr(p, field)} {p.unit}".strip()
            for p in options.parameters
            if (field := p.WhichOneof("value"))
        ]
        threshold = condition_text(options.thresholds) or "、".join(parameters) or "未设置"
        rows.append(
            {
                "id": rule.id,
                "basis_id": rule.basis_id,
                "clause_id": rule.clause_id,
                "algorithm_id": rule.algorithm_id,
                "options": {
                    "version": basis.version,
                    "category": basis.options.category,
                    "enabled": config.enabled and rule.id in enabled,
                    "threshold": threshold,
                    "unit": "",
                },
            }
        )
    groups: dict[str, set[str]] = {}
    for task in config.tasks:
        groups.setdefault(task.options.target_scope.upper(), set()).update(task.options.target_ids)
    return EvaluationConfig(
        rows,
        groups,
        [
            {
                "id": t.id,
                "level": t.options.target_scope.upper(),
                "targets": list(t.options.target_ids),
            }
            for t in config.tasks
            if t.enabled
        ],
    )


def policy_items(
    db: sqlite3.Connection, farm: str
) -> tuple[list[dict[str, Any]], dict[str, dict[str, object]]]:
    from google.protobuf.json_format import MessageToDict

    from configuration_service.offline import validate_policies

    evidence: dict[str, dict[str, object]] = {}
    items = []
    for key, policy in validate_policies(db, evidence=evidence).items():
        if policy.farm_id != farm:
            evidence.pop(key, None)
            continue
        row = MessageToDict(
            policy, preserving_proto_field_name=True, always_print_fields_with_no_presence=True
        )
        spec = policy.WhichOneof("spec")
        if spec is None:
            raise ValueError("策略缺少配置")
        row["spec"] = row.pop(spec)
        for name in ("from_ms", "to_ms", "revision"):
            if name in row:
                row[name] = int(row[name])
        items.append(row)

    return items, evidence


def approval_inputs(db: sqlite3.Connection) -> dict[str, tuple[bool, bytes]]:
    from configuration_service.offline import validate_policies

    return {
        key: (policy.enabled, policy.SerializeToString(deterministic=True))
        for key, policy in validate_policies(db).items()
    }


def approval_payload(raw: bytes, approval: Approval) -> bytes:
    policy = DomainPolicy.FromString(raw)
    policy.signal_spec.approved_digest = approval.digest
    policy.signal_spec.reviewer_id = approval.actor
    policy.signal_spec.reviewed_ms = approval.stamp
    return policy.SerializeToString(deterministic=True)


def state_rule(policy: DomainPolicy) -> StateRule:
    spec = policy.state_spec
    return StateRule(
        policy.scope,
        policy.object_id,
        policy.from_ms,
        tuple(spec.conditions),
        spec.logic,
        spec.priority,
        spec.axis,
        spec.state,
    )


def signal_rule(policy: DomainPolicy, active: dict[str, DomainPolicy]) -> SignalRule:
    spec = policy.signal_spec
    refs = (active[key].signal_spec for key in policy.inputs)
    return SignalRule(
        policy.id,
        policy.scope,
        policy.object_id,
        policy.from_ms,
        tuple(policy.inputs),
        spec.max_skew_ms,
        spec.operator,
        spec.unit,
        spec.role,
        tuple(Source(x.unit, x.role, x.approved_digest) for x in refs),
    )
