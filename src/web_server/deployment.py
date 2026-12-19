"""仅从服务端配置选择受管主机和 Compose 清单。计划和执行严格分离。"""

import json
from pathlib import Path

from fastapi import APIRouter, Request

from .identity import admin
from .routes import Protected
from .store import digest, encode, now, require, stamp

router = APIRouter(route_class=Protected)


def configuration(r: Request, farm: str):
    require(admin(r), 403)
    config = r.app.state.config.get("deployment", {}).get(farm)
    require(config, 412, "未登记部署主机")
    return config


def settings(config: dict, names: list[str]):
    from deployment.service import DeploymentSettings

    return DeploymentSettings(
        configuration_endpoint=config["configuration_endpoint"],
        compose_file=Path(config["compose_file"]),
        project="windhub-business",
        enable_evaluator=config.get("enable_evaluator", False),
        managed_infrastructure=tuple(config.get("infrastructure", {}).items()),
        input_files=tuple(Path(v) for v in config.get("input_files", [])),
        resource_limits=tuple((name, *config["limits"][name]) for name in names),
    )


def approved(r: Request, farm: str) -> tuple[dict, str]:
    config = configuration(r, farm)
    row = r.app.state.db.execute(
        "SELECT plan FROM deployment_plan WHERE domain=? ORDER BY rowid DESC LIMIT 1", (farm,)
    ).fetchone()
    plan = json.loads(row[0]) if row else config["compose"]
    return plan, digest(encode([farm, plan, config["limits"]]))


def inspect(r: Request, farm: str) -> tuple[dict, dict]:
    from deployment.service import managed_plan

    config = configuration(r, farm)
    plan, basis = approved(r, farm)
    host = config["hostname"]
    address = config["address"]
    units = []
    managed = {}
    engines = set()
    networks_by_name = {}
    for node in plan["nodes"]:
        require(node["hostname"] == host and node["address"] == address, 412)
        for name in node["services"]:
            require(name in config["limits"] and name not in managed, 412)
            observed = managed_plan([name], settings(config, [name]))
            engines.add(observed["host"])
            require(len(engines) == 1, 409, "部署检查期间容器引擎发生变化")
            managed[name] = observed["plan_digest"]
            instance = observed["instances"][name]
            current = instance["current"]
            runtime = (
                "not-installed"
                if current is None
                else {"running": "running", "created": "stopped", "exited": "stopped"}.get(
                    current["state"], "unknown"
                )
            )
            networks = [
                dict(name=k, driver=observed["networks"][k][1]) for k in instance["networks"]
            ]
            networks_by_name.update({network["name"]: network for network in networks})
            units.append(
                dict(
                    id=name,
                    title=name,
                    hostId=host,
                    hostname=name,
                    networks=networks,
                    runtime=runtime,
                    manageable=True,
                    deleteSupported=False,
                    telemetry=None,
                    info=[dict(label="镜像摘要", value=instance["image"])],
                    health=None,
                )
            )
    version = digest(encode([basis, managed]))
    # 只有 Docker 引擎与容器是本次实测。不能从引擎可用推断 SSH、ICMP 或业务健康。
    checks = {}
    hosts = []
    if engines:
        checks[host] = dict(ping=None, ssh=None, engine="ready", status="ready")
        hosts.append(
            dict(
                id=host,
                address=address,
                sampledAt=stamp(now()),
                docker="running",
                managementReachability="reachable",
                observationReachability="reachable",
                firewall=dict(backend="未检查", rules="未检查"),
                usage=None,
                listening=None,
                published=None,
                networks=list(networks_by_name.values()),
            )
        )
    return dict(
        farm_id=farm,
        plan_digest=version,
        compose=plan,
        units=units,
        hosts=hosts,
        checks=checks,
        servers=config.get("servers", []),
        images=config["images"],
        plan=config["topology"],
        endpoints=config.get("endpoints", []),
        edges=config.get("edges", []),
    ), managed


@router.get("/deployment")
def deployment(r: Request, farm_id: str) -> dict:
    return inspect(r, farm_id)[0]


@router.get("/admin/runtime/overview")
def overview(r: Request, farm: str) -> dict:
    return inspect(r, farm)[0]


