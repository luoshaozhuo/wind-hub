"""独立软件对端见证 Commander 的写入、交接、停机和查询边界。"""

from __future__ import annotations

import asyncio
import multiprocessing
import signal
import struct
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from types import SimpleNamespace
from typing import Any

import grpc
import pytest

from commander.application.control import CommandControl
from commander.application.metrics import CommandMetrics
from commander.application.persistence import BufferedJournal, PersistenceWorker
from commander.application.queued_executor import QueuedExecutor
from commander.domain.command import CommandState
from commander.infrastructure.adapters.inbound.grpc.server import CommanderRpc, _Authorized
from commander.infrastructure.persistence.safety_store import RepositoryError, SafetyStore
from contracts import commander_pb2_grpc as rpc
from tests.commander.component_helpers import make_spec, prepare_write, wait_for_result
from tests.core.protocol.conftest import iec104_driver, modbus_driver
from tests.fixtures.servers.modbus_server import ModbusMockServer
from tests.support.process import free_port

pytestmark = [pytest.mark.module, pytest.mark.real_service, pytest.mark.reliability]
_CTX = multiprocessing.get_context("spawn")


def _ads_point():
    from core.domain import PointAccess
    from tests.core.protocol.conftest import make_point

    return make_point("power", access=PointAccess.READ_WRITE, symbol="MAIN.power", data_type="REAL")


def _peer_process(protocol, pipe, entered, release):
    """仅在子进程内观察协议写入，计数独立于执行器的回执。"""
    writes = []

    class MeteredModbus(ModbusMockServer):
        def _trace_pdu(self, sending, pdu):
            result = super()._trace_pdu(sending, pdu)
            if not sending and pdu.function_code == 16:
                assert pdu.address == 200
                writes.append(struct.unpack(">f", struct.pack(">HH", *pdu.registers))[0])
                entered.set()
                assert release.wait(12)
            return result

    async def run():
        server: Any
        if protocol == "modbus":
            server = MeteredModbus(port=free_port())
            port = server.port
        elif protocol == "iec104":
            from collections import deque

            from tests.fixtures.servers.iec104_control_server import IEC104ControlServer

            class Witness(deque[Any]):
                def append(self, record):
                    super().append(record)
                    entered.set()
                    assert release.wait(12)

            server = IEC104ControlServer()
            server.control_history = Witness()
            port = server.port
        else:
            from core.domain.value_objects import DataType
            from tests.fixtures.servers.ads_virtual import EndpointPlan, _ADSVirtualServer

            port = 48898
            server = _ADSVirtualServer(
                EndpointPlan(
                    device_id="WT01",
                    protocol="ads",
                    host="127.0.0.38",
                    port=port,
                    options={},
                    points=(_ads_point(),),
                    data_types={"power": DataType.FLOAT32},
                )
            )
        await server.start()
        try:
            if protocol == "ads":
                variable, _ = server.variables[0]
                write = variable.write

                def observed(value, *args, **kwargs):
                    result = write(value, *args, **kwargs)
                    writes.append(struct.unpack("<f", value)[0])
                    entered.set()
                    assert release.wait(12)
                    return result

                variable.write = observed
            pipe.send(port)
            while await asyncio.to_thread(pipe.recv) == "read":
                pipe.send(list(server.control_history if protocol == "iec104" else writes))
        finally:
            await server.stop()
            pipe.close()

    asyncio.run(run())


async def _receive(pipe):
    assert await asyncio.to_thread(pipe.poll, 20), "child process did not respond"
    return pipe.recv()


async def _join(child):
    await asyncio.to_thread(child.join, 15)
    if child.is_alive():
        child.kill()
        await asyncio.to_thread(child.join)
    assert child.exitcode == 0


@asynccontextmanager
async def _peer(protocol, *, blocked=False):
    parent, child = _CTX.Pipe()
    entered, release = _CTX.Event(), _CTX.Event()
    if not blocked:
        release.set()
    process = _CTX.Process(target=_peer_process, args=(protocol, child, entered, release))
    process.start()
    child.close()

    async def read():
        parent.send("read")
        return await _receive(parent)

    try:
        yield await _receive(parent), read, entered, release
    finally:
        release.set()
        try:
            if process.is_alive():
                parent.send("stop")
        finally:
            parent.close()
            await _join(process)


