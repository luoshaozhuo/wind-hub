"""仅从服务端配置选择受管主机和 Compose 清单。计划和执行严格分离。"""

import json
from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, Request

from web_server.application.use_cases.deployment import (
    HostUnavailableError,
    inspect_hosts,
    prepare_modules,
)
from web_server.domain.exceptions import Reason, RejectedError, require
from web_server.domain.services.deployment import owner, registered
from web_server.infrastructure.adapters.inbound.access import admin
from web_server.infrastructure.adapters.inbound.routes import Protected, external
from web_server.infrastructure.adapters.outbound.deployment import observe, settings, verify
from web_server.infrastructure.persistence.operations import record_items
from web_server.infrastructure.persistence.store import digest, encode, now, stamp

router = APIRouter(route_class=Protected)


def configuration(r: Request, farm: str) -> dict[str, Any]:
    require(admin(r), Reason.FORBIDDEN)
    config = r.app.state.config.get("deployment", {}).get(farm)
    require(config, Reason.PRECONDITION, "未登记部署主机")
    return dict(config)


def approved(r: Request, farm: str) -> tuple[dict[str, Any], str]:
    config = configuration(r, farm)
    row = r.app.state.db.execute(
        "SELECT plan FROM deployment_plan WHERE domain=? ORDER BY rowid DESC LIMIT 1", (farm,)
    ).fetchone()
    plan = json.loads(row[0]) if row else config["compose"]
    return plan, digest(encode([farm, plan, registered(config)]))


def inspect(
    r: Request, farm: str, candidate: dict[str, Any] | None = None
) -> tuple[dict[str, Any], dict[str, Any]]:
    plan, basis = approved(r, farm)
    config = configuration(r, farm)

    def observe_plan() -> tuple[dict[str, Any], dict[str, Any]]:
        return inspect_hosts(
            farm,
            config,
            plan,
            basis,
            candidate,
            observe=observe,
            verify=verify,
            timestamp=lambda: stamp(now()),
            fingerprint=lambda items: digest(encode(items)),
        )

    try:
        result = external(r, observe_plan)
    except HostUnavailableError:
        require(approved(r, farm)[1] == basis, Reason.CONFLICT)
        raise
    require(approved(r, farm)[1] == basis, Reason.CONFLICT, "部署计划已变化")
    return result


def observed_deployment(r: Request, farm: str) -> dict[str, Any]:
    """仅查询可回退到相同登记和计划的末次样本。任何变更必须重新取得完整实况。"""
    from copy import deepcopy

    _, basis = approved(r, farm)
    cache: dict[str, tuple[str, dict[str, Any]]] = r.app.state.last_deployment
    try:
        view, _ = inspect(r, farm)
    except HostUnavailableError as exc:
        previous = cache.get(farm)
        if not previous or previous[0] != basis:
            raise RejectedError(Reason.UNAVAILABLE, "引擎不可达，尚无匹配的部署快照") from exc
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
    require(inspect(r, farm)[0]["plan_digest"] == body["plan_digest"], Reason.CONFLICT)
    plan = body["plan"]
    require(set(plan) == {"doc", "nodes", "baseline"})
    require(
        plan["doc"] == config["compose"]["doc"]
        and plan["baseline"] == config["compose"]["baseline"],
        Reason.PRECONDITION,
        "镜像与运行参数须来自受管清单",
    )
    validated, _ = inspect(r, farm, plan)
    db = r.app.state.db
    db.execute(
        "INSERT INTO deployment_plan VALUES(?,?,?,?,?,?)",
        (r.state.op, farm, digest(encode([plan, r.state.op])), r.state.actor, encode(plan), now()),
    )
    return validated


@router.post("/deployment/actions")
def operate(r: Request, body: dict[str, Any]) -> dict[str, Any]:
    from deployment.service import create_stopped, start_managed, stop_managed

    farm = body["farm_id"]
    config = configuration(r, farm)
    require(len(body["targets"]) == 1)
    action = body["action"]
    execute = {"install": create_stopped, "start": start_managed, "stop": stop_managed}
    require(action in execute, Reason.PRECONDITION, "不支持该部署动作")
    target = body["targets"][0]
    view, managed = inspect(r, farm)
    require(view["plan_digest"] == body["plan_digest"], Reason.CONFLICT)
    name = target.get("id") or target.get("instance") or target.get("role")
    require(name in managed, Reason.FORBIDDEN)
    config = owner(config, view["compose"], name)
    require(
        target["address"] == config["address"]
        and target.get("hostname", config["hostname"]) == config["hostname"],
        Reason.FORBIDDEN,
    )
    if action == "install":
        spec = view["compose"]["doc"]["services"][name]
        role = spec.get("x-wind-hub-role", name)
        require(
            target.get("role") == role and target.get("hostname") == config["hostname"],
            Reason.CONFLICT,
        )
    host = config["hostname"]
    setup = settings(config, [name])
    record_items(r.app.state.db, r.state.op, host, [name], "unknown")
    try:
        actual = external(r, lambda: execute[action]([name], managed[name], setup)[name])
    except RejectedError:
        raise
    except Exception as exc:
        raise RejectedError(Reason.UNAVAILABLE, "执行结果待核对，请按操作编号查询") from exc
    record_items(r.app.state.db, r.state.op, host, [name], "completed", {name: actual})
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


