"""独立 TCP 对端校验采集会话的边界和隔离。"""

import asyncio
import struct
from contextlib import asynccontextmanager

import pytest

from core.application.errors import ProtocolConnectionError, ProtocolError
from core.infrastructure.protocol.modbus.config import ModbusConfig
from core.infrastructure.protocol.modbus.reader import PollSession
from core.infrastructure.protocol.modbus.session import _ModbusIllegalDataAddressError

pytestmark = [pytest.mark.module, pytest.mark.functional, pytest.mark.asyncio]


@asynccontextmanager
async def connected(mode):
    seen = asyncio.Event()
    errors = []
    done = asyncio.Event()

    async def reply(reader, writer):
        try:
            while packet := await reader.read(12):
                if len(packet) < 12:
                    packet += await reader.readexactly(12 - len(packet))
                tid, pid, size, unit, fc, addr, n = struct.unpack(">HHHBBHH", packet)
                assert (pid, size, unit, addr) == (0, 6, 7, 8)
                seen.set()
                if mode == "silent":
                    await reader.read()
                    break
                body = b"\x55\x01" if fc <= 2 else b"\x12\x34\xab\xcd"
                data = bytes([len(body)]) + body
                if mode == "exception":
                    fc |= 128
                    data = b"\x02"
                if mode == "bad_count":
                    data = b"\0" + body
                header = struct.pack(
                    ">HHHBB",
                    tid + (mode == "tid"),
                    int(mode == "pid"),
                    2 + len(data) + (mode == "length"),
                    unit + (mode == "unit"),
                    fc + (mode == "fc"),
                )
                writer.write(header[:4])
                await asyncio.sleep(0)
                if mode == "short":
                    break
                writer.write(header[4:] + data)
        except Exception as exc:
            errors.append(exc)
        finally:
            writer.close()
            done.set()

    async with await asyncio.start_server(reply, "127.0.0.1", 0) as server:
        session = PollSession(
            ModbusConfig("127.0.0.1", server.sockets[0].getsockname()[1], timeout=0.1)
        )
        await session.open(for_control=False)
        try:
            yield session, seen
        finally:
            await session.close()
            await asyncio.wait_for(done.wait(), 1)
            assert not errors


@pytest.mark.parametrize("kind", ["holding", "input", "coil", "discrete_input"])
async def test_read(kind):
    async with connected("ok") as (s, _):
        bits = kind in ("coil", "discrete_input")
        s.tid = 65534
        values = await asyncio.gather(*(s.read(kind, 8, 9 if bits else 2, 7) for _ in range(2)))
        assert s.tid == 1
        for row in values:
            if bits:
                assert list(row) == [True, False] * 4 + [True]
                assert row.payload == b"\x55\x01"
            else:
                assert tuple(row) == (0x1234, 0xABCD)


@pytest.mark.parametrize(
    "mode", ["tid", "pid", "unit", "length", "fc", "bad_count", "short", "silent"]
)
async def test_invalid(mode):
    async with connected(mode) as (s, _):
        with pytest.raises(ProtocolConnectionError):
            await s.read("holding", 8, 2, 7)
        assert not s.is_open()


async def test_illegal_address():
    async with connected("exception") as (s, _):
        with pytest.raises(_ModbusIllegalDataAddressError):
            await s.read("holding", 8, 2, 7)
        assert s.is_open()


async def test_cancel():
    async with connected("silent") as (s, seen):
        job = asyncio.create_task(s.read("holding", 8, 2, 7))
        await asyncio.wait_for(seen.wait(), 1)
        job.cancel()
        with pytest.raises(asyncio.CancelledError):
            await job
        assert not s.is_open()


async def test_read_only():
    async with connected("ok") as (s, seen):
        with pytest.raises(ProtocolError):
            await s.write("holding", 8, [1], 7)
        with pytest.raises(ValueError):
            await s.read("holding", 8, 126, 7)
        assert not seen.is_set()


@pytest.mark.parametrize("length", [1, 4, 62])
async def test_float_block_equivalence(length):
    """固定原文与时标，比较逐字和直接解码的所有诊断列。"""
    from datetime import UTC, datetime

    from core.application.sample_columns import SampleColumns
    from core.infrastructure.protocol.modbus.driver import _compile_block, _fill_block, _fill_group
    from core.infrastructure.protocol.modbus.mapping import ModbusPoint

    names = tuple(f"p{i:03d}" for i in range(length))
    group = tuple(
        ModbusPoint(name, "holding", 8 + i * 2, 2, "float32", "big_endian")
        for i, name in enumerate(names)
    )
    left, right = SampleColumns(names), SampleColumns(names)
    plan = _compile_block(group, left.positions)
    assert plan is not None
    raw = struct.pack(f">{length}f", *(i - 23.25 for i in range(length)))
    stamp = datetime.now(UTC)
    _fill_group(left, group, struct.unpack(f">{length * 2}H", raw), stamp, plan)
    _fill_block(right, plan, raw, stamp, length)
    assert len(left) == len(right) == length
    assert all(left.diagnostic(n) == right.diagnostic(n) for n in names)


@pytest.mark.parametrize(("devices", "limit"), [(1, 700), (100, 6400), (300, 8192)])
async def test_gc_budget(devices, limit):
    import gc

    from collector.main import configure_poll_gc

    old = gc.get_threshold()
    try:
        gc.set_threshold(700, 10, 10)
        configure_poll_gc(devices)
        assert gc.get_threshold() == (limit, 10, 10)
        gc.set_threshold(0, 10, 10)
        configure_poll_gc(devices)
        assert gc.get_threshold() == (0, 10, 10)
    finally:
        gc.set_threshold(*old)
