"""十设备双通道，经真实批量 RPC 和 SQLite 日志验证接纳边界。"""

import asyncio
import time
from unittest.mock import Mock

import grpc
import pytest

from commander.infrastructure.adapters.inbound.grpc.server import CommanderRpc, _Authorized
from contracts import commander_pb2 as cmd
from contracts import commander_pb2_grpc as rpc
from contracts import common_pb2 as common
from energy_manager.application.dto.commander import CommandBinding
from energy_manager.application.services.joint_candidate import JointCandidate, JointSetpoint
from energy_manager.infrastructure.adapters.outbound.commander_client import CommanderClient
from tests.commander.component_helpers import FakeSession, build_executor

pytestmark = pytest.mark.module


class _Peer(CommanderRpc):
    devices = 0
    pages = 0

    async def GetDevice(self, request, context):  # noqa: N802
        self.devices += 1
        return cmd.GetDeviceResponse(
            device=cmd.Device(device_id=request.id, availability="CONFIGURED", revision="rev")
        )

    async def ListPoints(self, request, context):  # noqa: N802
        self.pages += 1
        return cmd.ListPointsResponse(
            points=[
                common.PointMetadata(point_id=k, unit=u, writable=True, revision="rev")
                for k, u in (("p", "kW"), ("q", "kvar"))
            ]
        )


@pytest.mark.parametrize("cause", ["capacity", "blocked", "healthy", "expired", "lost_receipt"])
async def test_ten_device_warmup_rejection_does_not_freeze_next_cycle(
    control, tmp_path, cause, monkeypatch
):
    sessions = {f"WT{i:02}": FakeSession() for i in range(10)}
    executor = build_executor(control, sessions, max_batch_points=20)
    service = Mock(control=control, executor=executor)
    peer = _Peer(
        _Authorized(service, {"test": ("energy_manager", frozenset({"control", "query"}))})
    )
    server = grpc.aio.server()
    rpc.add_CommanderServiceServicer_to_server(peer, server)
    port = server.add_insecure_port("127.0.0.1:0")
    await server.start()
    client = CommanderClient(
        f"127.0.0.1:{port}", token="test", timeout_s=3, journal_path=tmp_path / "pending.db"
    )
    bindings = tuple(
        CommandBinding(device, k, k, "rev", u)
        for device in sessions
        for k, u in (("p", "kW"), ("q", "kvar"))
    )

    def cycle(i):
        return JointCandidate(
            "a" * 64,
            i,
            f"p{i}",
            f"q{i}",
            time.time() + 20,
            tuple(JointSetpoint(device, 800.0, 10.0, 800.0, 10.0) for device in sessions),
        )

    try:
        await client.open()
        if cause == "lost_receipt":
            # 已持久化后即使返回相同容量错误也没有拒绝凭证，必须查询原批。
            original = peer._submission.submit

            async def lose(*args, **kwargs):
                await original(*args, **kwargs)
                raise OverflowError("late error")

            monkeypatch.setattr(peer._submission, "submit", lose)
            with pytest.raises(grpc.RpcError) as exc:
                await client.submit(cycle(1), bindings, now_utc=time.time(), request_id="warm")
            assert exc.value.code() == grpc.StatusCode.RESOURCE_EXHAUSTED
            assert client.unresolved == {"warm"}
            await client.close()
            await client.open()
            assert client.unresolved == {"warm"}
            async with asyncio.timeout(5):
                while client.unresolved:
                    await asyncio.sleep(0.02)
                    await client.query("warm")
            assert all(s.one_calls == ["p", "q"] for s in sessions.values())
            return
        if cause != "healthy":
            if cause == "blocked":
                executor._reloading.add("WT09")
            elif cause == "expired":
                from datetime import UTC, datetime, timedelta

                import commander.application.admission as admission

                class FutureClock:
                    @staticmethod
                    def now(zone):
                        return datetime.now(UTC) + timedelta(seconds=30)

                monkeypatch.setattr(admission, "datetime", FutureClock)
            else:
                executor._max_batch_points = 19
            reply = await client.submit(cycle(1), bindings, now_utc=time.time(), request_id="warm")
            assert not reply.accepted and reply.io_settled and not client.unresolved
            assert not await control.get_request("warm", "energy_manager")
            assert not any(s.one_calls or s.many_calls for s in sessions.values())
            if cause == "expired":
                monkeypatch.setattr(admission, "datetime", datetime)
            if cause == "capacity":
                await client.close()
                await client.open()
                assert not client.unresolved
            executor._reloading.clear()
            executor._max_batch_points = 20
        peer.devices = peer.pages = 0
        accepted = await client.submit(cycle(2), bindings, now_utc=time.time(), request_id="main")
        assert accepted.accepted and len(accepted.command_ids) == 20
        async with asyncio.timeout(5):
            while client.unresolved:
                await asyncio.sleep(0.02)
                state, result = await client.query("main")
        assert state.io_settled and result.state == "SUCCEEDED"
        assert all(s.one_calls == ["p", "q"] for s in sessions.values())
        assert peer.devices == (0 if cause in {"blocked", "expired"} else 10)
        assert peer.pages == (0 if cause in {"blocked", "expired"} else 10)
    finally:
        await client.close()
        await executor.close()
        await server.stop(0)


