"""GatewaySimulationSession 组件测试：真实带 Bearer 授权的 loopback Gateway 上的 APPLIED 确认闭环。

覆盖：
- 受理后轮询 PENDING/APPLIED，仅 APPLIED 结算 CONFIRMED_SUCCESS；
- REJECTED 立即 CONFIRMED_FAILURE，UNKNOWN 立即 UNKNOWN；
- 确认超时结算 UNKNOWN 且不产生新的执行请求（禁止新身份盲重试）；
- 同 command_id 重放保持单一 request_id；
- 无命令身份的 write_one/write_many 被显式拒绝。
"""

from __future__ import annotations

import asyncio
import multiprocessing
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import Mock, patch

import grpc
import pytest

from commander.application.control import CommandControl
from commander.application.metrics import CommandMetrics
from commander.application.persistence import BufferedJournal, PersistenceWorker
from commander.application.queued_executor import QueuedExecutor
from commander.application.service_lifecycle import CommanderService
from commander.application.settings import SimulationGatewayTarget
from commander.domain.command import AcceptedCommand, CommandOutcome, CommandSpec
from commander.infrastructure.adapters.inbound.grpc.server import CommanderRpc, _Authorized
from commander.infrastructure.adapters.outbound.gateway import GatewaySimulationSession
from commander.infrastructure.persistence.event_repository import EventRepository
from contracts import commander_pb2 as cmd
from contracts import commander_pb2_grpc as cmd_rpc
from contracts import common_pb2 as common
from contracts import industrial_gateway_pb2 as gw
from contracts.execution_identity import expected_execution, new_command_id
from core.application.protocol_contract import WriteOutcome
from tests.commander.component_helpers import prepare_write
from tests.support.gateway import reserve_port

pytestmark = [pytest.mark.module, pytest.mark.real_service]

GATEWAY_ID = "gw-wtg-sim01"
DEVICE_ID = "WTG_SIM01"
POINT_ID = "power_limit_setpoint"


