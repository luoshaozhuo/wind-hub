"""生效方案、试验、调节、评价及重算。"""

from typing import Any

from fastapi import APIRouter, HTTPException, Request

from .config_codec import EnergyEvaluatorServiceConfig, effective, evaluation_config
from .governance import consume
from .identity import authorize
from .routes import Protected
from .rpc import binding, call, cursor, message, revision
from .store import page, require

router = APIRouter(route_class=Protected)
EM = "energy_manager"
EE = "energy_evaluator"


def plans(r: Request, farm: str) -> dict[str, Any]:
    authorize(r, farm)
    model, version, _ = effective(binding(r, farm, EM), farm)
    rows = []
    for item in model.trial_plans:
        data = message(item)
        data["channel"] = data["channel"].removeprefix("CONTROL_CHANNEL_")
        allowed = item.enabled and model.enabled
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
    model, version, runtime = effective(binding(r, farm, EM), farm)
    require(model.enabled, 412, "控制服务未启用")
    if action == "trials":
        plan = next((p for p in model.trial_plans if p.plan_id == data["plan_id"]), None)
        if plan is None:
            raise HTTPException(409, "试验计划不存在")
        require(
            plan.enabled
            and version == data["config_hash"]
            and list(plan.device_ids) == data["confirmed_device_ids"],
            409,
        )
        targets = list(plan.device_ids)
    else:
        require(action in {"energy.enable", "energy.target"})
        device = data.get("device_id")
        require(not device or device in {item.device_id for item in model.device_bindings}, 403)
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
        409,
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
    return message(call(target, method, body))


def status(data: dict[str, Any]) -> dict[str, Any]:
    return {**data, "can_abort": data["phase"] in {"WAITING", "APPLYING", "RECOVERING"}}


@router.post("/trials", status_code=202)
def start(r: Request, body: dict[str, Any]) -> dict[str, Any]:
    checked_control(r, "trials", body)
    body.pop("confirmation_id")
    result = call(binding(r, body["farm_id"], EM), "StartTrial", {**body, "request_id": r.state.op})
    return status(message(result))


@router.post("/trials/{trial}/abort", status_code=202)
def abort(r: Request, trial: str, body: dict[str, Any]) -> dict[str, Any]:
    farm = body["farm_id"]
    authorize(r, farm, "trials.abort")
    return status(
        message(
            call(
                binding(r, farm, EM),
                "AbortTrial",
                {**body, "trial_id": trial, "request_id": r.state.op},
            )
        )
    )


@router.get("/trials/{trial}")
def trial_detail(r: Request, farm_id: str, trial: str) -> dict[str, Any]:
    authorize(r, farm_id)
    return status(
        message(call(binding(r, farm_id, EM), "GetTrial", {"farm_id": farm_id, "trial_id": trial}))
    )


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
    response = call(target, "ListTrialRounds", query)
    if trial:
        items = [message(row) for row in response.rounds]
        for item in items:
            item["status"] = status(item["status"])
            item.setdefault("ended_at", None)
    else:
        items = [status(message(row)) for row in response.trials]
    return {
        "items": items,
        "snapshot": version,
        "total": None,
        "next_cursor": cursor(r, version, response.next_cursor),
    }


def evaluator(r: Request, farm_id: str) -> tuple[dict[str, Any], EnergyEvaluatorServiceConfig, str]:
    authorize(r, farm_id)
    target = binding(r, farm_id, EE)
    return evaluation_config(target, farm_id)


def condition_text(condition: Any) -> str:
    if condition.HasField("predicate"):
        predicate = condition.predicate
        threshold = predicate.threshold
        field = threshold.WhichOneof("value")
        require(field, 502, "评价阈值缺少参数值")
        return (
            f"{predicate.variable} {predicate.comparison} "
            f"{getattr(threshold, field)} {threshold.unit}"
        ).strip()
    if condition.HasField("group"):
        separator = f" {condition.group.mode} "
        return "(" + separator.join(condition_text(term) for term in condition.group.terms) + ")"
    return ""


