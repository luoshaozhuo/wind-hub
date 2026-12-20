"""任务意图与 Commander 调用。以实际生效版本和服务回读裁决。"""

from contextlib import closing
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request, Response

from web_server.infrastructure.adapters.inbound.access import authorize
from web_server.infrastructure.adapters.inbound.confirmation import consume
from web_server.infrastructure.adapters.inbound.energy import preflight
from web_server.infrastructure.adapters.inbound.forms import Check
from web_server.infrastructure.adapters.inbound.routes import Protected
from web_server.infrastructure.adapters.outbound.rpc import (
    binding,
    call,
    connection,
    instance_info,
    message,
)
from web_server.infrastructure.persistence.store import digest, now, require, stamp
from web_server.infrastructure.persistence.workspace import read

router = APIRouter(route_class=Protected)
TASKS = {
    "task_collector": ("serv_collector", "collector", "collector_id", "Task"),
    "task_delivery": ("serv_sink", "sink_service", "sink_service_id", "Delivery"),
    "task_gateway": ("serv_gateway", "industrial_gateway", "gateway_id", "Gateway"),
    "task_commander": ("serv_commander", "commander", "commander_id", "TaskState"),
    "task_evaluation": ("serv_energy_evaluator", "energy_evaluator", "service_id", "TaskState"),
    "task_data_generator": ("serv_data_generator", "data_generator", "generator_id", "Generation"),
}


def business_hash(path: Path) -> str:
    from configuration_service.offline import global_config_hash

    with closing(read(path)) as db:
        db.execute("BEGIN")
        return global_config_hash(db)


def export_database(r: Request, farm: str) -> bytes:
    return fetch_snapshot(binding(r, farm, "configuration"), r.app.state.config)


def fetch_snapshot(target: dict[str, Any], settings: dict[str, Any]) -> bytes:
    instance_info(target)
    with connection(target, "ExportDatabase") as (rpc, factory, metadata):
        stream = rpc(factory(), timeout=30, metadata=metadata)
        header = next(stream).header
        limit = settings.get("upload_limit_mib", 256) * 1024**2
        require(0 < header.total_size_bytes <= limit and header.schema_version == "2.3.0", 412)
        data = bytearray()
        for block in stream:
            require(block.data and len(data) + len(block.data) <= header.total_size_bytes, 502)
            data.extend(block.data)
        require(len(data) == header.total_size_bytes and digest(data) == header.sha256_hex, 502)
        return bytes(data)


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
                502,
                "生成方案版本无效",
            )
            versions[item.scenario_id] = item.active_version
        token = page.next_page_token
        if not token:
            return versions
        require(token not in seen and len(seen) < 100, 502)
        seen.add(token)