class ScriptedGatewayService:
    """仅实现仿真闭环三 RPC 的脚本化 Gateway，其余方法保持 UNIMPLEMENTED。"""

    def __init__(
        self,
        *,
        execute_state: str = "ACCEPTED",
        execute_accepted: bool = True,
        evidence: list[gw.SimulationCommandResponse] | None = None,
        revision: str = "rev-42",
        get_gateway_error: grpc.StatusCode | None = None,
        execute_error: grpc.StatusCode | None = None,
        query_error: grpc.StatusCode | None = None,
        execute_response_request_id: str | None = None,
    ) -> None:
        self._execute_state = execute_state
        self._execute_accepted = execute_accepted
        self._evidence = list(evidence or [])
        self._revision = revision
        self._get_gateway_error = get_gateway_error
        self._execute_error = execute_error
        self._query_error = query_error
        self._execute_response_request_id = execute_response_request_id
        self.execute_calls: list[gw.SimulationCommandRequest] = []
        self.query_calls: list[gw.SimulationExecutionQuery] = []

    @staticmethod
    async def _authorize(context: grpc.aio.ServicerContext[Any, Any]) -> None:
        tokens = [
            value
            for key, value in (context.invocation_metadata() or ())
            if key.lower() == "authorization"
        ]
        if tokens != ["Bearer test-" + "a" * 40]:
            await context.abort(grpc.StatusCode.UNAUTHENTICATED, "Gateway token required")

    async def GetGateway(  # noqa: N802 - protobuf servicer 方法名由 .proto 强制
        self, request: common.ObjectId, context: grpc.aio.ServicerContext[Any, Any]
    ) -> gw.GetGatewayResponse:
        await self._authorize(context)
        if self._get_gateway_error is not None:
            await context.abort(self._get_gateway_error, "scripted GetGateway failure")
        return gw.GetGatewayResponse(
            gateway=gw.Gateway(gateway_id=request.id, revision=self._revision)
        )

    async def ExecuteSimulationCommand(  # noqa: N802 - protobuf servicer 方法名由 .proto 强制
        self, request: gw.SimulationCommandRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> gw.SimulationCommandResponse:
        await self._authorize(context)
        self.execute_calls.append(request)
        if self._execute_error is not None:
            await context.abort(self._execute_error, "scripted Execute failure")
        return gw.SimulationCommandResponse(
            request_id=self._execute_response_request_id or request.request_id,
            accepted=self._execute_accepted,
            execution_id=expected_execution(request.request_id, request.gateway_id) or "exec-1",
            state=self._execute_state,
            effective_step=9,
        )

    async def GetSimulationExecutionResult(  # noqa: N802 - protobuf servicer 方法名由 .proto 强制
        self, request: gw.SimulationExecutionQuery, context: grpc.aio.ServicerContext[Any, Any]
    ) -> gw.SimulationCommandResponse:
        await self._authorize(context)
        self.query_calls.append(request)
        if self._query_error is not None:
            await context.abort(self._query_error, "scripted query failure")
        if self._evidence:
            response = self._evidence.pop(0)
            return response
        return gw.SimulationCommandResponse(
            request_id=request.request_id,
            accepted=True,
            execution_id=expected_execution(request.request_id, request.gateway_id) or "exec-1",
            state="APPLIED",
            effective_step=9,
        )


async def _start(
    tmp_path: Path, service: ScriptedGatewayService
) -> tuple[GatewaySimulationSession, ScriptedGatewayService, grpc.aio.Server]:
    del tmp_path
    server = grpc.aio.server()
    handlers: dict[str, grpc.RpcMethodHandler[Any, Any]] = {
        "GetGateway": grpc.unary_unary_rpc_method_handler(
            service.GetGateway,
            request_deserializer=common.ObjectId.FromString,
            response_serializer=gw.GetGatewayResponse.SerializeToString,
        ),
        "ExecuteSimulationCommand": grpc.unary_unary_rpc_method_handler(
            service.ExecuteSimulationCommand,
            request_deserializer=gw.SimulationCommandRequest.FromString,
            response_serializer=gw.SimulationCommandResponse.SerializeToString,
        ),
        "GetSimulationExecutionResult": grpc.unary_unary_rpc_method_handler(
            service.GetSimulationExecutionResult,
            request_deserializer=gw.SimulationExecutionQuery.FromString,
            response_serializer=gw.SimulationCommandResponse.SerializeToString,
        ),
    }
    server.add_generic_rpc_handlers(
        (
            grpc.method_handlers_generic_handler(
                "windhub.gateway.IndustrialGatewayService", handlers
            ),
        )
    )
    port = reserve_port()
    server.add_insecure_port(f"127.0.0.1:{port}")
    await server.start()
    target = SimulationGatewayTarget(
        gateway_id=GATEWAY_ID,
        endpoint=f"127.0.0.1:{port}",
        token_env="WIND_HUB_TEST_GATEWAY_TOKEN",
    )
    session = GatewaySimulationSession(DEVICE_ID, target)
    with patch.dict("os.environ", {"WIND_HUB_TEST_GATEWAY_TOKEN": "test-" + "a" * 40}):
        await session.connect()
    return session, service, server


def _command(command_id: str, *, ttl_seconds: float = 5.0) -> AcceptedCommand:
    return AcceptedCommand(
        command_id=command_id,
        request_id=command_id,
        caller_id="operator-cn",
        spec=CommandSpec(
            device_id=DEVICE_ID,
            point_id=POINT_ID,
            value=1500.0,
            config_reference="WTG_SIM01/power_limit_setpoint",
            expires_at=datetime.now(UTC) + timedelta(seconds=ttl_seconds),
        ),
        received_at=datetime.now(UTC),
        receive_seq=1,
    )


async def test_applied_only_after_pending_polling(tmp_path: Path) -> None:
    service = ScriptedGatewayService(
        evidence=[
            gw.SimulationCommandResponse(
                request_id="cmd-001",
                execution_id="exec-1",
                accepted=True,
                state="PENDING",
                effective_step=9,
            ),
            gw.SimulationCommandResponse(
                request_id="cmd-001",
                execution_id="exec-1",
                accepted=True,
                state="APPLIED",
                effective_step=9,
            ),
        ]
    )
    session, service, server = await _start(tmp_path, service)
    try:
        result = await session.write_authorized(_command("cmd-001"))
        assert result.outcome is WriteOutcome.CONFIRMED_SUCCESS
        assert result.dispatched_at is not None
        assert len(service.execute_calls) == 1
        assert service.execute_calls[0].request_id == "cmd-001"
        assert service.execute_calls[0].expected_revision == "rev-42"
        assert [call.request_id for call in service.query_calls] == ["cmd-001", "cmd-001"]
    finally:
        await session.close()
        await server.stop(1.0)


async def test_immediate_applied_needs_no_polling(tmp_path: Path) -> None:
    service = ScriptedGatewayService(execute_state="APPLIED")
    session, service, server = await _start(tmp_path, service)
    try:
        result = await session.write_authorized(_command("cmd-002"))
        assert result.outcome is WriteOutcome.CONFIRMED_SUCCESS
        assert service.query_calls == []
    finally:
        await session.close()
        await server.stop(1.0)


async def test_rejected_is_confirmed_failure(tmp_path: Path) -> None:
    service = ScriptedGatewayService(execute_state="REJECTED", execute_accepted=False)
    session, service, server = await _start(tmp_path, service)
    try:
        result = await session.write_authorized(_command("cmd-003"))
        assert result.outcome is WriteOutcome.CONFIRMED_FAILURE
        assert service.query_calls == []
    finally:
        await session.close()
        await server.stop(1.0)


async def test_unknown_execution_never_settles_success(tmp_path: Path) -> None:
    service = ScriptedGatewayService(
        evidence=[
            gw.SimulationCommandResponse(
                request_id="cmd-004",
                execution_id="exec-1",
                accepted=True,
                state="UNKNOWN",
                error_code="EXECUTION_QUERY_FAILED",
            )
        ]
    )
    session, service, server = await _start(tmp_path, service)
    try:
        result = await session.write_authorized(_command("cmd-004"))
        assert result.outcome is WriteOutcome.UNKNOWN
        assert result.message == "EXECUTION_QUERY_FAILED"
        assert len(service.execute_calls) == 1
    finally:
        await session.close()
        await server.stop(1.0)


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (grpc.StatusCode.ABORTED, WriteOutcome.CONFIRMED_FAILURE),
        (grpc.StatusCode.ALREADY_EXISTS, WriteOutcome.CONFIRMED_FAILURE),
        (grpc.StatusCode.UNAVAILABLE, WriteOutcome.CONFIRMED_FAILURE),
        (grpc.StatusCode.DEADLINE_EXCEEDED, WriteOutcome.CONFIRMED_FAILURE),
    ],
)
async def test_get_gateway_rpc_errors_are_classified_without_execute(
    tmp_path: Path, status: grpc.StatusCode, expected: WriteOutcome
) -> None:
    service = ScriptedGatewayService(get_gateway_error=status)
    session, service, server = await _start(tmp_path, service)
    try:
        result = await session.write_authorized(_command(f"cmd-get-{status.name}"))
        assert result.outcome is expected
        assert result.message == status.name
        assert service.execute_calls == []
    finally:
        await session.close()
        await server.stop(1.0)


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (grpc.StatusCode.ABORTED, WriteOutcome.CONFIRMED_FAILURE),
        (grpc.StatusCode.ALREADY_EXISTS, WriteOutcome.CONFIRMED_FAILURE),
        (grpc.StatusCode.UNAVAILABLE, WriteOutcome.UNKNOWN),
        (grpc.StatusCode.DEADLINE_EXCEEDED, WriteOutcome.UNKNOWN),
    ],
)
async def test_execute_rpc_errors_are_classified_without_retry(
    tmp_path: Path, status: grpc.StatusCode, expected: WriteOutcome
) -> None:
    service = ScriptedGatewayService(execute_error=status)
    session, service, server = await _start(tmp_path, service)
    try:
        trace = Mock()
        with patch(
            "commander.infrastructure.adapters.outbound.gateway.timing_sink", return_value=trace
        ):
            result = await session.write_authorized(_command(f"cmd-exec-{status.name}"))
        trace.timing.assert_called_once()
        assert trace.timing.call_args is not None
        detail = trace.timing.call_args.kwargs["detail"]
        assert detail["rpc_error"] == status.name and "T22" in detail and "T23" not in detail
        assert result.outcome is expected
        assert result.message == status.name
        assert len(service.execute_calls) == 1
        assert service.query_calls == []
    finally:
        await session.close()
        await server.stop(1.0)


