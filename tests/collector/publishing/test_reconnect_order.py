"""新连接应接管失效代的重试，旧确认不能解锁同设备。"""

import asyncio
import time
from typing import cast

import pytest
from nats.aio.client import Client
from nats.aio.msg import Msg

from collector.infrastructure.adapters.outbound.dispatch import Pending
from tests.collector.publishing.test_publisher import FakeNatsClient, _publish, _publisher, _sample

pytestmark = [pytest.mark.module, pytest.mark.mock_service, pytest.mark.asyncio]


async def test_new_connection_retries_old_head_without_waiting(monkeypatch):
    pub = _publisher("reliable")
    for key in ("WTG003", "WTG004", "WTG003"):
        await _publish(pub, key, (_sample(),))
    sender = pub._reliable
    old, new = FakeNatsClient(), FakeNatsClient()
    seen = []

    async def hold(subject, payload, reply, headers):
        seen.append((subject, payload, reply, headers["Nats-Msg-Id"]))

    for client in (old, new):
        monkeypatch.setattr(client, "publish", hold)
    pub._connection = cast(Client, old)
    for _ in range(2):
        frame = await pub._queue.get(True)
        item = Pending(frame, time.monotonic())
        sender.pending[frame.batch_id] = item
        sender.busy.add(frame.route)
        sender.used += len(frame.payload)
        await sender._submit(item)
    first, second = sender.pending.values()
    first.due = time.monotonic() + 5
    pub._connection = cast(Client, new)
    await sender._submit(second)
    assert first.due <= time.monotonic()
    assert second.due > time.monotonic()

    async def ack(i, seq):
        await sender.receive(
            Msg(
                _client=cast(Client, new),
                subject=seen[i][2],
                data=b'{"stream":"WH_HISTORY","seq":%d}' % seq,
            )
        )

    await ack(0, 1)
    assert pub.pubacked == 0
    await ack(2, 2)
    pub._closing = True
    worker = asyncio.create_task(sender.run())
    try:
        async with asyncio.timeout(2):
            while len(seen) < 4:
                await asyncio.sleep(0.001)
            assert seen[0][:2] == seen[3][:2] and seen[0][3] == seen[3][3]
            assert seen[0][2] != seen[3][2]
            await ack(0, 1)
            assert pub.pubacked == 1 and len(seen) == 4
            await ack(3, 1)
            while len(seen) < 5:
                await asyncio.sleep(0.001)
            assert seen[4][0] == seen[0][0] and seen[4][3] != seen[0][3]
            await ack(4, 3)
            await pub._queue.join()
            assert not sender.busy and not sender.used and pub.pubacked == 3
    finally:
        worker.cancel()
        await asyncio.gather(worker, return_exceptions=True)


async def test_busy_route_does_not_block_other_devices(monkeypatch):
    """首设备未确认时允许跨主题发送，同一设备的第二帧必须等待。"""
    pub = _publisher("reliable")
    for key in ("WTG003", "WTG003", "WTG004"):
        await _publish(pub, key, (_sample(),))
    first, second, other = pub._queue.pending()
    client = FakeNatsClient()
    sent = []

    async def hold(subject, payload, reply, headers):
        sent.append((headers["Nats-Msg-Id"], reply))

    monkeypatch.setattr(client, "publish", hold)
    pub._connection = cast(Client, client)
    pub._closing = True
    sender = pub._reliable
    worker = asyncio.create_task(sender.run())

    async def ack(i):
        await sender.receive(
            Msg(
                _client=cast(Client, client),
                subject=sent[i][1],
                data=b'{"stream":"WH_HISTORY","seq":%d}' % (i + 1),
            )
        )

    try:
        async with asyncio.timeout(1):
            while len(sent) < 2:
                await asyncio.sleep(0.001)
            assert [entry[0] for entry in sent] == [first.batch_id, other.batch_id]
            await ack(1)
            await asyncio.sleep(0)
            assert pub._queue.pending() == [second]
            await ack(0)
            while len(sent) < 3:
                await asyncio.sleep(0.001)
            assert sent[2][0] == second.batch_id
            await ack(2)
            await pub._queue.join()
            assert pub.pubacked == 3 and not sender.busy and not sender.used
    finally:
        worker.cancel()
        await asyncio.gather(worker, return_exceptions=True)
