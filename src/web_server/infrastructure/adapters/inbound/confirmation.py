"""核对单消费与请求绑定。"""

import json
from typing import Any

from fastapi import Request

from web_server.infrastructure.persistence.store import digest, encode, now, require


def consume(r: Request, action: str, body: dict[str, Any], target: str = "") -> dict[str, Any]:
    payload = dict(body)
    key = payload.pop("confirmation_id", "")
    db = r.app.state.db
    fingerprint = digest(encode([action, target, payload]))
    item = db.execute(
        "UPDATE confirmation SET consumed_by=? WHERE id=? AND actor=? AND session_hash=? "
        "AND fingerprint=? AND expires_ms>? AND consumed_by IS NULL RETURNING scope",
        (r.state.op, key, r.state.actor, r.state.sid, fingerprint, now()),
    ).fetchone()
    require(item, 409, "核对单不匹配、已使用或已过期")
    db.commit()
    return dict(json.loads(item[0]))
