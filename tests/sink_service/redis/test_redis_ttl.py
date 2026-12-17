"""R-5: Redis realtime keys carry absolute expiry and enforce stale-write rules.

Every assertion runs against a real Redis endpoint through the production
``RedisOutput`` writer and the independent test RESP client.
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from sink_service.application.delivery_point import DeliveryPoint
from sink_service.application.output_quota import OutputQuota
from sink_service.infrastructure.adapters.outbound.realtime_adapters import (
    _REDIS_BATCH_CAS,
    RedisOutput,
)
from sink_service.infrastructure.realtime_runtime import _SerializedTarget
from tests.support.redis_client import RedisTestClient, parse_address

pytestmark = [
    pytest.mark.module,
    pytest.mark.functional,
    pytest.mark.redis,
    pytest.mark.real_service,
]


def _sample(
    *,
    sample_time: datetime,
    sample_id: str = "s1",
    value: float = 1.0,
    max_staleness_ms: int | None = 60_000,
) -> DeliveryPoint:
    return DeliveryPoint(
        wind_farm_id="simulation",
        collector_id="collector-realtime",
        task_id="task-1",
        device_type="turbine",
        device_id="wtg-1",
        point_table_id="pt-1",
        batch_id="batch-1",
        point_id="p1",
        sample_id=sample_id,
        value=value,
        quality="good",
        sample_time=sample_time,
        publish_time=sample_time,
        receive_time=sample_time,
        max_staleness_ms=max_staleness_ms,
    )


class _Chain:
    def __init__(self, address: str) -> None:
        host, port = parse_address(address)
        self.namespace = f"r5ttl:{uuid4().hex}"
        self.writer = RedisOutput(host=host, port=port, namespace=self.namespace, timeout_ms=2000)
        self.reader = RedisTestClient(address)

    async def __aenter__(self) -> _Chain:
        await self.writer.open()
        await self.reader.connect()
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.reader.close()
        await self.writer.close()

    def key(self) -> str:
        return f"{self.namespace}:simulation:collector-realtime:wtg-1:p1"

    async def value(self) -> float | None:
        raw = await self.reader.get(self.key())
        return None if raw is None else json.loads(raw)["value"]


async def test_staleness_window_sets_absolute_expiry_and_the_key_expires(
    redis_service: str,
) -> None:
    async with _Chain(redis_service) as chain:
        now = datetime.now(UTC)
        outcome = await chain.writer.write_batch((_sample(sample_time=now, max_staleness_ms=300),))
        assert outcome.delivered == (0,)
        remaining = await chain.reader.pttl(chain.key())
        assert 0 < remaining <= 300
        await asyncio.sleep(0.45)
        assert await chain.reader.get(chain.key()) is None
        assert await chain.reader.pttl(chain.key()) == -2


async def test_sample_without_staleness_keeps_the_key_permanent(
    redis_service: str,
) -> None:
    async with _Chain(redis_service) as chain:
        outcome = await chain.writer.write_batch(
            (_sample(sample_time=datetime.now(UTC), max_staleness_ms=None),)
        )
        assert outcome.delivered == (0,)
        assert await chain.reader.pttl(chain.key()) == -1
        assert await chain.value() == 1.0


async def test_stale_on_arrival_sample_never_creates_the_key(
    redis_service: str,
) -> None:
    async with _Chain(redis_service) as chain:
        stale = datetime.now(UTC) - timedelta(seconds=30)
        outcome = await chain.writer.write_batch(
            (_sample(sample_time=stale, max_staleness_ms=1_000),)
        )
        assert outcome.delivered == ()
        assert outcome.settled == (0,)
        assert await chain.reader.get(chain.key()) is None


async def test_expired_key_accepts_a_fresh_sample(redis_service: str) -> None:
    async with _Chain(redis_service) as chain:
        first = datetime.now(UTC)
        await chain.writer.write_batch(
            (_sample(sample_time=first, value=1.0, max_staleness_ms=200),)
        )
        await asyncio.sleep(0.35)
        assert await chain.reader.get(chain.key()) is None
        fresh = first + timedelta(seconds=1)
        outcome = await chain.writer.write_batch(
            (_sample(sample_time=fresh, value=2.0, sample_id="s2"),)
        )
        assert outcome.delivered == (0,)
        assert await chain.value() == 2.0


async def test_older_sample_cannot_roll_back_the_value(redis_service: str) -> None:
    async with _Chain(redis_service) as chain:
        base = datetime.now(UTC)
        await chain.writer.write_batch(
            (_sample(sample_time=base + timedelta(seconds=1), value=2.0, sample_id="s2"),)
        )
        outcome = await chain.writer.write_batch(
            (_sample(sample_time=base, value=1.0, sample_id="s1"),)
        )
        assert outcome.delivered == ()
        assert outcome.settled == (0,)
        assert await chain.value() == 2.0


async def test_duplicate_confirms_while_identity_conflict_is_settled(
    redis_service: str,
    monkeypatch,
) -> None:
    async with _Chain(redis_service) as chain:
        base = datetime.now(UTC)
        receive = chain.writer._integer_array

        async def lost_ack(count):
            await receive(count)
            raise TimeoutError("Redis reply lost after CAS")

        with monkeypatch.context() as patch:
            patch.setattr(chain.writer, "_integer_array", lost_ack)
            unknown = await chain.writer.write_batch((_sample(sample_time=base, value=1.0),))
        assert unknown.native_unknown and not unknown.delivered and not unknown.settled
        assert "reply lost after CAS" in unknown.error
        original = await chain.reader.get(chain.key())
        assert original is not None and await chain.value() == 1.0
        await chain.writer.close()
        host, port = parse_address(redis_service)
        chain.writer = RedisOutput(host=host, port=port, namespace=chain.namespace, timeout_ms=2000)
        await chain.writer.open()
        duplicate = await chain.writer.write_batch((_sample(sample_time=base, value=1.0),))
        assert duplicate.delivered == (0,)
        assert await chain.reader.get(chain.key()) == original
        conflict = await chain.writer.write_batch(
            (_sample(sample_time=base, value=9.0, sample_id="different"),)
        )
        assert conflict.delivered == ()
        assert conflict.settled == (0,)
        assert "conflicts" in conflict.error
        assert await chain.value() == 1.0


@pytest.mark.parametrize("quality", ["bad", "uncertain"])
async def test_redis_preserves_non_good_quality(redis_service: str, quality: str) -> None:
    async with _Chain(redis_service) as chain:
        sample = replace(_sample(sample_time=datetime.now(UTC)), quality=quality)
        receipt = await chain.writer.write_batch((sample,))
        assert receipt.delivered == (0,)
        raw = await chain.reader.get(chain.key())
        assert raw is not None
        stored = json.loads(raw)
        assert stored["quality"] == quality
        assert stored["sample_id"] == sample.sample_id
        assert stored["value"] == sample.value


async def test_unknown_requires_server_fence_before_next_sample(
    redis_service: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """回执丢失后旧连接的迟到脚本不能写入，下一批可自动恢复。"""
    async with _Chain(redis_service) as chain:
        quota = OutputQuota(
            global_capacity=1, sink_capacities={"a": 1}, endpoints={"a": redis_service}
        )
        target = _SerializedTarget(chain.writer, timeout_ms=2000, quota=quota, sink_id="a")
        base = datetime.now(UTC)
        token = chain.writer._token
        receive = chain.writer._integer_array

        async def lost_ack(count: int) -> None:
            await receive(count)
            raise TimeoutError("reply lost")

        with monkeypatch.context() as patch:
            patch.setattr(chain.writer, "_integer_array", lost_ack)
            receipt = await target.write_batch((_sample(sample_time=base),))
        assert receipt.native_unknown and not receipt.delivered and not receipt.settled
        await quota.require_safe_shutdown()
        assert chain.writer._token != token
        with pytest.raises(RuntimeError, match="STALE_SESSION"):
            await chain.reader._request(
                "EVAL",
                _REDIS_BATCH_CAS,
                "2",
                chain.key(),
                chain.writer._session_key,
                "{}",
                "9999",
                "old",
                "",
                token,
            )
        assert await chain.value() == 1.0
        fresh = _sample(sample_time=base + timedelta(milliseconds=1), value=2.0, sample_id="fresh")
        assert (await target.write_batch((fresh,))).delivered == (0,)
        assert await chain.value() == 2.0
        await quota.require_safe_shutdown()