@router.post("/deployment/plans")
def save(r: Request, body: dict) -> dict:
    farm = body["farm_id"]
    config = configuration(r, farm)
    require(inspect(r, farm)[0]["plan_digest"] == body["plan_digest"], 409)
    plan = body["plan"]
    require(set(plan) == {"doc", "nodes", "baseline"} and len(plan["nodes"]) == 1)
    require(
        plan["doc"] == config["compose"]["doc"]
        and plan["baseline"] == config["compose"]["baseline"],
        412,
        "镜像与运行参数须来自受管清单",
    )
    node = plan["nodes"][0]
    require(set(node) == {"hostname", "address", "services"} and node["services"])
    require(set(node["services"]) <= config["limits"].keys())
    db = r.app.state.db
    db.execute(
        "INSERT INTO deployment_plan VALUES(?,?,?,?,?,?)",
        (r.state.op, farm, digest(encode([plan, r.state.op])), r.state.actor, encode(plan), now()),
    )
    return inspect(r, farm)[0]


@router.post("/deployment/actions")
def operate(r: Request, body: dict) -> dict:
    from deployment.service import create_stopped, start_managed, stop_managed

    farm = body["farm_id"]
    config = configuration(r, farm)
    require(len(body["targets"]) == 1)
    action = body["action"]
    execute = {"install": create_stopped, "start": start_managed, "stop": stop_managed}
    require(action in execute, 412, "不支持该部署动作")
    target = body["targets"][0]
    require(
        target["address"] == config["address"]
        and target.get("hostname", config["hostname"]) == config["hostname"],
        403,
    )
    view, managed = inspect(r, farm)
    require(view["plan_digest"] == body["plan_digest"], 409)
    name = target.get("id") or target.get("instance") or target.get("role")
    require(name in managed, 403)
    if action == "install":
        spec = view["compose"]["doc"]["services"][name]
        role = spec.get("x-wind-hub-role", name)
        require(target.get("role") == role and target.get("hostname") == config["hostname"], 409)
    actual = execute[action]([name], managed[name], settings(config, [name]))[name]
    return dict(
        farm_id=farm,
        action=action,
        operation_id=r.state.op,
        items=[dict(id=name, state="completed", actual=actual["state"])],
    )


@router.post("/admin/runtime/registration")
def registration(r: Request, body: dict) -> list:
    config = configuration(r, body["farm"])
    node = body["node"]
    same = node["hostname"] == config["hostname"] and node["address"] == config["address"]
    result = [
        dict(
            label="主机登记",
            state="pass" if same else "fail",
            detail="已登记受管主机" if same else "该主机未纳入受管范围",
        )
    ]
    if same:
        _, managed = inspect(r, body["farm"])
        result.append(
            dict(
                label="容器引擎",
                state="pass" if managed else "skip",
                detail=f"已校核 {len(managed)} 个服务",
            )
        )
    return result


@router.get("/admin/runtime/admin")
def modules(r: Request, farm_id: str) -> dict:
    from fastapi import HTTPException

    from .rpc import binding, call, instance_info

    require(admin(r), 403)
    config = r.app.state.config
    desired = call(binding(r, farm_id, "configuration"), "GetDatabaseInfo").config_hash
    view = inspect(r, farm_id)[0] if farm_id in config.get("deployment", {}) else None
    containers = {unit["id"]: unit["runtime"] for unit in view["units"]} if view else {}
    entries = []
    for target in config["bindings"][farm_id]:
        name = target.get("compose_name", target["id"])
        item = dict(
            id=name,
            name=target["id"],
            role=target["service"],
            hostId=target["endpoint"],
            state="unreachable",
            configHash=None,
            manageable=target["service"] != "configuration" and name in containers,
        )
        try:
            instance_info(target)
            status = call(target, "GetServiceStatus", common=True)
            item.update(
                state={2: "running", 3: "degraded", 4: "degraded", 5: "degraded"}.get(
                    status.runtime_state, "unknown"
                ),
                configHash=status.config_hash,
            )
        except HTTPException as exc:
            if exc.status_code in (503, 504) and containers.get(name) in (
                "stopped",
                "not-installed",
            ):
                item["state"] = containers[name]
        entries.append(item)
    stage = r.app.state.validation.get((r.state.sid, farm_id), {})
    version = view["plan_digest"] if view else None
    if stage.get("config") != desired or stage.get("digest") != version:
        stage = {}
    history = [
        dict(id=row[0], label=row[1] + " · " + row[2], time=stamp(row[3]))
        for row in r.app.state.db.execute(
            "SELECT id,action,result,at_ms FROM audit WHERE farm_id=? "
            "AND action LIKE '%/admin/runtime/admin' ORDER BY seq DESC LIMIT 50",
            (farm_id,),
        )
    ]
    return dict(
        modules=entries,
        desiredConfigHash=desired,
        history=history,
        deployment=dict(phase=stage.get("phase", "plan"), checks=stage.get("checks", [])),
        plan_digest=version,
    )


