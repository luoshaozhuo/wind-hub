"""校验策略版本、引用图和直接测点的审核摘要，按服务筛选运行策略。"""

from __future__ import annotations

import hashlib
import math
import sqlite3
from copy import copy
from graphlib import CycleError, TopologicalSorter

from configuration_service.domain.services.changes import validate_publication
from configuration_service.infrastructure.persistence.evaluation_runtime import decode_options
from configuration_service.infrastructure.persistence.view_snapshot import _row
from contracts import configuration_pb2 as pb

_ADDRESS = {
    "ads": ("symbol", "index_group", "index_offset"),
    "modbus": ("register_type", "address", "count", "slave_id"),
    "iec104": ("ca", "ioa", "type_name", "type_code", "command_mode", "confirmation"),
}


def _end(p: pb.DomainPolicy) -> int:
    return p.to_ms if p.HasField("to_ms") else 2**63


def _read(row: sqlite3.Row) -> pb.DomainPolicy:
    p = pb.DomainPolicy()
    decode_options(p, row["payload"])
    if p.WhichOneof("spec") != p.kind + "_spec":
        raise ValueError("policy type mismatch")
    for name in (
        "id",
        "farm_id",
        "scope",
        "object_id",
        "kind",
        "name",
        "revision",
        "from_ms",
        "to_ms",
        "enabled",
    ):
        value = None if name == "to_ms" and not p.HasField("to_ms") else getattr(p, name)
        if row[name] != value:
            raise ValueError(f"policy column mismatch: {name}")
    if len(set(p.inputs)) != len(p.inputs):
        raise ValueError("duplicate policy input")
    return p


def _references(p: pb.DomainPolicy) -> dict[str, str]:
    refs = dict.fromkeys(p.inputs, "signal")
    if p.kind == "binding":
        refs[p.binding_spec.resource_id] = "resource"
    elif p.kind == "quality":
        refs.update(dict.fromkeys(p.quality_spec.roles, "signal"))
    elif p.kind == "operation":
        op = p.operation_spec
        refs.update(dict.fromkeys((op.output_role, op.feedback_role, op.permit_role), "signal"))
        refs[op.interlock_id] = "signal"
    elif p.kind == "recording":
        refs.update(dict.fromkeys(p.recording_spec.roles, "signal"))
    elif p.kind == "alarm":
        alarm = p.alarm_spec
        refs.update(dict.fromkeys(alarm.children, "alarm"))
        if alarm.recording_id:
            refs[alarm.recording_id] = "recording"
        if alarm.maintenance_role:
            refs[alarm.maintenance_role] = "signal"
    elif p.kind == "state":
        refs.update(dict.fromkeys(p.state_spec.conditions, "signal"))
    return refs


