"""实时输出跨批等待期间的最新值、质量和发送资格回归。"""

import asyncio
from dataclasses import replace
from datetime import UTC, datetime

import pytest

from contracts.sample_batch import validate_subject_token
from core.domain import (
    DIMENSIONLESS,
    BusinessPoint,
    BusinessPointId,
    DataType,
    Point,
    PointAccess,
    PointTable,
    PointTableId,
    Protocol,
    Unit,
)
from sink_service.application.business_projection import HistoricalPointTable
from sink_service.application.delivery_point import DeliveryPoint
from sink_service.application.realtime import RealtimeEngine, SharedProjection
from sink_service.domain.value_objects.outcome import BatchOutcome
from sink_service.infrastructure.adapters.outbound.realtime_adapters import RedisOutput

pytestmark = [pytest.mark.unit, pytest.mark.functional, pytest.mark.mock_service]


class _Writer:
    """在满批确认处等待，用事件控制更新顺序。"""

    def __init__(self) -> None:
        self.batches: list[tuple[DeliveryPoint, ...]] = []
        self.entered = asyncio.Event()
        self.release = asyncio.Event()

    async def write_batch(self, samples: tuple[DeliveryPoint, ...]) -> BatchOutcome:
        self.batches.append(samples)
        if len(samples) == 500:
            self.entered.set()
            await self.release.wait()
        offsets = tuple(range(len(samples)))
        return BatchOutcome(delivered=offsets, settled=offsets)


def _engine(writer: _Writer, policy: str) -> RealtimeEngine:
    return RealtimeEngine(
        writer=writer,
        wind_farm_id="farm",
        collector_id="collector",
        devices=frozenset(),
        points=frozenset(),
        policy=policy,
        source_interval_ms=100,
        period_ms=100,
        max_points=1000,
        max_age_ms=500,
        absolute_threshold=0.0,
        relative_threshold=0.0,
        forward_invalidations=True,
    )


def _point(point: str, version: str, value: float = 1.0) -> DeliveryPoint:
    now = datetime.now(UTC)
    return DeliveryPoint(
        wind_farm_id="farm",
        collector_id="collector",
        task_id="source",
        device_type="wtg",
        device_id="device",
        point_table_id="table",
        batch_id=version,
        point_id=point,
        sample_id=version + point,
        value=value,
        quality="good",
        sample_time=now,
        publish_time=now,
        receive_time=now,
        max_staleness_ms=1000,
    )


@pytest.mark.parametrize("policy", ["periodic", "on_change", "change_with_heartbeat"])
async def test_overwritten_tail_keeps_its_turn(policy: str) -> None:
    """前批等待确认时，尾批取同键最新值，不与下一轮新键混发。"""
    writer = _Writer()
    engine = _engine(writer, policy)
    for i in range(503):
        assert engine.offer(_point(f"p{i:03}", "old"))
    await engine.start()
    try:
        await asyncio.wait_for(writer.entered.wait(), timeout=2)
        assert engine.offer(_point("p500", "intermediate", 2.0))
        latest = _point("p500", "latest", 3.0)
        assert engine.offer(latest)
        invalid = replace(_point("p501", "invalid"), value=None, quality="bad")
        assert engine.offer(invalid)
        assert engine.offer(_point("a", "new"))
        writer.release.set()
        async with asyncio.timeout(2):
            while len(writer.batches) < 2:
                await asyncio.sleep(0.001)
        tail = writer.batches[1]
        assert [s.sample_id for s in tail] == ["latestp500", "invalidp501", "oldp502"]
        assert tail[:2] == tuple(replace(s, max_staleness_ms=500) for s in (latest, invalid))
    finally:
        writer.release.set()
        await engine.stop()


async def test_tail_rechecks_change_and_expiry() -> None:
    """前批确认前恢复原值或已过期的样本均不得写出。"""
    writer = _Writer()
    engine = _engine(writer, "on_change")
    assert engine.offer(_point("z", "initial"))
    await engine.start()
    try:
        async with asyncio.timeout(2):
            while not engine.confirmed_samples:
                await asyncio.sleep(0.001)
        for i in range(500):
            assert engine.offer(_point(f"p{i:03}", "old"))
        assert engine.offer(_point("z", "change", 2.0))
        assert engine.offer(_point("y", "old"))
        assert engine.offer(_point("x", "old"))
        await asyncio.wait_for(writer.entered.wait(), timeout=2)
        assert engine.offer(_point("z", "reverted"))
        assert engine.offer(replace(_point("y", "short"), max_staleness_ms=1))
        await asyncio.sleep(0.01)
        writer.release.set()
        async with asyncio.timeout(2):
            while len(writer.batches) < 3:
                await asyncio.sleep(0.001)
        assert [s.point_id for s in writer.batches[2]] == ["x"]
    finally:
        writer.release.set()
        await engine.stop()


