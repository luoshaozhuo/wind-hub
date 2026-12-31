"""Collector Bearer scope boundaries wired by production main.py.

The shared cross-module Common RPC harness mounts CollectorCommonService bare,
so it cannot observe the ScopedBearerInterceptor that production main.py
installs. These cases mount the same interceptor and method map so the
query/control/config boundary is verified against the real enforcement layer,
including that a rejected call leaves no side effect.
"""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import grpc
import grpc.aio
import pytest

from collector.application.telemetry import CollectorTelemetry
from collector.infrastructure.adapters.inbound.grpc.service import (
    CollectorCommonService,
    CollectorRpcService,
)
from contracts import collector_pb2 as collector_pb
from contracts import collector_pb2_grpc, common_pb2_grpc
from contracts import common_pb2 as common
from core.infrastructure.rpc_auth import (
    ScopedBearerInterceptor,
    load_role_tokens,
    method_scopes,
)

pytestmark = [pytest.mark.module, pytest.mark.asyncio, pytest.mark.mock_service]

QUERY_TOKEN = "collector-query-token-0123456789ab"
CONTROL_TOKEN = "collector-control-token-012345678a"
CONFIG_TOKEN = "collector-config-token-0123456789a"

# Mirrors the scope map production main.py installs for CollectorService.
_SCOPES = method_scopes(
    "windhub.collector.CollectorService",
    {
        "ListDevices",
        "GetDevice",
        "ListPoints",
        "GetPoint",
        "ReadPoints",
        "ListTasks",
        "GetTask",
        "GetPublishingStatus",
    },
    {"StartTask", "StopTask", "InterrogateDevice"},
)


class _RecordingIntent:
    """Fails the test if a rejected control RPC still mutates runtime intent."""

    def __init__(self) -> None:
        self.telemetry = CollectorTelemetry()
        self.changes: list[tuple[str, str]] = []

    def task_intent(self, task_id: str) -> str:
        return "STOP"

    def task_revision(self, task_id: str) -> str:
        return "1"

    @property
    def workers(self) -> dict[tuple[str, str], Any]:
        return {}

    async def set_task_intent(
        self, task_id: str, desired: str, expected_revision: str
    ) -> tuple[str, str, str]:
        self.changes.append((task_id, desired))
        return desired, "STOPPED", "2"


def _collector_envelope() -> Any:
    from contracts import configuration_pb2 as configuration

    response = configuration.ServiceRuntimeConfigResponse(
        service_type=configuration.SERVICE_COLLECTOR,
        service_id="collector-svc",
        config_hash="b" * 64,
    )
    dto = response.collector
    dto.service.service_id = "collector-svc"
    dto.service.enabled = True
    dto.farm.farm_id = "farm-a"
    dto.farm.enabled = True
    return response


class _EmptyManager:
    def __init__(self) -> None:
        self.current = SimpleNamespace(
            source=SimpleNamespace(
                config=_collector_envelope(),
                config_hash="b" * 64,
            ),
            loaded_at=datetime.now(UTC),
        )

    async def reload(self) -> SimpleNamespace:
        return SimpleNamespace(result="UNCHANGED", config_hash="b" * 64, message="")


async def _serve(monkeypatch: pytest.MonkeyPatch) -> tuple[grpc.aio.Server, int, _RecordingIntent]:
    monkeypatch.setenv("WIND_HUB_COLLECTOR_QUERY_TOKEN", QUERY_TOKEN)
    monkeypatch.setenv("WIND_HUB_COLLECTOR_CONTROL_TOKEN", CONTROL_TOKEN)
    monkeypatch.setenv("WIND_HUB_COLLECTOR_CONFIG_TOKEN", CONFIG_TOKEN)
    intent = _RecordingIntent()
    authorizer = ScopedBearerInterceptor(
        load_role_tokens("COLLECTOR", ("query", "control", "config")),
        _SCOPES,
    )
    server = grpc.aio.server(interceptors=[authorizer])
    manager = _EmptyManager()
    common_pb2_grpc.add_CommonServiceServicer_to_server(
        CollectorCommonService(
            "collector-svc",
            manager,  # type: ignore[arg-type]
            intent,  # type: ignore[arg-type]
            SimpleNamespace(
                connected=True, validate_encoding=None, redis_health=(), reliable_rejected=0
            ),  # type: ignore[arg-type]
            intent.telemetry,
        ),
        server,
    )
    collector_pb2_grpc.add_CollectorServiceServicer_to_server(
        CollectorRpcService(
            manager,  # type: ignore[arg-type]
            intent,  # type: ignore[arg-type]
            intent.telemetry,
        ),
        server,
    )
    port = server.add_insecure_port("127.0.0.1:0")
    await server.start()
    return server, port, intent


