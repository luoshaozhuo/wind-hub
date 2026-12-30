"""通过隔离回环 RPC 核对 CLI 丢失回执和 Commander 只读结果查询。"""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any

import grpc
import pytest
from typer.testing import CliRunner

from cli.main import app
from commander.application.metrics import CommandMetrics
from commander.infrastructure.adapters.inbound.grpc.server import CommanderRpc, _Authorized
from contracts import commander_pb2 as cmd
from contracts import commander_pb2_grpc as rpc
from contracts import common_pb2 as common
from contracts import common_pb2_grpc as common_rpc
from core.application.protocol_contract import WriteOutcome
from tests.commander.component_helpers import FakeSession, build_executor
from tests.support.rpc_peers import IdentityPeer

pytestmark = [pytest.mark.module, pytest.mark.functional, pytest.mark.mock_service]


class _Identity(IdentityPeer):
    async def GetServiceInfo(self, request, context):  # noqa: N802
        return common.GetServiceInfoResponse(
            service_id="cmd", process_role="commander", contract_version="1"
        )


async def test_cli_receipt_loss_and_result_queries_never_resubmit(control, monkeypatch) -> None:
    token = "test-cmd-" + "a" * 40
    other = "test-reader-" + "b" * 40
    sessions = {
        "ok": FakeSession(),
        "reject": FakeSession(outcome=WriteOutcome.CONFIRMED_FAILURE),
        "unknown": FakeSession(write_error=OSError("unconfirmed")),
        "lost": FakeSession(),
    }
    executor = build_executor(control, sessions)
    service: Any = SimpleNamespace(control=control, executor=executor, metrics=CommandMetrics())
    auth = _Authorized(
        service,
        {
            token: ("operator", frozenset({"control", "query"})),
            other: ("other", frozenset({"query"})),
        },
    )
    arrivals: list[str] = []
    received = asyncio.Event()

    class ObservedRpc(CommanderRpc):
        async def SubmitCommands(self, request, context):  # noqa: N802
            arrivals.append(request.request_id)
            reply = await super().SubmitCommands(request, context)
            if request.request_id == "lost":
                received.set()
                await asyncio.Event().wait()
            return reply

    server = grpc.aio.server()
    rpc.add_CommanderServiceServicer_to_server(ObservedRpc(auth), server)
    common_rpc.add_CommonServiceServicer_to_server(_Identity(), server)
    address = f"127.0.0.1:{server.add_insecure_port('127.0.0.1:0')}"
    target = {"endpoint": address, "auth_token_ref": "CLI_TEST_TOKEN", "rpc_timeout": 5}
    monkeypatch.setenv("CLI_TEST_TOKEN", token)
    monkeypatch.setenv("WIND_HUB_CLI_SERVICE_TARGETS", json.dumps({"cmd": target}))

    expiry = datetime.now(UTC) + timedelta(seconds=30)

    async def submit(name: str, code: int) -> None:
        command = {
            "deviceId": name,
            "expiresAt": expiry.isoformat(),
            "pointId": "setpoint",
            "expectedRevision": "ref-abc",
            "value": {"doubleValue": 12.5},
        }
        payload = json.dumps({"requestId": name, "commands": [command]})
        result = await asyncio.to_thread(
            CliRunner().invoke, app, ["call", "cmd", "SubmitCommands", "--request", payload]
        )
        assert result.exit_code == code, (result.output, result.exception)
        assert token not in result.output
        if code == 0:
            rows = (row for row in result.output.splitlines() if row.startswith("{"))
            reply = next(json.loads(row) for row in rows)
            assert reply["accepted"] and reply["request_id"] == name
            assert len(reply["command_ids"]) == 1

    await server.start()
    try:
        async with grpc.aio.insecure_channel(address) as channel:
            client = rpc.CommanderServiceStub(channel)
            metadata = (("authorization", f"Bearer {token}"),)
            plain = cmd.CommandItem(
                device_id="ok",
                point_id="setpoint",
                expected_revision="ref-abc",
                value=common.ScalarValue(double_value=12.5),
            )
            with pytest.raises(grpc.RpcError) as missing:
                await client.SubmitCommands(
                    cmd.SubmitCommandsRequest(request_id="no-expiry", commands=[plain]),
                    metadata=metadata,
                    timeout=3,
                )
            assert missing.value.code() == grpc.StatusCode.INVALID_ARGUMENT
            assert not await control.get_request("no-expiry", "operator")
            plain.expires_at.FromDatetime(expiry)
            protected = cmd.CommandItem(operation_id="op-v1")
            protected.MergeFrom(plain)
            with pytest.raises(grpc.RpcError) as denied:
                await client.SubmitCommands(
                    cmd.SubmitCommandsRequest(request_id="policy", commands=[plain, protected]),
                    metadata=metadata,
                    timeout=3,
                )
            assert denied.value.code() == grpc.StatusCode.PERMISSION_DENIED
            assert not await control.get_request("policy", "operator")

            for name, expected in (
                ("ok", "SUCCEEDED"),
                ("reject", "FAILED"),
                ("unknown", "UNKNOWN"),
            ):
                await submit(name, 0)
                (entry,) = await control.get_request(name, "operator")
                command_id = entry.command.command_id
                final = await asyncio.wait_for(executor.wait(command_id), timeout=3)
                assert final is not None and final.state.value == expected
                # UNKNOWN 的隔离结算异步完成，避免在两次查询之间发生状态切换。
                async with asyncio.timeout(3):
                    while executor.in_flight_native():
                        await asyncio.sleep(0.01)
                query = cmd.GetCommandResultRequest(command_id=command_id)
                for _ in range(2):
                    batch = await client.GetRequestResult(
                        cmd.GetRequestResultRequest(request_id=name), metadata=metadata, timeout=3
                    )
                    item = await client.GetCommandResult(query, metadata=metadata, timeout=3)
                    assert list(batch.commands) == [item]
                    assert item.device_id == name and item.point_id == "setpoint"
                    assert batch.state == item.state == expected
                    assert final.outcome is not None
                    assert item.outcome == final.outcome.value
                    assert batch.io_settled == item.io_settled
                with pytest.raises(grpc.aio.AioRpcError) as denied:
                    await client.GetCommandResult(
                        query, metadata=(("authorization", f"Bearer {other}"),), timeout=3
                    )
                assert denied.value.code() == grpc.StatusCode.NOT_FOUND
            # 已持久化、回执尚未返回。关闭监听器使客户端看到真实连接中断。
            async with asyncio.timeout(10), asyncio.TaskGroup() as tasks:
                tasks.create_task(submit("lost", 3))
                await received.wait()
                await server.stop(0)
            (lost,) = await control.get_request("lost", "operator")
            final = await asyncio.wait_for(executor.wait(lost.command.command_id), timeout=3)
            assert final is not None and final.state.value == "SUCCEEDED"
            assert arrivals == ["no-expiry", "policy", "ok", "reject", "unknown", "lost"]
            assert all(s.one_calls == ["setpoint"] and not s.many_calls for s in sessions.values())
    finally:
        await server.stop(0)
        await executor.close()
