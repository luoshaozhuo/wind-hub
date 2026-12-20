"""核对单消费与请求绑定。"""

from typing import Any

from fastapi import Request

from web_server.application.use_cases.operations import confirmation
from web_server.infrastructure.persistence.sessions import consume_confirmation
from web_server.infrastructure.persistence.store import digest, encode


def consume(r: Request, action: str, body: dict[str, Any], target: str = "") -> dict[str, Any]:
    return confirmation(
        action,
        target,
        body,
        lambda fields: digest(encode(fields)),
        lambda key, fp: consume_confirmation(
            r.app.state.db, r.state.op, key, r.state.actor, r.state.sid, fp
        ),
    )
