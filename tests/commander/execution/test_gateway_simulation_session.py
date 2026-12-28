"""真实协议写、授权拒绝及进程退出后的保护。"""

from __future__ import annotations

import asyncio
import multiprocessing
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock

import grpc
import pytest

from commander.application.control import CommandControl
from commander.application.metrics import CommandMetrics
from commander.application.persistence import BufferedJournal, PersistenceWorker
from commander.application.queued_executor import QueuedExecutor
from commander.application.service_lifecycle import CommanderService
from commander.application.settings import PermitTarget
from commander.domain.command import AcceptedCommand, CommandSpec
from commander.infrastructure.adapters.inbound.grpc.server import CommanderRpc, _Authorized
from commander.infrastructure.adapters.outbound.gateway import ProtocolSession
from commander.infrastructure.persistence.event_repository import EventRepository
from contracts import commander_pb2 as cmd
from contracts import commander_pb2_grpc as cmd_rpc
from contracts import industrial_gateway_pb2 as gw
from contracts import industrial_gateway_pb2_grpc as gr
from core.domain import ConnectionEndpoint
from core.infrastructure.protocol import ModbusDriver
from tests.commander.component_helpers import prepare_write
from tests.core.protocol.conftest import make_point, make_table
from tests.support.process import free_port

pytestmark = [pytest.mark.module, pytest.mark.real_service]

GATEWAY_ID = "gw-wtg-sim01"
DEVICE_ID = "WTG_SIM01"
POINT_ID = "power_limit_setpoint"


def _command(command_id: str, *, ttl_seconds: float = 5.0) -> AcceptedCommand:
    return AcceptedCommand(
        command_id=command_id,
        request_id=command_id,
        caller_id="operator-cn",
        spec=CommandSpec(
            device_id=DEVICE_ID,
            point_id=POINT_ID,
            value=1500,
            config_reference="WTG_SIM01/power_limit_setpoint",
            expires_at=datetime.now(UTC) + timedelta(seconds=ttl_seconds),
        ),
        received_at=datetime.now(UTC),
        receive_seq=1,
    )


@asynccontextmanager
async def _dispatcher(path: Path, target: tuple[PermitTarget, int], *, write_timeout: float = 15):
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
            lambda device: _session(device, *target),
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


def _run_until_killed(path: Path, target: tuple[PermitTarget, int]) -> None:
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


def _session(device, target, port):
    table = make_table(
        "modbus", make_point(POINT_ID, register_type="holding", address=0, data_type="uint16")
    )
    driver = ModbusDriver(
        ConnectionEndpoint("127.0.0.1", port), table, {"slave_id": 7, "timeout": 5.0}
    )
    return ProtocolSession(device, target, driver, prepare_write, protocol="modbus")


@pytest.mark.parametrize("pending", [False, True])
async def test_kill_during_gateway_write_and_reconcile(tmp_path, monkeypatch, pending):
    """在许可返回前或实际写帧后强杀。没有安全交接凭据必须维持隔离。"""
    from industrial_gateway.application.variable_store import VariableStore
    from tests.industrial_gateway.lifecycle.test_reload_diagnostics import _listener, _view

    reached = asyncio.Event()
    release = asyncio.Event()
    requests = []
    writes = []

    class Permit(gr.IndustrialGatewayServiceServicer):
        async def GetGateway(self, request, context):  # noqa: N802
            return gw.GetGatewayResponse(gateway=gw.Gateway(revision="r"))

        async def PrepareProtocolWrite(self, request, context):  # noqa: N802
            requests.append(request.request_id)
            if not pending:
                reached.set()
                await release.wait()
            return gw.PermitResponse(request_id=request.request_id, accepted=True)

    async def hold(point, value):
        writes.append(value)
        reached.set()
        await release.wait()

    port = free_port()
    plc = _listener("test", _view(port), VariableStore({"power": "uint16"}), hold)
    server = grpc.aio.server()
    gr.add_IndustrialGatewayServiceServicer_to_server(Permit(), server)
    endpoint = f"127.0.0.1:{server.add_insecure_port('127.0.0.1:0')}"
    await server.start()
    await plc.start()
    monkeypatch.setenv("TEST_CONTROL_TOKEN", "x" * 40)
    target = (PermitTarget(GATEWAY_ID, endpoint, "TEST_CONTROL_TOKEN"), port)
    path = tmp_path / "commands.db"
    process = multiprocessing.get_context("spawn").Process(
        target=_run_until_killed, args=(path, target)
    )
    process.start()
    try:
        await asyncio.wait_for(reached.wait(), 10)
        process.kill()
        await asyncio.to_thread(process.join, 5)
        assert process.exitcode and process.exitcode < 0
        release.set()
        async with _dispatcher(path, target) as (executor, control):
            assert not await executor.isolate_device(DEVICE_ID)
            await _verify_recovered_rpc(executor, control, requests[0], False)
            assert len(requests) == 1 and writes == ([1500] if pending else [])
    finally:
        release.set()
        if process.is_alive():
            process.kill()
            process.join(3)
        await plc.stop()
        await server.stop(0)
