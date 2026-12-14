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


@pytest.mark.asyncio
async def test_http_traceparent_is_remote_and_context_restores_after_error() -> None:
    """使用 tracing 可选依赖和真实内存导出器，避免改变全局 TracerProvider。"""
    pytest.importorskip(
        "opentelemetry.sdk.trace", reason="BLOCKED: requires the locked tracing extra"
    )
    from opentelemetry import trace
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    tracer = provider.get_tracer("test.http")
    original = trace.get_current_span()

    async def invoke(identity: int) -> None:
        parent = f"00-{identity:032x}-{identity + 10:016x}-01"

        async def app(scope: Any, receive: Any, send: Any) -> None:
            await asyncio.sleep(0)
            current = trace.get_current_span().get_span_context()
            assert current.trace_id == identity and not current.is_remote
            assert get_request_id() == str(identity)
            raise RuntimeError("handler failed")

        scope = {
            "type": "http",
            "method": "GET",
            "headers": [
                (b"traceparent", parent.encode()),
                (b"x-request-id", str(identity).encode()),
            ],
        }
        with pytest.raises(RuntimeError, match="handler failed"):
            await RequestIdASGIMiddleware(app, tracer=tracer)(scope, None, None)
        assert trace.get_current_span() is original
        assert get_request_id() == "outer"

    try:
        with bind_request_id("outer"):
            await asyncio.gather(invoke(1), invoke(2))
        spans = exporter.get_finished_spans()
        assert len(spans) == 2
        assert {span.context.trace_id for span in spans} == {1, 2}
        for span in spans:
            assert span.kind == trace.SpanKind.SERVER
            assert span.parent is not None and span.parent.is_remote
            assert span.parent.trace_id == span.context.trace_id
            assert span.parent.span_id == span.context.trace_id + 10
            assert span.status.status_code == trace.StatusCode.ERROR
    finally:
        provider.shutdown()
