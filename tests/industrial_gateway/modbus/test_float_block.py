"""连续只读寄存器保留逐点校验和数据时效边界。"""

import struct
from datetime import UTC, datetime, timedelta
from typing import Literal

import pytest

from contracts.scalar_codec import decode_scalar, encode_scalar
from industrial_gateway.application.variable_store import VariableStore
from industrial_gateway.infrastructure.adapters.inbound.modbus.codec import RegisterMapping
from industrial_gateway.infrastructure.adapters.inbound.modbus.server import DeviceModbusServer
from tests.industrial_gateway.protocol_helpers import WriteCapture, free_port

pytestmark = [pytest.mark.module, pytest.mark.functional]


def test_float_block_reads_current_slots() -> None:
    store = VariableStore({"a": "float32", "b": "float32"})
    server = DeviceModbusServer(
        host="127.0.0.1",
        port=free_port(),
        unit_id=1,
        mappings=tuple(
            RegisterMapping("dev", name, "holding", 10 + 2 * i, "float32")
            for i, name in enumerate(("a", "b"))
        ),
        store=store,
        on_write=WriteCapture(),
        allowed_writes=frozenset(),
    )
    read = server._read_registers
    assert read(1, 3, 10, 4) is None
    store.publish_batch([("a", 1.25), ("b", -4.0)])
    assert read(1, 3, 10, 4) == struct.pack(">ff", 1.25, -4.0)
    for args in [
        (2, 3, 10, 4),
        (1, 4, 10, 4),
        (1, 3, 11, 2),
        (1, 3, 10, 1),
        (1, 3, 12, 4),
        (1, 3, 10, 126),
    ]:
        assert read(*args) is None
    results = store.publish_batch([("a", 2.5), ("b", 1e80), ("missing", 1.0)])
    assert [r.success for r in results] == [True, False, False]
    assert read(1, 3, 10, 4) == struct.pack(">ff", 2.5, -4.0)
    stamp = datetime.now(UTC) + timedelta(seconds=1)
    assert store.accept_source("a", 5.0, stamp, stamp + timedelta(seconds=1), stamp)
    assert read(1, 3, 10, 4) is None
    server.required_sources = frozenset({"b"})
    assert read(1, 3, 12, 2) is None


def test_scalar_oneof_preserves_types() -> None:
    for value in (None, 0.0, -1.5, True, 0, "x", b"x"):
        decoded = decode_scalar(encode_scalar(value))
        assert type(decoded) is type(value) and decoded == value
    invalid = encode_scalar(0.0)
    invalid.double_value = float("nan")
    with pytest.raises(ValueError):
        decode_scalar(invalid)


@pytest.mark.asyncio
@pytest.mark.parametrize("area,function", [("holding", 3), ("input", 4)])
async def test_dense_area_keeps_tail_access_and_rejects_partial_reads(
    area: Literal["holding", "input"], function: int
) -> None:
    import asyncio

    names = tuple(f"p{i}" for i in range(500))
    store = VariableStore(dict.fromkeys(names, "float32"))
    store.publish_batch([(name, float(i)) for i, name in enumerate(names)])
    port = free_port()
    server = DeviceModbusServer(
        host="127.0.0.1",
        port=port,
        unit_id=1,
        mappings=tuple(
            RegisterMapping("dev", name, area, 20000 + 2 * i, "float32")
            for i, name in enumerate(names)
        ),
        store=store,
        allowed_writes=frozenset(),
    )
    for _ in range(2):
        await server.start()
        try:
            async with asyncio.timeout(3):
                reader, writer = await asyncio.open_connection("127.0.0.1", port)
                try:
                    pack = struct.Struct(">HHHBBHH").pack
                    first = pack(9, 0, 6, 1, function, 20000, 2)
                    second = pack(10, 0, 6, 1, function, 20002, 2)
                    writer.write(first[:5])
                    await asyncio.sleep(0.01)
                    writer.write(first[5:] + second)
                    expected = struct.pack(">HHHBBBf", 9, 0, 7, 1, function, 4, 0.0)
                    expected += struct.pack(">HHHBBBf", 10, 0, 7, 1, function, 4, 1.0)
                    assert await reader.readexactly(26) == expected
                    for tid, addr in enumerate((20998, 20997, 21000), 1):
                        writer.write(struct.pack(">HHHBBHH", tid, 0, 6, 1, function, addr, 2))
                        header = await reader.readexactly(7)
                        tx, protocol, size, unit = struct.unpack(">HHHB", header)
                        assert (tx, protocol, unit) == (tid, 0, 1)
                        data = await reader.readexactly(size - 1)
                        if tid == 1:
                            assert data == struct.pack(">BBf", function, 4, 499.0)
                        else:
                            assert data == bytes((function | 128, 2))
                finally:
                    writer.close()
                    await writer.wait_closed()
        finally:
            await server.stop()