@pytest.mark.parametrize(
    "status",
    [
        grpc.StatusCode.ABORTED,
        grpc.StatusCode.ALREADY_EXISTS,
        grpc.StatusCode.UNAVAILABLE,
        grpc.StatusCode.DEADLINE_EXCEEDED,
    ],
)
async def test_query_rpc_errors_are_unknown_after_acceptance(
    tmp_path: Path, status: grpc.StatusCode
) -> None:
    # Once the command has been accepted, a query failure cannot prove
    # command rejection; every code therefore settles UNKNOWN, never FAILED.
    service = ScriptedGatewayService(query_error=status)
    session, service, server = await _start(tmp_path, service)
    try:
        result = await session.write_authorized(_command(f"cmd-query-{status.name}"))
        assert result.outcome is WriteOutcome.UNKNOWN
        assert result.message == status.name
        assert len(service.execute_calls) == 1
        assert len(service.query_calls) == 1
        assert service.execute_calls[0].request_id == service.query_calls[0].request_id
    finally:
        await session.close()
        await server.stop(1.0)


async def test_confirmation_timeout_is_unknown_without_resubmission(tmp_path: Path) -> None:
    # 网关始终回答 PENDING；命令 0.4s 过期，必须以 UNKNOWN 结束且只执行一次。
    service = ScriptedGatewayService(
        evidence=[
            gw.SimulationCommandResponse(
                request_id="cmd-timeout", execution_id="exec-1", accepted=True, state="PENDING"
            )
        ]
        * 32
    )
    session, service, server = await _start(tmp_path, service)
    try:
        result = await session.write_authorized(_command("cmd-timeout", ttl_seconds=0.4))
        assert result.outcome is WriteOutcome.UNKNOWN
        # 预算在轮询间隔或在途查询中耗尽，均保留同一未决原因。
        assert result.message == "EXECUTION_CONFIRMATION_TIMEOUT"
        assert len(service.execute_calls) == 1
        assert {call.request_id for call in service.execute_calls} == {"cmd-timeout"}
    finally:
        await session.close()
        await server.stop(1.0)