def _signal(db: sqlite3.Connection, p: pb.DomainPolicy, uses: set[str]) -> dict[str, object] | None:
    spec = p.signal_spec
    if not spec.role.strip() or not spec.unit:
        raise ValueError("missing signal role or unit")
    review = [
        spec.HasField("approved_digest"),
        spec.HasField("reviewer_id"),
        spec.HasField("reviewed_ms"),
    ]
    if not spec.point:
        if (
            not p.inputs
            or any(review)
            or spec.device_id
            or spec.operator not in {"sum", "mean", "difference", "ratio", "available_power"}
            or (spec.operator in {"difference", "ratio"} and len(p.inputs) != 2)
        ):
            raise ValueError("invalid derived signal")
        return None
    rows = db.execute(
        """SELECT d.model_id,t.* FROM inst_device_view d JOIN pt_table_view t
        ON d.point_table_name=t.table_name AND d.protocol=t.protocol
        WHERE d.farm_id=? AND d.id=? AND t.business_point_name=?""",
        (p.farm_id, spec.device_id, spec.point),
    ).fetchall()
    if (
        p.inputs
        or spec.operator not in {"", "direct"}
        or len(rows) != 1
        or (p.scope == "device" and spec.device_id != p.object_id)
        or (p.scope == "model" and rows[0]["model_id"] != p.object_id)
        or rows[0]["unit"] != spec.unit
    ):
        raise ValueError("unresolved direct signal")
    r = rows[0]
    write = "control" in uses
    if write and (
        len(uses) > 1
        or r["register_type"] in {"input", "discrete_input"}
        or str(r["type_name"]).startswith("M_")
    ):
        raise ValueError("signal is not an exclusive writable point")
    keys = _ADDRESS[r["protocol"]]
    if r[keys[0]] is None:
        raise ValueError("missing signal address")
    address = _row([r[k] for k in keys])
    conversion = _row([r["scale"], r["offset"]])
    digest = hashlib.sha256(
        _row(
            [
                p.farm_id,
                r["model_id"],
                spec.device_id,
                r["table_name"],
                spec.point,
                address,
                "write" if write else "read",
                None,
                r["dtype"],
                r["unit"],
                conversion,
                spec.role,
                *sorted(uses or {"monitor"}),
            ]
        )
    ).hexdigest()
    if (p.enabled or any(review)) and (
        not all(review)
        or not spec.reviewer_id.strip()
        or spec.reviewed_ms <= 0
        or spec.approved_digest != digest
    ):
        raise ValueError("missing or stale signal approval")
    return {
        "model": r["model_id"],
        "table": r["table_name"],
        "point": spec.point,
        "direction": "write" if write else "read",
        "unit": spec.unit,
        "purpose": ",".join(sorted(uses or {"monitor"})),
        "digest": digest,
        "approved": all(review),
    }


def _resource(db: sqlite3.Connection, p: pb.DomainPolicy, resources: list[pb.DomainPolicy]) -> None:
    r = p.resource_spec
    if not db.execute(
        "SELECT 1 FROM inst_infrastructure WHERE id=? AND kind=?", (r.infrastructure_id, r.kind)
    ).fetchone():
        raise ValueError("invalid infrastructure reference")
    if r.kind != "redis":
        return
    if not r.HasField("db_index") or not r.key_prefix.strip():
        raise ValueError("missing Redis logical database or key prefix")
    if r.sink_id:
        if not db.execute(
            """SELECT 1 FROM task_delivery t JOIN serv_sink s ON t.sink_service_id=s.id
            JOIN inst_sink_ext_redis r ON r.sink_id=t.sink_id
            JOIN inst_dependency d ON d.sink_id=t.sink_id WHERE t.id=? AND t.sink_id=?
            AND t.data_level='business' AND t.delivery_mode='realtime'
            AND r.db_index=? AND r.key_prefix=? AND d.infrastructure_id=? AND s.farm_id=?""",
            (r.delivery_id, r.sink_id, r.db_index, r.key_prefix, r.infrastructure_id, p.farm_id),
        ).fetchone():
            raise ValueError("inconsistent Redis delivery")
    elif not (r.ttl_ms and r.quota_bytes and r.rate_limit):
        raise ValueError("unbounded Redis cache")
    if p.enabled:
        for other in resources:
            previous = other.resource_spec
            if (
                previous.infrastructure_id == r.infrastructure_id
                and previous.db_index == r.db_index
                and p.from_ms < _end(other)
                and other.from_ms < _end(p)
                and (
                    previous.key_prefix.startswith(r.key_prefix)
                    or r.key_prefix.startswith(previous.key_prefix)
                )
            ):
                raise ValueError("overlapping Redis prefixes")
        resources.append(p)


