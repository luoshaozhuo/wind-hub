"""读取会话、账户及风场授权。"""

import json
import sqlite3
from typing import Any

from web_server.domain.exceptions import require
from web_server.infrastructure.persistence.store import now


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


def active_session(db: sqlite3.Connection, sid: str, at: int) -> sqlite3.Row | None:
    row: sqlite3.Row | None = db.execute(
        "SELECT * FROM session WHERE token_hash=? AND revoked_ms IS NULL "
        "AND expires_ms>? AND last_ms>?",
        (sid, at, at - 1800000),
    ).fetchone()
    return row


def consume_confirmation(
    db: sqlite3.Connection, operation: str, key: str, actor: str, sid: str, fingerprint: str
) -> dict[str, Any]:
    item = db.execute(
        "UPDATE confirmation SET consumed_by=? WHERE id=? AND actor=? AND session_hash=? "
        "AND fingerprint=? AND expires_ms>? AND consumed_by IS NULL RETURNING scope",
        (operation, key, actor, sid, fingerprint, now()),
    ).fetchone()
    require(item, 409, "核对单不匹配、已使用或已过期")
    db.commit()
    return dict(json.loads(item[0]))
