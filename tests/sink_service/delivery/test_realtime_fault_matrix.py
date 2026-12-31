"""P1 fault matrix for the Sink realtime delivery chain (Redis / G1 outlets).

The original P1 symptom was "Redis and G1 realtime outlets stop updating while
the Kafka Reliable chain keeps running; only a Sink restart recovers".  Its root
cause was an unbounded native write inside the single serial output owner: a
hung target write stalled ``RealtimeEngine._run`` forever and nothing reported
the dead scheduler.  These tests pin the closing behaviours against the
production ``RealtimeEngine`` and ``_SerializedTarget`` with hand-written fake
writers only at the ``BatchWriter`` port boundary:

1.  hung / slow writer: bounded quarantine, scheduler keeps cycling
2.  (adapter-level Redis faults live in ``test_realtime_outlet_faults.py``)
5.  cancellation settles honestly: native I/O ownership is retained
6.  one failing outlet never stalls the healthy outlets
7.  TTL freshness: expired samples are dropped and counted, fresh ones cached
8.  scheduler termination is reported through ``last_error`` / ``delivery_state``
9.  stop releases the scheduler task, start restarts it without leaks
10. sustained offers keep confirming across ticks
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Literal

import pytest

from sink_service.application import realtime
from sink_service.application.delivery_point import DeliveryPoint
from sink_service.application.realtime import RealtimeEngine
from sink_service.domain.value_objects.outcome import BatchOutcome
from sink_service.infrastructure.realtime_runtime import CurrentSinkRealtime, _SerializedTarget
from tests.sink_service.modbus.modbus_dto import field, modbus_sink_source

pytestmark = [pytest.mark.unit, pytest.mark.reliability, pytest.mark.fault_injection]

FARM = "farm-a"
COLLECTOR = "collector-1"


def _sample(
    sample_id: str,
    *,
    value: float = 1.0,
    device: str = "WT001",
    point: str = "active_power",
    task: str = "task-1",
    when: datetime | None = None,
    staleness: int | None = 5000,
    quality: str = "good",
) -> DeliveryPoint:
    now = datetime.now(UTC)
    return DeliveryPoint(
        wind_farm_id=FARM,
        collector_id=COLLECTOR,
        task_id=task,
        device_type="wind_turbine",
        device_id=device,
        point_table_id="point_table_wtg_sim",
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


def _engine(writer: object, **overrides: object) -> RealtimeEngine:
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
        "absolute_threshold": 0.0,
        "relative_threshold": 0.0,
    }
    params.update(overrides)
    return RealtimeEngine(**params)  # type: ignore[arg-type]


class RecordingWriter:
    def __init__(self) -> None:
        self.batches: list[tuple[DeliveryPoint, ...]] = []

    async def open(self) -> None:
        pass

    async def close(self) -> None:
        pass

    async def write_batch(self, samples: tuple[DeliveryPoint, ...]) -> BatchOutcome:
        self.batches.append(samples)
        n = len(samples)
        return BatchOutcome(
            delivered=tuple(range(n)),
            settled=tuple(range(n)),
            successful_attempts=1,
            successful_latencies_ms=(1.0,),
        )


class HangingWriter:
    """Native write blocks until released; optionally settles with a failure."""

    def __init__(self) -> None:
        self.calls = 0
        self.closed = False
        self.settle_error = ""
        self.entered = asyncio.Event()
        self.release = asyncio.Event()

    async def open(self) -> None:
        pass

    async def close(self) -> None:
        self.closed = True

    async def write_batch(self, samples: tuple[DeliveryPoint, ...]) -> BatchOutcome:
        self.calls += 1
        self.entered.set()
        await self.release.wait()
        if self.settle_error:
            raise ConnectionError(self.settle_error)
        n = len(samples)
        return BatchOutcome(
            delivered=tuple(range(n)),
            settled=tuple(range(n)),
            successful_attempts=1,
            successful_latencies_ms=(1.0,),
        )


class SlowWriter:
    """Each write completes after ``delay`` but never overlaps another write."""

    def __init__(self, delay: float) -> None:
        self.delay = delay
        self.active = 0
        self.max_active = 0
        self.batches: list[tuple[DeliveryPoint, ...]] = []

    async def open(self) -> None:
        pass

    async def close(self) -> None:
        pass

    async def write_batch(self, samples: tuple[DeliveryPoint, ...]) -> BatchOutcome:
        self.active += 1
        self.max_active = max(self.max_active, self.active)
        await asyncio.sleep(self.delay)
        self.active -= 1
        self.batches.append(samples)
        n = len(samples)
        return BatchOutcome(
            delivered=tuple(range(n)),
            settled=tuple(range(n)),
            successful_attempts=1,
            successful_latencies_ms=(1.0,),
        )


class CountingTarget:
    """Counts engine-side target calls to prove the scheduler keeps cycling."""

    def __init__(self, inner: _SerializedTarget) -> None:
        self.inner = inner
        self.sample_ids: list[str] = []

    @property
    def calls(self) -> int:
        return len(self.sample_ids)

    async def write_batch(self, samples: tuple[DeliveryPoint, ...]) -> BatchOutcome:
        assert len(samples) == 1
        self.sample_ids.append(samples[0].sample_id)
        return await self.inner.write_batch(samples)


async def _wait_for_batches(writer: RecordingWriter, count: int) -> None:
    deadline = asyncio.get_running_loop().time() + 2.0
    while len(writer.batches) < count:
        if asyncio.get_running_loop().time() > deadline:
            raise AssertionError("timed out waiting for scheduled output batch")
        await asyncio.sleep(0.002)


async def _wait_until(condition: object, *, timeout: float = 2.0) -> None:
    deadline = asyncio.get_running_loop().time() + timeout
    while not bool(condition()):  # type: ignore[operator]
        if asyncio.get_running_loop().time() > deadline:
            raise AssertionError("timed out waiting for engine state")
        await asyncio.sleep(0.005)


# --- Scenario 1: hung and slow writers -------------------------------------


async def test_hung_native_write_is_quarantined_and_other_outlet_keeps_delivering(
    sample_utc: Callable[[], datetime],
) -> None:
    """A hung target write is bounded by the target budget, never blocks forever.

    Regression for the P1 root cause: pre-fix the engine awaited the native
    write without a bound, so Redis and G1 both stalled until a Sink restart.
    """
    await _exercise_hung_write(sample_utc)


async def test_hung_native_write_forward_step_requires_fresh_retry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """强制前跳跨过原样本寿命，必须清退旧值且仅确认替代值。"""
    offset = timedelta()
    base = datetime.now(UTC)
    loop = asyncio.get_running_loop()
    origin = loop.time()

    class Clock:
        @staticmethod
        def now(tz: object = UTC) -> datetime:
            assert tz is UTC
            return base + timedelta(seconds=loop.time() - origin) + offset

    def jump() -> None:
        nonlocal offset
        offset = timedelta(seconds=4)

    monkeypatch.setattr(realtime, "datetime", Clock)
    await _exercise_hung_write(Clock.now, jump)


async def _exercise_hung_write(
    sample_utc: Callable[[], datetime], jump: Callable[[], None] | None = None
) -> None:
    hung = HangingWriter()
    target = _SerializedTarget(hung, timeout_ms=100)  # budget = 2.0 s floor
    counting = CountingTarget(target)
    engine = _engine(counting, policy="on_change", period_ms=30)

    healthy_writer = RecordingWriter()
    healthy = _engine(healthy_writer, policy="on_change", period_ms=30)

    try:
        await engine.start()
        await healthy.start()
        tick = asyncio.get_running_loop().time()
        start = sample_utc()
        assert engine.offer(_sample("s1", when=start, point="p1", value=1.0))
        await asyncio.wait_for(hung.entered.wait(), timeout=2.0)

        # While the native write hangs, the other outlet keeps confirming.
        assert healthy.offer(_sample("h1", when=sample_utc(), point="p1", value=2.0))
        await _wait_for_batches(healthy_writer, 1)
        assert healthy.delivered_total == 1

        # 在原生 I/O 仍挂起时连续交付，不以首个成功样本代替整个窗口。
        for number in (2, 3):
            await asyncio.sleep(0.25)
            assert not hung.release.is_set() and hung.calls == 1
            assert healthy.offer(
                _sample(f"h{number}", when=sample_utc(), point=f"p{number}", value=float(number))
            )
            await _wait_until(lambda expected=number: healthy.delivered_total == expected)

        if jump is not None:
            jump()

        # The budget elapses: the write is quarantined as UNKNOWN, not awaited
        # forever, and the scheduler keeps cycling (target calls keep growing).
        await _wait_until(lambda: engine.last_error == "TARGET_IO_UNSETTLED", timeout=4.0)
        assert engine.running is True
        assert engine.delivered_total == 0
        assert hung.calls == 1  # UNKNOWN I/O: never a second native write
        cycles_when_quarantined = counting.calls
        # 调度周期受事件循环负载影响，等待实际的下一次尝试。
        try:
            await _wait_until(
                lambda: counting.calls > cycles_when_quarantined or engine.dropped_total > 0
            )
            expired = engine.dropped_total > 0
            if jump is not None:
                assert expired
            expected_id = "s1"
            if expired:
                # 只接受已跨过 TTL 的时钟台阶。调度停顿、提前丢弃均应失败。
                elapsed = asyncio.get_running_loop().time() - tick
                assert elapsed < 5 <= (sample_utc() - start).total_seconds()
                assert engine.dropped_total == 1 and not engine._latest
                assert not engine._retry_pending and engine.delivered_total == 0
                expected_id = "replacement"
                assert engine.offer(_sample(expected_id, when=sample_utc(), point="p1", value=2.0))
                # 新值首次尝试后还必须发生周期重试，不能仅凭 offer 唤醒通过。
                await _wait_until(lambda: counting.calls >= cycles_when_quarantined + 2)
            assert counting.calls > cycles_when_quarantined
        except AssertionError as exc:
            raise AssertionError(
                f"retry stalled: calls={counting.calls}, native={hung.calls}, "
                f"pending={engine._retry_pending}, cached={len(engine._latest)}, "
                f"dropped={engine.dropped_total}, running={engine.running}, "
                f"error={engine.last_error}, "
                f"loop_elapsed={asyncio.get_running_loop().time() - tick}, "
                f"utc_elapsed={(sample_utc() - start).total_seconds()}"
            ) from exc
        assert engine.running and engine.last_error == "TARGET_IO_UNSETTLED"
        assert hung.calls == 1

        assert healthy.offer(_sample("h4", when=sample_utc(), point="p4", value=4.0))
        await _wait_until(lambda: healthy.delivered_total == 4)
        assert [batch[0].sample_id for batch in healthy_writer.batches] == ["h1", "h2", "h3", "h4"]
        assert hung.calls == 1 and engine.delivered_total == 0

        # Settle the quarantined write: its outcome is discarded (it was never
        # confirmed), the retry re-sends the sample and settles exactly once.
        hung.release.set()
        await _wait_until(lambda: engine.delivered_total == 1)
        assert hung.calls == 2
        assert engine.write_success_total == 1
        assert engine.dropped_total == int(expired)
        if jump is not None:
            assert counting.sample_ids.count("s1") == 1
        assert counting.sample_ids[-2:] == [expected_id, expected_id]
        assert engine.failed_total == 0
        assert engine.last_error == ""
        evidence = engine.confirmed_samples
        assert [(item["device_id"], item["point_id"], item["sample_id"]) for item in evidence] == [
            ("WT001", "p1", expected_id)
        ]
    finally:
        hung.release.set()
        try:
            await asyncio.gather(engine.stop(), healthy.stop())
        finally:
            await target.close()


async def test_slow_writer_delays_its_own_cycles_but_settles_every_sample_once() -> None:
    """A writer slower than the output period stays serial and settles once."""
    writer = SlowWriter(delay=0.1)
    engine = _engine(writer, policy="on_change", period_ms=20)
    await engine.start()
    try:
        for index in range(3):
            assert engine.offer(_sample(f"slow-{index}", point=f"p{index}", value=float(index)))
            await asyncio.sleep(0.03)
        await _wait_until(lambda: engine.delivered_total == 3)
        assert writer.max_active == 1  # one serial output owner, no overlap
        assert engine.dropped_total == 0
        assert engine.failed_total == 0
        assert engine.last_error == ""
        keys = {(item["device_id"], item["point_id"]) for item in engine.confirmed_samples}
        assert keys == {("WT001", f"p{index}") for index in range(3)}
    finally:
        await engine.stop()


# --- Scenario 5: native I/O cancellation and actual settlement -------------


async def test_cancelled_target_write_retains_native_io_ownership() -> None:
    """Cancellation is not a negative ACK: the in-flight write stays owned."""
    hung = HangingWriter()
    target = _SerializedTarget(hung, timeout_ms=100)
    try:
        call = asyncio.create_task(target.write_batch((_sample("c1", point="p1"),)))
        await hung.entered.wait()
        call.cancel()
        with pytest.raises(asyncio.CancelledError):
            await call
        # The shielded native operation survives its awaiting caller.
        assert target._unsettled is not None
        assert not target._unsettled.done()

        # No follow-up write may be issued while the outcome is UNKNOWN.
        blocked = await target.write_batch((_sample("c2", point="p2"),))
        assert blocked.delivered == ()
        assert blocked.settled == ()
        assert blocked.error == "TARGET_IO_UNSETTLED"
        assert hung.calls == 1

        # Once the native write settles, ownership is drained and new writes flow.
        hung.release.set()
        await _wait_until(lambda: target._unsettled is not None and target._unsettled.done())
        outcome = await target.write_batch((_sample("c3", point="p3"),))
        assert outcome.delivered == (0,)
        assert hung.calls == 2
    finally:
        hung.release.set()
        await target.close()


async def test_close_waits_for_in_flight_native_write_and_survives_its_failure() -> None:
    """close() settles pending native I/O first and tolerates a settled failure."""
    hung = HangingWriter()
    hung.settle_error = "native write failed"
    target = _SerializedTarget(hung, timeout_ms=100)
    try:
        call = asyncio.create_task(target.write_batch((_sample("c1", point="p1"),)))
        await hung.entered.wait()
        call.cancel()
        await asyncio.gather(call, return_exceptions=True)

        closing = asyncio.create_task(target.close())
        await asyncio.sleep(0.05)
        assert not closing.done()  # close is waiting for the unsettled native write
        assert not hung.closed  # native resources are not released early

        hung.release.set()  # the pending write settles with a failure
        await closing  # a settled failure still closes cleanly
        assert hung.closed
    finally:
        hung.release.set()
        if not hung.closed:
            await target.close()


@pytest.mark.timeout_semantics
async def test_close_refuses_to_release_a_quarantined_native_session() -> None:
    """While the native write never settles, close() must fail rather than lie."""
    hung = HangingWriter()
    target = _SerializedTarget(hung, timeout_ms=100)  # budget = 2.0 s floor
    try:
        call = asyncio.create_task(target.write_batch((_sample("c1", point="p1"),)))
        await hung.entered.wait()
        call.cancel()
        await asyncio.gather(call, return_exceptions=True)

        with pytest.raises(TimeoutError):
            await target.close()  # budget elapses: quarantine still owns the session
        assert not hung.closed

        hung.release.set()
        await _wait_until(lambda: target._unsettled is not None and target._unsettled.done())
        await target.close()
        assert hung.closed
    finally:
        hung.release.set()
        if not hung.closed:
            with pytest.raises(TimeoutError):
                await target.close()


async def test_cancelled_scheduler_reports_itself_and_keeps_counters_consistent() -> None:
    """A cancelled scheduler is reported and never fabricates confirmations."""
    hung = HangingWriter()
    target = _SerializedTarget(hung, timeout_ms=100)
    engine = _engine(target, policy="periodic", period_ms=20)
    await engine.start()
    try:
        assert engine.offer(_sample("cancel-1", point="p1"))
        await hung.entered.wait()
        assert engine._task is not None
        engine._task.cancel()  # external cancellation of the scheduler task
        await asyncio.gather(engine._task, return_exceptions=True)
        await asyncio.sleep(0)

        assert engine.running is False
        assert engine.last_error == "Realtime scheduler was cancelled unexpectedly"
        # The native write is still owned; nothing was confirmed or dropped.
        assert target._unsettled is not None
        assert engine.delivered_total == 0
        assert engine.dropped_total == 0
        assert engine.confirmed_samples == ()
    finally:
        await engine.stop()
        hung.release.set()
        await target.close()


# --- Scenario 6: single-outlet failure isolation ---------------------------


class RaisingWriter:
    """Redis-connect-refused style writer: the write itself raises."""

    def __init__(self) -> None:
        self.closed = False

    async def open(self) -> None:
        pass

    async def close(self) -> None:
        self.closed = True

    async def write_batch(self, samples: tuple[DeliveryPoint, ...]) -> BatchOutcome:
        raise ConnectionError("redis is gone")


class FailClosedWriter:
    """Gateway-lease-unavailable style writer: settled nothing, error outcome."""

    def __init__(self) -> None:
        self.closed = False

    async def open(self) -> None:
        pass

    async def close(self) -> None:
        self.closed = True

    async def write_batch(self, samples: tuple[DeliveryPoint, ...]) -> BatchOutcome:
        return BatchOutcome((), (), "GATEWAY_LEASE_UNAVAILABLE")


async def test_failing_outlets_never_stall_the_healthy_outlets() -> None:
    """One raising outlet, one fail-closed outlet and one healthy outlet run
    concurrently: only the healthy one keeps confirming, and the failing
    schedulers stay alive with their own error evidence (no cross-contagion).
    """
    raising_target = _SerializedTarget(RaisingWriter(), timeout_ms=100)
    fail_closed_target = _SerializedTarget(FailClosedWriter(), timeout_ms=100)
    healthy_writer = RecordingWriter()
    raising = _engine(raising_target, policy="periodic", period_ms=20)
    fail_closed = _engine(fail_closed_target, policy="periodic", period_ms=20)
    healthy = _engine(healthy_writer, policy="periodic", period_ms=20)

    await raising.start()
    await fail_closed.start()
    await healthy.start()
    try:
        assert raising.offer(_sample("r1", point="p1", value=1.0))
        assert fail_closed.offer(_sample("g1", point="p1", value=2.0))
        assert healthy.offer(_sample("k1", point="p1", value=3.0))

        await _wait_until(lambda: raising.last_error != "")
        await _wait_until(lambda: fail_closed.last_error == "GATEWAY_LEASE_UNAVAILABLE")
        await _wait_until(lambda: healthy.delivered_total >= 1)

        observed = healthy.delivered_total
        await asyncio.sleep(0.2)  # several output cycles for every outlet
        assert healthy.delivered_total > observed
        assert healthy.last_error == ""
        assert healthy_writer.batches

        # The failing outlets are contained: their schedulers are still alive.
        assert raising.running is True
        assert fail_closed.running is True
        assert "redis is gone" in raising.last_error
        assert raising.delivered_total == 0
        assert fail_closed.delivered_total == 0
    finally:
        await raising.stop()
        await fail_closed.stop()
        await healthy.stop()
        await raising_target.close()
        await fail_closed_target.close()


# --- Scenario 7: realtime cache TTL and freshness --------------------------


@pytest.mark.time_order
async def test_expired_cached_sample_is_evicted_by_the_sweep_and_counted() -> None:
    """A sample that expires before the write cycle is dropped and accounted."""
    writer = RecordingWriter()
    engine = _engine(writer, policy="periodic", period_ms=150)
    await engine.start()
    try:
        # Fresh on arrival but with a 60 ms staleness budget; the first
        # scheduler sweep runs at ~150 ms and must evict it before any write.
        assert engine.offer(_sample("perish", point="p1", staleness=60))
        assert ("WT001", "p1") in engine._latest
        await _wait_until(lambda: engine._latest == {})
        assert writer.batches == []
        assert engine.dropped_total == 1
        assert engine.delivered_total == 0
        assert engine.confirmed_samples == ()
    finally:
        await engine.stop()


@pytest.mark.time_order
async def test_fresh_sample_enters_latest_and_engine_max_age_clamps_staleness() -> None:
    """Engine max_age clamps upstream staleness on both freshness and output."""
    writer = RecordingWriter()
    engine = _engine(writer, policy="periodic", period_ms=15, max_age_ms=200)
    await engine.start()
    try:
        clamped = _sample(
            "clamp",
            point="p1",
            staleness=5000,
            when=datetime.now(UTC) - timedelta(milliseconds=250),
        )
        assert engine.offer(clamped) is False  # min(5000, 200) = 200 ms already exceeded
        assert engine.dropped_total == 1
        assert engine._latest == {}

        fresh = _sample("fresh", point="p2", staleness=5000)
        assert engine.offer(fresh) is True
        assert ("WT001", "p2") in engine._latest
        await _wait_for_batches(writer, 1)
        # The engine clamps the wire staleness to its own max_age_ms budget.
        assert writer.batches[0][0].max_staleness_ms == 200
    finally:
        await engine.stop()


async def test_preserve_upstream_sample_keeps_original_staleness_on_the_wire() -> None:
    """preserve_upstream_sample disables the engine-side staleness clamp."""
    writer = RecordingWriter()
    engine = _engine(
        writer,
        policy="periodic",
        period_ms=15,
        max_age_ms=200,
        preserve_upstream_sample=True,
    )
    await engine.start()
    try:
        assert engine.offer(_sample("keep", point="p1", staleness=5000))
        await _wait_for_batches(writer, 1)
        assert writer.batches[0][0].max_staleness_ms == 5000
    finally:
        await engine.stop()


# --- Scenario 8: scheduler termination state reporting ---------------------


async def test_on_task_finished_reports_failed_cancelled_and_unexpected_exits() -> None:
    engine = _engine(RecordingWriter())

    async def _task(failure: Exception | None, *, cancelled: bool = False) -> asyncio.Task[None]:
        async def body() -> None:
            if cancelled:
                raise asyncio.CancelledError
            if failure is not None:
                raise failure

        task = asyncio.create_task(body())
        await asyncio.gather(task, return_exceptions=True)
        return task

    failed = await _task(RuntimeError("writer exploded"))
    engine._on_task_finished(failed)
    assert engine.last_error == "Realtime scheduler terminated: writer exploded"

    cancelled = await _task(None, cancelled=True)
    engine._on_task_finished(cancelled)
    assert engine.last_error == "Realtime scheduler was cancelled unexpectedly"

    quiet = await _task(None)
    engine._on_task_finished(quiet)
    assert engine.last_error == "Realtime scheduler exited without STOP"

    # A clean exit after STOP is not an error at all.
    engine._stop.set()
    engine.last_error = ""
    engine._on_task_finished(quiet)
    assert engine.last_error == ""


class InvalidLatencyWriter:
    """Contract-violating adapter: a negative latency reaches the scheduler."""

    def __init__(self) -> None:
        self.healthy = False

    async def open(self) -> None:
        pass

    async def close(self) -> None:
        pass

    async def write_batch(self, samples: tuple[DeliveryPoint, ...]) -> BatchOutcome:
        n = len(samples)
        if not self.healthy:
            return BatchOutcome(
                delivered=tuple(range(n)),
                settled=tuple(range(n)),
                successful_attempts=1,
                successful_latencies_ms=(-1.0,),
            )
        return BatchOutcome(
            delivered=tuple(range(n)),
            settled=tuple(range(n)),
            successful_attempts=1,
            successful_latencies_ms=(1.0,),
        )


class _ExplodingLatency:
    """Iterating these latencies raises a non-recoverable scheduler fault."""

    def __iter__(self):
        raise RuntimeError("latency source exploded")


class ExplodingLatencyWriter:
    """Adapter outcome carrying an iterator that escapes observability guards."""

    def __init__(self) -> None:
        self.healthy = False

    async def open(self) -> None:
        pass

    async def close(self) -> None:
        pass

    async def write_batch(self, samples: tuple[DeliveryPoint, ...]) -> BatchOutcome:
        n = len(samples)
        if not self.healthy:
            return BatchOutcome(
                delivered=tuple(range(n)),
                settled=tuple(range(n)),
                successful_attempts=1,
                successful_latencies_ms=_ExplodingLatency(),  # type: ignore[arg-type]
            )
        return BatchOutcome(
            delivered=tuple(range(n)),
            settled=tuple(range(n)),
            successful_attempts=1,
            successful_latencies_ms=(1.0,),
        )


async def test_invalid_latency_does_not_kill_scheduler_or_touch_confirmed_writes() -> None:
    """P2: a bad observability latency must never kill the realtime task.

    Transfers already settled stay confirmed; the scheduler keeps cycling and
    the diagnostic is surfaced via last_error instead of a dead output loop.
    """
    writer = InvalidLatencyWriter()
    engine = _engine(writer, policy="periodic", period_ms=15)
    await engine.start()
    try:
        assert engine.offer(_sample("stable", point="p0"))
        await _wait_until(lambda: engine.delivered_total >= 1)
        settled_before = engine.delivered_total
        # Distinct points avoid snapshot coalescing so each batch settles.
        for index in range(5):
            assert engine.offer(_sample(f"bad-{index}", point=f"p{index + 1}"))
        await _wait_until(lambda: engine.delivered_total >= 6)
        assert engine.running is True
        assert engine.last_error.startswith("INVALID_TARGET_LATENCY")
        # Settled confirmations keep advancing and none of them are rewound.
        assert engine.delivered_total >= settled_before + 5
        assert engine.dropped_total == 0
    finally:
        await engine.stop()


async def test_scheduler_death_is_reported_and_operator_can_restart_the_loop() -> None:
    """An unexpected scheduler exit must be loud (last_error) and recoverable.

    The P1 symptom was a silently dead output loop visible only as "nothing
    updates"; now the death is reported and stop/start brings the loop back.
    """
    writer = ExplodingLatencyWriter()
    engine = _engine(writer, policy="periodic", period_ms=15)
    await engine.start()
    try:
        assert engine.offer(_sample("doomed", point="p1"))
        await _wait_until(lambda: not engine.running)
        assert engine.last_error.startswith("Realtime scheduler terminated:")
        assert "latency source exploded" in engine.last_error

        # Operator recovery: explicit stop() then start() — no Sink restart.
        await engine.stop()
        writer.healthy = True
        await engine.start()
        assert engine.running is True
        assert engine.offer(_sample("revived", point="p2"))
        await _wait_until(lambda: engine.delivered_total >= 1)
    finally:
        await engine.stop()


async def test_dead_delivery_reports_failed_and_never_appears_active() -> None:
    """CurrentSinkRealtime maps a dead scheduler to FAILED, not to RUNNING."""
    source = modbus_sink_source(port=6379, target_type="redis")
    parameters = source.config.sink.targets[0].target_parameters
    del parameters[:]
    parameters.extend(
        [
            field("key_prefix", "test:prefix"),
            field("write_timeout_ms", 1000),
            # inst_sink_ext_redis.db_index NOT NULL DEFAULT 0（Configuration 设计 §15 DDL）
            field("db_index", 0),
        ]
    )
    for table in source.config.sink.point_tables:
        for point in table.points:
            point.raw_dtype = point.dtype = "float64"
    runtime = CurrentSinkRealtime(source)
    engine = runtime._engines["delivery-0"]

    # Never activated: reported as STOPPED, never as a live delivery.
    assert runtime.delivery_state("delivery-0") == "STOPPED"
    assert runtime.status.delivery_ids == ()

    # Activated but with no living scheduler task: FAILED with evidence.
    runtime._active_deliveries.add("delivery-0")
    assert engine.running is False
    assert runtime.delivery_state("delivery-0") == "FAILED"
    assert runtime.status.delivery_ids == ()

    async def boom() -> None:
        raise RuntimeError("writer exploded")

    task = asyncio.create_task(boom())
    await asyncio.gather(task, return_exceptions=True)
    engine._on_task_finished(task)
    assert runtime.delivery_error("delivery-0") == "Realtime scheduler terminated: writer exploded"


# --- Scenario 9: stop, restart and resource release ------------------------


async def test_stop_releases_the_scheduler_task_and_start_restarts_without_leaks() -> None:
    baseline = asyncio.all_tasks()
    writer = RecordingWriter()
    engine = _engine(writer, policy="periodic", period_ms=15)
    try:
        await engine.start()
        assert engine.offer(_sample("first", point="p1"))
        await _wait_for_batches(writer, 1)
        first_task = engine._task
        assert first_task is not None

        await engine.stop()
        assert engine._task is None
        assert first_task.done()
        assert engine.running is False
        # Admission is closed after STOP; an offer is not silently counted.
        received = engine.received_total
        assert engine.offer(_sample("after-stop", point="p2")) is False
        assert engine.received_total == received
        await engine.stop()  # idempotent

        await engine.start()  # restart without restarting the Sink process
        assert engine.running is True
        assert engine._task is not first_task
        assert engine.offer(_sample("second", point="p2"))
        await _wait_until(lambda: engine.delivered_total >= 2)
        await engine.stop()
        assert engine._task is None
        assert asyncio.all_tasks() == baseline  # no leaked scheduler tasks
    finally:
        await engine.stop()


@pytest.mark.deadline
async def test_stop_completes_within_the_target_budget_while_native_write_hangs() -> None:
    """STOP is bounded by the target write budget even during a hung write."""
    hung = HangingWriter()
    target = _SerializedTarget(hung, timeout_ms=100)  # budget = 2.0 s floor
    engine = _engine(target, policy="periodic", period_ms=20)
    await engine.start()
    try:
        assert engine.offer(_sample("hang-stop", point="p1"))
        await asyncio.wait_for(hung.entered.wait(), timeout=2.0)
        loop = asyncio.get_running_loop()
        started = loop.time()
        await engine.stop()  # returns after the budget quarantines the write
        elapsed = loop.time() - started
        assert elapsed < 3.5  # bounded by the budget, not an eternal wait
        assert engine._task is None
    finally:
        hung.release.set()
        await engine.stop()
        await target.close()


# --- Scenario 10: sustained real updates keep confirming -------------------


async def test_sustained_offers_keep_confirming_across_ticks() -> None:
    writer = RecordingWriter()
    engine = _engine(writer, policy="periodic", period_ms=20)
    await engine.start()
    try:
        checkpoints: list[int] = []
        for wave in range(5):
            for index in range(20):
                assert engine.offer(
                    _sample(f"w{wave}-p{index:02d}", point=f"p{index:02d}", value=float(index))
                )
            await asyncio.sleep(0.12)
            checkpoints.append(engine.delivered_total)
        # Confirmation advances on every observation window without stalling.
        assert all(
            newer > older for older, newer in zip((0, *checkpoints[:-1]), checkpoints, strict=True)
        )
        assert engine.dropped_total == 0
        assert engine.last_error == ""
        evidence = engine.confirmed_samples
        # One latest confirmed sample per (device, point): the 20 point keys.
        assert len(evidence) == 20
        confirmed_ids = {item["sample_id"] for item in evidence}
        # The newest wave is what the outlets have actually confirmed.
        assert confirmed_ids == {f"w4-p{index:02d}" for index in range(20)}
    finally:
        await engine.stop()


async def test_scheduler_records_failure_before_done_callbacks() -> None:
    """直接等待调度协程，验证错误可见性不依赖完成回调的执行顺序。"""
    engine = _engine(ExplodingLatencyWriter(), policy="periodic", period_ms=15)
    assert engine.offer(_sample("doomed", point="p1"))
    with pytest.raises(RuntimeError, match="latency source exploded"):
        await asyncio.wait_for(engine._run(), timeout=2)
    assert engine.last_error.startswith("Realtime scheduler terminated:")
    assert "latency source exploded" in engine.last_error


async def test_expired_hung_write_never_retries_stale_data_or_loses_replacement() -> None:
    """真实时钟下让首样本在隔离前过期，待结算期间只能重试新值。"""
    hung = HangingWriter()
    target = _SerializedTarget(hung, timeout_ms=100)
    counting = CountingTarget(target)
    engine = _engine(counting, policy="on_change", period_ms=30)
    await engine.start()
    try:
        assert engine.offer(_sample("expired", staleness=1000))
        await asyncio.wait_for(hung.entered.wait(), timeout=2)
        await _wait_until(lambda: engine.last_error == "TARGET_IO_UNSETTLED", timeout=4)
        await _wait_until(lambda: engine.dropped_total == 1)
        assert not engine._latest and not engine._retry_pending
        assert engine.running and counting.calls == hung.calls == 1
        assert engine.offer(_sample("fresh", value=2.0))
        await _wait_until(lambda: counting.calls >= 3)
        assert hung.calls == 1 and engine.delivered_total == 0
        hung.release.set()
        await _wait_until(lambda: engine.delivered_total == 1)
        assert hung.calls == 2 and engine.write_success_total == 1
        assert engine.dropped_total == 1 and not engine.last_error
        assert [item["sample_id"] for item in engine.confirmed_samples] == ["fresh"]
    finally:
        hung.release.set()
        try:
            await engine.stop()
        finally:
            await target.close()


async def test_realtime_stop_discards_unsent_before_restart() -> None:
    writer = RecordingWriter()
    engine = _engine(writer)
    await engine.start()
    assert engine.offer(_sample("old"))
    await engine.stop()
    assert engine.dropped_total == 1
    assert not engine.offer(_sample("stopped"))
    await engine.start()
    try:
        assert engine.offer(_sample("new", point="second"))
        await _wait_until(lambda: bool(writer.batches))
        assert {p.sample_id for batch in writer.batches for p in batch} == {"new"}
    finally:
        await engine.stop()
    await engine.stop()
    evidence = engine.confirmed_samples
    assert [row["sample_id"] for row in evidence] == ["new"]
    evidence[0]["sample_id"] = "altered"
    assert engine.confirmed_samples[0]["sample_id"] == "new"
    await engine.start()
    try:
        assert engine.confirmed_samples == ()
    finally:
        await engine.stop()


async def test_overwritten_tail_gets_a_turn_without_writing_stale_samples(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """每次首批写入时刷新三点，原尾点只能以新身份进入后续批次。"""
    monkeypatch.setattr(realtime, "_BATCH_SIZE", 2)

    class RefreshingWriter(RecordingWriter):
        async def write_batch(self, samples: tuple[DeliveryPoint, ...]) -> BatchOutcome:
            result = await super().write_batch(samples)
            refresh(len(self.batches))
            return result

    writer = RefreshingWriter()
    engine = _engine(writer)

    def refresh(version: int) -> None:
        for point in ("a", "b", "c"):
            assert engine.offer(_sample(f"{point}-{version}", point=point))

    await engine.start()
    try:
        refresh(0)
        await _wait_until(lambda: len(writer.batches) >= 3)
    finally:
        await engine.stop()
    assert [s.sample_id for s in writer.batches[0]] == ["a-0", "b-0"]
    assert "c-1" in {s.sample_id for s in writer.batches[1]}
    for version, batch in enumerate(writer.batches):
        assert all(s.sample_id == f"{s.point_id}-{version}" for s in batch)


async def test_ten_devices_refresh_during_each_real_batch() -> None:
    """持续刷新 700 点，任意连续两轮应覆盖全部设备的最新样本。"""

    class Writer(RecordingWriter):
        async def write_batch(self, samples: tuple[DeliveryPoint, ...]) -> BatchOutcome:
            result = await super().write_batch(samples)
            refresh(len(self.batches))
            return result

    writer = Writer()
    engine = _engine(writer)
    keys = [(f"WT{i:02}", str(j)) for i in range(1, 11) for j in range(70)]

    def refresh(index: int) -> None:
        for device, point in keys:
            assert engine.offer(_sample(f"{device}-{point}-{index}", device=device, point=point))

    await engine.start()
    try:
        refresh(0)
        await _wait_until(lambda: len(writer.batches) >= 6)
    finally:
        await engine.stop()
    for i, batch in enumerate(writer.batches):
        # 每次调度固定 700 个键，首批 500、尾批 200，不能重复填充。
        assert len(batch) == (500 if i % 2 == 0 else 200)
        assert len({(s.device_id, s.point_id) for s in batch}) == len(batch)
        assert all(s.sample_id == f"{s.device_id}-{s.point_id}-{i}" for s in batch)
        if i:
            assert {(s.device_id, s.point_id) for s in (*writer.batches[i - 1], *batch)} == set(
                keys
            )


async def test_redis_queue_selects_latest_after_target_becomes_available() -> None:
    """共享 Redis 出口等待期间，同点新值必须取代尚未提交的旧值。"""
    from sink_service.infrastructure.realtime_runtime import _ScopedRealtimeEngine

    class Recorder(RecordingWriter):
        entered = asyncio.Event()
        release = asyncio.Event()

        async def write_batch(self, samples: tuple[DeliveryPoint, ...]) -> BatchOutcome:
            if samples[0].sample_id == "blocker":
                self.entered.set()
                await self.release.wait()
            return await super().write_batch(samples)

    waiting = asyncio.Event()

    class ObservedLock(asyncio.Lock):
        async def acquire(self) -> Literal[True]:
            if self.locked():
                waiting.set()
            return await super().acquire()

    writer = Recorder()
    target = _SerializedTarget(writer, timeout_ms=500)
    target._lock = ObservedLock()
    engine = _ScopedRealtimeEngine(
        allowed={"WT001": frozenset({"active_power", "reactive_power"})},
        writer=target,
        wind_farm_id=FARM,
        collector_id=COLLECTOR,
        devices=frozenset(),
        points=frozenset(),
        policy="periodic",
        period_ms=100,
        source_interval_ms=100,
        forward_invalidations=True,
        max_points=100,
        max_age_ms=500,
        absolute_threshold=0,
        relative_threshold=0,
    )
    first = asyncio.create_task(target.write_batch((_sample("blocker", point="other"),)))
    await engine.start()
    try:
        await asyncio.wait_for(writer.entered.wait(), 1)
        assert engine.offer(_sample("old"))
        await asyncio.wait_for(waiting.wait(), 1)
        assert engine.offer(_sample("new"))
        assert engine.offer(_sample("other-axis", point="reactive_power"))
        writer.release.set()
        await _wait_for_batches(writer, 2)
        assert [s.sample_id for s in writer.batches[1]] == ["new", "other-axis"]
    finally:
        writer.release.set()
        await first
        await engine.stop()