async def _native(protocol, port):
    driver: Any
    if protocol == "ads":
        from core.application.settings import ADSLocalConfig
        from core.domain import ConnectionEndpoint
        from core.infrastructure.protocol.ads import ADSDriver
        from tests.core.protocol.conftest import make_table

        driver = ADSDriver(
            ConnectionEndpoint("127.0.0.38", 851),
            make_table("ads", _ads_point()),
            {"target_net_id": "127.0.0.38.1.1"},
        )
        await ADSDriver.initialize_local(ADSLocalConfig("127.0.0.1.1.1", "127.0.0.1"))
        point = "power"
    elif protocol == "iec104":
        driver, point = iec104_driver(port), "switch"
    else:
        driver, point = modbus_driver(port), "command"
    return driver, point


@pytest.mark.parametrize("protocol", ["modbus", "ads", "iec104"])
async def test_native_write_order_and_request_replay(control, protocol):
    async with _peer(protocol) as (port, read, _, _):
        from core.infrastructure.protocol.ads import ADSDriver

        driver, point = await _native(protocol, port)
        executor = QueuedExecutor(
            control,
            lambda _: driver,
            lambda spec: spec.device_id == "WT01" and spec.point_id == point,
            prepare_write,
        )
        try:
            values = (True, False) if protocol == "iec104" else (21.5, 13.25)
            expected = []
            for index, value in enumerate(values):
                spec = make_spec(point, value=value)
                request = {"caller_id": "operator", "request_id": f"wire-{index}"}
                (command,) = await executor.accept([spec], **request)
                result = await wait_for_result(executor, command, timeout=10)
                assert result and result.state is CommandState.SUCCEEDED, (
                    protocol,
                    index,
                    result.error_code,
                    result.error_message,
                    await read(),
                )
                (again,) = await executor.accept([spec], **request)
                assert again.command_id == command.command_id
                expected.append(("C_SC_NA_1", 1001, value) if protocol == "iec104" else value)
                assert await read() == expected
                if protocol == "iec104":
                    assert driver.is_open()
                else:
                    assert (await driver.read_one(point)).diagnostic(point).value == value
        finally:
            try:
                assert not await executor.close()
            finally:
                if protocol == "ads":
                    await ADSDriver.close_local()
        assert await read() == expected


def _writer_process(
    path, pipe, port, cut=None, reached=None, *, recovering=False, protocol="modbus"
):
    def make_session(_):
        driver = native if protocol != "modbus" else modbus_driver(port, timeout=10)
        if cut is None:
            return driver
        assert driver is not None
        native_write = driver.write_one

        async def interrupted(write):
            if cut == "before_write":
                reached.set()
                await asyncio.Event().wait()
            result = await native_write(write)
            if cut == "after_ack":
                from core.application.protocol_contract import WriteOutcome

                assert result.outcome is WriteOutcome.CONFIRMED_SUCCESS
                reached.set()
                await asyncio.Event().wait()
            return result

        vars(driver)["write_one"] = interrupted
        return driver

    native = None

    async def run():
        nonlocal native
        point = {"ads": "power", "iec104": "switch", "modbus": "command"}[protocol]
        if not recovering and protocol != "modbus":
            native, point = await _native(protocol, port)
        loop = asyncio.get_running_loop()
        stop = asyncio.Event()
        loop.add_signal_handler(signal.SIGTERM, stop.set)
        with ThreadPoolExecutor(max_workers=1) as writer:
            try:
                journal = await loop.run_in_executor(writer, SafetyStore, path)
            except RepositoryError as exc:
                assert "owned by another process" in str(exc)
                pipe.send("excluded")
                return
            await loop.run_in_executor(writer, journal.recover)
            sequence = await loop.run_in_executor(writer, journal.latest_receive_seq)
            buffer = BufferedJournal(initial_sequence=sequence)
            persistence = PersistenceWorker(buffer, journal, writer)
            persistence.start()
            control = CommandControl(journal, writer, buffer)
            blocked = await loop.run_in_executor(writer, journal.recovery_blocked_devices)
            executor = QueuedExecutor(
                control,
                make_session,
                lambda _: True,
                prepare_write,
                write_timeout=12,
                initially_blocked=blocked,
            )
            try:
                pipe.send("owner")
                assert await asyncio.to_thread(pipe.recv) == "submit"
                try:
                    (command,) = await executor.accept(
                        [make_spec(point, value=True if protocol == "iec104" else 19.5)],
                        caller_id="op",
                        request_id="handoff",
                    )
                    pipe.send(command.command_id)
                except FileExistsError as exc:
                    assert "request reserved" in str(exc)
                    assert await loop.run_in_executor(writer, journal.reserved, "handoff", "op")
                    pipe.send("reserved")
                await stop.wait()
                pipe.send("stopping")
            finally:
                expected = frozenset({"WT01"}) if recovering else frozenset()
                assert blocked == expected
                assert await executor.close(grace_seconds=10) == expected
                assert await persistence.stop(5)
                await loop.run_in_executor(writer, journal.close)

    asyncio.run(run())


