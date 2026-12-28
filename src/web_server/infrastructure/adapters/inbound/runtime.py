"""任务意图与 Commander 调用。以实际生效版本和服务回读裁决。"""

from contextlib import closing
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Request, Response

from web_server.application.use_cases.commands import read_command_result, submit_command
from web_server.domain.exceptions import Reason, RejectedError, require
from web_server.infrastructure.adapters.inbound.access import authorize
from web_server.infrastructure.adapters.inbound.confirmation import consume
from web_server.infrastructure.adapters.inbound.energy import preflight
from web_server.infrastructure.adapters.inbound.forms import Check
from web_server.infrastructure.adapters.inbound.routes import Protected, external
from web_server.infrastructure.adapters.outbound.publication import fetch_snapshot
from web_server.infrastructure.adapters.outbound.rpc import (
    binding,
    call,
    command_version,
    fetch_command_result,
    instance_info,
    message,
    ns,
)
from web_server.infrastructure.persistence.command_state import business_state, reserve_check
from web_server.infrastructure.persistence.operations import (
    bind_receipt,
    command_receipts,
    reserve_command,
)
from web_server.infrastructure.persistence.store import digest, now, stamp
from web_server.infrastructure.persistence.workspace import business_hash, read

router = APIRouter(route_class=Protected)
TASKS = {
    "task_collector": ("serv_collector", "collector", "collector_id", "Task"),
    "task_delivery": ("serv_sink", "sink_service", "sink_service_id", "Delivery"),
    "task_gateway": ("serv_gateway", "industrial_gateway", "gateway_id", "Gateway"),
    "task_commander": ("serv_commander", "commander", "commander_id", "TaskState"),
    "task_evaluation": ("serv_energy_evaluator", "energy_evaluator", "service_id", "TaskState"),
    "task_data_generator": ("serv_data_generator", "data_generator", "generator_id", "Generation"),
}


def export_database(r: Request, farm: str) -> bytes:
    return fetch_snapshot(binding(r, farm, "configuration"), r.app.state.config)


def scenarios(target: dict[str, Any]) -> dict[str, str]:
    versions: dict[str, str] = {}
    token = ""
    seen: set[str] = set()
    while True:
        page = call(target, "ListScenarios", {"page_size": 500, "page_token": token})
        for item in page.scenarios:
            require(
                item.scenario_id not in versions
                and item.active_version in item.available_versions
                and item.active_version,
                Reason.INVALID_RECEIPT,
                "生成方案版本无效",
            )
            versions[item.scenario_id] = item.active_version
        token = page.next_page_token
        if not token:
            return versions
        require(token not in seen and len(seen) < 100, Reason.INVALID_RECEIPT)
        seen.add(token)


def states(
    r: Request, farm: str, table: str, base: str, key: str = "", *, editing: bool = False
) -> list[Any]:
    authorize(r, farm)
    require(table in TASKS)
    path = getattr(r.state, "work_path", None)
    if path is None:
        r.app.state.project.check(base)
        path = r.app.state.project.path
    else:
        require(digest(path.read_bytes()) == base, Reason.CONFLICT, "工作库已变化")
    if not editing and not hasattr(r.state, "work_path"):
        return external(r, lambda: _read_states(r, path, farm, table, key, editing))
    return _read_states(r, path, farm, table, key, editing)


