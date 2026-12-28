"""生效方案、试验、调节、评价及重算。"""

from typing import Any

from fastapi import APIRouter, Request

from web_server.domain.exceptions import Reason, RejectedError, require
from web_server.infrastructure.adapters.inbound.access import authorize
from web_server.infrastructure.adapters.inbound.confirmation import consume
from web_server.infrastructure.adapters.inbound.pagination import page
from web_server.infrastructure.adapters.inbound.routes import Protected, external
from web_server.infrastructure.adapters.outbound.config_codec import (
    EvaluationConfig,
    effective,
    evaluation_config,
)
from web_server.infrastructure.adapters.outbound.rpc import binding, call_data, cursor, revision

router = APIRouter(route_class=Protected)
EM = "energy_manager"
EE = "energy_evaluator"


def plans(r: Request, farm: str) -> dict[str, Any]:
    authorize(r, farm)
    model, version, _ = effective(binding(r, farm, EM), farm)
    rows = []
    for data in model.trial_plans:
        data["channel"] = data["channel"].removeprefix("CONTROL_CHANNEL_")
        allowed = data["enabled"] and model.enabled
        data.update(
            config_hash=version,
            can_start=allowed,
            reason="" if allowed else "方案或服务未启用",
            recovery_policy="按生效方案恢复并核实反馈",
        )
        rows.append(data)
    return page(r, rows, version)


def preflight(r: Request, action: str, data: dict[str, Any]) -> dict[str, Any]:
    farm = data["farm_id"]
    authorize(r, farm, action)
    target = binding(r, farm, EM)
    model, version, runtime = external(r, lambda: effective(target, farm))
    require(model.enabled, Reason.PRECONDITION, "控制服务未启用")
    if action == "trials":
        plan = next((p for p in model.trial_plans if p["plan_id"] == data["plan_id"]), None)
        if plan is None:
            raise RejectedError(Reason.CONFLICT, "试验计划不存在")
        require(
            plan["enabled"]
            and version == data["config_hash"]
            and list(plan["device_ids"]) == data["confirmed_device_ids"],
            Reason.CONFLICT,
        )
        targets = list(plan["device_ids"])
    else:
        require(action in {"energy.enable", "energy.target"})
        if action == "energy.enable" and data.get("scope") == "CONTROL_SCOPE_MODE":
            channels = {
                "CONTROL_MODE_" + m: ("Q" if m in ("AVC", "PVR") else "P")
                for m in ("AGC", "AVC", "PFR", "INR", "PVR")
            }
            channel = channels.get(str(data.get("control_mode")))
            require(
                channel and data.get("channel") == "CONTROL_CHANNEL_" + channel,
                Reason.INVALID,
                "控制模式与通道不一致",
            )
        device = data.get("device_id")
        require(not device or device in model.device_ids, Reason.FORBIDDEN)
        targets = [device or farm]
    return {
        "config_hash": version,
        "version": version,
        "targets": targets,
        "count": len(targets),
        "runtime_instance_id": runtime,
    }


def checked_control(r: Request, action: str, body: dict[str, Any]) -> None:
    baseline = preflight(r, action, body)
    check = consume(r, action, body)
    require(
        all(check.get(key) == value for key, value in baseline.items()),
        Reason.CONFLICT,
        "控制实例、配置或对象已变化，请重新核对",
    )


@router.post("/energy/enable")
@router.post("/energy/target")
def control(r: Request, body: dict[str, Any]) -> dict[str, Any]:
    action = "energy." + r.url.path.rsplit("/", 1)[1]
    require(body.get("request_id") == r.state.op)
    checked_control(r, action, body)
    target = binding(r, body.pop("farm_id"), EM)
    body.pop("confirmation_id")
    method = "SetControlEnabled" if action == "energy.enable" else "SetControlTarget"
    return external(r, lambda: call_data(target, method, body))


def status(data: dict[str, Any]) -> dict[str, Any]:
    return {**data, "can_abort": data["phase"] in {"WAITING", "APPLYING", "RECOVERING"}}


@router.post("/trials", status_code=202)
def start(r: Request, body: dict[str, Any]) -> dict[str, Any]:
    checked_control(r, "trials", body)
    body.pop("confirmation_id")
    target = binding(r, body["farm_id"], EM)
    request = {**body, "request_id": r.state.op}
    result = external(r, lambda: call_data(target, "StartTrial", request))
    return status(result)