async def test_sigterm_inflight_and_exclusive_writer_handoff(tmp_path):
    path = tmp_path / "handoff.sqlite3"
    async with _peer("modbus", blocked=True) as (port, read, entered, release):
        children = []

        def launch():
            parent, child = _CTX.Pipe()
            proc = _CTX.Process(target=_writer_process, args=(path, child, port))
            proc.start()
            child.close()
            children.append((proc, parent))
            return proc, parent

        try:
            first, owner = launch()
            assert await _receive(owner) == "owner"
            contender, refused = launch()
            assert await _receive(refused) == "excluded"
            await _join(contender)
            owner.send("submit")
            identity = await _receive(owner)
            assert identity and identity != "reserved"
            assert await asyncio.to_thread(entered.wait, 5)
            first.terminate()
            assert await _receive(owner) == "stopping"
            assert first.is_alive()
            release.set()
            await _join(first)
            assert await read() == [19.5]
            second, successor = launch()
            assert await _receive(successor) == "owner"
            successor.send("submit")
            assert await _receive(successor) == "reserved"
            second.terminate()
            assert await _receive(successor) == "stopping"
            await _join(second)
            assert await read() == [19.5]
        finally:
            release.set()
            for proc, connection in children:
                connection.close()
                if proc.is_alive():
                    proc.kill()
                await asyncio.to_thread(proc.join, 5)


async def test_late_native_write_after_kill_cannot_be_replayed(tmp_path):
    await _kill_at_write_boundary(tmp_path, None)


@pytest.mark.parametrize("cut", ["before_write", "after_ack"])
async def test_crash_on_either_side_of_native_write(tmp_path, cut):
    await _kill_at_write_boundary(tmp_path, cut)


@pytest.mark.parametrize("protocol", ["ads", "iec104"])
@pytest.mark.parametrize("cut", ["before_write", None, "after_ack"])
async def test_other_protocol_crash_and_restart(tmp_path, protocol, cut):
    await _kill_at_write_boundary(tmp_path, cut, protocol)


