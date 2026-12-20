"""仅从服务端配置选择受管主机和 Compose 清单。计划和执行严格分离。"""

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request

from deployment.service import DeploymentSettings, EngineUnavailableError
from web_server.infrastructure.adapters.inbound.access import admin
from web_server.infrastructure.adapters.inbound.routes import Protected
from web_server.infrastructure.persistence.store import digest, encode, now, require, stamp

router = APIRouter(route_class=Protected)


def configuration(r: Request, farm: str) -> dict[str, Any]:
    require(admin(r), 403)
    config = r.app.state.config.get("deployment", {}).get(farm)
    require(config, 412, "未登记部署主机")
    return dict(config)


def settings(config: dict[str, Any], names: list[str]) -> DeploymentSettings:
    return DeploymentSettings(
        docker_context=config.get("docker_context", ""),
        engine_id=config.get("engine_id", ""),
        configuration_endpoint=config["configuration_endpoint"],
        compose_file=Path(config["compose_file"]),
        project="windhub-business",
        enable_evaluator=config.get("enable_evaluator", False),
        managed_infrastructure=tuple(config.get("infrastructure", {}).items()),
        input_files=tuple(Path(v) for v in config.get("input_files", [])),
        resource_limits=tuple((name, *config["limits"][name]) for name in names),
    )


