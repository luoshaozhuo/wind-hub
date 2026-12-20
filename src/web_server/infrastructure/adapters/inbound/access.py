"""会话身份与权限核验。"""

import hmac
import json
from typing import Any

from fastapi import Request

from web_server.application.use_cases.access import check_permission
from web_server.domain.exceptions import Reason, RejectedError, require
from web_server.infrastructure.persistence.sessions import active_session, user
from web_server.infrastructure.persistence.store import digest, now

ADMIN = "管理员"

COOKIE = "__Host-windhub"


def admin(r: Request) -> bool:
    return bool(r.state.actor == "admin" and r.state.user["role"] == ADMIN)


def authorize(r: Request, farm: str, action: str = "read") -> None:
    check_permission(
        r.state.actor, r.state.user, farm, action, r.app.state.config.get("permissions", {})
    )
    r.state.farm = farm


def csrf(r: Request, token: str) -> str:
    return hmac.digest(r.app.state.secret, token.encode(), "sha256").hex()


def authenticate(r: Request) -> None:
    token = r.cookies.get(COOKIE, "")
    db = r.app.state.db
    sid = digest(token.encode())
    row = active_session(db, sid, now())
    if row is None:
        raise RejectedError(Reason.SESSION, "请重新登录")
    r.state.actor = row["user_id"]
    r.state.user = user(db, r.state.actor)
    r.state.sid = sid
    require(r.state.user["enabled"], Reason.SESSION, "账号已停用")
    if r.method != "GET":
        require(
            hmac.compare_digest(
                row["csrf_hash"], digest(r.headers.get("X-CSRF-Token", "").encode())
            ),
            Reason.FORBIDDEN,
            "防伪凭据无效",
        )
    db.execute("UPDATE session SET last_ms=? WHERE token_hash=?", (now(), sid))


def preferences(r: Request) -> dict[str, Any]:
    row = r.app.state.db.execute(
        "SELECT farm_id,settings FROM preference WHERE user_id=?", (r.state.actor,)
    ).fetchone()
    if not row:
        return {}
    return {**json.loads(row[1]), "farm_id": row[0]}


def snapshot(r: Request) -> None:
    """在会话事务内完成授权及读取，后续分页和响应编码不再访问共享连接。"""
    if r.url.path == "/api/v1/sessions/current":
        r.state.snapshot = {
            "current": r.state.user,
            "preferences": preferences(r),
            "label": "Wind Hub",
            "passwordRequired": True,
        }
    else:
        require(admin(r), Reason.FORBIDDEN)
        if r.url.path == "/api/v1/users":
            db = r.app.state.db
            r.state.snapshot = [
                user(db, row[0]) for row in db.execute("SELECT id FROM account ORDER BY id")
            ]