def _observe_modules(
    bindings: list[dict[str, Any]], containers: dict[str, Any], placement: dict[str, str]
) -> list[dict[str, Any]]:
    from web_server.infrastructure.adapters.outbound.rpc import call, instance_info

    entries = []
    for target in bindings:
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
        except RejectedError as exc:
            if exc.reason in (Reason.UNAVAILABLE, Reason.TIMEOUT) and containers.get(name) in (
                "stopped",
                "not-installed",
            ):
                item["state"] = containers[name]
        if (
            item["configHash"]
            and target["service"] == "sink"
            and target.get("credentials", {}).get("GetMetrics")
        ):
            try:
                metrics = call(target, "GetMetrics", {"scope": "service"}, common=True)
                values = {
                    entry.name.removeprefix("process.reliable.history."): entry
                    for entry in metrics.metrics
                    if entry.name.startswith("process.reliable.history.")
                }
                if {"buffer_max_bytes", "used_bytes", "buffer_seconds"} <= values.keys():
                    item["historyCache"] = {
                        "limit": int(values["buffer_max_bytes"].value),
                        "used": int(values["used_bytes"].value),
                        "seconds": int(values["buffer_seconds"].value),
                        "sampledAt": values["used_bytes"].sampled_at.ToJsonString(),
                        "coverage": values["coverage_seconds"].value
                        if "coverage_seconds" in values
                        else None,
                    }
            except (RejectedError, OSError):
                # 独立观测不可用不改变服务状态，页面必须区分缺测与零占用。
                item["historyCache"] = None
        entries.append(item)
    return entries


@router.get("/admin/runtime/admin")
def modules(r: Request, farm_id: str) -> dict[str, Any]:
    from web_server.infrastructure.adapters.outbound.rpc import binding, call

    require(admin(r), Reason.FORBIDDEN)
    config = r.app.state.config
    target = binding(r, farm_id, "configuration")
    desired = external(r, lambda: call(target, "GetDatabaseInfo").config_hash)
    basis = approved(r, farm_id)[1] if farm_id in config.get("deployment", {}) else None
    view = inspect(r, farm_id)[0] if farm_id in config.get("deployment", {}) else None
    containers = {unit["id"]: unit["runtime"] for unit in view["units"]} if view else {}
    placement = {unit["id"]: unit["hostId"] for unit in view["units"]} if view else {}
    bindings = config["bindings"][farm_id]
    entries = external(r, lambda: _observe_modules(bindings, containers, placement))
    if view:
        require(approved(r, farm_id)[1] == basis, Reason.CONFLICT)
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
    require(current["desiredConfigHash"] == body["config_hash"], Reason.CONFLICT)
    action = body["action"]
    key = (r.state.sid, farm_id)
    if action in {"plan", "validate", "deploy"}:
        view, managed = inspect(r, farm_id)
        from functools import partial

        from deployment.service import DeploymentSettings
        from web_server.infrastructure.adapters.outbound.deployment import host_plan, install_hosts

        groups: dict[str, list[str]] = {}
        setups: dict[str, DeploymentSettings] = {}

        basis = approved(r, farm_id)[1]
        original = r.app.state.validation.get(key)

        def plan(selected: list[str]) -> dict[str, str]:
            nonlocal groups, setups
            groups, setups, batch = external(
                r, lambda: host_plan(config, view["compose"], selected)
            )
            require(r.app.state.validation.get(key) is original, Reason.CONFLICT)
            require(approved(r, farm_id)[1] == basis, Reason.CONFLICT)
            return batch

        def install(batch: dict[str, str]) -> dict[str, tuple[str, str]]:
            r.app.state.validation.pop(key)

            def run_host(send: Callable[[], dict[str, Any]]) -> dict[str, Any]:
                require(approved(r, farm_id)[1] == basis, Reason.CONFLICT)
                return external(r, send)

            return install_hosts(
                groups, setups, batch, partial(record_items, r.app.state.db, r.state.op), run_host
            )

        prepared = prepare_modules(
            action,
            r.app.state.config["bindings"][farm_id],
            managed,
            view,
            current,
            body,
            r.app.state.validation.get(key, {}),
            plan,
            install,
        )
        if action != "deploy" or key not in r.app.state.validation:
            r.app.state.validation[key] = prepared
    else:
        name = body["id"]
        candidates = [
            b
            for b in r.app.state.config["bindings"][farm_id]
            if b.get("compose_name") == name and b["service"] != "configuration"
        ]
        require(len(candidates) == 1, Reason.FORBIDDEN)
        config = owner(config, approved(r, farm_id)[0], name)
        require(name in config["limits"], Reason.FORBIDDEN)
        target = candidates[0]
        if action == "reload":
            request = {"request_id": r.state.op}

            def reload_config() -> Any:
                instance_info(target)
                return call(target, "ReloadConfig", request, common=True)

            receipt = external(r, reload_config)
            require(
                receipt.result in (1, 2) and receipt.config_hash == current["desiredConfigHash"],
                Reason.PRECONDITION,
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

    require(admin(r), Reason.FORBIDDEN)
    target = binding(r, farm_id, "storage_service")
    reply = external(r, lambda: call(target, "GetStorageStats", {"wind_farm_id": farm_id}))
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
