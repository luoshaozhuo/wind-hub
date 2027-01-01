"""Modbus 真实会话并发与请求关联验证。"""

from __future__ import annotations

import asyncio

import pytest
from pymodbus.client import AsyncModbusTcpClient

from core.domain import ConnectionEndpoint, PointAccess
from core.infrastructure.protocol.modbus import ModbusDriver
from tests.core.protocol.conftest import make_point, make_table, modbus_driver
from tests.fixtures.servers.modbus_server import ModbusMockServer


@pytest.mark.asyncio
async def test_concurrent_reads_do_not_cross_assign_points(modbus_server) -> None:
    driver = modbus_driver(modbus_server.port)
    await driver.connect()
    try:
        points = ["speed", "power", "temperature"] * 12
        result = await asyncio.gather(*(driver.read_one(point) for point in points))
        expected = {"speed": 1200.5, "power": 800.0, "temperature": 25}
        for point, columns in zip(points, result, strict=True):
            sample = columns.diagnostic(point)
            assert sample.point_id == point
            assert sample.value == pytest.approx(expected[point])
    finally:
        await driver.close()


@pytest.mark.asyncio
async def test_cancelled_modbus_caller_does_not_orphan_native_transaction() -> None:
    """取消调用方后，Session.close 必须等待已进入 PyModbus 的事务收敛。"""
    from typing import Any

    from core.infrastructure.protocol.modbus.config import ModbusConfig
    from core.infrastructure.protocol.modbus.session import _ModbusSession

    class FakeClient:
        connected = True

        def __init__(self) -> None:
            self.entered = asyncio.Event()
            self.release = asyncio.Event()
            self.closed = False

        async def read_holding_registers(self, address: int, *, count: int, device_id: int) -> Any:
            assert (address, count, device_id) == (100, 1, 1)
            self.entered.set()
            await self.release.wait()

            class Response:
                function_code = 3
                registers = [42]

                def isError(self) -> bool:  # noqa: N802
                    return False

            return Response()

        def close(self) -> None:
            self.closed = True
            self.connected = False

    client = FakeClient()
    session = _ModbusSession(ModbusConfig(host="127.0.0.1"))
    session._client = client  # type: ignore[assignment]
    waiting = asyncio.create_task(session.read("holding", 100, 1, 1))
    await asyncio.wait_for(client.entered.wait(), timeout=2.0)
    waiting.cancel()
    with pytest.raises(asyncio.CancelledError):
        await waiting
    closing = asyncio.create_task(session.close())
    await asyncio.sleep(0)
    assert not closing.done()
    assert not client.closed
    client.release.set()
    await asyncio.wait_for(closing, timeout=2.0)
    assert client.closed
    assert session.closed
    assert not session._active


@pytest.mark.asyncio
async def test_ready_transport_can_read_while_connect_returns_late(
    modbus_server: ModbusMockServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """TCP 已就绪即可读，关闭仍须等待原生建链任务退出。"""
    release = asyncio.Event()
    entered = asyncio.Event()
    original = AsyncModbusTcpClient.connect

    async def delayed_return(client: AsyncModbusTcpClient) -> bool:
        ok = await original(client)
        entered.set()
        await release.wait()
        return ok

    monkeypatch.setattr(AsyncModbusTcpClient, "connect", delayed_return)
    driver = modbus_driver(modbus_server.port)
    opening = asyncio.create_task(driver.connect())
    try:
        await asyncio.wait_for(entered.wait(), 2)
        assert opening.done()
        await opening
        assert (await driver.read_one("speed")).diagnostic("speed").value == pytest.approx(1200.5)
        closing = asyncio.create_task(driver.close())
        await asyncio.sleep(0)
        assert not closing.done()
    finally:
        release.set()
        await opening
        await driver.close()
    await closing
    assert not driver.is_open()


@pytest.mark.asyncio
async def test_late_connect_failure_invalidates_ready_session(
    modbus_server: ModbusMockServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """就绪通知之后的建链失败仍必须封闭原会话。"""
    original = AsyncModbusTcpClient.connect
    release = asyncio.Event()
    closed = asyncio.Event()
    close = AsyncModbusTcpClient.close

    async def late_failure(client: AsyncModbusTcpClient) -> bool:
        assert await original(client)
        await release.wait()
        return False

    def observe_close(client: AsyncModbusTcpClient) -> None:
        close(client)
        closed.set()

    monkeypatch.setattr(AsyncModbusTcpClient, "connect", late_failure)
    monkeypatch.setattr(AsyncModbusTcpClient, "close", observe_close)
    driver = modbus_driver(modbus_server.port)
    try:
        await asyncio.wait_for(driver.connect(), 2)
        assert driver.is_open()
        release.set()
        await asyncio.wait_for(closed.wait(), 2)
        assert not driver.is_open()
    finally:
        release.set()
        await driver.close()


@pytest.mark.asyncio
async def test_read_only_connection_waits_for_complete_handshake(
    modbus_server: ModbusMockServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """只读采集连接保持原启动顺序，不因控制连接优化提前采样。"""
    original = AsyncModbusTcpClient.connect
    ready = asyncio.Event()
    release = asyncio.Event()

    async def delayed_return(client: AsyncModbusTcpClient) -> bool:
        ok = await original(client)
        ready.set()
        await release.wait()
        return ok

    monkeypatch.setattr(AsyncModbusTcpClient, "connect", delayed_return)
    table = make_table(
        "modbus",
        make_point(
            "speed",
            access=PointAccess.READ,
            register_type="holding",
            address=100,
            data_type="float32",
        ),
    )
    driver = ModbusDriver(
        ConnectionEndpoint("127.0.0.1", modbus_server.port), table, {"word_order": "big_endian"}
    )
    opening = asyncio.create_task(driver.connect())
    try:
        await asyncio.wait_for(ready.wait(), 2)
        assert not opening.done()
        release.set()
        await opening
        assert (await driver.read_one("speed")).diagnostic("speed").value == pytest.approx(1200.5)
    finally:
        release.set()
        await opening
        await driver.close()
