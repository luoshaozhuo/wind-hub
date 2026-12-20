"""会话身份与权限核验。"""

import hmac
import json
import sqlite3
from typing import Any

from fastapi import Request

from web_server.infrastructure.persistence.store import digest, now, require

ADMIN = "管理员"

COOKIE = "__Host-windhub"


def user(db: sqlite3.Connection, uid: str) -> dict[str, Any]:
    row = db.execute(
        "SELECT id,name,phone,email,enabled,version,role_id AS role FROM account "
        "JOIN domain_grant ON user_id=id WHERE id=? AND domain='web'",
        (uid,),
    ).fetchone()
    require(row, 404, "账号不存在")
    farms = [
        r[0]
        for r in db.execute(
            "SELECT farm_id FROM grant_scope WHERE user_id=? ORDER BY farm_id", (uid,)
        )
    ]
    return {**row, "enabled": bool(row["enabled"]), "farm_ids": farms}


def admin(r: Request) -> bool:
    return bool(r.state.actor == "admin" and r.state.user["role"] == ADMIN)


def authorize(r: Request, farm: str, action: str = "read") -> None:
    require(farm and (admin(r) or farm in r.state.user["farm_ids"]), 403, "风场未授权")
    r.state.farm = farm
    if action != "read" and r.state.user["role"] != ADMIN:
        allowed = r.app.state.config.get("permissions", {}).get(r.state.user["role"], [])
        require(action in allowed, 403, "未授权操作")


def csrf(r: Request, token: str) -> str:
    return hmac.digest(r.app.state.secret, token.encode(), "sha256").hex()


def authenticate(r: Request) -> None:
    token = r.cookies.get(COOKIE, "")
    db = r.app.state.db
    sid = digest(token.encode())
    row = db.execute(
        "SELECT * FROM session WHERE token_hash=? AND revoked_ms IS NULL "
        "AND expires_ms>? AND last_ms>?",
        (sid, now(), now() - 1800000),
    ).fetchone()
    require(row, 401, "请重新登录")
    r.state.actor = row["user_id"]
    r.state.user = user(db, r.state.actor)
    r.state.sid = sid
    require(r.state.user["enabled"], 401, "账号已停用")
    if r.method != "GET":
        require(
            hmac.compare_digest(
                row["csrf_hash"], digest(r.headers.get("X-CSRF-Token", "").encode())
            ),
            403,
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
        require(admin(r), 403)
        if r.url.path == "/api/v1/users":
            db = r.app.state.db
            r.state.snapshot = [
                user(db, row[0]) for row in db.execute("SELECT id FROM account ORDER BY id")
            ]
