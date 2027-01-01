"""校验策略版本、引用图和直接测点的审核摘要，按服务筛选运行策略。"""

from __future__ import annotations

import hashlib
import sqlite3
from copy import copy

from configuration_service.application.use_cases.runtime import PolicyBinding, select_policies
from configuration_service.domain.services import limits
from configuration_service.domain.services.changes import validate_publication
from configuration_service.domain.services.signals import (
    check_source,
    direct_point,
    validate_approval,
    validate_signal,
)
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
    review = (
        spec.HasField("approved_digest"),
        spec.HasField("reviewer_id"),
        spec.HasField("reviewed_ms"),
    )
    validate_signal(
        spec.role, spec.unit, spec.point, spec.device_id, spec.operator, len(p.inputs), review
    )
    if not spec.point:
        return None
    rows = db.execute(
        """SELECT d.model_id,t.* FROM inst_device_view d JOIN pt_table_view t
        ON d.point_table_name=t.table_name AND d.protocol=t.protocol
        WHERE d.farm_id=? AND d.id=? AND t.business_point_name=?""",
        (p.farm_id, spec.device_id, spec.point),
    ).fetchall()
    write = direct_point(
        p.scope, p.object_id, spec.device_id, spec.unit, [dict(row) for row in rows], uses
    )
    r = rows[0]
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
    validate_approval(
        p.enabled, review, spec.reviewer_id, spec.reviewed_ms, spec.approved_digest, digest
    )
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


def _resource(
    db: sqlite3.Connection,
    p: pb.DomainPolicy,
    resources: list[tuple[limits.RedisRange, str, str, str]],
) -> None:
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
        current = limits.RedisRange(
            r.infrastructure_id, r.db_index, r.key_prefix, p.from_ms, _end(p)
        )
        task = ""
        if r.sink_id:
            task = db.execute(
                "SELECT collector_task_id FROM task_delivery WHERE id=?", (r.delivery_id,)
            ).fetchone()[0]
        for other, farm, sink, source in resources:
            if current.overlaps(other) and not (
                task
                and source
                and task != source
                and farm == p.farm_id
                and sink == r.sink_id
                and other.prefix == current.prefix
            ):
                raise ValueError("overlapping Redis prefixes")
        resources.append((current, p.farm_id, r.sink_id, task))


def _validate_spec(db: sqlite3.Connection, p: pb.DomainPolicy) -> None:
    spec = getattr(p, p.kind + "_spec")
    for key in ("unit", "x_unit", "y_unit"):
        unit = getattr(spec, key, None)
        if unit and not db.execute("SELECT 1 FROM meta_unit WHERE unit=?", (unit,)).fetchone():
            raise ValueError("unresolved policy unit")
    if p.kind == "parameter":
        v = p.parameter_spec
        limits.parameter(v.unit, v.minimum, v.maximum, v.value)
    elif p.kind == "curve":
        c = p.curve_spec
        limits.curve(c.x_unit, c.y_unit, c.x, c.y, c.interpolation, c.kind)
    elif p.kind == "binding":
        b = p.binding_spec
        limits.binding(b.consumer, b.purpose, b.access)
    elif p.kind == "recording":
        r = p.recording_spec
        limits.recording(
            bool(r.roles), r.sample_ms, r.max_ms, r.pre_ms, r.post_ms, r.retain_days, r.quota_bytes
        )
    elif p.kind == "quality":
        q = p.quality_spec
        limits.quality(q.window_ms, q.limit, q.action)
    elif p.kind == "operation":
        op = p.operation_spec
        limits.operation(
            op.action,
            op.timeout_ms,
            op.tolerance,
            op.output_role,
            op.feedback_role,
            op.value,
            op.minimum,
            op.maximum,
            op.HasField("minimum"),
            op.HasField("maximum"),
            op.HasField("value"),
            bool(
                db.execute(
                    """SELECT 1 FROM task_commander t JOIN serv_commander c
        ON t.commander_id=c.id WHERE t.id=? AND c.farm_id=? AND t.device_id=?""",
                    (op.command_task_id, p.farm_id, p.object_id),
                ).fetchone()
            ),
        )


