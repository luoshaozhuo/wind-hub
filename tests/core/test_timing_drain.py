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
