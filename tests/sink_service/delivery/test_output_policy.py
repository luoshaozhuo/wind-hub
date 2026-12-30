"""RealtimeEngine policy, cache and deterministic batching against a fake writer.

The fake writer is an in-process test double for the downstream *port* only; the
engine under test is the production ``RealtimeEngine`` with its real scheduler,
threshold math, authority bookkeeping and 500-point batching.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import pytest

from sink_service.application import realtime
from sink_service.application.delivery_point import DeliveryPoint
from sink_service.application.realtime import RealtimeEngine
from sink_service.domain.value_objects.outcome import BatchOutcome

pytestmark = [pytest.mark.unit, pytest.mark.reliability]

FARM = "farm-a"
COLLECTOR = "collector-1"


def _sample(
    sample_id: str,
    *,
    value: float | int | bool | str | None = 1.0,
    device: str = "WT001",
    point: str = "active_power",
    task: str = "task-1",
    when: datetime | None = None,
    staleness: int | None = 5000,
    quality: str = "good",
    farm: str = FARM,
) -> DeliveryPoint:
    now = datetime.now(UTC)
    return DeliveryPoint(
        wind_farm_id=farm,
        collector_id=COLLECTOR,
        task_id=task,
        device_type="wind_turbine",
        device_id=device,
        point_table_id="point_table_wtg_sim.0.0",
        batch_id="batch-test",
        point_id=point,
        sample_id=sample_id,
        value=value,
        quality=quality,  # type: ignore[arg-type]
        sample_time=when or now,
        publish_time=now,
        receive_time=None,
        max_staleness_ms=staleness,
    )


class RecordingWriter:
    def __init__(self, *, fail_times: int = 0) -> None:
        self.batches: list[tuple[DeliveryPoint, ...]] = []
        self.fail_times = fail_times

    async def write_batch(self, samples: tuple[DeliveryPoint, ...]) -> BatchOutcome:
        self.batches.append(samples)
        if self.fail_times > 0:
            self.fail_times -= 1
            raise RuntimeError("downstream unavailable")
        n = len(samples)
        return BatchOutcome(
            delivered=tuple(range(n)),
            settled=tuple(range(n)),
            successful_attempts=n,
            successful_latencies_ms=tuple(1.0 for _ in samples),
        )


def _engine(writer: RecordingWriter, **overrides: object) -> RealtimeEngine:
    params: dict[str, object] = {
        "writer": writer,
        "wind_farm_id": FARM,
        "collector_id": COLLECTOR,
        "devices": frozenset(),
        "points": frozenset(),
        "policy": "periodic",
        "period_ms": 30,
        "max_points": 1000,
        "max_age_ms": None,
        "absolute_threshold": 1.0,
        "relative_threshold": 0.0,
    }
    params.update(overrides)
    return RealtimeEngine(**params)  # type: ignore[arg-type]


def test_constructor_rejects_bad_policy_interval_and_thresholds() -> None:
    writer = RecordingWriter()
    with pytest.raises(ValueError, match="unknown realtime output policy"):
        _engine(writer, policy="burst")
    with pytest.raises(ValueError, match="invalid realtime interval"):
        _engine(writer, period_ms=0)
    with pytest.raises(ValueError, match="negative change threshold"):
        _engine(writer, absolute_threshold=-0.1)


def test_foreign_source_is_ignored_without_being_counted() -> None:
    engine = _engine(RecordingWriter(), devices=frozenset({"WT001"}), points=frozenset({"p"}))
    assert engine.offer(_sample("a", device="WT999")) is False
    assert engine.offer(_sample("b", point="other")) is False
    assert engine.offer(_sample("c", farm="farm-b")) is False
    assert engine.received_total == 0
    assert engine.dropped_total == 0


def test_stale_sample_is_dropped() -> None:
    engine = _engine(RecordingWriter())
    old = _sample("old", when=datetime.now(UTC) - timedelta(seconds=10), staleness=1000)
    assert engine.offer(old) is False
    assert engine.received_total == 1
    assert engine.dropped_total == 1
    assert engine.source_identity == (FARM, COLLECTOR)


def test_out_of_order_and_duplicate_samples_are_dropped_or_ignored() -> None:
    engine = _engine(RecordingWriter())
    base = datetime.now(UTC)
    first = _sample("a", when=base)
    assert engine.offer(first) is True
    older = _sample("b", when=base - timedelta(milliseconds=50))
    assert engine.offer(older) is False  # older sample_time -> dropped
    same_time = _sample("c", when=base)
    assert engine.offer(same_time) is False  # equal time, different id -> dropped
    assert engine.dropped_total == 2
    duplicate = _sample("a", when=base)
    assert engine.offer(duplicate) is False  # same sample_id -> no-op, not a drop
    assert engine.dropped_total == 2


def test_conflicting_task_authority_quarantines_the_point() -> None:
    engine = _engine(RecordingWriter())
    assert engine.offer(_sample("a", task="task-1")) is True
    intruder = _sample("b", task="task-2")
    assert engine.offer(intruder) is False
    assert "conflicting task authorities" in engine.last_error
    # The quarantined key rejects every later sample, even the original authority.
    assert engine.offer(_sample("c", task="task-1")) is False
    assert engine.received_total == 3
    assert engine.dropped_total == 0


def test_cache_capacity_rejects_a_new_point_but_kept_points_accept_updates() -> None:
    engine = _engine(RecordingWriter(), max_points=1)
    assert (
        engine.offer(_sample("a", point="p1", when=datetime.now(UTC) - timedelta(milliseconds=100)))
        is True
    )
    overflow = _sample("b", point="p2")
    assert engine.offer(overflow) is False
    assert engine.dropped_total == 1
    assert "at capacity" in engine.last_error
    # An existing key still accepts a newer sample.
    update = _sample("a2", point="p1")
    assert engine.offer(update) is True


def test_change_detection_honours_absolute_and_relative_thresholds() -> None:
    engine = _engine(
        RecordingWriter(),
        policy="on_change",
        absolute_threshold=1.0,
        relative_threshold=0.1,
    )
    base = _sample("a", value=10.0)
    # No previous sent value: any first sample is a change.
    assert engine._changed(base, None) is True
    assert engine._changed(_sample("b", value=10.5), base) is False  # below both
    assert engine._changed(_sample("c", value=11.0), base) is True  # absolute hit
    assert engine._changed(_sample("d", value=12.0), base) is True  # relative hit (20%)
    quality = _sample("e", value=10.0, quality="bad")
    assert engine._changed(quality, base) is True  # quality flips are always changes


async def test_periodic_policy_emits_even_without_value_change() -> None:
    writer = RecordingWriter()
    engine = _engine(writer, policy="periodic", period_ms=20)
    await engine.start()
    try:
        engine.offer(_sample("a", value=1.0))
        await asyncio.sleep(0.12)
    finally:
        await engine.stop()
    assert writer.batches, "periodic scheduler must emit on every tick"
    all_ids = [s.sample_id for batch in writer.batches for s in batch]
    assert "a" in all_ids
    assert engine.delivered_total >= 1


async def test_on_change_policy_stays_idle_below_threshold(
    sample_utc: Callable[[], datetime],
) -> None:
    writer = RecordingWriter()
    engine = _engine(
        writer,
        policy="on_change",
        period_ms=20,
        absolute_threshold=5.0,
        relative_threshold=0.0,
    )
    await engine.start()
    try:
        assert engine.offer(_sample("a", when=sample_utc(), value=10.0))
        await asyncio.sleep(0.08)
        writes_after_first = len(writer.batches)
        assert writes_after_first >= 1
        # A sub-threshold update must not trigger an additional output.
        assert engine.offer(_sample("b", when=sample_utc(), value=11.0))
        await asyncio.sleep(0.08)
        assert len(writer.batches) == writes_after_first
        # A change at/above the absolute threshold wakes the scheduler immediately.
        assert engine.offer(_sample("c", when=sample_utc(), value=20.0))
        await asyncio.sleep(0.08)
        assert len(writer.batches) > writes_after_first
    finally:
        await engine.stop()


async def test_change_with_heartbeat_resends_unchanged_value_on_tick() -> None:
    writer = RecordingWriter()
    engine = _engine(writer, policy="change_with_heartbeat", period_ms=20)
    await engine.start()
    try:
        engine.offer(_sample("a", value=1.0))
        await asyncio.sleep(0.12)
    finally:
        await engine.stop()
    # The single cached point is re-emitted on periodic ticks despite no change.
    emitted = [s for batch in writer.batches for s in batch if s.sample_id == "a"]
    assert len(emitted) >= 2


async def test_batch_is_chunked_at_500_points() -> None:
    writer = RecordingWriter()
    engine = _engine(writer, policy="periodic", period_ms=30, max_points=1000)
    await engine.start()
    try:
        for index in range(650):
            engine.offer(_sample(f"s{index}", point=f"p{index}"))
        await asyncio.sleep(0.1)
    finally:
        await engine.stop()
    # Every physical write is capped at 500 points; the 650 points split 500+150
    # on each periodic tick and every offered point reaches the writer at least once.
    sizes = [len(batch) for batch in writer.batches]
    assert sizes and all(size <= 500 for size in sizes)
    assert {150, 500} <= set(sizes)
    seen = {s.sample_id for batch in writer.batches for s in batch}
    assert len(seen) == 650


async def test_writer_failure_is_retried_and_then_delivered() -> None:
    writer = RecordingWriter(fail_times=2)
    engine = _engine(writer, policy="periodic", period_ms=20)
    await engine.start()
    try:
        engine.offer(_sample("a", value=1.0))
        await asyncio.sleep(0.2)
    finally:
        await engine.stop()
    assert writer.fail_times == 0  # both failures were retried and exhausted
    # After recovery the periodic scheduler delivers (and keeps re-emitting) the point.
    assert engine.delivered_total >= 1
    assert engine.last_error == ""
    assert engine.failed_total == 0  # raised attempts break the cycle, not counted


async def test_confirmed_sample_evidence_is_bounded_for_large_delivery() -> None:
    writer = RecordingWriter()
    engine = _engine(writer, period_ms=1, max_points=10000)
    await engine.start()
    try:
        for index in range(10000):
            engine.offer(_sample(f"id-{index:05}", point=f"p{index:05}"))
        for _ in range(100):
            if writer.batches:
                break
            await asyncio.sleep(0.02)
        assert writer.batches
    finally:
        await engine.stop()
    evidence = engine.confirmed_samples
    # 每（设备、点位）一条，键数硬上限；JSON 必须保持在 Worker IPC 64 KiB 帧内。
    assert len(evidence) == RealtimeEngine.EVIDENCE_MAX_KEYS
    encoded = json.dumps(evidence, separators=(",", ":")).encode()
    assert len(encoded) < 48 * 1024
    keys = [(item["device_id"], item["point_id"]) for item in evidence]
    assert len(keys) == len(set(keys))
    assert all(item["device_id"] and item["point_id"] and item["confirmed_at"] for item in evidence)


async def test_confirmed_evidence_keeps_non_dominant_device_under_fanout() -> None:
    """H-03：高频设备扇出不得把其他设备的确认证据挤出诊断面。"""
    writer = RecordingWriter()
    engine = _engine(writer, period_ms=1, max_points=10000)
    await engine.start()
    try:
        # 非主导设备 PV 的一个点位先确认。
        engine.offer(_sample("pv-1", device="PV_SIM01", point="active_power"))
        # 主导设备 WTG 随后大量点位扇出。
        for index in range(200):
            engine.offer(_sample(f"wtg-{index:03}", device="WTG_SIM01", point=f"p{index:03}"))
        for _ in range(100):
            if len(writer.batches) >= 2:
                break
            await asyncio.sleep(0.02)
    finally:
        await engine.stop()
    evidence = engine.confirmed_samples
    pv = [item for item in evidence if item["device_id"] == "PV_SIM01"]
    assert len(pv) == 1 and pv[0]["sample_id"] == "pv-1"
    assert all(item["device_id"] in {"PV_SIM01", "WTG_SIM01"} for item in evidence)


def test_clock_rollback_pauses_only_admitted_samples_until_original_deadline() -> None:
    """回拨不接纳未来输入，不延长有效期，也不丢失尚未过期的重试。"""
    engine = _engine(RecordingWriter(), policy="on_change", max_age_ms=1000)
    now = datetime(2026, 1, 1, tzinfo=UTC)
    earlier = now - timedelta(seconds=3)
    sample = _sample("a", when=now - timedelta(milliseconds=800))
    assert not engine.offer(sample, now=earlier)
    assert engine.offer(sample, now=now)
    key = (sample.device_id, sample.point_id)
    _, deadline = engine._latest[key]
    engine._evict_expired(earlier, deadline - 0.1)
    assert not engine._writable(sample, earlier, deadline - 0.1)
    assert engine._retry_pending
    assert engine._writable(sample, now, deadline - 0.05)
    assert not engine._writable(sample, earlier, deadline)
    engine._evict_expired(earlier, deadline)
    engine._evict_expired(now, deadline + 1)
    assert not engine._latest
    assert engine.dropped_total == 2  # 未来输入拒绝一次，缓存到期一次
    assert engine.offer(sample, now=now)
    assert not engine._writable(sample, now + timedelta(milliseconds=200), deadline - 0.05)
    assert not engine._latest and engine.dropped_total == 3


class _Clock:
    def __init__(self) -> None:
        self.current = datetime(2026, 1, 1, tzinfo=UTC)

    def now(self, tz: object) -> datetime:
        assert tz is UTC
        return self.current


@pytest.fixture
def utc_clock(monkeypatch: pytest.MonkeyPatch) -> _Clock:
    clock = _Clock()
    monkeypatch.setattr(realtime, "datetime", clock)
    return clock


async def test_rollback_preserves_confirmed_threshold_and_pending_retry(
    monkeypatch: pytest.MonkeyPatch,
    utc_clock: _Clock,
) -> None:
    """控制 UTC，保持真实调度时钟，验证回拨、恢复和不同测点隔离。"""
    base = utc_clock.current
    paused = asyncio.Event()
    original = RealtimeEngine._writable

    def observe(self: RealtimeEngine, sample: DeliveryPoint, now: datetime, tick: float) -> bool:
        writable = original(self, sample, now, tick)
        if not writable and sample.sample_id == "b" and self._retry_pending:
            paused.set()
        return writable

    monkeypatch.setattr(RealtimeEngine, "_writable", observe)
    entered = asyncio.Event()
    resume = asyncio.Event()
    recovered = asyncio.Event()

    class Writer(RecordingWriter):
        async def write_batch(self, samples: tuple[DeliveryPoint, ...]) -> BatchOutcome:
            self.batches.append(samples)
            if len(self.batches) == 1:
                entered.set()
                await resume.wait()
                return BatchOutcome((0,), (0,), error="TARGET_IO_UNSETTLED")
            recovered.set()
            return BatchOutcome((0,), (0,))

    writer = Writer()
    engine = _engine(writer, policy="on_change", absolute_threshold=5.0, period_ms=20)
    assert engine.offer(_sample("a", point="a", when=base, value=10.0))
    assert engine.offer(_sample("b", point="b", when=base))
    await engine.start()
    try:
        await asyncio.wait_for(entered.wait(), timeout=1)
        utc_clock.current = base - timedelta(seconds=3)
        resume.set()
        await asyncio.wait_for(paused.wait(), timeout=1)
        assert engine.delivered_total == 1
        assert engine._retry_pending and len(engine._latest) == 2
        assert len(writer.batches) == 1 and engine.dropped_total == 0
        utc_clock.current = base + timedelta(milliseconds=100)
        await asyncio.wait_for(recovered.wait(), timeout=1)
        assert engine.offer(_sample("c", point="a", when=utc_clock.current, value=11.0))
        assert not engine._wakeup.is_set()
        assert [[s.sample_id for s in b] for b in writer.batches] == [["a", "b"], ["b"]]
        assert engine.delivered_total == 2 and not engine._retry_pending
    finally:
        resume.set()
        await engine.stop()


async def test_second_batch_rechecks_expiry_and_replacement(utc_clock: _Clock) -> None:
    """首批在途时，第 501 点到期、第 502 点被覆盖，旧值均不得出站。"""
    base = utc_clock.current
    delivered = asyncio.Event()

    class Writer(RecordingWriter):
        async def write_batch(self, samples: tuple[DeliveryPoint, ...]) -> BatchOutcome:
            result = await super().write_batch(samples)
            if len(self.batches) == 1:
                utc_clock.current += timedelta(seconds=1)
                assert engine.offer(_sample("new", point="z2", when=utc_clock.current))
            else:
                delivered.set()
            return result

    writer = Writer()
    engine = _engine(writer, policy="on_change")
    for index in range(500):
        assert engine.offer(_sample(str(index), point=f"p{index}", when=base))
    assert engine.offer(_sample("expired", point="z1", staleness=1000, when=base))
    assert engine.offer(_sample("old", point="z2", when=base))
    await engine.start()
    try:
        await asyncio.wait_for(delivered.wait(), timeout=1)
        assert [len(batch) for batch in writer.batches] == [500, 1]
        assert writer.batches[-1][0].sample_id == "new"
        assert engine.dropped_total == 2 and engine.delivered_total == 501
    finally:
        await engine.stop()


@pytest.mark.parametrize("first", ["success", "error", "skip", "partial"])
async def test_replaced_inflight_samples_settle_once(first: str) -> None:
    done = asyncio.Event()

    class ReplacingWriter(RecordingWriter):
        async def write_batch(self, samples: tuple[DeliveryPoint, ...]) -> BatchOutcome:
            if samples[0].sample_id.startswith("old"):
                for point in ("a", "b"):
                    assert engine.offer(_sample("mid-" + point, point=point))
                    assert engine.offer(_sample("new-" + point, point=point))
                if first == "error":
                    raise RuntimeError("unavailable")
                if first == "skip":
                    return BatchOutcome((), (0, 1))
                if first == "partial":
                    return BatchOutcome((0,), (0,))
            else:
                done.set()
            return await super().write_batch(samples)

    engine = _engine(ReplacingWriter(), source_interval_ms=30)
    for point in ("a", "b"):
        assert engine.offer(_sample("old-" + point, point=point))
    await engine.start()
    try:
        await asyncio.wait_for(done.wait(), 2)
    finally:
        await engine.stop()
    expected = {"success": 4, "error": 2, "skip": 2, "partial": 3}[first]
    assert engine.delivered_total == expected
    assert engine.dropped_total == 6 - expected