def _read_states(
    r: Request, path: Path, farm: str, table: str, key: str, editing: bool
) -> list[Any]:
    """只读取已固定的工作文件，远端等待期间不访问共享管理连接。"""
    version = business_hash(path)
    parent, service, owner, noun = TASKS[table]
    items = []
    with closing(read(path)) as db:
        for target in r.app.state.config["bindings"].get(farm, []):
            if target["service"] != service:
                continue
            rows = db.execute(
                f"SELECT t.id,t.enabled FROM {table} t JOIN {parent} s ON s.id=t.{owner} "
                "WHERE s.id=? AND s.farm_id=? ORDER BY t.id",
                (target["id"], farm),
            )
            info = None
            failure = None
            for ident, enabled in rows:
                if key and ident != key:
                    continue
                item = {
                    "id": ident,
                    "service_id": target["id"],
                    "enabled": bool(enabled),
                    "desired": None,
                    "actual": None,
                    "ready": None,
                    "running": None,
                    "observed_at": None,
                    "reason": None,
                    "actions": [],
                    "runtime_instance_id": None,
                }
                items.append(item)
                try:
                    if failure:
                        raise failure
                    if info is None:
                        try:
                            binding(r, farm, service, target["id"])
                            identity = instance_info(target)
                            status = call(target, "GetServiceStatus", common=True)
                            require(
                                status.config_hash and (editing or status.config_hash == version),
                                Reason.CONFLICT,
                                "任务运行版本与工作库不一致",
                            )
                            methods = set(call(target, "GetCapabilities", common=True).rpc_names)
                            require(
                                "Get" + noun in methods, Reason.PRECONDITION, "服务缺少任务查询能力"
                            )
                            versions = {}
                            if noun == "Generation":
                                require(
                                    "ListScenarios" in methods,
                                    Reason.PRECONDITION,
                                    "服务缺少场景查询能力",
                                )
                                versions = scenarios(target)
                            info = identity
                        except RejectedError as exc:
                            failure = exc
                            raise
                    query = {"id": ident}
                    if noun == "TaskState":
                        query = {"task_id": ident}
                        if service == "energy_evaluator":
                            query["farm_id"] = farm
                    if noun == "Generation":
                        require(ident in versions, Reason.PRECONDITION, "生成方案尚未加载")
                        item["scenario_version"] = versions[ident]
                        active = []
                        for dependency in status.dependencies:
                            if dependency.dependency_type != "simulation_generation":
                                continue
                            generation = call(
                                target, "GetGeneration", {"id": dependency.name}
                            ).generation
                            require(
                                generation.generation_id == dependency.name, Reason.INVALID_RECEIPT
                            )
                            if generation.scenario_id == ident and generation.actual_state not in {
                                "STOPPED",
                                "COMPLETED",
                                "CANCELLED",
                            }:
                                active.append(generation)
                        require(len(active) <= 1, Reason.CONFLICT, "同场景存在多个运行实例")
                        state = (
                            message(active[0])
                            if active
                            else {"actual_state": "STOPPED", "desired_state": "STOPPED"}
                        )
                        item["generation_id"] = active[0].generation_id if active else ""
                    else:
                        reply = message(call(target, "Get" + noun, query))
                        state = reply if noun == "TaskState" else reply[noun.lower()]
                        if service == "energy_evaluator":
                            require(
                                state.get("key") == query,
                                Reason.INVALID_RECEIPT,
                                "评价任务身份错误",
                            )
                        else:
                            field = "task_id" if noun == "TaskState" else noun.lower() + "_id"
                            require(
                                state.get(field) == ident, Reason.INVALID_RECEIPT, "任务身份错误"
                            )
                    actual = state.get("actual_state", state.get("actual", state.get("state")))
                    desired = state.get(
                        "desired_state", state.get("desired", state.get("requested"))
                    )
                    running = {"RUNNING": True, "STOPPED": False, "DISABLED": False}.get(
                        str(actual)
                    )
                    if isinstance(desired, bool):
                        desired = "RUNNING" if desired else "STOPPED"
                    revision = (
                        status.config_hash
                        if noun in {"Generation", "TaskState"}
                        else state.get("revision")
                    )
                    stop = running is True or desired == "RUNNING"
                    method = (
                        "SetTaskState"
                        if noun == "TaskState"
                        else ("Stop" if stop else "Start") + noun
                    )
                    capable = method in methods and bool(target["credentials"].get(method))
                    ready = status.runtime_state == 2 and bool(revision) and capable
                    actionable = running is not None or (service == "energy_evaluator" and stop)
                    item["enabled"] = bool(enabled and state.get("enabled", True))
                    item.update(
                        runtime_instance_id=info.runtime_instance_id,
                        ready=ready,
                        actual=actual,
                        desired=desired,
                        running=running,
                        observed_at=stamp(now()),
                        reason=state.get("reason", state.get("last_error")),
                        revision=revision,
                        config_hash=status.config_hash,
                        actions=["stop" if stop else "start"]
                        if item["enabled"] and ready and actionable
                        else [],
                    )
                    if method not in methods:
                        item["reason"] = f"服务未声明 {method} 操作能力"
                    elif not capable:
                        item["reason"] = f"未配置 {method} 操作凭据"
                    elif not revision:
                        item["reason"] = "任务缺少可信修订"
                    elif not ready and not item["reason"]:
                        item["reason"] = "服务尚未就绪"
                except RejectedError as exc:
                    if key:
                        raise
                    item.update(reason=exc.detail)
    return items


@router.get("/admin/runtime/tasks")
def tasks(r: Request, farm: str, table: str, hash: str) -> dict[str, Any]:
    return {"items": states(r, farm, table, hash)}