async def test_execute_response_request_id_mismatch_is_unknown(tmp_path: Path) -> None:
    service = ScriptedGatewayService(execute_response_request_id="wrong-request-id")
    session, service, server = await _start(tmp_path, service)
    try:
        result = await session.write_authorized(_command("cmd-exec-mismatch"))
        assert result.outcome is WriteOutcome.UNKNOWN
        assert result.message == "SIMULATION_REQUEST_ID_MISMATCH"
        assert len(service.execute_calls) == 1
        assert service.query_calls == []
    finally:
        await session.close()
        await server.stop(1.0)


async def test_query_response_request_id_mismatch_is_unknown(tmp_path: Path) -> None:
    service = ScriptedGatewayService(
        evidence=[
            gw.SimulationCommandResponse(
                request_id="wrong-query-id", accepted=True, state="APPLIED"
            )
        ]
    )
    session, service, server = await _start(tmp_path, service)
    try:
        result = await session.write_authorized(_command("cmd-query-mismatch"))
        assert result.outcome is WriteOutcome.UNKNOWN
        assert result.message == "SIMULATION_REQUEST_ID_MISMATCH"
        assert len(service.execute_calls) == 1
        assert len(service.query_calls) == 1
    finally:
        await session.close()
        await server.stop(1.0)


async def test_replay_keeps_single_command_identity(tmp_path: Path) -> None:
    service = ScriptedGatewayService()
    session, service, server = await _start(tmp_path, service)
    try:
        command = _command("cmd-replay")
        first = await session.write_authorized(command)
        second = await session.write_authorized(command)
        assert first.outcome is WriteOutcome.CONFIRMED_SUCCESS
        assert second.outcome is WriteOutcome.CONFIRMED_SUCCESS
        assert [call.request_id for call in service.execute_calls] == [
            "cmd-replay",
            "cmd-replay",
        ]
    finally:
        await session.close()
        await server.stop(1.0)


async def test_raw_writes_are_refused(tmp_path: Path) -> None:
    service = ScriptedGatewayService()
    session, _service, server = await _start(tmp_path, service)
    try:
        with pytest.raises(RuntimeError, match="durable command identity"):
            await session.write_one(None)  # type: ignore[arg-type]
        with pytest.raises(RuntimeError, match="per-command identities"):
            await session.write_many([])
    finally:
        await session.close()
        await server.stop(1.0)