def registered(config: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """主机、引擎和资源限额只能来自服务端登记。"""
    entries = config.get("hosts", [config])
    require(isinstance(entries, list) and entries, 412)
    hosts = {item["hostname"]: item for item in entries}
    require(len(hosts) == len(entries) == len({item["address"] for item in entries}), 412)
    if len(entries) > 1:
        for field in ("docker_context", "engine_id"):
            require(
                all(item.get(field) for item in entries)
                and len({item[field] for item in entries}) == len(entries),
                412,
            )
    return hosts


def owner(config: dict[str, Any], plan: dict[str, Any], name: str) -> dict[str, Any]:
    nodes = [node for node in plan["nodes"] if name in node["services"]]
    require(len(nodes) == 1, 403)
    return registered(config)[nodes[0]["hostname"]]


def approved(r: Request, farm: str) -> tuple[dict[str, Any], str]:
    config = configuration(r, farm)
    row = r.app.state.db.execute(
        "SELECT plan FROM deployment_plan WHERE domain=? ORDER BY rowid DESC LIMIT 1", (farm,)
    ).fetchone()
    plan = json.loads(row[0]) if row else config["compose"]
    return plan, digest(encode([farm, plan, registered(config)]))


class HostUnavailableError(EngineUnavailableError):
    def __init__(self, host: str) -> None:
        self.host = host
        super().__init__("registered engine unavailable")


def inspect(
    r: Request, farm: str, candidate: dict[str, Any] | None = None
) -> tuple[dict[str, Any], dict[str, Any]]:
    from deployment.service import managed_plan, verify_domain_owners

    config = configuration(r, farm)
    plan, basis = approved(r, farm)
    registry = registered(config)
    if candidate is not None:
        plan = candidate
        basis = digest(encode([farm, plan, registry]))
    require(isinstance(plan["nodes"], list) and plan["nodes"])
    units = []
    managed = {}
    checks = {}
    hosts = []
    identities: set[str] = set()
    assignments: dict[str, dict[str, str]] = {key: {} for key in registry}
    engines: set[str] = set()
    for node in plan["nodes"]:
        require(isinstance(node, dict) and set(node) == {"hostname", "address", "services"})
        host, address = node["hostname"], node["address"]
        require(isinstance(host, str) and host in registry and host not in checks, 412)
        entry = registry[host]
        require(entry["address"] == address, 412)
        names = node["services"]
        require(isinstance(names, list) and names)
        networks_by_name = {}
        engine: str | None = None
        for name in names:
            require(isinstance(name, str) and name in entry["limits"] and name not in managed, 412)
            require(name in plan["doc"]["services"], 412)
            try:
                observed = managed_plan([name], settings(entry, [name]))
            except EngineUnavailableError as exc:
                raise HostUnavailableError(host) from exc
            if engine is None:
                engine = str(observed["host"])
                require(engine not in engines, 409, "重复的容器引擎")
                engines.add(engine)
            require(engine == observed["host"], 409, "部署检查期间容器引擎发生变化")
            managed[name] = observed["plan_digest"]
            instance = observed["instances"][name]
            identity = instance["service_id"]
            assignments[host][name] = identity
            if identity:
                require(identity not in identities, 409, "跨主机服务标识重复")
                identities.add(identity)
            current = instance["current"]
            runtime = (
                "not-installed"
                if current is None
                else {"running": "running", "created": "stopped", "exited": "stopped"}.get(
                    current["state"], "unknown"
                )
            )
            networks = [
                {"name": k, "driver": observed["networks"][k][1]} for k in instance["networks"]
            ]
            networks_by_name.update({network["name"]: network for network in networks})
            units.append(
                {
                    "id": name,
                    "title": name,
                    "hostId": host,
                    "hostname": name,
                    "networks": networks,
                    "runtime": runtime,
                    "manageable": True,
                    "deleteSupported": False,
                    "telemetry": None,
                    "info": [{"label": "镜像摘要", "value": instance["image"]}],
                    "health": None,
                }
            )
        checks[host] = {"ping": None, "ssh": None, "engine": "ready", "status": "ready"}
        hosts.append(
            {
                "id": host,
                "address": address,
                "sampledAt": stamp(now()),
                "docker": "running",
                "managementReachability": "reachable",
                "observationReachability": "not-checked",
                "firewall": {"backend": "未检查", "rules": "未检查"},
                "usage": None,
                "listening": None,
                "published": None,
                "networks": list(networks_by_name.values()),
            }
        )
    if len(registry) > 1:
        for host, local in assignments.items():
            remote = {
                name: identity
                for other, group in assignments.items()
                if other != host
                for name, identity in group.items()
            }
            try:
                verify_domain_owners(settings(registry[host], []), local, remote)
            except EngineUnavailableError as exc:
                raise HostUnavailableError(host) from exc
    return {
        "farm_id": farm,
        "plan_digest": digest(encode([basis, managed])),
        "compose": plan,
        "units": units,
        "hosts": hosts,
        "checks": checks,
        "servers": config.get("servers", []),
        "images": config["images"],
        "plan": config["topology"],
        "endpoints": config.get("endpoints", []),
        "edges": config.get("edges", []),
    }, managed


def observed_deployment(r: Request, farm: str) -> dict[str, Any]:
    """仅查询可回退到相同登记和计划的末次样本。任何变更必须重新取得完整实况。"""
    from copy import deepcopy

    _, basis = approved(r, farm)
    cache = r.app.state.last_deployment
    try:
        view, _ = inspect(r, farm)
    except HostUnavailableError as exc:
        previous = cache.get(farm)
        if not previous or previous[0] != basis:
            raise HTTPException(503, "引擎不可达，尚无匹配的部署快照") from exc
        view = deepcopy(previous[1])
        view.pop("plan_digest", None)
        at = now()
        view.update(stale=True, failedAt=stamp(at), failedHost=exc.host)
        for host in view["hosts"]:
            failed = host["id"] == exc.host
            if failed:
                host["lastRetryAt"] = stamp(at)
            host.update(
                docker="unknown",
                managementReachability="unreachable" if failed else "not-checked",
                observationReachability="not-checked",
            )
            view["checks"][host["id"]].update(
                engine="unavailable" if failed else "unchecked",
                status="offline" if failed else "engine",
            )
        for unit in view["units"]:
            unit.update(lastRuntime=unit["runtime"], runtime="unknown", manageable=False)
        return view
    cache[farm] = (basis, deepcopy(view))
    return view


@router.get("/deployment")
def deployment(r: Request, farm_id: str) -> dict[str, Any]:
    return observed_deployment(r, farm_id)


@router.get("/admin/runtime/overview")
def overview(r: Request, farm: str) -> dict[str, Any]:
    return observed_deployment(r, farm)


@router.post("/deployment/plans")
def save(r: Request, body: dict[str, Any]) -> dict[str, Any]:
    farm = body["farm_id"]
    config = configuration(r, farm)
    require(inspect(r, farm)[0]["plan_digest"] == body["plan_digest"], 409)
    plan = body["plan"]
    require(set(plan) == {"doc", "nodes", "baseline"})
    require(
        plan["doc"] == config["compose"]["doc"]
        and plan["baseline"] == config["compose"]["baseline"],
        412,
        "镜像与运行参数须来自受管清单",
    )
    validated, _ = inspect(r, farm, plan)
    db = r.app.state.db
    db.execute(
        "INSERT INTO deployment_plan VALUES(?,?,?,?,?,?)",
        (r.state.op, farm, digest(encode([plan, r.state.op])), r.state.actor, encode(plan), now()),
    )
    return validated


def record_items(
    r: Request,
    host: str,
    names: list[str],
    state: str,
    actual: dict[str, dict[str, Any]] | None = None,
) -> None:
    """在外部动作前后分开提交，异常或进程退出时仍能逐项回读。"""
    db = r.app.state.db
    with db:
        for name in names:
            item = {"hostId": host, "id": name, "state": state}
            if actual is not None:
                item["actual"] = actual[name]["state"]
            db.execute(
                """INSERT INTO operation_item VALUES('web',?,'deployment',?,?,?,?,?)
            ON CONFLICT(domain,op_id,action,target) DO UPDATE SET state=excluded.state,
            receipt=excluded.receipt""",
                (r.state.op, name, r.state.op, host, state, encode(item)),
            )


@router.post("/deployment/actions")
def operate(r: Request, body: dict[str, Any]) -> dict[str, Any]:
    from deployment.service import create_stopped, start_managed, stop_managed

    farm = body["farm_id"]
    config = configuration(r, farm)
    require(len(body["targets"]) == 1)
    action = body["action"]
    execute = {"install": create_stopped, "start": start_managed, "stop": stop_managed}
    require(action in execute, 412, "不支持该部署动作")
    target = body["targets"][0]
    view, managed = inspect(r, farm)
    require(view["plan_digest"] == body["plan_digest"], 409)
    name = target.get("id") or target.get("instance") or target.get("role")
    require(name in managed, 403)
    config = owner(config, view["compose"], name)
    require(
        target["address"] == config["address"]
        and target.get("hostname", config["hostname"]) == config["hostname"],
        403,
    )
    if action == "install":
        spec = view["compose"]["doc"]["services"][name]
        role = spec.get("x-wind-hub-role", name)
        require(target.get("role") == role and target.get("hostname") == config["hostname"], 409)
    host = config["hostname"]
    setup = settings(config, [name])
    record_items(r, host, [name], "unknown")
    try:
        actual = execute[action]([name], managed[name], setup)[name]
    except Exception as exc:
        raise HTTPException(503, "执行结果待核对，请按操作编号查询") from exc
    record_items(r, host, [name], "completed", {name: actual})
    return {
        "farm_id": farm,
        "action": action,
        "operation_id": r.state.op,
        "items": [
            {
                "id": name,
                "hostId": config["hostname"],
                "state": "completed",
                "actual": actual["state"],
            }
        ],
    }


@router.post("/admin/runtime/registration")
def registration(r: Request, body: dict[str, Any]) -> list[Any]:
    config = configuration(r, body["farm"])
    node = body["node"]
    entry = registered(config).get(node["hostname"])
    same = entry is not None and node["address"] == entry["address"]
    result = [
        {
            "label": "主机登记",
            "state": "pass" if same else "fail",
            "detail": "已登记受管主机" if same else "该主机未纳入受管范围",
        }
    ]
    if same:
        view, _ = inspect(r, body["farm"])
        managed = [unit for unit in view["units"] if unit["hostId"] == node["hostname"]]
        result.append(
            {
                "label": "容器引擎",
                "state": "pass" if managed else "skip",
                "detail": f"已校核 {len(managed)} 个服务",
            }
        )
    return result


@router.get("/admin/runtime/admin")
def modules(r: Request, farm_id: str) -> dict[str, Any]:
    from web_server.infrastructure.adapters.outbound.rpc import binding, call, instance_info

    require(admin(r), 403)
    config = r.app.state.config
    desired = call(binding(r, farm_id, "configuration"), "GetDatabaseInfo").config_hash
    view = inspect(r, farm_id)[0] if farm_id in config.get("deployment", {}) else None
    containers = {unit["id"]: unit["runtime"] for unit in view["units"]} if view else {}
    placement = {unit["id"]: unit["hostId"] for unit in view["units"]} if view else {}
    entries = []
    for target in config["bindings"][farm_id]:
        name = target.get("compose_name", target["id"])
        item = {
            "id": name,
            "name": target["id"],
            "role": target["service"],
            "hostId": placement.get(name, target["endpoint"]),
            "state": "unreachable",
            "configHash": None,
            "manageable": target["service"] != "configuration" and name in containers,
        }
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
        {"id": row[0], "label": row[1] + " · " + row[2], "time": stamp(row[3])}
        for row in r.app.state.db.execute(
            "SELECT id,action,result,at_ms FROM audit WHERE farm_id=? "
            "AND action LIKE '%/admin/runtime/admin' ORDER BY seq DESC LIMIT 50",
            (farm_id,),
        )
    ]
    return {
        "modules": entries,
        "desiredConfigHash": desired,
        "history": history,
        "deployment": {"phase": stage.get("phase", "plan"), "checks": stage.get("checks", [])},
        "plan_digest": version,
    }