async def _kill_at_write_boundary(tmp_path, cut, protocol="modbus"):
    import sqlite3

    path = tmp_path / "late.sqlite3"
    expected = (
        []
        if cut == "before_write"
        else ([("C_SC_NA_1", 1001, True)] if protocol == "iec104" else [19.5])
    )
    async with _peer(protocol, blocked=cut is None) as (port, read, entered, release):
        reached = entered if cut is None else _CTX.Event()
        parent, child = _CTX.Pipe()
        writer = _CTX.Process(
            target=_writer_process,
            args=(path, child, port, cut, reached),
            kwargs={"protocol": protocol},
        )
        writer.start()
        child.close()
        try:
            assert await _receive(parent) == "owner"
            parent.send("submit")
            identity = await _receive(parent)
            assert await asyncio.to_thread(reached.wait, 5)
            db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
            try:
                async with asyncio.timeout(4):
                    while not db.execute(
                        "SELECT 1 FROM pending_io WHERE id=? AND uncertain=0",
                        (identity,),
                    ).fetchone():
                        await asyncio.sleep(0.02)
            finally:
                db.close()
            writer.kill()
            await asyncio.to_thread(writer.join, 5)
            assert writer.exitcode == -signal.SIGKILL
            journal = SafetyStore(path)
            try:
                assert journal.recover() == (identity,)
                assert journal.recovery_blocked_devices() == frozenset({"WT01"})
                assert journal.unknown_commands_for_device("WT01") == (identity,)
                assert journal.reserved("handoff", "op")
                release.set()
                if protocol == "modbus":
                    observer = modbus_driver(port)
                    await observer.connect()
                    try:
                        observed = (await observer.read_one("command")).diagnostic("command").value
                        if cut == "before_write":
                            assert observed != 19.5
                        else:
                            assert observed == 19.5
                    finally:
                        await observer.close()
                assert journal.recover() == ()
                assert journal.unknown_commands_for_device("WT01") == (identity,)
                assert journal.reserved("handoff", "op")
                assert await read() == expected
            finally:
                journal.close()

            # 重新打开同一日志并重交相同请求。原命令身份必须保留，禁止再次写入。
            successor, channel = _CTX.Pipe()
            restarted = _CTX.Process(
                target=_writer_process,
                args=(path, channel, port),
                kwargs={"recovering": True, "protocol": protocol},
            )
            restarted.start()
            channel.close()
            try:
                assert await _receive(successor) == "owner"
                successor.send("submit")
                assert await _receive(successor) == "reserved"
                restarted.terminate()
                assert await _receive(successor) == "stopping"
                await _join(restarted)
                assert await read() == expected
            finally:
                successor.close()
                if restarted.is_alive():
                    restarted.kill()
                await asyncio.to_thread(restarted.join, 5)
        finally:
            parent.close()
            release.set()
            if writer.is_alive():
                writer.kill()
            await asyncio.to_thread(writer.join, 5)