async def test_settlement_query_never_reexecutes(tmp_path: Path) -> None:
    service = ScriptedGatewayService(
        evidence=[
            gw.SimulationCommandResponse(
                request_id="other", accepted=True, state="APPLIED", execution_id="x"
            ),
            gw.SimulationCommandResponse(request_id="old", accepted=True, state="PENDING"),
            gw.SimulationCommandResponse(request_id="old", accepted=False, state="UNKNOWN"),
            gw.SimulationCommandResponse(
                request_id="old", accepted=True, state="APPLIED", execution_id="   "
            ),
            gw.SimulationCommandResponse(request_id="old", accepted=True, state="APPLIED"),
            gw.SimulationCommandResponse(
                request_id="old", accepted=True, state="APPLIED", execution_id="x"
            ),
            gw.SimulationCommandResponse(request_id="old", accepted=False, state="REJECTED"),
        ]
    )
    session, peer, server = await _start(tmp_path, service)
    try:
        assert [await session.write_settled("old") for _ in range(7)] == [False] * 7
        assert [q.request_id for q in peer.query_calls] == ["old"] * 7
        assert not peer.execute_calls
    finally:
        await session.close()
        await server.stop(None)


@asynccontextmanager
async def _dispatcher(path: Path, target: SimulationGatewayTarget, *, write_timeout: float = 15):
    loop = asyncio.get_running_loop()
    with ThreadPoolExecutor(max_workers=1) as writer:
        journal = await loop.run_in_executor(writer, EventRepository, path)
        await loop.run_in_executor(writer, journal.recover)
        blocked = await loop.run_in_executor(writer, journal.recovery_blocked_devices)
        sequence = await loop.run_in_executor(writer, journal.latest_receive_seq)
        buffer = BufferedJournal(initial_sequence=sequence)
        worker = PersistenceWorker(buffer, journal, writer)
        worker.start()
        control = CommandControl(journal, writer, buffer)
        executor = QueuedExecutor(
            control,
            lambda device: GatewaySimulationSession(device, target),
            lambda spec: spec.device_id == DEVICE_ID,
            prepare_write,
            initially_blocked=blocked,
            write_timeout=write_timeout,
        )
        try:
            yield executor, control
        finally:
            await executor.close()
            assert await worker.stop(5)
            await loop.run_in_executor(writer, journal.close)


@pytest.mark.parametrize("revision", ["", "   ", "rev-42"])
async def test_preflight_failure_does_not_isolate_device(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, revision: str
) -> None:
    """只读预检失败后仍能接纳新命令，不为未提交的请求查询执行结果。"""
    peer = ScriptedGatewayService(
        execute_state="APPLIED",
        revision=revision,
        get_gateway_error=grpc.StatusCode.DEADLINE_EXCEEDED if revision.strip() else None,
    )
    session, _, server = await _start(tmp_path, peer)
    target = session._target
    await session.close()
    monkeypatch.setenv(target.token_env, "test-" + "a" * 40)
    try:
        async with _dispatcher(tmp_path / "preflight.db", target) as (executor, _):
            (first,) = await executor.accept(
                [_command("first").spec], caller_id="em", request_id="first"
            )
            result = await executor.wait(first.command_id)
            assert result.state.value == "FAILED"
            assert result.error_code == (
                "DEADLINE_EXCEEDED" if revision.strip() else "GATEWAY_NO_REVISION"
            )
            assert not executor.blocked_devices()
            assert not peer.execute_calls and not peer.query_calls
            peer._revision = "rev-42"
            peer._get_gateway_error = None
            (second,) = await executor.accept(
                [_command("second").spec], caller_id="em", request_id="second"
            )
            assert (await executor.wait(second.command_id)).state.value == "SUCCEEDED"
            assert [c.request_id for c in peer.execute_calls] == [second.command_id]
            assert not peer.query_calls
            assert not await executor.close()
    finally:
        await server.stop(None)