@router.post("/admin/runtime/admin")
def module_action(r: Request, farm_id: str, body: dict) -> dict:
    from .rpc import call, instance_info

    config = configuration(r, farm_id)
    r.state.farm = farm_id
    current = modules(r, farm_id)
    require(current["desiredConfigHash"] == body["config_hash"], 409)
    action = body["action"]
    key = (r.state.sid, farm_id)
    if action in {"plan", "validate", "deploy"}:
        view, managed = inspect(r, farm_id)
        selected = [
            b["compose_name"]
            for b in r.app.state.config["bindings"][farm_id]
            if b["service"] != "configuration" and b.get("compose_name") in managed
        ]
        require(selected, 412)
        checks = [
            dict(id=name, label=name, status="ready", detail=managed[name]) for name in selected
        ]
        phase = {"plan": "plan", "validate": "validated", "deploy": "applied"}[action]
        from deployment.service import create_stopped, managed_plan

        require(view["plan_digest"] == current["plan_digest"], 409)
        setup = settings(config, selected)
        batch = managed_plan(selected, setup)["plan_digest"]
        if action == "deploy":
            stage = r.app.state.validation.get(key, {})
            require(
                current["deployment"]["phase"] == "validated"
                and current["plan_digest"] == body["plan_digest"]
                and stage.get("batch") == batch,
                409,
                "部署计划发生变化，请重新校验",
            )
            r.app.state.validation.pop(key)
            create_stopped(selected, stage["batch"], setup)
        r.app.state.validation[key] = dict(
            phase=phase,
            checks=checks,
            digest=view["plan_digest"],
            config=current["desiredConfigHash"],
            batch=batch,
        )
    else:
        name = body["id"]
        candidates = [
            b
            for b in r.app.state.config["bindings"][farm_id]
            if b.get("compose_name") == name and b["service"] != "configuration"
        ]
        require(len(candidates) == 1 and name in config["limits"], 403)
        target = candidates[0]
        if action == "reload":
            instance_info(target)
            receipt = call(target, "ReloadConfig", {"request_id": r.state.op}, common=True)
            require(
                receipt.result in (1, 2) and receipt.config_hash == current["desiredConfigHash"],
                412,
            )
        else:
            require(action in ("start", "stop"))
            operate(
                r,
                dict(
                    farm_id=farm_id,
                    plan_digest=body["plan_digest"],
                    action=action,
                    targets=[dict(id=name, address=config["address"])],
                ),
            )
    if action in {"start", "stop"}:
        r.app.state.validation.pop(key, None)
    return modules(r, farm_id)


@router.get("/admin/runtime/storage")
def storage_stats(r: Request, farm_id: str) -> dict:
    from .rpc import binding, call

    require(admin(r), 403)
    reply = call(
        binding(r, farm_id, "storage_service"), "GetStorageStats", dict(wind_farm_id=farm_id)
    )
    return dict(
        persistedRows=reply.persisted_rows_total,
        bufferRows=reply.buffer_rows,
        writeUnknown=reply.write_unknown_total,
        partitions=[
            dict(
                topic=item.topic,
                partition=item.partition,
                lag=item.lag,
                lastConfirmedOffset=item.last_confirmed_offset,
                blockReason=item.block_reason,
            )
            for item in reply.partitions
        ],
    )