@router.post("/trials/{trial}/abort", status_code=202)
def abort(r: Request, trial: str, body: dict[str, Any]) -> dict[str, Any]:
    farm = body["farm_id"]
    authorize(r, farm, "trials.abort")
    target = binding(r, farm, EM)
    request = {**body, "trial_id": trial, "request_id": r.state.op}
    return status(external(r, lambda: call_data(target, "AbortTrial", request)))


@router.get("/trials/{trial}")
def trial_detail(r: Request, farm_id: str, trial: str) -> dict[str, Any]:
    authorize(r, farm_id)
    target = binding(r, farm_id, EM)
    result = external(
        r, lambda: call_data(target, "GetTrial", {"farm_id": farm_id, "trial_id": trial})
    )
    require(binding(r, farm_id, EM) == target, Reason.CONFLICT)
    return status(result)


@router.get("/trials")
@router.get("/trials/{trial}/rounds")
def trials(r: Request, farm_id: str, page_size: int = 100, trial: str = "") -> dict[str, Any]:
    authorize(r, farm_id)
    require(1 <= page_size <= 500)
    target = binding(r, farm_id, EM)
    version = revision(r, target)
    query = {"farm_id": farm_id, "page_size": page_size, "cursor": cursor(r, version)}
    require(not trial or "/rounds" in r.url.path)
    if trial:
        query["trial_id"] = trial
    response = call_data(target, "ListTrialRounds", query)
    if trial:
        items = response["rounds"]
        for item in items:
            item["status"] = status(item["status"])
            item.setdefault("ended_at", None)
    else:
        items = [status(row) for row in response["trials"]]
    return {
        "items": items,
        "snapshot": version,
        "total": None,
        "next_cursor": cursor(r, version, response["next_cursor"]),
    }


def evaluator(r: Request, farm_id: str) -> tuple[dict[str, Any], EvaluationConfig, str]:
    authorize(r, farm_id)
    target = binding(r, farm_id, EE)
    return evaluation_config(target, farm_id)


def rules(r: Request, farm_id: str) -> dict[str, Any]:
    _, config, version = evaluator(r, farm_id)
    rows = config.rules
    return page(r, rows, version)


@router.get("/evaluations")
@router.get("/statistics")
def results(r: Request, farm_id: str, page_size: int = 100) -> dict[str, Any]:
    require(1 <= page_size <= 500)
    target, config, version = evaluator(r, farm_id)
    groups = config.groups
    q = r.query_params
    level = q.get("target_scope", "").upper()
    if not level:
        require(len(groups) == 1, Reason.PRECONDITION, "请选择评价对象层级")
        level = next(iter(groups))
    ids = q.getlist("target_ids") or sorted(groups.get(level, set()))
    require(ids and set(ids) <= groups.get(level, set()), Reason.FORBIDDEN)
    scope = {
        "farm_id": farm_id,
        "target_scope": level,
        "target_ids": ids,
        "window": {"start": q["from"], "end": q["to"]},
    }
    query: dict[str, Any] = {"scope": scope}
    if "batch_id" in q:
        query["batch_id"] = q["batch_id"]
    if r.url.path.endswith("/statistics"):
        query.update(group_by=q.get("group_by", "OBJECT"), metrics=q.getlist("metrics"))
        result = call_data(target, "GetStatistics", query)
        for bucket in result["buckets"]:
            for key in ("incomplete", "exempt"):
                bucket[key] = int(bucket[key])
        return result
    if "trial_id" in q:
        query["trial_id"] = q["trial_id"]
    query.update(page_size=page_size, page_token=cursor(r, version), verdicts=q.getlist("verdicts"))
    coverage_only = q.get("coverage_only") == "1"
    if coverage_only:
        query["coverage_only"] = True
    result = call_data(target, "ListEvents", query)
    return {
        "items": result["segments" if coverage_only else "items"],
        "snapshot": result["snapshot"],
        "total": int(result["total"]),
        "coverage": result.get("coverage", {}),
        "next_cursor": cursor(r, version, result["next_page_token"]),
    }


@router.get("/evaluations/{key}")
def event(r: Request, farm_id: str, key: str) -> dict[str, Any]:
    authorize(r, farm_id)
    return call_data(binding(r, farm_id, EE), "GetEvent", {"farm_id": farm_id, "result_id": key})


@router.get("/evaluation-tasks")
def evaluation_tasks(r: Request, farm_id: str) -> dict[str, Any]:
    _, config, version = evaluator(r, farm_id)
    return {"items": config.tasks, "version": version}