def _business_engine(table: HistoricalPointTable, *, mapped: bool = False) -> RealtimeEngine:
    return RealtimeEngine(
        writer=_Writer(),
        wind_farm_id="farm",
        collector_id="collector",
        devices=frozenset(),
        points=frozenset(),
        policy="on_change",
        period_ms=100,
        max_points=100,
        max_age_ms=500,
        absolute_threshold=0,
        relative_threshold=0,
        data_level="business",
        tables={"table": table},
        mappings={("device", "p"): (("dest", "w_to_kw"),)} if mapped else {},
    )


def test_projection_bound_to_source_table_and_mapping() -> None:
    """相同表的普通出口可复用结果，其他测点、目标映射和表实例不可混用。"""
    unit = Unit("W", "W", DIMENSIONLESS)
    identity = BusinessPointId("active")
    point = Point("p", identity, unit, PointAccess.READ)
    base = PointTable(PointTableId("table"), Protocol("modbus"), {"p": point})
    table = HistoricalPointTable(
        "table", "wtg", "a" * 64, base, {identity: BusinessPoint(identity, DataType.FLOAT64, unit)}
    )
    source = _point("p", "a", 2000)
    shared = SharedProjection(source)
    first = _business_engine(table)
    second = _business_engine(table)
    assert first.offer(source, shared=shared)
    assert second.offer(source, shared=shared)
    key = ("device", "p")
    value = first._latest[key][0]
    assert value is second._latest[key][0]
    assert value.value == 2000 and not value.target_values
    assert not first.offer(source, shared=shared)
    mapped = _business_engine(table, mapped=True)
    assert mapped.offer(source, shared=shared)
    assert mapped._latest[key][0].target_values == (("dest", 2.0),)
    assert not value.target_values
    other = _business_engine(
        replace(table, table=replace(base, points={"p": replace(point, scale=2.0)}))
    )
    assert other.offer(source, shared=shared)
    assert other._latest[key][0].value == 4000
    fresh = _point("p", "b", 3000)
    assert other.offer(fresh, shared=shared)
    assert other._latest[key][0].value == 6000


async def test_redis_multiple_replies_and_truncation() -> None:
    output = RedisOutput(host="127.0.0.1", port=6379, namespace="test", timeout_ms=500)
    reader = asyncio.StreamReader()
    output._reader = reader
    reader.feed_data(b"*4\r\n:1\r\n:0\r\n:-1\r\n:2\r\n*1\r\n:1\r\n")
    assert await output._integer_array(4) == [1, 0, -1, 2]
    assert await output._integer_array(1) == [1]
    reader.feed_data(b"*2\r\n:1\r\n:0")
    reader.feed_eof()
    with pytest.raises(ConnectionError):
        await output._integer_array(2)


def test_subject_token_rejects_control_characters() -> None:
    assert validate_subject_token("机组-01") == "机组-01"
    for code in (*range(32), 127):
        with pytest.raises(ValueError):
            validate_subject_token("p" + chr(code) + "x")


async def test_incomplete_redis_array_never_returns_partial_success() -> None:
    """Redis 仅返回首项就停住时，不能将部分确认当成整批成功。"""
    output = RedisOutput(host="127.0.0.1", port=6379, namespace="test", timeout_ms=20)
    reader = asyncio.StreamReader()
    output._reader = reader
    reader.feed_data(b"*2\r\n:1\r\n")
    with pytest.raises(TimeoutError):
        await output._integer_array(2)


