"""常驻实时写入器的所有权与异常收束。"""

import asyncio
import time

import pytest

from sink_service.application.output_quota import OutputQuota
from sink_service.domain.value_objects.outcome import BatchOutcome
from sink_service.infrastructure.realtime_runtime import _SerializedTarget
from tests.sink_service.redis.test_realtime_dispatch import _point
from tests.sink_service.redis.test_shared_target import Writer

pytestmark = [pytest.mark.unit, pytest.mark.mock_service]


class Controlled(Writer):
    def __init__(self):
        super().__init__()
        self.enter = asyncio.Event()
        self.finish = asyncio.Event()
        self.closed = False

    async def write_batch(self, samples):
        self.calls.append(len(samples))
        self.enter.set()
        await self.finish.wait()
        return BatchOutcome((0,), (0,))

    async def close(self):
        self.closed = True


def setup_target():
    w = Controlled()
    q = OutputQuota(
        global_capacity=1, sink_capacities={"a": 1, "b": 1}, endpoints={"a": "r", "b": "r"}
    )
    t = _SerializedTarget(w, timeout_ms=100, quota=q, sink_id="a")
    t._budget = 0.06
    return w, q, t


async def send(t):
    return await t.write_latest(lambda n: (_point("p", "1"),))


@pytest.mark.parametrize("cancel", [False, True])
async def test_pending_owns_quota_on_shutdown(cancel):
    w, q, t = setup_target()
    await t.open()
    worker = t._worker
    call = asyncio.create_task(send(t))
    await asyncio.wait_for(w.enter.wait(), 1)
    if cancel:
        call.cancel()
        with pytest.raises(asyncio.CancelledError):
            await call
    else:
        assert (await call).native_unknown
    assert q.in_flight == 1 and q.unsettled_for_sink("b")
    assert not (await send(t)).delivered and w.calls == [1]
    with pytest.raises(TimeoutError):
        await t.close()
    assert not w.closed and not worker.done()
    with pytest.raises(RuntimeError):
        await q.require_safe_shutdown()
    w.finish.set()
    await t.close()
    assert w.closed and worker.done()
    await q.require_safe_shutdown()


async def test_cancel_before_quota_and_reuse():
    w, q, t = setup_target()
    await t.open()
    worker = t._worker
    await q._acquire("b")
    call = asyncio.create_task(send(t))
    async with asyncio.timeout(1):
        while not q._windows["a"]._waiting:
            await asyncio.sleep(0)
    call.cancel()
    with pytest.raises(asyncio.CancelledError):
        await call
    await q._release("b")
    assert not w.calls
    w.finish.set()
    for _ in range(100):
        assert (await send(t)).delivered == (0,)
        assert q.in_flight == 0 and t._worker is worker
    assert len(w.calls) == 100
    await t.close()
    await q.require_safe_shutdown()


async def test_freeze_while_waiting():
    w, q, t = setup_target()
    await q._acquire("b")
    call = asyncio.create_task(send(t))
    async with asyncio.timeout(1):
        while not q._windows["a"]._waiting:
            await asyncio.sleep(0)
    q.freeze_submissions("a", time.monotonic())
    assert (await call).error == "TARGET_NOT_SUBMITTED"
    await q._release("b")
    assert not w.calls
    await t.close()
    await q.require_safe_shutdown()


@pytest.mark.parametrize("fail", [False, True])
async def test_fence_retains_shared_permit(fail):
    w, q, t = setup_target()

    async def unknown():
        return BatchOutcome((), (), "unknown", native_unknown=True)

    async def fence():
        assert q.in_flight == 1 and q.unsettled_for_sink("b")
        if fail:
            raise OSError("no fence")

    if fail:
        with pytest.raises(OSError):
            await q.run_resident("a", unknown, fence)
        assert q.quarantined_for_sink("b") and q.in_flight == 1
        with pytest.raises(RuntimeError):
            await q.require_safe_shutdown()
    else:
        assert (await q.run_resident("a", unknown, fence)).native_unknown
        await q.require_safe_shutdown()
