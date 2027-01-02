"""Real pymodbus client against DeviceModbusServer over loopback TCP.

Covers connection, read/write by area, batch writes, type boundaries, illegal
requests, authorization, concurrency, reconnect and resource release.
"""

from __future__ import annotations

import asyncio
import socket
import time
from collections.abc import AsyncIterator
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, Mock

import pytest
from pymodbus.client import AsyncModbusTcpClient
from pymodbus.constants import ExcCodes
from pymodbus.pdu import ExceptionResponse

from industrial_gateway.application.runtime import GatewayApplicationRuntime
from industrial_gateway.application.variable_store import VariableStore
from industrial_gateway.infrastructure.adapters.inbound.modbus.codec import RegisterMapping
from industrial_gateway.infrastructure.adapters.inbound.modbus.server import DeviceModbusServer
from industrial_gateway.infrastructure.config.resolution import (
    ResolvedGateway,
    ResolvedServer,
    ResolvedVariable,
)
from industrial_gateway.infrastructure.config.schema import (
    ControlTarget,
    ServerConfig,
    ServerControl,
    TargetMapping,
)
from industrial_gateway.infrastructure.runtime import _make_listener
from tests.industrial_gateway.protocol_helpers import WriteCapture, free_port
from tests.support.gateway_writes import write_ids

pytestmark = pytest.mark.module

UNIT = 7


def _mappings() -> tuple[RegisterMapping, ...]:
    return (
        RegisterMapping("dev1", "setpoint", "holding", 0, "float32"),
        RegisterMapping("dev1", "counter", "holding", 2, "int32"),
        RegisterMapping("dev1", "status_word", "holding", 4, "uint16"),
        RegisterMapping("dev1", "run_flag", "coil", 0, "bool"),
        RegisterMapping("dev1", "trip_flag", "coil", 1, "bool"),
        RegisterMapping("dev1", "analog_in", "input", 0, "float32"),
        RegisterMapping("dev1", "bit_in", "discrete_input", 0, "bool"),
    )


class _Env:
    def __init__(self, *, allow_trip: bool = False) -> None:
        self.port = free_port()
        self.capture = WriteCapture()
        self.store = VariableStore(
            {
                "setpoint": "float32",
                "counter": "int32",
                "status_word": "uint16",
                "run_flag": "bool",
                "trip_flag": "bool",
                "analog_in": "float32",
                "bit_in": "bool",
            }
        )
        self.server = DeviceModbusServer(
            host="127.0.0.1",
            port=self.port,
            unit_id=UNIT,
            mappings=_mappings(),
            store=self.store,
            on_write=self.capture,
            allowed_writes=frozenset({"setpoint", "counter", "status_word", "run_flag"})
            | ({"trip_flag"} if allow_trip else set()),
        )

    async def start(self) -> None:
        await self.server.start()

    async def stop(self) -> None:
        await self.server.stop()


@pytest.fixture
async def env() -> AsyncIterator[_Env]:
    instance = _Env()
    await instance.start()
    try:
        yield instance
    finally:
        await instance.stop()


async def _connect(env: _Env) -> AsyncModbusTcpClient:
    client = AsyncModbusTcpClient("127.0.0.1", port=env.port, timeout=5)
    assert await client.connect()
    return client


def _check(response: Any) -> Any:
    assert not response.isError(), response
    return response


@pytest.mark.asyncio
async def test_read_write_areas_and_batch(env: _Env) -> None:
    await env.store.update("setpoint", 12.5)
    await env.store.update("counter", -42)
    await env.store.update("status_word", 65535)
    await env.store.update("run_flag", True)
    await env.store.update("analog_in", 3.25)
    await env.store.update("bit_in", True)
    client = await _connect(env)
    try:
        holding = _check(await client.read_holding_registers(0, count=5, device_id=UNIT))
        assert holding.registers == [0x4148, 0x0000, 0xFFFF, 0xFFD6, 0xFFFF]
        run_bits = _check(await client.read_coils(0, count=2, device_id=UNIT))
        assert list(run_bits.bits[:2]) == [True, False]
        analog = _check(await client.read_input_registers(0, count=2, device_id=UNIT))
        assert analog.registers == [0x4050, 0x0000]
        discrete = _check(await client.read_discrete_inputs(0, count=1, device_id=UNIT))
        assert discrete.bits[0] is True

        _check(await client.write_register(4, 513, device_id=UNIT))
        _check(await client.write_registers(0, [0x4000, 0x0000, 0x0000, 0x0001], device_id=UNIT))
        _check(await client.write_coil(0, True, device_id=UNIT))
        # trip_flag 不在 allowed_writes：混合批整体拒绝，不做部分写。
        mixed = await client.write_coils(0, [False, True], device_id=UNIT)
        assert mixed.isError()

        assert env.store.read("status_word").value == 513
        assert env.store.read("setpoint").value == pytest.approx(2.0)
        assert env.store.read("counter").value == 1
        assert env.store.read("run_flag").value is True
        assert env.store.read("trip_flag").value is None
        assert ("setpoint", 2.0) in env.capture.events
        assert ("run_flag", True) in env.capture.events
    finally:
        client.close()