async def test_periodic_tail_refreshes_updated_head_without_delaying_tail() -> None:
    """首批等待时更新的测点应利用尾批余量，不能挤掉尾批或重复发送旧值。"""
    writer = _Writer()
    engine = _engine(writer, "periodic")
    for i in range(750):
        assert engine.offer(_point(f"p{i:03}", "old"))
    await engine.start()
    try:
        await asyncio.wait_for(writer.entered.wait(), timeout=2)
        for i in range(75):
            assert engine.offer(_point(f"p{i:03}", "new", 2.0))
        assert engine.offer(_point("p000", "latest", 3.0))
        writer.release.set()
        async with asyncio.timeout(2):
            while len(writer.batches) < 2:
                await asyncio.sleep(0.001)
        tail = writer.batches[1]
        assert [s.point_id for s in tail[:250]] == [f"p{i:03}" for i in range(500, 750)]
        assert [s.sample_id for s in tail[250:]] == [
            "latestp000",
            *(f"newp{i:03}" for i in range(1, 75)),
        ]
        assert all(s.max_staleness_ms == 500 for s in tail)
    finally:
        writer.release.set()
        await engine.stop()


async def test_periodic_refresh_does_not_favor_a_prefix_under_full_load() -> None:
    """持续满载时不让键序靠前的刷新抢占本轮尾批。"""
    writer = _Writer()
    engine = _engine(writer, "periodic")
    for i in range(750):
        assert engine.offer(_point(f"p{i:03}", "old"))
    await engine.start()
    try:
        await asyncio.wait_for(writer.entered.wait(), timeout=2)
        for i in range(750):
            assert engine.offer(_point(f"p{i:03}", "new", 2.0))
        writer.release.set()
        async with asyncio.timeout(2):
            while len(writer.batches) < 3:
                await asyncio.sleep(0.001)
        assert [s.sample_id for s in writer.batches[1]] == [f"newp{i:03}" for i in range(500, 750)]
        assert [s.sample_id for s in writer.batches[2]] == [f"newp{i:03}" for i in range(500)]
    finally:
        writer.release.set()
        await engine.stop()


@pytest.mark.parametrize("truncated", [True, False])
async def test_two_ready_redis_commands_share_one_write(truncated: bool) -> None:
    from unittest.mock import AsyncMock, Mock

    from sink_service.infrastructure.realtime_runtime import _SerializedTarget

    output = RedisOutput(host="localhost", port=6379, namespace="test", timeout_ms=500)
    reader = asyncio.StreamReader()
    writer = Mock(drain=AsyncMock())
    output._reader = reader
    output._writer = writer
    samples = tuple(_point(str(i), "b") for i in range(760))
    reader.feed_data(b"*500\r\n" + b":1\r\n" * 500 + b"*260\r\n" + b":1\r\n" * 259)
    if not truncated:
        reader.feed_data(b":-1\r\n")
    reader.feed_eof()
    target = _SerializedTarget(output, timeout_ms=1000)
    refused = await target.write_batch(samples)
    assert refused.error and not refused.native_unknown
    writer.write.assert_not_called()
    result = await target.write_latest(lambda limit: samples[:limit])
    writer.write.assert_called_once()
    assert writer.write.call_args.args[0].count(b"$4\r\nEVAL\r\n") == 2
    if truncated:
        assert not result.delivered and result.native_unknown
        writer.transport.abort.assert_called_once()
    else:
        assert result.delivered == tuple(range(759))
        assert result.permanent == (759,) and "759" in result.error


def test_redis_wire_keys_and_per_point_expiry() -> None:
    from sink_service.infrastructure.adapters.outbound.realtime_adapters import (
        _REDIS_BATCH_CAS,
        _quality_key,
        _redis_command,
    )

    writer = RedisOutput(host="localhost", port=6379, namespace="场", timeout_ms=500)
    a = replace(_point("有功", "一"), max_staleness_ms=500)
    b = replace(a, point_id="无功", sample_id="二", max_staleness_ms=100)
    c = replace(a, point_id="状态", sample_id="三", max_staleness_ms=None)
    data = writer._encode_batch((a, b, c))
    keys = [f"场:farm:collector:device:{p.point_id}" for p in (a, b, c)]
    head = _redis_command(
        "EVAL",
        _REDIS_BATCH_CAS,
        "7",
        *keys,
        *(_quality_key("场", k) for k in keys),
        writer._session_key,
    )
    assert data.startswith(b"*23\r\n" + head.split(b"\r\n", 1)[1])
    at = int(a.sample_time.timestamp() * 1000)
    for sample, expiry in [(a, str(at + 500)), (b, str(at + 100)), (c, "")]:
        assert _redis_command(sample.sample_id, expiry)[4:] in data