def _validate_spec(db: sqlite3.Connection, p: pb.DomainPolicy) -> None:
    spec = getattr(p, p.kind + "_spec")
    for key in ("unit", "x_unit", "y_unit"):
        unit = getattr(spec, key, None)
        if unit and not db.execute("SELECT 1 FROM meta_unit WHERE unit=?", (unit,)).fetchone():
            raise ValueError("unresolved policy unit")
    if p.kind == "parameter":
        v = p.parameter_spec
        if (
            not v.unit
            or not all(map(math.isfinite, [v.minimum, v.maximum, v.value]))
            or not v.minimum <= v.value <= v.maximum
        ):
            raise ValueError("invalid parameter bounds")
    elif p.kind == "curve":
        c = p.curve_spec
        if (
            not c.x_unit
            or not c.y_unit
            or len(c.x) < 2
            or len(c.x) != len(c.y)
            or not all(map(math.isfinite, [*c.x, *c.y]))
            or any(a >= b for a, b in zip(c.x, c.x[1:], strict=False))
            or c.interpolation not in {"linear", "step", "loglog"}
            or (c.interpolation == "loglog" and (c.kind != "S-N" or min(*c.x, *c.y) <= 0))
        ):
            raise ValueError("invalid curve")
    elif p.kind == "binding":
        b = p.binding_spec
        if (
            not b.consumer
            or not b.purpose
            or b.access not in {"read", "write", "publish", "subscribe"}
        ):
            raise ValueError("invalid resource binding")
    elif p.kind == "recording":
        r = p.recording_spec
        if not (
            r.roles
            and r.sample_ms
            and r.max_ms >= r.pre_ms + r.post_ms
            and r.max_ms
            and r.retain_days
            and r.quota_bytes
        ):
            raise ValueError("invalid recording limits")
    elif p.kind == "quality":
        q = p.quality_spec
        if (
            not q.window_ms
            or not math.isfinite(q.limit)
            or q.action not in {"mark", "exclude", "block"}
        ):
            raise ValueError("invalid quality policy")
    elif p.kind == "operation":
        op = p.operation_spec
        if (
            op.action not in {"start", "stop", "reset", "restart", "mode", "limit", "release"}
            or not op.timeout_ms
            or op.tolerance < 0
            or op.output_role == op.feedback_role
            or not all(map(math.isfinite, [op.value, op.minimum, op.maximum, op.tolerance]))
            or op.HasField("minimum") != op.HasField("maximum")
            or op.HasField("value") == op.HasField("minimum")
            or op.minimum > op.maximum
            or not db.execute(
                """SELECT 1 FROM task_commander t JOIN serv_commander c
                ON t.commander_id=c.id WHERE t.id=? AND c.farm_id=? AND t.device_id=?""",
                (op.command_task_id, p.farm_id, p.object_id),
            ).fetchone()
        ):
            raise ValueError("invalid operation target or limits")