@pytest.mark.asyncio
async def test_illegal_address_and_type_boundaries(env: _Env) -> None:
    client = await _connect(env)
    try:
        missing = await client.read_holding_registers(100, count=2, device_id=UNIT)
        assert missing.isError()

        # 逻辑值不允许部分写：float32 占 2 个寄存器，从中间/单寄存器写必须拒绝。
        partial = await client.write_register(1, 1, device_id=UNIT)
        assert partial.isError()
        assert env.store.read("setpoint").value is None

        # 同理读也只允许完整逻辑值跨度：counter(2..3) 内部单寄存器读拒绝。
        gap = await client.read_holding_registers(3, count=1, device_id=UNIT)
        assert gap.isError()

        hole = await client.read_holding_registers(5, count=1, device_id=UNIT)
        assert hole.isError()
    finally:
        client.close()


@pytest.mark.asyncio
async def test_write_authorization_is_enforced(env: _Env) -> None:
    await env.store.update("trip_flag", False)
    client = await _connect(env)
    try:
        # trip_flag 是 coil 映射但不在 allowed_writes：不得更新、不得捕获控制。
        denied = await client.write_coil(1, True, device_id=UNIT)
        assert denied.isError()
        assert env.store.read("trip_flag").value is False
        assert env.capture.events == []
    finally:
        client.close()


@pytest.mark.asyncio
async def test_capture_failure_rejects_write_without_model_change(env: _Env) -> None:
    env.capture.fail = True
    client = await _connect(env)
    try:
        denied = await client.write_register(4, 9, device_id=UNIT)
        assert denied.isError()
        assert env.store.read("status_word").value is None
        assert env.capture.events == []
    finally:
        client.close()


@pytest.mark.asyncio
async def test_unit_isolation_and_reconnect_release(env: _Env) -> None:
    client = await _connect(env)
    try:
        try:
            wrong = await client.read_holding_registers(0, count=1, device_id=UNIT + 1)
            assert wrong.isError()
        except Exception:  # noqa: BLE001 - 无响应/断开同样是隔离证据
            pass
    finally:
        client.close()

    # 重连后正常服务（单监听器，连接可回收）。
    for _ in range(3):
        again = await _connect(env)
        _check(await again.read_holding_registers(4, count=1, device_id=UNIT))
        again.close()
    assert env.server.is_serving

    await env.server.stop()
    assert not env.server.is_serving
    # 端口释放后可重新绑定同一端口。
    env.server = DeviceModbusServer(
        host="127.0.0.1",
        port=env.port,
        unit_id=UNIT,
        mappings=_mappings(),
        store=env.store,
        on_write=env.capture,
        allowed_writes=frozenset({"setpoint", "counter", "status_word", "run_flag"}),
    )
    await env.server.start()
    final = await _connect(env)
    try:
        _check(await final.read_holding_registers(4, count=1, device_id=UNIT))
    finally:
        final.close()
        await env.server.stop()


@pytest.mark.asyncio
async def test_concurrent_clients_are_serialized_safely(env: _Env) -> None:
    clients = [await _connect(env) for _ in range(4)]
    try:

        async def churn(index: int) -> None:
            client = clients[index]
            for step in range(10):
                _check(await client.write_register(4, index * 100 + step, device_id=UNIT))
                _check(await client.read_holding_registers(0, count=5, device_id=UNIT))

        await asyncio.gather(*(churn(index) for index in range(4)))
        value = env.store.read("status_word").value
        assert isinstance(value, int)
        assert len(env.capture.events) == 40
    finally:
        for client in clients:
            client.close()


@pytest.mark.asyncio
async def test_malformed_frame_closes_connection_only(env: _Env) -> None:
    reader, writer = await asyncio.open_connection("127.0.0.1", env.port)
    try:
        writer.write(b"\xff\xff\xff\xff\xff\xff")
        await writer.drain()
        with pytest.raises((asyncio.IncompleteReadError, ConnectionError, OSError)):
            await asyncio.wait_for(reader.readexactly(64), timeout=5)
    finally:
        writer.close()
    # 服务端不被畸形帧打倒：正常客户端仍可读。
    client = await _connect(env)
    try:
        _check(await client.read_holding_registers(4, count=1, device_id=UNIT))
    finally:
        client.close()