def rules(r: Request, farm_id: str) -> dict[str, Any]:
    _, config, version = evaluator(r, farm_id)
    bases = {basis.id: basis for basis in config.bases if basis.farm_id == farm_id}
    enabled = {task.rule_id for task in config.tasks if task.enabled}
    rows = []
    for rule in config.rules:
        require(rule.basis_id in bases, 502)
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
    return page(r, rows, version)


@router.get("/evaluations")
@router.get("/statistics")
def results(r: Request, farm_id: str, page_size: int = 100) -> dict[str, Any]:
    require(1 <= page_size <= 500)
    target, config, version = evaluator(r, farm_id)
    groups: dict[str, set[str]] = {}
    for task in config.tasks:
        groups.setdefault(task.options.target_scope.upper(), set()).update(task.options.target_ids)
    q = r.query_params
    level = q.get("target_scope", "").upper()
    if not level:
        require(len(groups) == 1, 412, "请选择评价对象层级")
        level = next(iter(groups))
    ids = q.getlist("target_ids") or sorted(groups.get(level, set()))
    require(ids and set(ids) <= groups.get(level, set()), 403)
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
        result = message(call(target, "GetStatistics", query))
        for bucket in result["buckets"]:
            for key in ("incomplete", "exempt"):
                bucket[key] = int(bucket[key])
        return result
    if "trial_id" in q:
        query["trial_id"] = q["trial_id"]
    query.update(page_size=page_size, page_token=cursor(r, version), verdicts=q.getlist("verdicts"))
    result = call(target, "ListEvents", query)
    return {
        "items": [message(row) for row in result.items],
        "snapshot": result.snapshot,
        "total": result.total,
        "coverage": message(result.coverage),
        "next_cursor": cursor(r, version, result.next_page_token),
    }


@router.get("/evaluations/{key}")
def event(r: Request, farm_id: str, key: str) -> dict[str, Any]:
    authorize(r, farm_id)
    return message(
        call(binding(r, farm_id, EE), "GetEvent", {"farm_id": farm_id, "result_id": key})
    )


@router.post("/evaluations/{key}/reviews")
def review(r: Request, key: str, body: dict[str, Any]) -> dict[str, Any]:
    farm = body.pop("farm_id")
    authorize(r, farm, "evaluations.review")
    body.update(request_id=r.state.op, key={"farm_id": farm, "result_id": key})
    return message(call(binding(r, farm, EE), "ReviewEvent", body))


@router.post("/replays", status_code=202)
def replay(r: Request, body: dict[str, Any]) -> dict[str, Any]:
    farm = body.pop("farm_id")
    authorize(r, farm, "replays")
    scope = body["scope"]
    require(
        isinstance(scope, dict)
        and set(scope) <= {"farm_id", "target_ids", "target_scope", "window"}
    )
    require(scope["farm_id"] == farm, 403)
    return message(call(binding(r, farm, EE), "StartReplay", {**body, "request_id": r.state.op}))


@router.get("/replays/{key}")
def replay_result(r: Request, farm_id: str, key: str) -> dict[str, Any]:
    authorize(r, farm_id)
    return message(
        call(binding(r, farm_id, EE), "GetReplay", {"farm_id": farm_id, "batch_id": key})
    )


@router.get("/energy/draft")
def draft(r: Request, farm_id: str, base_digest: str) -> dict[str, Any]:
    import json

    authorize(r, farm_id)
    project = r.app.state.project
    project.check(base_digest)
    require(farm_id in project.farms(), 404)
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
    from .store import encode

    farm, base = body["farm_id"], body["base_digest"]
    authorize(r, farm, "energy.draft")
    current = draft(r, farm, base)
    require(current["revision"] == body["revision"], 409, "草稿已更新")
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