@pytest.mark.parametrize("mode", ["before", "blocked", "unproved", "wrong_id", "normal"])
async def test_single_gateway_receipt_matches_request(mode, caplog, monkeypatch):
    from datetime import UTC, datetime, timedelta
    from unittest.mock import AsyncMock

    from commander.application.admission import AdmissionUnavailableError
    from commander.application.submission import SubmissionReceipt
    from industrial_gateway.application.forwarding import UnverifiedReceiptError
    from industrial_gateway.infrastructure.adapters.outbound.grpc.commander_client import (
        CommanderRpcClient,
    )

    service = Mock()
    peer = CommanderRpc(_Authorized(service, {"gateway-test": ("gateway", frozenset({"control"}))}))
    submit = AsyncMock(
        return_value=SubmissionReceipt(
            "wrong" if mode == "wrong_id" else "original", ("command",), "ACCEPTED"
        )
    )
    if mode == "before":
        submit.side_effect = AdmissionUnavailableError("private diagnostic")
    if mode == "blocked":
        submit.side_effect = AdmissionUnavailableError("device unavailable for control")
    if mode == "unproved":
        submit.side_effect = RuntimeError("post-commit failure")
    monkeypatch.setattr(peer._submission, "submit", submit)
    server = grpc.aio.server()
    rpc.add_CommanderServiceServicer_to_server(peer, server)
    port = server.add_insecure_port("127.0.0.1:0")
    await server.start()
    try:
        async with grpc.aio.insecure_channel(f"127.0.0.1:{port}") as channel:
            client = CommanderRpcClient(Mock(endpoint=f"127.0.0.1:{port}"))
            client._metadata = (("authorization", "Bearer gateway-test"),)
            client._stub = rpc.CommanderServiceStub(channel)
            work = client.submit(
                device_id="WT01",
                point_id="p",
                value=10.0,
                expires_at=datetime.now(UTC) + timedelta(seconds=3),
                expected_revision="rev",
                request_id="original",
                timeout=2,
            )
            if mode in ("wrong_id", "unproved"):
                with pytest.raises(UnverifiedReceiptError):
                    await work
            else:
                result = await work
                assert result.accepted == (mode == "normal")
                if mode in ("before", "blocked"):
                    code = "UNCLASSIFIED" if mode == "before" else "DEVICE_BLOCKED_OR_RELOADING"
                    assert f"reason={code}" in caplog.text
                    assert "private diagnostic" not in caplog.text
                    assert result.message == "not admitted StatusCode.FAILED_PRECONDITION"
            submit.assert_awaited_once()
    finally:
        await server.stop(0)
