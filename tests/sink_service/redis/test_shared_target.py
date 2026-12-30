"""共享 Redis 批次的逐任务确认、容量及取消。"""

import asyncio

import pytest

from sink_service.application.delivery_point import DeliveryPoint
from sink_service.application.output_quota import OutputQuota
from sink_service.domain.value_objects.outcome import BatchOutcome
from sink_service.infrastructure.adapters.outbound.realtime_adapters import RedisBatchOutcome
from sink_service.infrastructure.realtime_runtime import _SerializedTarget
from tests.sink_service.redis.test_realtime_dispatch import _point

pytestmark = [pytest.mark.unit, pytest.mark.mock_service]


class Writer:
    def __init__(self) -> None:
        self.calls: list[int] = []

    async def open(self) -> None:
        pass

    async def close(self) -> None:
        pass

    async def write_batch(self, samples: tuple[DeliveryPoint, ...]) -> BatchOutcome:
        self.calls.append(len(samples))
        return RedisBatchOutcome(
            (0, 2),
            (0, 1, 2),
            "Redis CAS conflicts at samples [1]",
            successful_attempts=1,
            permanent=(1,),
            conflicts=(1,),
        )


async def test_shared_redis_conflict_is_local() -> None:
    writer = Writer()
    target = _SerializedTarget(writer, timeout_ms=1000)
    left, right = await asyncio.gather(
        target.write_latest(lambda limit: (_point("p", "a"),)),
        target.write_latest(lambda limit: (_point("q", "b"), _point("r", "c"))),
    )
    assert writer.calls == [3]
    assert left.delivered == (0,) and not left.error
    assert right.delivered == (1,) and right.settled == (0, 1) and right.permanent == (0,)
    assert right.error == "Redis CAS conflicts at samples [0]"
    assert left.successful_attempts + right.successful_attempts == 1


async def test_shared_redis_batch_limit_and_cancel() -> None:
    class Success(Writer):
        async def write_batch(self, samples: tuple[DeliveryPoint, ...]) -> BatchOutcome:
            self.calls.append(len(samples))
            indexes = tuple(range(len(samples)))
            return BatchOutcome(indexes, indexes)

    writer = Success()
    target = _SerializedTarget(writer, timeout_ms=1000)

    async def send(size: int) -> None:
        while size:

            def prepare(limit: int, remaining: int = size) -> tuple[DeliveryPoint, ...]:
                return (_point("p", "a"),) * min(remaining, limit)

            result = await target.write_latest(prepare)
            assert result.delivered
            size -= len(result.delivered)

    async with target._lock:
        cancelled = asyncio.create_task(send(1))
        await asyncio.sleep(0)
        cancelled.cancel()
        with pytest.raises(asyncio.CancelledError):
            await cancelled
    await asyncio.gather(*(send(n) for n in (13, 20, 15, 16, 2, 4, 3, 760)))
    assert writer.calls == [500, 333]


async def test_shared_timeout_is_unknown_and_blocks_following_write() -> None:
    release = asyncio.Event()

    class Slow(Writer):
        async def write_batch(self, samples: tuple[DeliveryPoint, ...]) -> BatchOutcome:
            self.calls.append(len(samples))
            await release.wait()
            indexes = tuple(range(len(samples)))
            return BatchOutcome(indexes, indexes)

    writer = Slow()
    target = _SerializedTarget(writer, timeout_ms=1)

    async def submit() -> BatchOutcome:
        return await target.write_latest(lambda limit: (_point("p", "a"),))

    try:
        first, second = await asyncio.gather(submit(), submit())
        assert writer.calls == [2]
        assert not first.settled and not second.settled
        assert first.native_unknown and second.native_unknown
        blocked = await submit()
        assert not blocked.delivered and not blocked.settled and not blocked.native_unknown
        assert writer.calls == [2]
    finally:
        release.set()
        if target._unsettled is not None:
            await target._unsettled
    assert (await submit()).delivered == (0,)
    assert writer.calls == [2, 1]
    await target.close()


@pytest.mark.parametrize("timeout", [False, True])
async def test_quota_wait_uses_latest_and_timeout_never_submits(timeout: bool) -> None:
    """待配额期间只用最新样本。未获配额的超时批不得在返回后启动写入。"""
    quota = OutputQuota(global_capacity=1, sink_capacities={"redis": 1}, endpoints={"redis": "r"})
    entered = asyncio.Event()
    release = asyncio.Event()
    observed: list[str] = []

    async def occupy() -> None:
        entered.set()
        await release.wait()

    class Capture(Writer):
        async def write_batch(self, samples: tuple[DeliveryPoint, ...]) -> BatchOutcome:
            observed.extend(sample.sample_id for sample in samples)
            return BatchOutcome((0,), (0,))

    target = _SerializedTarget(Capture(), timeout_ms=100, quota=quota, sink_id="redis")
    holding = asyncio.create_task(quota.run("redis", occupy))
    await entered.wait()
    latest = _point("p", "old")
    delivery = asyncio.create_task(target.write_latest(lambda limit: (latest,)))
    try:
        async with asyncio.timeout(1):
            while not target._lock.locked():
                await asyncio.sleep(0)
        await asyncio.sleep(0.02)
        latest = _point("p", "new")
        if timeout:
            result = await delivery
            assert result.error and not result.settled
    finally:
        release.set()
        await holding
        result = await delivery
        await target.close()
    assert observed == ([] if timeout else [latest.sample_id])
    assert not result.native_unknown
    assert result.delivered == (() if timeout else (0,))
    await quota.require_safe_shutdown()
