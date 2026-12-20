"""依据当前会话和授权范围裁决访问。"""

from collections.abc import Callable
from typing import Any

from web_server.domain.exceptions import Reason, require


def check_permission(
    actor: str, user: dict[str, Any], farm: str, action: str, permissions: dict[str, list[str]]
) -> None:
    administrator = user["role"] == "管理员"
    require(
        farm and ((actor == "admin" and administrator) or farm in user["farm_ids"]),
        Reason.FORBIDDEN,
        "风场未授权",
    )
    if action != "read" and not administrator:
        require(action in permissions.get(user["role"], []), Reason.FORBIDDEN, "未授权操作")


def check_replay(stored: bytes | None, current: bytes) -> None:
    require(stored is not None and stored == current, Reason.FORBIDDEN, "操作授权范围已变化")


def account_edit(
    actor: str,
    administrator: bool,
    uid: str,
    values: dict[str, Any],
    load: Callable[[], dict[str, Any]],
) -> tuple[dict[str, Any], bool]:
    privileged = bool(values.keys() & {"enabled", "role", "farm_ids"})
    require(administrator or (uid == actor and not privileged), Reason.FORBIDDEN)
    require(not privileged or uid != actor, Reason.FORBIDDEN)
    old = load()
    require(values.get("version") == old["version"], Reason.CONFLICT, "账号版本已变化")
    require(all(v is not None for v in values.values()))
    if uid == "admin":
        require(
            values.get("enabled", True) and values.get("role", "管理员") == "管理员",
            Reason.FORBIDDEN,
        )
    return old, privileged


def new_account(
    administrator: bool,
    name: str | None,
    has_password: bool,
    role: str | None,
    farms: list[str] | None,
) -> None:
    require(administrator, Reason.FORBIDDEN)
    require(
        name and has_password and role == "只读用户" and not farms,
        Reason.INVALID,
        "新账户必须为未授权的只读用户",
    )


def grant_scope(farms: list[str], available: set[str]) -> None:
    require(set(farms) <= available)
