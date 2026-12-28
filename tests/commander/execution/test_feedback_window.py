"""反馈并行观察与 Redis 读者隔离。"""

import asyncio
from unittest.mock import AsyncMock

import pytest

from commander.infrastructure.adapters.outbound.operations import _ReadWindow

pytestmark = pytest.mark.module


async def test_twenty_points_share_one_read_per_authorized_reader():
    group = _ReadWindow()
    reader = AsyncMock()
    reader.mget.side_effect = lambda keys: [k.encode() for k in keys]
    keys = tuple(f"wtg{n}:{axis}" for n in range(10) for axis in ("p", "q"))
    assert await asyncio.gather(*(group.read(reader, k) for k in keys)) == [
        k.encode() for k in keys
    ]
    reader.mget.assert_awaited_once_with(keys)
    other = AsyncMock()
    other.mget.return_value = [b"independent"]
    reader.mget.side_effect = None
    reader.mget.return_value = [b"fresh"]
    assert await asyncio.gather(group.read(reader, keys[0]), group.read(other, keys[0])) == [
        b"fresh",
        b"independent",
    ]


async def test_one_expired_waiter_cannot_cancel_the_other():
    reads = _ReadWindow()
    entered, release = asyncio.Event(), asyncio.Event()

    async def pending(keys):
        entered.set()
        await release.wait()
        return [b"p", b"q"]

    reader = AsyncMock()
    reader.mget.side_effect = pending
    first, second = (asyncio.create_task(reads.read(reader, k)) for k in ("p", "q"))
    await asyncio.wait_for(entered.wait(), 1)
    first.cancel()
    release.set()
    with pytest.raises(asyncio.CancelledError):
        await first
    assert await second == b"q"