def validate_policies(
    db: sqlite3.Connection, *, evidence: dict[str, dict[str, object]] | None = None
) -> dict[str, pb.DomainPolicy]:
    """同一事务内验证完整引用图，避免按单条修改顺序判断依赖。"""
    policies = {
        row["id"]: _read(row)
        for row in db.execute("SELECT * FROM serv_domain_policy_view ORDER BY id")
    }
    graph = {key: _references(policy) for key, policy in policies.items()}
    versions = {
        key: (p.kind, p.farm_id, p.enabled, p.from_ms, _end(p)) for key, p in policies.items()
    }
    order = limits.dependency_order(graph, versions)
    uses: dict[str, set[str]] = {}
    resources: list[tuple[limits.RedisRange, str, str, str]] = []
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
            limits.add_interval(intervals, p.from_ms, _end(p))
        _validate_spec(db, p)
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

    sources: dict[str, list[tuple[int, int]]] = {}
    covered: set[str] = set()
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
        intervals = sources.setdefault(r.delivery_id, [])
        check_source(p.binding_spec.access, p.from_ms, _end(p), intervals)
        intervals.append((p.from_ms, _end(p)))
        row = db.execute(
            """SELECT t.collector_id,t.device_group,m.enabled AS manager_enabled,
            t.collector_task_id FROM task_delivery t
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
            if db.execute(
                """SELECT 1 FROM inst_device_view d JOIN dev_group_member g
                    ON g.device_id=d.id AND d.farm_id=g.farm_id
                    JOIN task_collector src ON src.id=? AND src.model_id=d.model_id
                    WHERE d.id=? AND d.farm_id=? AND g.device_group=?
                    AND (d."group"=g.device_group OR (?=0 AND EXISTS (
                        SELECT 1 FROM task_collector t JOIN serv_collector c ON c.id=t.collector_id
                        WHERE t.id=? AND c.enabled=0 AND c.farm_id=d.farm_id AND t.enabled
                        AND NOT t.retired AND t.model_id=d.model_id
                        AND t.device_group=g.device_group
                    )))""",
                (
                    row["collector_task_id"],
                    owner,
                    p.farm_id,
                    row["device_group"],
                    row["manager_enabled"],
                    row["collector_task_id"],
                ),
            ).fetchone():
                covered.add(point.redis_key)
    if points and not sources:
        raise ValueError("EnergyManager Redis source missing")
    if any(point.redis_key not in covered for point in points):
        raise ValueError("EnergyManager Redis device outside delivery")


def runtime_policies(
    db: sqlite3.Connection, response: pb.ServiceRuntimeConfigResponse
) -> list[pb.DomainPolicy]:
    """只投影本实例的资源授权与任务依赖，保留各有效期版本。"""
    policies = validate_policies(db)
    if not policies and response.collector.redis_sources:
        raise ValueError("Collector 缺少 Redis 写授权")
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
    bindings = {
        key: PolicyBinding(
            kind=p.kind,
            farm=p.farm_id,
            enabled=p.enabled,
            dependencies=tuple(_references(p)),
            consumer=p.binding_spec.consumer,
            access=p.binding_spec.access,
            task=p.operation_spec.command_task_id,
            action=p.operation_spec.action,
            device=p.signal_spec.device_id if p.kind == "signal" else p.object_id,
            output=p.operation_spec.output_role,
            point=p.signal_spec.point,
            role=p.signal_spec.role,
            quality_roles=tuple(p.quality_spec.roles),
        )
        for key, p in policies.items()
    }
    selected = select_policies(
        bindings, pb.ServiceType.Name(kind), service, farms, tasks, em_points, roles
    )
    if kind == pb.SERVICE_COLLECTOR:
        # 声明过的写授权即使被停用，也不能退回无绑定的默认路径。
        sources = {(d.sink_id, d.task_id) for d in response.collector.redis_sources}
        routes = {
            (sink, ident): task
            for sink, ident, task in db.execute(
                "SELECT sink_id,id,collector_task_id FROM task_delivery_view "
                "WHERE effective_enabled AND NOT retired"
            )
            if (sink, task) in sources
        }
        declared = set()
        allowed = set()
        for ident, policy in policies.items():
            binding = policy.binding_spec
            if policy.kind != "binding" or binding.access != "write":
                continue
            resource = policies[binding.resource_id].resource_spec
            route = (resource.sink_id, resource.delivery_id)
            if resource.kind == "redis" and route in routes:
                declared.add(route)
                if ident in selected and binding.consumer == service:
                    allowed.add(route)
        if (
            declared - allowed
            or {(sink, routes[sink, route]) for sink, route in allowed} != sources
        ):
            raise ValueError("Collector 未取得 Redis 分发写授权")
        for key in selected:
            record = policies[key]
            if record.HasField("resource_spec") and record.resource_spec.kind == "redis":
                spec = record.resource_spec
                if (spec.sink_id, spec.delivery_id) not in allowed:
                    raise ValueError("Collector 写授权与启用的 Redis 来源不匹配")
                spec.redis_task_id = routes[(spec.sink_id, spec.delivery_id)]
                spec.ClearField("delivery_id")
    return [policies[key] for key in selected]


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