@pytest.mark.asyncio
async def test_exception_response_shape(env: _Env) -> None:
    client = await _connect(env)
    try:
        response = await client.read_holding_registers(1000, count=1, device_id=UNIT)
        assert response.isError()
        if isinstance(response, ExceptionResponse):
            assert response.exception_code in {1, 2}
    finally:
        client.close()


@pytest.mark.asyncio
async def test_repeated_multi_writes_emit_per_point_events() -> None:
    endpoint = _Env(allow_trip=True)
    await endpoint.start()
    try:
        client = await _connect(endpoint)
        try:
            for _ in range(2):
                _check(await client.write_coils(0, [True, False], device_id=UNIT))
                _check(await client.write_registers(0, [0x4000, 0, 0, 1], device_id=UNIT))
            assert (
                endpoint.capture.events
                == [("run_flag", True), ("trip_flag", False), ("setpoint", 2.0), ("counter", 1)] * 2
            )
        finally:
            client.close()
    finally:
        await endpoint.stop()


def _control_runtime(port: int) -> GatewayApplicationRuntime:
    """真实监听及生命周期，仅隔离 Commander 出口与遥测。"""
    settings = ServerConfig(
        server_id="g1",
        device_id="dev1",
        listen_host="127.0.0.1",
        listen_port=port,
        desired_state="START",
        control=ServerControl(
            enabled=True,
            target=ControlTarget(
                kind="commander",
                endpoint="127.0.0.1:50052",
                token_env="WIND_HUB_COMMANDER_GATEWAY_TOKEN",
                request_timeout_ms=250,
            ),
            mappings=(TargetMapping(variable_id="status_word", target_point_id="target"),),
        ),
    )
    resolved = ResolvedServer(
        settings=settings,
        protocol="modbus",
        unit_id=UNIT,
        variables={
            "status_word": ResolvedVariable(
                variable_id="status_word", data_type="uint16", address={}
            )
        },
        registers=(_mappings()[2],),
    )
    return GatewayApplicationRuntime(
        ResolvedGateway(service=SimpleNamespace(), servers={"g1": resolved}, revision="test"),
        build_listener=_make_listener,
        build_forwarder=lambda *_: Mock(
            start=AsyncMock(), stop=AsyncMock(), capture=Mock(return_value=True)
        ),
        observability=Mock(stop=AsyncMock()),
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("pause_seconds", [0.35, 2.2])
async def test_stall_rejects_existing_and_pending_tcp_writes_before_watchdog_restart(
    pause_seconds: float,
) -> None:
    """暂停时已连接与尚未 accept 的两路 FC16 均不得在恢复后转发。"""
    port = free_port()
    runtime = _control_runtime(port)
    await runtime.start()
    instance = runtime.instances["g1"]
    assert instance.protocol_server is not None
    address = ("127.0.0.1", port)
    request = bytes.fromhex("0040 0000 0009 07 10 0004 0001 02 002a")
    try:
        with socket.create_connection(address, timeout=1) as old:
            # 空闲时间超过控制超时，但循环心跳仍在正常调度。
            await asyncio.sleep(0.45)
            assert instance.protocol_server.is_serving
            # 同步阻塞事件循环，内核仍可完成握手、缓存请求。
            with socket.create_connection(address, timeout=1) as pending:
                old.sendall(request * 2)
                pending.sendall(request * 2)
                time.sleep(pause_seconds)
                async with asyncio.timeout(6):
                    while (
                        instance.lifecycle.status.restart_count == 0
                        or not instance.protocol_server.is_serving
                    ):
                        await asyncio.sleep(0.02)
                for conn in (old, pending):
                    try:
                        received = await asyncio.to_thread(conn.recv, 32)
                    except ConnectionResetError:
                        continue
                    assert received == b""
        assert not write_ids(runtime)
        assert instance.store.read("status_word").value is None
        capture = runtime.forwarders["g1"].capture
        assert isinstance(capture, Mock)
        capture.assert_not_called()
        client = AsyncModbusTcpClient("127.0.0.1", port=port, timeout=1, retries=0)
        try:
            assert await client.connect()
            for _ in range(2):
                _check(await client.write_registers(4, [42], device_id=UNIT))
            assert instance.store.read("status_word").value == 42
            assert len(write_ids(runtime)) == 2
            assert capture.call_count == 2
        finally:
            client.close()
    finally:
        await runtime.stop()


@pytest.mark.asyncio
async def test_stall_fences_write_waiting_for_lock_and_stop_prevents_restart() -> None:
    runtime = _control_runtime(free_port())
    await runtime.start()
    listener = runtime.instances["g1"].protocol_server
    assert isinstance(listener, DeviceModbusServer)
    try:
        async with listener._access_lock:
            task = asyncio.create_task(listener._handle_access(6, 4, 4, 1, [0], [42]))
            await asyncio.sleep(0)
            assert not task.done()
            time.sleep(0.35)
        assert await task == ExcCodes.DEVICE_FAILURE
        assert not write_ids(runtime)
        await runtime.stop_server("g1")
        await asyncio.sleep(2.1)
        assert not listener.is_serving
        assert runtime.instances["g1"].lifecycle.status.restart_count == 0
    finally:
        await runtime.stop()


@pytest.mark.asyncio
async def test_sparse_ranges_stage_only_requested_registers() -> None:
    store = VariableStore({"low": "uint16", "high": "uint16", "flag": "bool", "other": "bool"})
    server = DeviceModbusServer(
        host="127.0.0.1",
        port=free_port(),
        unit_id=UNIT,
        store=store,
        mappings=(
            RegisterMapping("dev1", "low", "holding", 0, "uint16"),
            RegisterMapping("dev1", "high", "holding", 41501, "uint16"),
            RegisterMapping("dev1", "other", "coil", 0, "bool"),
            RegisterMapping("dev1", "flag", "coil", 12809, "bool"),
        ),
    )
    await store.update("high", 123)
    await store.update("flag", True)
    registers = [7] * 41503
    assert await server._handle_access(3, 0, 41501, 1, registers, None) is None
    assert registers[41500:] == [7, 123, 7]
    bits = [0] * 802
    assert await server._handle_access(1, 0, 12809, 1, bits, None) is None
    assert bits[800] == 512 and sum(bits) == 512


@pytest.mark.asyncio
@pytest.mark.parametrize("delay", ["fragment", "lock"])
async def test_expired_write_with_healthy_heartbeat(delay: str) -> None:
    """心跳正常时，慢分帧和锁前积压均不得刷新控制期限。"""
    port = free_port()
    runtime = _control_runtime(port)
    await runtime.start()
    instance = runtime.instances["g1"]
    listener = instance.protocol_server
    assert isinstance(listener, DeviceModbusServer)
    request = bytes.fromhex("0040 0000 0009 07 10 0004 0001 02 002a")
    try:
        reader, writer = await asyncio.open_connection("127.0.0.1", port)
        try:
            if delay == "fragment":
                writer.write(request[:-1])
                await writer.drain()
                await asyncio.sleep(0.4)
                writer.write(request[-1:])
            else:
                async with listener._access_lock:
                    writer.write(request * 2)
                    await writer.drain()
                    await asyncio.sleep(0.4)
            async with asyncio.timeout(1):
                for _ in range(1 if delay == "fragment" else 2):
                    assert await reader.readexactly(9) == bytes.fromhex("0040 0000 0003 07 90 04")
            assert not write_ids(runtime)
            assert instance.store.read("status_word").value is None
            capture = runtime.forwarders["g1"].capture
            assert isinstance(capture, Mock)
            capture.assert_not_called()
            assert listener.is_serving
            writer.write(request[:-1] + b"\x2b")
            async with asyncio.timeout(1):
                assert await reader.readexactly(12) == bytes.fromhex(
                    "0040 0000 0006 07 10 0004 0001"
                )
            capture.assert_called_once()
            assert instance.store.read("status_word").value == 43
        finally:
            writer.close()
            await writer.wait_closed()
    finally:
        await runtime.stop()


async def test_required_measurement_and_rejection_evidence(env: _Env) -> None:
    """未接收源帧不能返回零。拒绝的写请求保留原因且不改变目标。"""
    from datetime import UTC, datetime, timedelta

    env.server.required_sources = frozenset({"analog_in"})
    events: list[str] = []
    env.server.on_rejection = events.append
    client = await _connect(env)
    try:
        cold = await client.read_input_registers(0, count=2, device_id=UNIT)
        assert cold.isError() and cold.exception_code == ExcCodes.DEVICE_FAILURE
        stamp = datetime.now(UTC)
        assert env.store.accept_source(
            "analog_in", 0.0, stamp, stamp + timedelta(milliseconds=500), stamp
        )
        good = await client.read_input_registers(0, count=2, device_id=UNIT)
        assert not good.isError() and good.registers == [0, 0]
        assert not events
        await asyncio.sleep(0.51)
        expired = await client.read_input_registers(0, count=2, device_id=UNIT)
        assert expired.isError() and expired.exception_code == ExcCodes.DEVICE_FAILURE
        fresh = datetime.now(UTC)
        assert env.store.accept_source(
            "analog_in", 0.0, fresh, fresh + timedelta(milliseconds=500), fresh
        )
        restored = await client.read_input_registers(0, count=2, device_id=UNIT)
        assert not restored.isError() and restored.registers == [0, 0]
        partial = await client.write_register(1, 1, device_id=UNIT)
        assert partial.isError() and len(events) == 1 and "reason=partial" in events[0]
        assert env.store.read("setpoint").value is None
    finally:
        client.close()
