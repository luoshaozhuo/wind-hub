"""设备帧调度隔离测试，使用仓库现有写入夹具。"""

import asyncio
from dataclasses import replace
from time import monotonic

import pytest

from tests.sink_service.redis.test_realtime_dispatch import _engine, _point, _Writer

pytestmark = [pytest.mark.unit, pytest.mark.functional, pytest.mark.mock_service]


def create():
    writer = _Writer()
    engine = _engine(writer, "periodic")
    engine._frame_window = lambda t: t + 0.022
    engine._capacity = 2
    return engine, writer


async def test_first_deadline_and_full():
    e, w = create()
    await e.start()
    try:
        assert e._store(_point("a", "1"), monotonic() + 0.5)
        timer = e._timer
        assert timer and not e._wakeup.is_set()
        assert e._store(_point("a", "2"), monotonic() + 0.5)
        assert timer is e._timer and e.dropped_total == 1 and not e._wakeup.is_set()
        assert e._store(_point("b", "3"), monotonic() + 0.5)
        assert e._wakeup.is_set()
        async with asyncio.timeout(1):
            while not w.batches:
                await asyncio.sleep(0.001)
        assert [x.sample_id for x in w.batches[0]] == ["2a", "3b"]
        assert timer.cancelled() and e._timer is None
    finally:
        await e.stop()


@pytest.mark.parametrize("mode", ["invalid", "urgent", "stop", "timer", "expired"])
async def test_timer_cleanup(mode):
    e, w = create()
    await e.start()
    try:
        frame = _point("a", "1")
        if mode == "invalid":
            frame = replace(frame, value=None)
        ttl = {"urgent": 0.08, "expired": -0.01}.get(mode, 0.5)
        assert e._store(frame, monotonic() + ttl)
        assert e._wakeup.is_set() == (mode in ("invalid", "urgent", "expired"))
        if mode != "stop":
            async with asyncio.timeout(1):
                while not w.batches and not e.dropped_total:
                    await asyncio.sleep(0.001)
    finally:
        await e.stop()
    assert not e._dirty and e._timer is None
    assert len(w.batches) == int(mode not in ("stop", "expired"))


@pytest.mark.parametrize("age_ms", [0, 10, 25, 75])
async def test_age_debits_wait_budget(age_ms):
    e, w = create()
    now = monotonic()
    assert e._store(_point("a", "1"), now + 0.5 - age_ms / 1000)
    try:
        if age_ms >= 25:
            assert e._timer is None and e._wakeup.is_set()
        else:
            assert e._timer is not None
            assert e._timer.when() <= now + 0.025 - age_ms / 1000 + 1e-6
            assert not e._wakeup.is_set()
    finally:
        await e.stop()


async def test_late_arrival_brings_forward_first_cutoff():
    e, w = create()
    e._capacity = 4
    now = monotonic()
    assert e._store(_point("a", "1"), now + 0.5)
    old = e._timer
    assert e._store(_point("b", "2"), now + 0.485)
    assert old.cancelled() and e._timer.when() <= now + 0.010001
    earlier = e._timer
    assert e._store(_point("c", "3"), now + 0.5)
    assert e._timer is earlier
    await e.stop()
