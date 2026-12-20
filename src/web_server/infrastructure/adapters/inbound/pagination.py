"""将请求身份、过滤条件与快照绑定到分页游标。"""

import hmac
from typing import Any

from fastapi import Request

from web_server.domain.exceptions import Reason, require
from web_server.infrastructure.persistence.store import digest, encode


def page(request: Request, items: list[Any], snapshot: str = "") -> dict[str, Any]:
    query = dict(request.query_params)
    cursor = query.pop("cursor", "")
    limit = int(query.get("page_size", 100))
    require(1 <= limit <= 500)
    snapshot = snapshot or digest(encode(items))
    scope = [request.state.actor, request.url.path, query, snapshot]

    def token(offset: int) -> str:
        signature = hmac.digest(request.app.state.secret, encode([scope, offset]), "sha256")
        return f"{offset}.{signature.hex()}"

    start = int(cursor.split(".")[0]) if cursor else 0
    require(
        not cursor or (0 < start < len(items) and hmac.compare_digest(cursor, token(start))),
        Reason.CONFLICT,
        "列表版本或查询范围已变化",
    )
    end = start + limit
    return {
        "items": items[start:end],
        "total": len(items),
        "snapshot": snapshot,
        "next_cursor": token(end) if end < len(items) else None,
    }