def preview(r: Request, form: Check) -> dict[str, Any]:
    data = form.payload
    if form.action == "admin.runtime.tasks":
        rows = states(r, form.farm_id, data["table"], form.base_digest, data["id"])
        require(len(rows) == 1 and data["action"] in rows[0]["actions"], Reason.PRECONDITION)
        return {"targets": rows, "count": 1, "version": form.base_digest, "farm_id": form.farm_id}
    if form.action == "commands":
        return command_check(r, data)
    return preflight(r, form.action, data)


@router.post("/admin/runtime/tasks", status_code=202)
def act(
    r: Request, response: Response, farm: str, table: str, hash: str, body: dict[str, Any]
) -> dict[str, Any]:
    authorize(r, farm, "admin.runtime.tasks")
    key = body["id"]
    rows = states(r, farm, table, hash, key)
    require(len(rows) == 1 and body["action"] in rows[0]["actions"], Reason.PRECONDITION)
    current = rows[0]
    check = consume(r, "admin.runtime.tasks", {**body, "table": table})
    require(
        check["farm_id"] == farm
        and check["version"] == hash
        and all(
            current.get(k) == check["targets"][0].get(k)
            for k in (
                "runtime_instance_id",
                "service_id",
                "revision",
                "running",
                "desired",
                "actual",
                "generation_id",
                "scenario_version",
            )
        ),
        Reason.CONFLICT,
    )
    _, service, _, noun = TASKS[table]
    target = binding(r, farm, service, current["service_id"])
    start = body["action"] == "start"
    if noun == "TaskState":
        query = {"request_id": r.state.op}
        if service == "commander":
            query.update(task_id=key, running=start, config_hash=current["config_hash"])
        else:
            query.update(key={"farm_id": farm, "task_id": key}, start=start)
        external(r, lambda: call(target, "SetTaskState", query))
    else:
        field = ("scenario_id" if start else "generation_id") if noun == "Generation" else "id"
        query = {
            field: current["generation_id"] if field == "generation_id" else key,
            "expected_revision": current["revision"],
        }
        if noun == "Generation" and start:
            query["scenario_version"] = current["scenario_version"]
        result = external(r, lambda: call(target, ("Start" if start else "Stop") + noun, query))
        require(result.accepted, Reason.PRECONDITION, result.error_code)
    # 已受理后即使查证失败，也要保留原实例与目标，只允许按原操作查询。
    if noun == "Generation" and start:
        require(result.generation_id, Reason.INVALID_RECEIPT)
        current["generation_id"] = result.generation_id
    fresh: dict[str, Any] = dict(
        current, running=None, actual=None, actions=[], reason="等待原实例回读"
    )
    try:
        after = states(r, farm, table, hash, key)
        if len(after) == 1 and same_task(current, after[0], start):
            fresh = after[0]
    except RejectedError as exc:
        if r.state.uncertain:
            raise
        fresh["reason"] = exc.detail
    state = "SUCCEEDED" if fresh["running"] is start else "PENDING"
    response.headers["Location"] = "/api/operations/" + r.state.op
    return {
        "operation_id": r.state.op,
        "state": state,
        "items": [dict(fresh, target_id=key, state=state, requested_running=start)],
    }


def same_task(expected: dict[str, Any], actual: dict[str, Any], start: bool) -> bool:
    if not all(
        expected[k] == actual.get(k)
        for k in ("id", "service_id", "runtime_instance_id", "config_hash")
    ):
        return False
    return not start or expected.get("generation_id") == actual.get("generation_id")


