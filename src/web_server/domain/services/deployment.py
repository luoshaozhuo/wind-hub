"""部署登记的唯一性与实例归属。"""

from typing import Any

from web_server.domain.exceptions import Reason, require


def registered(config: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """主机、引擎和资源限额只能来自服务端登记。"""
    entries = config.get("hosts", [config])
    require(isinstance(entries, list) and entries, Reason.PRECONDITION)
    hosts = {item["hostname"]: item for item in entries}
    require(
        len(hosts) == len(entries) == len({item["address"] for item in entries}),
        Reason.PRECONDITION,
    )
    if len(entries) > 1:
        for field in ("docker_context", "engine_id"):
            require(
                all(item.get(field) for item in entries)
                and len({item[field] for item in entries}) == len(entries),
                Reason.PRECONDITION,
            )
    return hosts


def owner(config: dict[str, Any], plan: dict[str, Any], name: str) -> dict[str, Any]:
    nodes = [node for node in plan["nodes"] if name in node["services"]]
    require(len(nodes) == 1, Reason.FORBIDDEN)
    return registered(config)[nodes[0]["hostname"]]
