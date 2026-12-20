"""核对单消费与请求绑定。"""

from typing import Any

from fastapi import Request

from web_server.infrastructure.persistence.sessions import consume_confirmation
from web_server.infrastructure.persistence.store import digest, encode


def consume(r: Request, action: str, body: dict[str, Any], target: str = "") -> dict[str, Any]:
    payload = dict(body)
    key = payload.pop("confirmation_id", "")
    db = r.app.state.db
    fingerprint = digest(encode([action, target, payload]))
    return consume_confirmation(db, r.state.op, key, r.state.actor, r.state.sid, fingerprint)