@pytest.mark.parametrize("after_send", [False, True])
async def test_write_deadline_during_gateway_rpc(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, after_send: bool
) -> None:
    """在发送边界两侧截断同一执行预算，只有写入侧需要原身份远端结算。"""
    entered = asyncio.Event()
    release = asyncio.Event()

    class HeldGateway(ScriptedGatewayService):
        async def GetGateway(self, request, context):  # noqa: N802
            if not after_send:
                entered.set()
                await release.wait()
            return await super().GetGateway(request, context)

        async def ExecuteSimulationCommand(self, request, context):  # noqa: N802
            reply = await super().ExecuteSimulationCommand(request, context)
            if after_send:
                entered.set()
                await release.wait()
            return reply

    peer = HeldGateway(execute_state="APPLIED")
    session, _, server = await _start(tmp_path, peer)
    target = session._target
    await session.close()
    monkeypatch.setenv(target.token_env, "test-" + "a" * 40)
    try:
        async with _dispatcher(tmp_path / "deadline.db", target, write_timeout=0.3) as (
            executor,
            _,
        ):
            (command,) = await executor.accept(
                [_command("held").spec], caller_id="em", request_id="held"
            )
            await asyncio.wait_for(entered.wait(), 2)
            result = await executor.wait(command.command_id)
            assert DEVICE_ID in executor.blocked_devices()
            release.set()
            assert result.outcome is (
                CommandOutcome.UNKNOWN if after_send else CommandOutcome.NOT_SENT
            )
            async with asyncio.timeout(3):
                while executor.blocked_devices():
                    await asyncio.sleep(0.01)
            expected = [command.command_id] if after_send else []
            assert [c.request_id for c in peer.execute_calls] == expected
            assert [q.request_id for q in peer.query_calls] == expected
            assert not await executor.close()
    finally:
        release.set()
        await server.stop(None)


def _run_until_killed(path: Path, target: SimulationGatewayTarget) -> None:
    async def run() -> None:
        async with _dispatcher(path, target) as (executor, _):
            await executor.accept(
                [_command("old", ttl_seconds=20).spec], caller_id="em", request_id="old"
            )
            await asyncio.Event().wait()

    asyncio.run(run())


async def _verify_recovered_rpc(
    executor: QueuedExecutor, control: CommandControl, ident: str, settled: bool
) -> None:
    """只读 RPC 不得重发或将已收敛的未知结果改判为成功。"""
    service = Mock(
        spec=CommanderService, executor=executor, control=control, metrics=CommandMetrics()
    )
    roles = {key: (key, frozenset({"query"})) for key in ("em", "other")}
    server = grpc.aio.server()
    cmd_rpc.add_CommanderServiceServicer_to_server(
        CommanderRpc(_Authorized(service, roles)), server
    )
    port = server.add_insecure_port("127.0.0.1:0")
    await server.start()
    try:
        async with grpc.aio.insecure_channel(f"127.0.0.1:{port}") as channel:
            client = cmd_rpc.CommanderServiceStub(channel)
            metadata = (("authorization", "Bearer em"),)
            one = await client.GetCommandResult(
                cmd.GetCommandResultRequest(command_id=ident), metadata=metadata, timeout=3
            )
            request = cmd.GetRequestResultRequest(request_id="old")
            batch = await client.GetRequestResult(request, metadata=metadata, timeout=3)
            assert list(batch.commands) == [one]
            assert batch.request_id == "old" and one.command_id == ident
            assert batch.io_settled == one.io_settled == settled
            assert batch.state == one.state == one.outcome == "UNKNOWN"
            with pytest.raises(grpc.aio.AioRpcError) as denied:
                await client.GetRequestResult(
                    request, metadata=(("authorization", "Bearer other"),), timeout=3
                )
            assert denied.value.code() == grpc.StatusCode.NOT_FOUND
            legacy: grpc.aio.UnaryUnaryMultiCallable[bytes, bytes] = channel.unary_unary(
                "/windhub.commander.CommanderService/RecoverDeviceControl"
            )
            with pytest.raises(grpc.aio.AioRpcError) as retired:
                await legacy(b"", metadata=metadata, timeout=3)
            assert retired.value.code() == grpc.StatusCode.UNIMPLEMENTED
    finally:
        await server.stop(None)


