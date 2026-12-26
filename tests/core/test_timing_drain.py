"""验证诊断流在停止前结算未配对事件。"""

import asyncio
from types import SimpleNamespace

import pytest

from core.infrastructure.timing_stream import Mark, TimingPublisher

pytestmark = [pytest.mark.unit, pytest.mark.reliability]


@pytest.mark.asyncio
async def test_close_flushes_pending_and_queued(monkeypatch: pytest.MonkeyPatch) -> None:
    writer = TimingPublisher("SINK", "farm", "all")
    monkeypatch.setattr(writer, "_client", SimpleNamespace(is_connected=True))
    sent = []

    async def consume() -> None:
        while True:
            item = await writer._queue.get()
            await asyncio.sleep(0)
            sent.append(item.signal)
            writer._queue.task_done()

    writer._task = asyncio.create_task(consume())
    for signal in ("other", "receive"):
        writer.offer(Mark("unit", signal, 1, "rev", "cycle", "", "", {}, 2), False, False)
    assert writer._pending
    await writer.close()
    assert sent == ["other", "receive"] and not writer._pending
    assert not writer.loss["shutdown"]


@pytest.mark.asyncio
async def test_reconnect_keeps_unsent_in_order(monkeypatch: pytest.MonkeyPatch) -> None:
    """连接尚未就绪时保留待发事件，恢复后由原队列排空。"""
    from core.infrastructure import timing_stream

    ready = asyncio.Event()
    sent = []

    class Channel:
        is_connected = True

        async def connect(self, *args, **kwargs):
            await ready.wait()

        def jetstream(self):
            return self

        async def close(self):
            self.is_connected = False

    async def send(js, item):
        sent.append(item.signal)

    monkeypatch.setattr(timing_stream, "Client", Channel)
    writer = TimingPublisher("SINK", "farm", "all")
    monkeypatch.setattr(writer, "_send", send)
    writer._task = asyncio.create_task(writer._run("nats://test"))
    for name in ("first", "second"):
        writer.offer(Mark("unit", name, 1, "rev", "cycle", "", "", {}, 2), False, False)
    assert not sent and writer._queue.qsize() == 2
    ready.set()
    await asyncio.wait_for(writer._queue.join(), timeout=1)
    await writer.close()
    assert sent == ["first", "second"] and not writer.loss["offline"]