def command_check(r: Request, data: dict[str, Any]) -> dict[str, Any]:
    from configuration_service.offline import validate_policies

    farm = data["farm_id"]
    authorize(r, farm, "commands")
    target = binding(r, farm, "commander")
    instance, version = external(r, lambda: command_version(target))
    device = data["device_id"]
    project = r.app.state.project
    require(version == data["config_hash"] == business_hash(project.path), Reason.CONFLICT)
    with closing(read(project.path)) as db:
        policies = validate_policies(db)
        policy = policies.get(data["operation_id"])
        if policy is None:
            raise RejectedError(Reason.FORBIDDEN, "未授权的操作")
        require(
            policy and policy.farm_id == farm and policy.enabled and policy.kind == "operation",
            Reason.FORBIDDEN,
        )
        signal = policies[policy.operation_spec.output_role]
        at = now()
        require(
            all(
                p.enabled
                and p.farm_id == farm
                and p.from_ms <= at
                and (not p.to_ms or at < p.to_ms)
                for p in (policy, signal)
            ),
            Reason.PRECONDITION,
            "操作或输出策略已失效",
        )
        output = signal.signal_spec
        require(output.device_id == device and output.approved_digest, Reason.PRECONDITION)
        points = db.execute(
            "SELECT t.point_name FROM inst_device_view d JOIN pt_table_view t "
            "ON d.point_table_name=t.table_name AND d.protocol=t.protocol "
            "WHERE d.id=? AND d.farm_id=? AND d.enabled=1 AND t.business_point_name=?",
            (device, farm, output.point),
        ).fetchall()
        require(len(points) == 1, Reason.PRECONDITION)
    actual = external(r, lambda: call(target, "GetDevice", {"id": device}).device)
    require(actual.device_id == device and actual.availability, Reason.PRECONDITION)
    op = policy.operation_spec
    value = data["value"]
    if value is None and op.HasField("value"):
        value = op.value
    elif isinstance(value, str) and op.action == "mode":
        value = r.app.state.config.get("mode_codes", {}).get(policy.id, {}).get(value)
    require(type(value) in (float, int, bool))
    require(value == op.value if op.HasField("value") else op.minimum <= value <= op.maximum)
    monitor = r.app.state.monitors.get(farm)
    require(
        monitor is not None
        and monitor[0]["version"] == version
        and now() - monitor[2] <= 5000
        and op.feedback_role in monitor[0]["sources"],
        Reason.PRECONDITION,
        "缺少授权设备状态源",
    )
    status = monitor[0]["sources"][op.feedback_role][3]
    require(
        status.device_id == device
        and status.approved_digest
        and status.reviewer_id
        and status.reviewed_ms > 0
        and status.max_skew_ms > 0
        and status.point != output.point,
        Reason.PRECONDITION,
        "设备状态测点未审核",
    )
    # 脉冲写入值不代表操作后状态，只有明确的状态语义才可下发。
    expected: Any = value
    if op.action in {"start", "stop", "reset", "restart"}:
        if op.action == "reset":
            require(status.role in {"is_fault", "fault"}, Reason.PRECONDITION, "未绑定故障状态")
            expected = False
        else:
            require(status.role in {"is_running", "running"}, Reason.PRECONDITION, "未绑定运行状态")
            expected = op.action in {"start", "restart"}
    return {
        "restart": op.action == "restart",
        "state_signal": op.feedback_role,
        "expected_state": expected,
        "tolerance": op.tolerance,
        "timeout_ms": op.timeout_ms,
        "resolved_value": value,
        "version": version,
        "count": 1,
        "instance": instance,
        "point_id": points[0][0],
        "revision": actual.revision,
        "targets": [
            {
                "device_id": device,
                "operation_id": policy.id,
                "observed_at": stamp(now()),
                "current": actual.availability,
            }
        ],
    }


@router.post("/commands", status_code=202)
def command(r: Request, body: dict[str, Any]) -> dict[str, Any]:
    check = command_check(r, body)
    target = binding(r, body["farm_id"], "commander")
    op = r.state.op

    def reserve() -> None:
        reserve_command(r.app.state.db, op, body["device_id"], target["id"])
        reserve_check(r.app.state.business, op, body, check, now())

    return submit_command(
        body,
        op,
        check,
        lambda: consume(r, "commands", body),
        reserve,
        lambda req: external(r, lambda: message(call(target, "SubmitCommand", req))),
        lambda key: bind_receipt(r.app.state.db, op, target["id"], body["device_id"], key),
    )


@router.get("/commands/{key}")
def command_result(r: Request, key: str, farm_id: str) -> dict[str, Any]:
    authorize(r, farm_id)
    target = binding(r, farm_id, "commander")
    db = r.app.state.db

    def receipts() -> list[tuple[str, str, str, str]]:
        require(binding(r, farm_id, "commander") == target, Reason.CONFLICT)
        return command_receipts(db, target["id"], key)

    owners = receipts()
    result = read_command_result(
        r.state.actor,
        farm_id,
        key,
        receipts,
        lambda command: external(r, lambda: fetch_command_result(target, command)),
    )
    require(len(owners) == 1 and receipts() == owners, Reason.CONFLICT)
    (owner,) = owners
    if result["state"] == "SUCCEEDED" and (
        not result.get("io_settled") or result.get("outcome") != "CONFIRMED_SUCCESS"
    ):
        result["operation_state"] = "UNKNOWN"
        return result
    result["operation_state"] = business_state(
        r.app.state.business,
        owner[2],
        result["state"],
        ns(result["updated_at"]) if result.get("updated_at") else 0,
        now(),
    )
    return result