def validate_policies(
    db: sqlite3.Connection, *, evidence: dict[str, dict[str, object]] | None = None
) -> dict[str, pb.DomainPolicy]:
    """同一事务内验证完整引用图，避免按单条修改顺序判断依赖。"""
    policies = {
        row["id"]: _read(row)
        for row in db.execute("SELECT * FROM serv_domain_policy_view ORDER BY id")
    }
    graph: dict[str, set[str]] = {}
    uses: dict[str, set[str]] = {}
    resources: list[pb.DomainPolicy] = []
    spans: dict[tuple[str, ...], list[tuple[int, int]]] = {}
    for p in policies.values():
        if (
            (p.scope == "farm" and p.object_id != p.farm_id)
            or (
                p.scope == "device"
                and not db.execute(
                    "SELECT 1 FROM inst_device WHERE id=? AND farm_id=?", (p.object_id, p.farm_id)
                ).fetchone()
            )
            or (
                p.scope == "model"
                and not db.execute("SELECT 1 FROM dev_model WHERE id=?", (p.object_id,)).fetchone()
            )
        ):
            raise ValueError("invalid policy scope")
        if p.enabled:
            intervals = spans.setdefault((p.farm_id, p.scope, p.object_id, p.kind, p.name), [])
            if any(p.from_ms < b and a < _end(p) for a, b in intervals):
                raise ValueError("overlapping policy versions")
            intervals.append((p.from_ms, _end(p)))
        _validate_spec(db, p)
        refs = _references(p)
        graph[p.id] = set(refs)
        for ident, kind in refs.items():
            parent = policies.get(ident)
            if (
                parent is None
                or parent.kind != kind
                or parent.farm_id != p.farm_id
                or (
                    p.enabled
                    and (not parent.enabled or parent.from_ms > p.from_ms or _end(parent) < _end(p))
                )
            ):
                raise ValueError("invalid policy dependency")
        for ident in p.inputs:
            uses.setdefault(ident, set()).add(p.kind)
        if p.kind == "operation":
            op = p.operation_spec
            for ident, purpose in (
                (op.output_role, "control"),
                (op.feedback_role, "feedback"),
                (op.interlock_id, "interlock"),
            ):
                uses.setdefault(ident, set()).add(purpose)
            if any(
                policies[k].signal_spec.device_id != p.object_id
                for k in (op.output_role, op.feedback_role)
            ):
                raise ValueError("operation signal device mismatch")
        if p.kind == "resource":
            _resource(db, p, resources)
    try:
        order = tuple(TopologicalSorter(graph).static_order())
    except CycleError as exc:
        raise ValueError("cyclic policy dependencies") from exc
    for ident in order:
        p = policies[ident]
        if p.kind == "signal":
            binding = _signal(db, p, uses.get(ident, set()))
            if binding and evidence is not None:
                evidence[ident] = binding
    for (service_id,) in db.execute("SELECT id FROM serv_energy_manager"):
        _validate_redis_source(db, service_id, policies)
    return policies


def _validate_redis_source(
    db: sqlite3.Connection, service_id: str, policies: dict[str, pb.DomainPolicy]
) -> None:
    """绑定同场实时分发，拒绝授权指向另一端点或与声明设备不符的键。"""
    from contracts import energy_manager_config_pb2 as em

    sources: list[tuple[int, int]] = []
    points = []
    for (payload,) in db.execute(
        "SELECT options FROM serv_energy_manager_point WHERE service_id=?", (service_id,)
    ):
        point = em.EnergyPointBinding()
        decode_options(point, payload)
        if point.redis_key:
            points.append(point)
    for p in policies.values():
        if p.kind != "binding" or not p.enabled or p.binding_spec.consumer != service_id:
            continue
        r = policies[p.binding_spec.resource_id].resource_spec
        if r.kind != "redis" or not r.sink_id:
            continue
        if p.binding_spec.access != "read" or any(
            p.from_ms < b and a < _end(p) for a, b in sources
        ):
            raise ValueError("EnergyManager requires a unique read-only Redis source")
        sources.append((p.from_ms, _end(p)))
        row = db.execute(
            """SELECT t.collector_id,t.device_group FROM task_delivery t
            JOIN inst_sink i ON i.id=t.sink_id JOIN serv_energy_manager m ON m.farm_id=?
            WHERE t.id=? AND m.id=? AND m.redis_endpoint=coalesce(i.hostname,i.ip)||':'||i.port
            AND t.enabled AND i.enabled""",
            (p.farm_id, r.delivery_id, service_id),
        ).fetchone()
        if row is None:
            raise ValueError("invalid EnergyManager Redis endpoint or delivery")
        prefix = f"{r.key_prefix}:{p.farm_id}:{row['collector_id']}:"
        for point in points:
            key = point.redis_key.removeprefix(prefix)
            owner, _, name = key.partition(":")
            if (
                not point.redis_key.startswith(prefix)
                or not owner
                or not name
                or ":" in name
                or (point.device_id and point.device_id != owner)
            ):
                raise ValueError("EnergyManager Redis key does not match delivery")
            if (
                point.device_id
                and not db.execute(
                    'SELECT 1 FROM inst_device WHERE id=? AND farm_id=? AND "group"=?',
                    (owner, p.farm_id, row["device_group"]),
                ).fetchone()
            ):
                raise ValueError("EnergyManager Redis device outside delivery")
    if points and not sources:
        raise ValueError("EnergyManager Redis source missing")


