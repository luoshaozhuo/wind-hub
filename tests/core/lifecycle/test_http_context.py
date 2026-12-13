"""HTTP 请求并发隔离、关联回写与异常退出恢复。"""

from __future__ import annotations

import asyncio
from typing import Any

import pytest

from core.infrastructure.crosscutting.correlation import bind_request_id, get_request_id
from core.infrastructure.crosscutting.observability import RequestIdASGIMiddleware

pytestmark = [pytest.mark.unit, pytest.mark.functional]


@pytest.mark.asyncio
async def test_http_request_ids_are_per_task_and_restored_on_error() -> None:
    async def invoke(identity: str) -> None:
        frames: list[dict[str, Any]] = []

        async def send(frame: dict[str, Any]) -> None:
            frames.append(frame)

        async def app(scope: dict[str, Any], receive: Any, emit: Any) -> None:
            await asyncio.sleep(0)
            assert get_request_id() == identity
            await emit(
                {
                    "type": "http.response.start",
                    "status": 500,
                    "headers": [(b"X-Request-ID", b"stale"), (b"x-other", b"ok")],
                }
            )
            raise RuntimeError("after response")

        scope = {"type": "http", "headers": [(b"x-request-id", identity.encode())]}
        with pytest.raises(RuntimeError, match="after response"):
            await RequestIdASGIMiddleware(app)(scope, None, send)
        assert get_request_id() == "outer"
        assert frames[0]["headers"] == [(b"x-other", b"ok"), (b"x-request-id", identity.encode())]

    with bind_request_id("outer"):
        await asyncio.gather(invoke("first"), invoke("second"))