def _meta(token: str) -> tuple[tuple[str, str], ...]:
    return (("authorization", f"Bearer {token}"),)


async def test_production_scope_map_requires_config_role_for_reload() -> None:
    assert _SCOPES["/windhub.common.CommonService/ReloadConfig"] == "config"
    assert _SCOPES["/windhub.common.CommonService/GetConfig"] == "query"
    assert _SCOPES["/windhub.collector.CollectorService/StartTask"] == "control"
    assert _SCOPES["/windhub.collector.CollectorService/StopTask"] == "control"
    assert _SCOPES["/windhub.collector.CollectorService/InterrogateDevice"] == "control"


async def test_anonymous_common_calls_are_rejected_without_side_effects(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    server, port, intent = await _serve(monkeypatch)
    try:
        channel = grpc.aio.insecure_channel(f"127.0.0.1:{port}")
        stub = common_pb2_grpc.CommonServiceStub(channel)
        with pytest.raises(grpc.RpcError) as anonymous:
            await stub.GetConfig(common.Empty(), timeout=5)
        assert anonymous.value.code() == grpc.StatusCode.UNAUTHENTICATED
        with pytest.raises(grpc.RpcError) as anonymous_reload:
            await stub.ReloadConfig(common.ReloadConfigRequest(request_id="anon"), timeout=5)
        assert anonymous_reload.value.code() == grpc.StatusCode.UNAUTHENTICATED
        assert intent.changes == []
        await channel.close()
    finally:
        await server.stop(grace=0)


async def test_query_role_cannot_reach_control_or_config_scope(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    server, port, intent = await _serve(monkeypatch)
    try:
        channel = grpc.aio.insecure_channel(f"127.0.0.1:{port}")
        stub = common_pb2_grpc.CommonServiceStub(channel)
        # query is enough for the read-only Common surface
        await stub.GetConfig(common.Empty(), metadata=_meta(QUERY_TOKEN), timeout=5)
        with pytest.raises(grpc.RpcError) as denied_reload:
            await stub.ReloadConfig(
                common.ReloadConfigRequest(request_id="q"), metadata=_meta(QUERY_TOKEN), timeout=5
            )
        assert denied_reload.value.code() == grpc.StatusCode.PERMISSION_DENIED

        collector = collector_pb2_grpc.CollectorServiceStub(channel)
        with pytest.raises(grpc.RpcError) as denied_start:
            await collector.StartTask(
                common.OperationRequest(id="task-a"),
                metadata=_meta(QUERY_TOKEN),
                timeout=5,
            )
        assert denied_start.value.code() == grpc.StatusCode.PERMISSION_DENIED
        assert intent.changes == []
        await channel.close()
    finally:
        await server.stop(grace=0)


async def test_config_role_is_accepted_for_reload(monkeypatch: pytest.MonkeyPatch) -> None:
    server, port, _intent = await _serve(monkeypatch)
    try:
        channel = grpc.aio.insecure_channel(f"127.0.0.1:{port}")
        stub = common_pb2_grpc.CommonServiceStub(channel)
        reply = await stub.ReloadConfig(
            common.ReloadConfigRequest(request_id="ok"), metadata=_meta(CONFIG_TOKEN), timeout=5
        )
        assert reply.result in (
            common.RELOAD_APPLIED,
            common.RELOAD_UNCHANGED,
            common.RELOAD_FAILED,
            common.RELOAD_RESTART_REQUIRED,
        )
        await channel.close()
    finally:
        await server.stop(grace=0)


async def test_unlisted_rpc_scope_is_denied(monkeypatch: pytest.MonkeyPatch) -> None:
    """A method missing from the scope map must be rejected even with a valid token."""
    monkeypatch.setenv("WIND_HUB_COLLECTOR_QUERY_TOKEN", QUERY_TOKEN)
    monkeypatch.setenv("WIND_HUB_COLLECTOR_CONTROL_TOKEN", CONTROL_TOKEN)
    monkeypatch.setenv("WIND_HUB_COLLECTOR_CONFIG_TOKEN", CONFIG_TOKEN)
    intent = _RecordingIntent()
    incomplete = dict(_SCOPES)
    incomplete.pop("/windhub.collector.CollectorService/ListDevices")
    server = grpc.aio.server(
        interceptors=[
            ScopedBearerInterceptor(
                load_role_tokens("COLLECTOR", ("query", "control", "config")),
                incomplete,
            )
        ]
    )
    manager = _EmptyManager()
    collector_pb2_grpc.add_CollectorServiceServicer_to_server(
        CollectorRpcService(
            manager,  # type: ignore[arg-type]
            intent,  # type: ignore[arg-type]
            intent.telemetry,
        ),
        server,
    )
    port = server.add_insecure_port("127.0.0.1:0")
    await server.start()
    try:
        channel = grpc.aio.insecure_channel(f"127.0.0.1:{port}")
        stub = collector_pb2_grpc.CollectorServiceStub(channel)
        with pytest.raises(grpc.RpcError) as denied:
            await stub.ListDevices(
                collector_pb.ListDevicesRequest(), metadata=_meta(QUERY_TOKEN), timeout=5
            )
        assert denied.value.code() == grpc.StatusCode.PERMISSION_DENIED
        await channel.close()
    finally:
        await server.stop(grace=0)


async def test_telemetry_cursor_and_diagnosis_do_not_mutate_intent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    server, port, intent = await _serve(monkeypatch)
    options = {"metadata": _meta(QUERY_TOKEN), "timeout": 5}
    try:
        async with grpc.aio.insecure_channel(f"127.0.0.1:{port}") as channel:
            stub = common_pb2_grpc.CommonServiceStub(channel)
            intent.telemetry.increment("collector.poll.executions", 7)
            metrics = await stub.GetMetrics(common.GetMetricsRequest(window_ms=60000), **options)
            poll = next(m for m in metrics.metrics if m.name == "collector.poll.executions")
            assert (poll.value, poll.unit, poll.window_ms) == (7, "count", 60000)
            assert poll.sampled_at.seconds > 0
            for code in ("E1", "E2"):
                intent.telemetry.event("WARNING", "collector", code, "test")
            first = await stub.GetEvents(common.GetEventsRequest(page_size=1), **options)
            assert first.next_page_token and len(first.events) == 1
            intent.telemetry.event("WARNING", "collector", "E3", "later")
            second = await stub.GetEvents(
                common.GetEventsRequest(page_size=1, page_token=first.next_page_token), **options
            )
            assert len(second.events) == 1 and not second.next_page_token
            assert [first.events[0].error_code, second.events[0].error_code] == ["E1", "E2"]
            with pytest.raises(grpc.aio.AioRpcError) as invalid:
                await stub.GetEvents(
                    common.GetEventsRequest(filter="another", page_token=first.next_page_token),
                    **options,
                )
            assert invalid.value.code() == grpc.StatusCode.INVALID_ARGUMENT
            diag = await stub.Diagnose(common.DiagnoseRequest(target_id="collector-svc"), **options)
            assert [(stage.stage, stage.status) for stage in diag.stages] == [
                ("NATS_CONNECTION", "PASS"),
                ("NATS_PUBLISH", "NOT_RUN"),
            ]
            assert diag.limitations and not intent.changes
    finally:
        await server.stop(grace=0)