@router.post("/admin/runtime/admin")
def module_action(r: Request, farm_id: str, body: dict[str, Any]) -> dict[str, Any]:
    from web_server.infrastructure.adapters.outbound.rpc import call, instance_info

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
        require(selected and len(selected) == len(set(selected)), 412)
        checks = [
            {"id": name, "label": name, "status": "ready", "detail": managed[name]}
            for name in selected
        ]
        phase = {"plan": "plan", "validate": "validated", "deploy": "applied"}[action]
        from deployment.service import create_stopped, deployment_order, managed_plan

        require(view["plan_digest"] == current["plan_digest"], 409)
        groups: dict[str, list[str]] = {}
        assignments = {
            service: owner(config, view["compose"], service)["hostname"] for service in selected
        }
        for service in deployment_order(selected, view["compose"]["doc"]["services"], assignments):
            host = assignments[service]
            groups.setdefault(host, []).append(service)
        registry = registered(config)
        setups = {host: settings(registry[host], names) for host, names in groups.items()}
        batch = {
            host: managed_plan(names, setups[host])["plan_digest"] for host, names in groups.items()
        }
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
            from functools import partial

            from deployment.service import HostExecutionError, execute_hosts

            try:
                results = execute_hosts(
                    groups,
                    lambda host, names: create_stopped(names, batch[host], setups[host]),
                    partial(record_items, r),
                )
            except HostExecutionError as exc:
                done = "、".join(exc.completed) or "无"
                raise HTTPException(
                    503, f"已完成主机 {done}，请核对 {exc.host}，后续主机未执行"
                ) from exc
            for check in checks:
                host, status = results[check["id"]]
                check["detail"] = f"{host} · {status}"
        r.app.state.validation[key] = {
            "phase": phase,
            "checks": checks,
            "digest": view["plan_digest"],
            "config": current["desiredConfigHash"],
            "batch": batch,
        }
    else:
        name = body["id"]
        candidates = [
            b
            for b in r.app.state.config["bindings"][farm_id]
            if b.get("compose_name") == name and b["service"] != "configuration"
        ]
        require(len(candidates) == 1, 403)
        config = owner(config, approved(r, farm_id)[0], name)
        require(name in config["limits"], 403)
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
                {
                    "farm_id": farm_id,
                    "plan_digest": body["plan_digest"],
                    "action": action,
                    "targets": [{"id": name, "address": config["address"]}],
                },
            )
    if action in {"start", "stop"}:
        r.app.state.validation.pop(key, None)
    return modules(r, farm_id)


@router.get("/admin/runtime/storage")
def storage_stats(r: Request, farm_id: str) -> dict[str, Any]:
    from web_server.infrastructure.adapters.outbound.rpc import binding, call

    require(admin(r), 403)
    reply = call(
        binding(r, farm_id, "storage_service"), "GetStorageStats", {"wind_farm_id": farm_id}
    )
    return {
        "persistedRows": reply.persisted_rows_total,
        "bufferRows": reply.buffer_rows,
        "writeUnknown": reply.write_unknown_total,
        "partitions": [
            {
                "topic": item.topic,
                "partition": item.partition,
                "lag": item.lag,
                "lastConfirmedOffset": item.last_confirmed_offset,
                "blockReason": item.block_reason,
            }
            for item in reply.partitions
        ],
    }