def runtime_policies(
    db: sqlite3.Connection, response: pb.ServiceRuntimeConfigResponse
) -> list[pb.DomainPolicy]:
    """只投影本实例的资源授权与任务依赖，保留各有效期版本。"""
    policies = validate_policies(db)
    if not policies:
        return []
    service = response.service_id
    kind = response.service_type
    if kind == pb.SERVICE_STORAGE:
        farms = {
            r[0]
            for r in db.execute(
                "SELECT farm_id FROM serv_storage_farm WHERE storage_id=?", (service,)
            )
        }
    elif kind == pb.SERVICE_ENERGY_EVALUATOR:
        farms = {response.energy_evaluator.farm_id}
    elif kind == pb.SERVICE_ENERGY_MANAGER:
        farms = {response.energy_manager.farm_id}
    else:
        farms = {getattr(response, response.WhichOneof("config") or "").service.farm_id}
    tasks = {
        r[0] for r in db.execute("SELECT id FROM task_commander WHERE commander_id=?", (service,))
    }
    em_points = {
        (point.device_id, point.business_point_id)
        for point in response.energy_manager.point_bindings
        if point.commander_point_id
    }
    roles = {
        signal.role
        for task in response.energy_evaluator.tasks
        for signal in task.options.signal_bindings
    }
    roots = set()
    for p in policies.values():
        if not p.enabled or p.farm_id not in farms:
            continue
        if (
            p.kind == "binding"
            and p.binding_spec.consumer == service
            and (kind != pb.SERVICE_COMMANDER or p.binding_spec.access == "read")
        ):
            roots.add(p.id)
        if (
            kind == pb.SERVICE_COMMANDER
            and p.kind == "operation"
            and p.operation_spec.command_task_id in tasks
        ):
            roots.add(p.id)
        if (
            kind == pb.SERVICE_ENERGY_MANAGER
            and p.kind == "operation"
            and p.operation_spec.action in {"limit", "release"}
        ):
            output = policies[p.operation_spec.output_role].signal_spec
            if (p.object_id, output.point) in em_points and output.device_id == p.object_id:
                roots.add(p.id)
        if (
            kind == pb.SERVICE_ENERGY_EVALUATOR
            and p.kind == "signal"
            and (p.id in roles or p.signal_spec.role in roles)
        ):
            roots.add(p.id)
    if kind == pb.SERVICE_ENERGY_EVALUATOR:
        roots.update(
            p.id
            for p in policies.values()
            if p.enabled
            and p.farm_id in farms
            and p.kind == "quality"
            and set(p.quality_spec.roles).intersection(roots)
        )
    pending = list(roots)
    while pending:
        for dep in _references(policies[pending.pop()]):
            if dep not in roots:
                roots.add(dep)
                pending.append(dep)
    return [policies[k] for k in sorted(roots)]


def check_policy_transition(
    before: dict[str, pb.DomainPolicy], after: dict[str, pb.DomainPolicy], *, restore: bool = False
) -> None:
    """启用版本只允许停用。导入的审核信息必须能与当前库已核准内容对应。"""
    for ident in sorted(before.keys() | after.keys()):
        old = before.get(ident)
        current = after.get(ident)
        previous = copy(old)
        if previous is not None and current is not None:
            previous.enabled = current.enabled
        validate_publication(
            published=old is not None and old.enabled,
            retained=current is not None,
            unchanged=previous == current,
            imported_approval=restore
            and current is not None
            and current.kind == "signal"
            and current.signal_spec.HasField("approved_digest"),
            same_signal=old is not None
            and current is not None
            and old.signal_spec == current.signal_spec,
        )