@pytest.mark.parametrize("pending", [False, True])
async def test_kill_during_gateway_write_and_reconcile(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pending: bool
) -> None:
    """实际强杀执行器子进程，脚本化 gRPC 对端记录新旧命令次数。"""

    class DelayedGateway(ScriptedGatewayService):
        async def ExecuteSimulationCommand(self, request, context):  # noqa: N802
            reply = await super().ExecuteSimulationCommand(request, context)
            if len(self.execute_calls) == 1:
                received.set()
                await asyncio.Event().wait()
            return reply

    received = asyncio.Event()
    peer = DelayedGateway(execute_state="APPLIED")
    session, _, server = await _start(tmp_path, peer)
    target = session._target
    await session.close()
    monkeypatch.setenv(target.token_env, "test-" + "a" * 40)
    path = tmp_path / "interrupted.db"
    process = multiprocessing.get_context("spawn").Process(
        target=_run_until_killed, args=(path, target)
    )
    process.start()
    try:
        await asyncio.wait_for(received.wait(), 10)
        process.kill()
        await asyncio.to_thread(process.join, 5)
        assert process.exitcode is not None and process.exitcode < 0
        (old,) = peer.execute_calls
        reserved = expected_execution(old.request_id, old.gateway_id)
        assert reserved
        peer._evidence.append(
            gw.SimulationCommandResponse(
                request_id=old.request_id,
                accepted=True,
                state="PENDING" if pending else "APPLIED",
                execution_id=reserved if pending else "wrong-nonempty-id",
            )
        )
        async with _dispatcher(path, target) as (executor, control):
            assert not await executor.isolate_device(DEVICE_ID)
            await _verify_recovered_rpc(executor, control, old.request_id, False)
            with pytest.raises(RuntimeError, match="device unavailable"):
                await executor.accept([_command("next").spec], caller_id="em", request_id="next")
            assert len(peer.execute_calls) == 1
            executor.check_blocked_devices()
            async with asyncio.timeout(5):
                while executor.blocked_devices():
                    await asyncio.sleep(0.01)
            assert [q.request_id for q in peer.query_calls] == [old.request_id] * 2
            (new,) = await executor.accept(
                [_command("next").spec], caller_id="em", request_id="next"
            )
            assert (await executor.wait(new.command_id)).state.value == "SUCCEEDED"
            assert new.command_id != old.request_id
            assert [c.request_id for c in peer.execute_calls] == [old.request_id, new.command_id]
        async with _dispatcher(path, target) as (executor, control):
            assert not executor.blocked_devices()
            assert await control.has_settlement(old.request_id)
            await _verify_recovered_rpc(executor, control, old.request_id, True)
            assert (await control.get_command(old.request_id)).state.value == "UNKNOWN"
            assert len(peer.execute_calls) == 2
    finally:
        if process.is_alive():
            process.kill()
            await asyncio.to_thread(process.join, 5)
        await server.stop(None)


@pytest.mark.parametrize("execution", ["", "different"])
async def test_applied_requires_original_execution(tmp_path: Path, execution: str) -> None:
    service = ScriptedGatewayService(
        evidence=[
            gw.SimulationCommandResponse(
                request_id="cmd-001", accepted=True, state="APPLIED", execution_id=execution
            )
        ]
    )
    session, service, server = await _start(tmp_path, service)
    try:
        result = await session.write_authorized(_command("cmd-001"))
        assert result.outcome is WriteOutcome.UNKNOWN
        assert result.message == "SIMULATION_EXECUTION_ID_MISMATCH"
        assert len(service.execute_calls) == 1
    finally:
        await session.close()
        await server.stop(1.0)


async def test_prebound_settlement_rejects_wrong_execution(tmp_path: Path) -> None:
    session, peer, server = await _start(tmp_path, ScriptedGatewayService())
    try:
        key = new_command_id()
        expected = expected_execution(key, session._target.gateway_id)
        assert expected and expected != expected_execution(key, "another")
        for state in ("APPLIED", "REJECTED"):
            for eid in ("", "wrong", expected):
                peer._evidence.append(
                    gw.SimulationCommandResponse(
                        request_id=key, accepted=state == "APPLIED", state=state, execution_id=eid
                    )
                )
                assert await session.write_settled(key) == (eid == expected)
        assert not peer.execute_calls
    finally:
        await session.close()
        await server.stop(1.0)
