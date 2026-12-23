"""绑定操作主体、授权快照和目标，副作用前提交唯一意图。"""

from collections.abc import Callable
from typing import Any

from web_server.domain.exceptions import Reason, require


def begin_operation(
    op: str,
    action: str,
    query: str,
    load: Callable[[], bytes | None],
    reserve: Callable[[str], None],
    payload: Callable[[], Any],
) -> tuple[bytes | None, str | None]:
    require(0 < len(op) <= 128)
    reply = load()
    if reply is not None:
        return reply, None
    farm = None
    if action in {
        "POST /api/v1/trials",
        "POST /api/v1/replays",
        "POST /api/v1/evaluation-deletions",
        "POST /api/v1/commands",
    }:
        data = payload()
        require(isinstance(data, dict) and isinstance(data.get("farm_id"), str))
        farm = data["farm_id"]
    reserve(farm or query)
    return None, farm


def confirmation(
    action: str,
    target: str,
    body: dict[str, Any],
    fingerprint: Callable[[list[Any]], str],
    consume: Callable[[str, str], dict[str, Any]],
) -> dict[str, Any]:
    payload = dict(body)
    key = payload.pop("confirmation_id", "")
    require(isinstance(key, str) and key, Reason.CONFLICT, "核对单不匹配、已使用或已过期")
    return consume(key, fingerprint([action, target, payload]))