def states(
    r: Request, farm: str, table: str, base: str, key: str = "", *, editing: bool = False
) -> list[Any]:
    authorize(r, farm)
    require(table in TASKS)
    project = r.app.state.project
    project.check(base)
    version = business_hash(project.path)
    parent, service, owner, noun = TASKS[table]
    items = []
    with closing(read(project.path)) as db:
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
                                409,
                                "任务运行版本与工作库不一致",
                            )
                            methods = set(call(target, "GetCapabilities", common=True).rpc_names)
                            require("Get" + noun in methods, 412, "服务缺少任务查询能力")
                            versions = {}
                            if noun == "Generation":
                                require("ListScenarios" in methods, 412, "服务缺少场景查询能力")
                                versions = scenarios(target)
                            info = identity
                        except HTTPException as exc:
                            failure = exc
                            raise
                    query = {"id": ident}
                    if noun == "TaskState":
                        query = {"task_id": ident}
                        if service == "energy_evaluator":
                            query["farm_id"] = farm
                    if noun == "Generation":
                        require(ident in versions, 412, "生成方案尚未加载")
                        item["scenario_version"] = versions[ident]
                        active = []
                        for dependency in status.dependencies:
                            if dependency.dependency_type != "simulation_generation":
                                continue
                            generation = call(
                                target, "GetGeneration", {"id": dependency.name}
                            ).generation
                            require(generation.generation_id == dependency.name, 502)
                            if generation.scenario_id == ident and generation.actual_state not in {
                                "STOPPED",
                                "COMPLETED",
                                "CANCELLED",
                            }:
                                active.append(generation)
                        require(len(active) <= 1, 409, "同场景存在多个运行实例")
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
                            require(state.get("key") == query, 502, "评价任务身份错误")
                        else:
                            field = "task_id" if noun == "TaskState" else noun.lower() + "_id"
                            require(state.get(field) == ident, 502, "任务身份错误")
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
                    if not capable or not revision:
                        item["reason"] = "缺少任务操作能力、授权或可信修订"
                except HTTPException as exc:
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
        require(len(rows) == 1 and data["action"] in rows[0]["actions"], 412)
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
    require(len(rows) == 1 and body["action"] in rows[0]["actions"], 412)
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
        409,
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
        call(target, "SetTaskState", query)
    else:
        field = ("scenario_id" if start else "generation_id") if noun == "Generation" else "id"
        query = {
            field: current["generation_id"] if field == "generation_id" else key,
            "expected_revision": current["revision"],
        }
        if noun == "Generation" and start:
            query["scenario_version"] = current["scenario_version"]
        result = call(target, ("Start" if start else "Stop") + noun, query)
        require(result.accepted, 412, result.error_code)
    # 已受理后即使查证失败，也要保留原实例与目标，只允许按原操作查询。
    if noun == "Generation" and start:
        require(result.generation_id, 502)
        current["generation_id"] = result.generation_id
    fresh = dict(current, running=None, actual=None, actions=[], reason="等待原实例回读")
    try:
        after = states(r, farm, table, hash, key)
        if len(after) == 1 and same_task(current, after[0], start):
            fresh = after[0]
    except HTTPException as exc:
        fresh["reason"] = exc.detail
    state = "SUCCEEDED" if fresh["running"] is start else "PENDING"
    response.headers["Location"] = "/api/v1/operations/" + r.state.op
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
    info = instance_info(target)
    device = data["device_id"]
    version = call(target, "GetConfig", common=True).config_hash
    project = r.app.state.project
    require(version == data["config_hash"] == business_hash(project.path), 409)
    with closing(read(project.path)) as db:
        policies = validate_policies(db)
        policy = policies.get(data["operation_id"])
        if policy is None:
            raise HTTPException(403, "未授权的操作")
        require(
            policy and policy.farm_id == farm and policy.enabled and policy.kind == "operation", 403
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
            412,
            "操作或输出策略已失效",
        )
        output = signal.signal_spec
        require(output.device_id == device and output.approved_digest, 412)
        points = db.execute(
            "SELECT t.point_name FROM inst_device_view d JOIN pt_table_view t "
            "ON d.point_table_name=t.table_name AND d.protocol=t.protocol "
            "WHERE d.id=? AND d.farm_id=? AND d.enabled=1 AND t.business_point_name=?",
            (device, farm, output.point),
        ).fetchall()
        require(len(points) == 1, 412)
    actual = call(target, "GetDevice", {"id": device}).device
    require(actual.device_id == device and actual.availability, 412)
    op = policy.operation_spec
    value = data["value"]
    if value is None and op.HasField("value"):
        value = op.value
    elif isinstance(value, str) and op.action == "mode":
        value = r.app.state.config.get("mode_codes", {}).get(policy.id, {}).get(value)
    require(type(value) in (float, int, bool))
    require(value == op.value if op.HasField("value") else op.minimum <= value <= op.maximum)
    return {
        "resolved_value": value,
        "version": version,
        "count": 1,
        "instance": info.runtime_instance_id,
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
    saved = consume(r, "commands", body)
    require(
        all(
            saved[k] == check[k]
            for k in ("instance", "point_id", "revision", "version", "resolved_value")
        ),
        409,
    )
    value = check["resolved_value"]
    require(isinstance(value, int | float | bool))
    field = "bool_value" if isinstance(value, bool) else "double_value"
    request = {
        "device_id": body["device_id"],
        "point_id": check["point_id"],
        "value": {field: value},
        "expires_at": body["expires_at"],
        "expected_revision": check["revision"],
        "request_id": r.state.op,
        "operation_id": body["operation_id"],
    }
    target = binding(r, body["farm_id"], "commander")
    db = r.app.state.db
    with db:
        db.execute(
            "INSERT INTO operation_item VALUES('web',?,'command',?,?,?,'pending',NULL)",
            (r.state.op, body["device_id"], r.state.op, target["id"]),
        )
    result = message(call(target, "SubmitCommand", request))
    require(result["accepted"], 412, result["error_code"])
    require(result["request_id"] == r.state.op, 502)
    bind_receipt(r, r.state.op, target["id"], body["device_id"], result["command_id"])
    result.update(
        encoded=None,
        readback=None,
        farm_id=body["farm_id"],
        device_id=body["device_id"],
        operation_id=body["operation_id"],
    )
    result["outcome"] = result["outcome"].lower() or "unknown"
    return result


def bind_receipt(r: Request, op: str, service: str, device: str, command: str) -> None:
    require(command, 502)
    with r.app.state.db as db:
        updated = db.execute(
            "UPDATE operation_item SET state='accepted',receipt=? WHERE domain='web' AND op_id=? "
            "AND action='command' AND instance=? AND target=? AND (receipt IS NULL OR receipt=?)",
            (command.encode(), op, service, device, command.encode()),
        )
        require(updated.rowcount == 1, 502, "指令回执与下发记录不符")


@router.get("/commands/{key}")
def command_result(r: Request, key: str, farm_id: str) -> dict[str, Any]:
    authorize(r, farm_id)
    target = binding(r, farm_id, "commander")
    row = r.app.state.db.execute(
        "SELECT i.target FROM operation_item i JOIN operation o ON "
        "o.domain=i.domain AND o.id=i.op_id "
        "WHERE i.domain='web' AND i.action='command' AND i.instance=? AND i.receipt=? "
        "AND o.scope=? AND o.actor=? AND o.action='POST /api/v1/commands'",
        (target["id"], key.encode(), farm_id, r.state.actor),
    ).fetchone()
    require(row, 404)
    instance_info(target)
    result = message(call(target, "GetCommandResult", {"command_id": key}))
    require(result["command_id"] == key and result["device_id"] == row[0], 502)
    return dict(result, farm_id=farm_id, protocol_state=result["outcome"])