@router.post("/replays", status_code=202)
@router.post("/evaluation-deletions", status_code=202)
def operation(r: Request, body: dict[str, Any]) -> dict[str, Any]:
    farm = body.pop("farm_id")
    deleting = r.url.path.endswith("/evaluation-deletions")
    authorize(r, farm, "evaluations.delete" if deleting else "replays")
    scope = body["scope"]
    require(
        isinstance(scope, dict)
        and set(scope) <= {"farm_id", "target_ids", "target_scope", "window"}
    )
    require(scope.get("farm_id") == farm, Reason.FORBIDDEN)
    ids = scope.get("target_ids", [])
    all_targets = body.get("all_targets", False)
    window = scope.get("window")
    require(
        isinstance(ids, list)
        and all(isinstance(v, str) and v.strip() for v in ids)
        and len(set(ids)) == len(ids)
        and isinstance(all_targets, bool)
        and all_targets != bool(ids)
        and isinstance(window, dict)
        and set(window) == {"start", "end"}
        and ("persist" not in body or (not deleting and isinstance(body["persist"], bool)))
    )
    require(set(body) <= {"task_id", "scope", "persist", "all_targets", "version"})
    target, config, version = evaluator(r, farm)
    require(body.pop("version") == version, Reason.CONFLICT, "评价配置已变化")
    task = next((t for t in config.tasks if t["id"] == body["task_id"]), None)
    require(
        task
        and task["level"] == scope["target_scope"]
        and set(scope.get("target_ids", [])) <= set(task["targets"]),
        Reason.FORBIDDEN,
    )
    method = "DeleteResults" if deleting else "StartReplay"
    return external(r, lambda: call_data(target, method, {**body, "request_id": r.state.op}))


@router.get("/evaluation-operations")
def list_operations(r: Request, farm_id: str) -> dict[str, Any]:
    authorize(r, farm_id)
    return call_data(binding(r, farm_id, EE), "ListOperations", {"farm_id": farm_id})


@router.get("/evaluation-operations/{key}")
def get_operation(r: Request, farm_id: str, key: str) -> dict[str, Any]:
    authorize(r, farm_id)
    return call_data(
        binding(r, farm_id, EE), "GetOperation", {"farm_id": farm_id, "operation_id": key}
    )


@router.post("/evaluation-operations/{key}/cancel")
def cancel_operation(r: Request, key: str, body: dict[str, Any]) -> dict[str, Any]:
    farm = body["farm_id"]
    op = get_operation(r, farm, key)
    require(op.get("method") in {"StartReplay", "DeleteResults"}, Reason.FORBIDDEN)
    authorize(r, farm, "evaluations.delete" if op["method"] == "DeleteResults" else "replays")
    target = dict(binding(r, farm, EE))
    credentials = dict(target["credentials"])
    credentials["CancelOperation"] = credentials.get(op["method"])
    target["credentials"] = credentials
    return external(
        r, lambda: call_data(target, "CancelOperation", {"farm_id": farm, "operation_id": key})
    )


@router.get("/energy/draft")
def draft(r: Request, farm_id: str, base_digest: str) -> dict[str, Any]:
    import json

    authorize(r, farm_id)
    project = r.app.state.project
    project.check(base_digest)
    require(farm_id in project.farms(), Reason.MISSING)
    row = r.app.state.db.execute(
        "SELECT revision,groups_json FROM control_draft WHERE farm=? AND base=?",
        (farm_id, base_digest),
    ).fetchone()
    return {
        "farm_id": farm_id,
        "base_digest": base_digest,
        "revision": row[0] if row else 0,
        "groups": json.loads(row[1]) if row else {},
    }


@router.post("/energy/draft")
def save_draft(r: Request, body: dict[str, Any]) -> dict[str, Any]:
    from web_server.infrastructure.persistence.store import encode

    farm, base = body["farm_id"], body["base_digest"]
    authorize(r, farm, "energy.draft")
    current = draft(r, farm, base)
    require(current["revision"] == body["revision"], Reason.CONFLICT, "草稿已更新")
    groups = body["groups"]
    require(isinstance(groups, dict) and len(groups) <= 2000)
    for name, item in groups.items():
        require(
            len(name.split(":")) == 4
            and name.split(":")[0]
            and isinstance(item, dict)
            and set(item) <= {"values", "order", "curve", "bindings"}
        )
        require(
            isinstance(item.get("values"), dict)
            and all(type(v) in (float, bool, int, str) for v in item["values"].values())
        )
        require(all(isinstance(item[k], list) for k in set(item) - {"values"}))
    r.app.state.db.execute(
        "INSERT OR REPLACE INTO control_draft VALUES(?,?,?,?,?,?)",
        (farm, base, current["revision"] + 1, encode(groups), r.state.actor, r.state.op),
    )
    return draft(r, farm, base)
