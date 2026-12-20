"""依据当前会话和授权范围裁决访问。"""

from typing import Any

from web_server.domain.exceptions import require


def check_permission(
    actor: str, user: dict[str, Any], farm: str, action: str, permissions: dict[str, list[str]]
) -> None:
    administrator = user["role"] == "管理员"
    require(
        farm and ((actor == "admin" and administrator) or farm in user["farm_ids"]),
        403,
        "风场未授权",
    )
    if action != "read" and not administrator:
        require(action in permissions.get(user["role"], []), 403, "未授权操作")


def check_replay(stored: bytes | None, current: bytes) -> None:
    require(stored is not None and stored == current, 403, "操作授权范围已变化")