async def test_gateway_modbus_to_commander_and_independent_readback(control, monkeypatch):
    from pymodbus.client import AsyncModbusTcpClient

    from industrial_gateway.application.forwarding import ForwardState
    from industrial_gateway.application.variable_store import VariableStore
    from industrial_gateway.infrastructure.adapters.inbound.modbus.codec import RegisterMapping
    from industrial_gateway.infrastructure.adapters.inbound.modbus.server import DeviceModbusServer
    from industrial_gateway.infrastructure.adapters.outbound.forwarder import CommandForwarder
    from industrial_gateway.infrastructure.config.schema import ControlTarget
    from tests.industrial_gateway.variables.test_forwarder import _terminal

    async with _peer("modbus") as (port, read, _, _):
        driver = modbus_driver(port)
        revision = "a" * 64
        executor = QueuedExecutor(
            control,
            lambda _: driver,
            lambda spec: spec.device_id == "WT01"
            and spec.point_id == "command"
            and spec.config_reference == revision,
            prepare_write,
        )
        device = SimpleNamespace(
            device_model_id="model",
            enabled=True,
            endpoint=SimpleNamespace(host="127.0.0.1", port=port),
        )
        snapshot = SimpleNamespace(
            site=SimpleNamespace(devices={"WT01": device}),
            device_models={"model": SimpleNamespace(point_table_id="table")},
            point_tables={"table": SimpleNamespace(protocol=SimpleNamespace(name="MODBUS"))},
        )
        service: Any = SimpleNamespace(
            executor=executor,
            control=control,
            metrics=CommandMetrics(),
            config_manager=SimpleNamespace(snapshot=snapshot, device_revision=lambda _: revision),
            health=lambda: SimpleNamespace(blocked_devices=()),
        )
        token = "gateway-" + "g" * 40
        key = "WIND_HUB_TEST_COMMANDER_WIRE"
        monkeypatch.setenv(key, token)
        boundary = _Authorized(service, {token: ("gw", frozenset({"query", "control"}))})
        server = grpc.aio.server()
        rpc.add_CommanderServiceServicer_to_server(CommanderRpc(boundary), server)
        grpc_port = server.add_insecure_port("127.0.0.1:0")
        forwarder = CommandForwarder(
            ControlTarget(
                kind="commander",
                endpoint=f"127.0.0.1:{grpc_port}",
                token_env=key,
                queue_capacity=16,
                max_inflight=1,
                request_timeout_ms=5000,
            )
        )
        events = []

        async def capture(point, value):
            events.append((point, value))
            assert forwarder.capture(
                event_id="wire-1",
                gateway_id="g1",
                device_id="WT01",
                point_id=point,
                value=value,
                revision="g1-v1",
            )

        entry = free_port()
        gateway = DeviceModbusServer(
            host="127.0.0.1",
            port=entry,
            unit_id=7,
            mappings=(RegisterMapping("WT01", "command", "holding", 0, "uint16"),),
            store=VariableStore({"command": "uint16"}),
            on_write=capture,
            allowed_writes=frozenset({"command"}),
        )
        client = AsyncModbusTcpClient("127.0.0.1", port=entry, timeout=5)
        await server.start()
        try:
            await forwarder.start()
            await gateway.start()
            assert await client.connect()
            assert not (await client.write_register(0, 23, device_id=7)).isError()
            assert events == [("command", 23)]
            record = await _terminal(forwarder, "wire-1", timeout=6)
            assert record.state is ForwardState.ACCEPTED and record.command_id
            result = await asyncio.wait_for(executor.wait(record.command_id), 8)
            assert result and result.state is CommandState.SUCCEEDED
            assert result.command.spec.config_reference == revision
            assert (await forwarder.get_command_result(record.command_id)).state == "SUCCEEDED"
            assert (await driver.read_one("command")).diagnostic("command").value == 23
            assert await read() == [23.0]
        finally:
            client.close()
            await gateway.stop()
            await forwarder.stop()
            await server.stop(0)
            await executor.close()


@pytest.mark.parametrize("protocol", ["modbus", "ads", "iec104"])
async def test_late_wire_reply_after_timeout(control, protocol):
    """原生写越过执行器期限，仅终结型协议应答可以作为解除隔离的凭证。"""
    from commander.infrastructure.adapters.outbound.protocol import ProtocolSession

    async with _peer(protocol, blocked=True) as (port, read, entered, release):
        driver, point = await _native(protocol, port)
        session = ProtocolSession("WT01", driver, protocol=protocol)
        executor = QueuedExecutor(
            control, lambda _: session, lambda _: True, prepare_write, write_timeout=0.15
        )
        try:
            value = True if protocol == "iec104" else 21.5
            (command,) = await executor.accept(
                [make_spec(point, value=value)], caller_id="operator", request_id="late-wire"
            )
            assert await asyncio.to_thread(entered.wait, 3)
            result = await wait_for_result(executor, command, timeout=3)
            assert result.state is CommandState.UNKNOWN
            assert executor.blocked_devices() == {"WT01"}
            release.set()
            async with asyncio.timeout(4):
                while executor._native or executor._auto_recovery:
                    await asyncio.sleep(0.01)
            assert await read() == (
                [("C_SC_NA_1", 1001, value)] if protocol == "iec104" else [value]
            )
            assert executor.io_settled(command.command_id, result.state, result.error_code) == (
                protocol in {"modbus", "ads"}
            )
            assert executor.blocked_devices() == ({"WT01"} if protocol == "iec104" else set())
            assert (await control.get_command(command.command_id)).state is CommandState.UNKNOWN
        finally:
            release.set()
            try:
                await executor.close(grace_seconds=1)
            finally:
                if protocol == "ads":
                    from core.infrastructure.protocol.ads import ADSDriver

                    await ADSDriver.close_local()
