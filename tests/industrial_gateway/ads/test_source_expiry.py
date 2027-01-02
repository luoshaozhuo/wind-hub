"""通过真实 AMS/TCP 读取恒值，验证失效与恢复通知。"""

import asyncio
import struct
from datetime import UTC, datetime, timedelta

import pytest

from industrial_gateway.application.variable_store import VariableStore
from industrial_gateway.infrastructure.adapters.inbound.ads.server import DeviceAdsServer
from industrial_gateway.infrastructure.config.resolution import ResolvedVariable
from tests.industrial_gateway.protocol_helpers import WriteCapture, free_port


@pytest.mark.asyncio
@pytest.mark.parametrize("absolute", (True, False))
async def test_expired_source_blocks_ads_and_rearms_equal_notification(absolute: bool) -> None:
    port = free_port()
    store = VariableStore({"p": "float32"})
    server = DeviceAdsServer(
        host="127.0.0.1",
        port=port,
        target_net_id="1.2.3.4.1.1",
        ams_port=851,
        variables={"p": ResolvedVariable("p", "float32", {"symbol": "MAIN.p"})},
        store=store,
        on_write=WriteCapture(),
        allowed_writes=frozenset(),
        read_stale_after_ms=1000 if absolute else 250,
    )
    await server.start()
    try:
        reader, writer = await asyncio.open_connection("127.0.0.1", port)
        try:

            async def receive(command: int) -> bytes:
                async with asyncio.timeout(2):
                    _, count = struct.unpack("<HI", await reader.readexactly(6))
                    frame = await reader.readexactly(count)
                assert struct.unpack_from("<H", frame, 16)[0] == command
                return frame[32:]

            async def send(command: int, body: bytes) -> bytes:
                header = struct.pack(
                    "<6sH6sHHHIII",
                    bytes([1, 2, 3, 4, 1, 1]),
                    851,
                    bytes([1, 2, 3, 5, 1, 1]),
                    30000,
                    command,
                    4,
                    len(body),
                    0,
                    1,
                )
                writer.write(struct.pack("<HI", 0, 32 + len(body)) + header + body)
                await writer.drain()
                return await receive(command)

            async def publish() -> None:
                if absolute:
                    now = datetime.now(UTC)
                    assert store.accept_source(
                        "p", 7.0, now, now + timedelta(milliseconds=500), now
                    )
                else:
                    await store.update("p", 7.0)

            await publish()
            read = struct.pack("<III", 0x4020, 0, 4)
            assert await send(2, read) == struct.pack("<IIf", 0, 4, 7)
            name = b"MAIN.p\0"
            handle = (await send(9, struct.pack("<IIII", 0xF003, 0, 4, len(name)) + name))[8:]
            assert len(handle) == 4
            assert (await send(6, read + struct.pack("<III", 4, 0, 100000) + bytes(16)))[
                :4
            ] == bytes(4)
            assert (await receive(8))[-4:] == struct.pack("<f", 7)
            await asyncio.sleep(0.56 if absolute else 0.35)
            for request in (read, struct.pack("<I", 0xF005) + handle + struct.pack("<I", 4)):
                assert await send(2, request) == struct.pack("<II", 0x707, 0)
            await publish()
            assert (await receive(8))[-4:] == struct.pack("<f", 7)
        finally:
            writer.close()
            await writer.wait_closed()
    finally:
        await server.stop()
