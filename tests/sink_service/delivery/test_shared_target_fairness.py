"""前一任务占用 499 点时，后一任务仍要优先刷新最久未确认的键。"""

import pytest

from sink_service.application.realtime import PrepareBatch, RealtimeEngine
from sink_service.domain.value_objects.outcome import BatchOutcome
from tests.sink_service.delivery.test_realtime_fault_matrix import (
    RecordingWriter,
    _engine,
    _sample,
    _wait_until,
)

pytestmark = [pytest.mark.unit, pytest.mark.reliability]


async def test_oldest_confirmed_gets_remaining_slot(monkeypatch: pytest.MonkeyPatch) -> None:
    writer = RecordingWriter()

    async def one_slot(self: RealtimeEngine, prepare: PrepareBatch) -> BatchOutcome:
        batch = prepare(1)
        return await writer.write_batch(batch) if batch else BatchOutcome((), ())

    monkeypatch.setattr(RealtimeEngine, "_dispatch", one_slot)
    engine = _engine(writer)
    await engine.start()
    try:
        for key, ts in (("a", 2.0), ("b", 1.0)):
            assert engine.offer(_sample(key, point=key))
            engine._sent_at["WT001", key] = ts
        await _wait_until(lambda: len(writer.batches) >= 2)
        assert [b[0].point_id for b in writer.batches[:2]] == ["b", "a"]
    finally:
        await engine.stop()
