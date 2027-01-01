"""Reload hot-replacement of changed device plans (UC-02-S03).

These cases drive the real CollectorAcquisition.switch_task_state path that
applies device-group / point-group / PointTable changes during Reload. They
pin the invariants the frozen design requires: unchanged devices keep their
session and runtime intent, a replacement never overlaps the old session,
sample identity never mixes point tables, a failed stop rolls the whole plan
back, and every worker whose plan says START is actually running afterwards.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any, cast

import pytest

from collector.application.acquisition import (
    AcquisitionPlan,
    CollectorAcquisition,
    DevicePlan,
    DeviceWorker,
)
from core.application import (
    ConnectionHealth,
    ProtocolCapability,
    ProtocolPort,
    ProtocolSample,
)
from core.domain import Device, DeviceId, PointTable
from core.domain.point import Point
from core.domain.value_objects import ConnectionEndpoint, PointAccess, Protocol
from tests.support.units import RPM_UNIT

pytestmark = [pytest.mark.module, pytest.mark.mock_service]


class FakeDriver:
    def __init__(self) -> None:
        self.open = False
        self.connects = 0
        self.closes = 0
        self.reads = 0

    def capabilities(self) -> frozenset[ProtocolCapability]:
        return frozenset({ProtocolCapability.READ_MANY})

    async def connect(self) -> None:
        self.connects += 1
        self.open = True

    async def close(self) -> None:
        self.closes += 1
        self.open = False

    def is_open(self) -> bool:
        return self.open

    async def health(self) -> ConnectionHealth:
        return ConnectionHealth(True)

    async def read_many(self, point_ids: tuple[str, ...]) -> tuple[ProtocolSample, ...]:
        self.reads += 1
        return tuple(
            ProtocolSample(point_id=point, value=1, timestamp=datetime.now(UTC))
            for point in point_ids
        )


class SlowCloseDriver(FakeDriver):
    def __init__(self) -> None:
        super().__init__()
        self.close_started = asyncio.Event()
        self.release = asyncio.Event()

    async def close(self) -> None:
        self.closes += 1
        self.close_started.set()
        await self.release.wait()
        self.open = False


class RecordingPublisher:
    def __init__(self) -> None:
        self.batches: list[tuple[str, str, tuple[str, ...]]] = []

    def update_site(self, site_id: str) -> None:
        self.site_id = site_id

    async def start(self) -> None:
        return None

    async def stop(self) -> None:
        return None

    async def publish(
        self,
        device_id: str,
        samples: tuple[ProtocolSample, ...],
        *,
        device_type: str,
        point_table_id: str,
        task_id: str,
        device_config_id: str,
        sample_time: datetime,
        expected_point_ids: tuple[str, ...],
    ) -> None:
        self.batches.append((device_id, point_table_id, tuple(s.point_id for s in samples)))


def _table(point_ids: tuple[str, ...] = ("p1",), *, table_id: str = "pt_component") -> PointTable:
    return PointTable(
        point_table_id=table_id,
        protocol=Protocol(name="modbus"),
        points={
            name: Point(
                point_id=name,
                business_point_id=f"bp_{name}",
                source_unit=RPM_UNIT,
                access=PointAccess.READ,
            )
            for name in point_ids
        },
    )


def _device(name: str = "device_farm-a_1") -> Device:
    return Device(
        device_id=DeviceId(name),
        device_model_id="model_component",
        endpoint=ConnectionEndpoint(host="127.0.0.1", port=1502),
        device_group_ids=("group_farm-a",),
    )


def _plan(
    table: PointTable,
    device: Device,
    *,
    desired: str = "START",
    interval: float = 0.05,
    point_table_id: str | None = None,
) -> AcquisitionPlan:
    return AcquisitionPlan(
        "site",
        (
            DevicePlan(
                device,
                table,
                interval,
                desired,
                "poll",
                device_type="device_type_component",
                point_table_id=point_table_id or table.point_table_id,
                task_id="task-component",
                device_config_id="device_farm-a.0.0",
            ),
        ),
        0.5,
        0.5,
        0.05,
    )


async def _wait_until(predicate: object, *, timeout: float = 1.0) -> None:
    deadline = asyncio.get_running_loop().time() + timeout
    while not predicate():  # type: ignore[operator]
        if asyncio.get_running_loop().time() >= deadline:
            raise AssertionError("condition not met before deadline")
        await asyncio.sleep(0.01)


@pytest.mark.asyncio
async def test_unchanged_device_keeps_driver_and_task_intent() -> None:
    table = _table()
    device = _device()
    drivers: list[FakeDriver] = []

    def factory(_device: Device, _table: PointTable) -> ProtocolPort:
        driver = FakeDriver()
        drivers.append(driver)
        return cast(ProtocolPort, driver)

    publisher = RecordingPublisher()
    runtime = CollectorAcquisition(factory, cast(Any, publisher))  # type: ignore[name-defined]
    await runtime.start(_plan(table, device), revision="r1")
    try:
        key = (str(device.device_id), "task-component")
        original = runtime.workers[key]
        await _wait_until(lambda: bool(original.last_samples))
        await runtime.set_task_intent("task-component", "STOP", "0")
        await _wait_until(lambda: original.actual_state == "STOPPED")
        assert not original.last_samples
        before = drivers[0]

        await runtime.switch_task_state(_plan(table, device), revision="r2")

        assert runtime.workers[key] is original
        assert drivers[0] is before
        assert len(drivers) == 1
        # A reload must not resurrect a manually stopped Task.
        assert runtime.task_intent("task-component") == "STOP"
        assert runtime.workers[key].desired_state == "STOP"
        await runtime.set_task_intent("task-component", "START", "1")
        await _wait_until(lambda: bool(original.last_samples))
        assert before.connects == 2
    finally:
        await runtime.stop()


@pytest.mark.asyncio
async def test_point_table_change_replaces_session_without_mixing_identity() -> None:
    old_table = _table(("p1",), table_id="pt_old")
    new_table = _table(("p1", "p2"), table_id="pt_new")
    device = _device()
    drivers: list[FakeDriver] = []

    def factory(_device: Device, _table: PointTable) -> ProtocolPort:
        driver = FakeDriver()
        drivers.append(driver)
        return cast(ProtocolPort, driver)

    publisher = RecordingPublisher()
    runtime = CollectorAcquisition(factory, cast(Any, publisher))  # type: ignore[name-defined]
    await runtime.start(_plan(old_table, device), revision="r1")
    try:
        key = (str(device.device_id), "task-component")
        old_worker = runtime.workers[key]
        await _wait_until(lambda: drivers and drivers[0].connects == 1)
        await _wait_until(lambda: any(b[1] == "pt_old" for b in publisher.batches))

        await runtime.switch_task_state(
            _plan(new_table, device, point_table_id="pt_" + "b" * 64), revision="r2"
        )

        new_worker = runtime.workers[key]
        assert new_worker is not old_worker
        assert len(drivers) == 2
        # The old generation is fully closed before the replacement connects.
        assert drivers[0].closes >= 1
        await _wait_until(lambda: drivers[1].connects == 1)
        assert new_worker.plan.point_table_id == "pt_" + "b" * 64
        # Each generation publishes under its own creation-time identity.
        await _wait_until(lambda: any(b[1] == "pt_" + "b" * 64 for b in publisher.batches))
        identities = {identity for _, identity, _ in publisher.batches}
        assert identities == {"pt_old", "pt_" + "b" * 64}
        for _, identity, points in publisher.batches:
            assert (set(points) <= {"p1"}) if identity == "pt_old" else True
    finally:
        await runtime.stop()


@pytest.mark.asyncio
async def test_stale_stable_worker_is_restarted_after_reload() -> None:
    """A worker left stopped by a failed reload must not be left dead.

    switch_task_state classifies an unchanged plan as "stable" and only wakes
    the worker. If a previous attempt stopped that worker, waking it is not
    enough: its supervision loop is gone, so the device would silently stop
    sampling while the reload reports success.
    """
    table = _table()
    device = _device()
    drivers: list[FakeDriver] = []

    def factory(_device: Device, _table: PointTable) -> ProtocolPort:
        driver = FakeDriver()
        drivers.append(driver)
        return cast(ProtocolPort, driver)

    runtime = CollectorAcquisition(factory, cast(Any, RecordingPublisher()))  # type: ignore[name-defined]
    await runtime.start(_plan(table, device), revision="r1")
    try:
        key = (str(device.device_id), "task-component")
        worker = runtime.workers[key]
        await _wait_until(lambda: drivers and drivers[0].connects == 1)

        # Stand in for the aftermath of a failed reload: the worker was stopped
        # and its supervision loop is gone, but it is still the owner of record.
        await worker.stop()
        assert worker._monitor is None

        await runtime.switch_task_state(_plan(table, device), revision="r2")

        assert worker._monitor is not None
        await _wait_until(lambda: runtime.workers[key].actual_state == "RUNNING")
    finally:
        await runtime.stop()


@pytest.mark.asyncio
async def test_switch_reuses_an_inflight_stop_instead_of_doubling_it() -> None:
    """A reload must not orphan an unsettled stop of the generation it retires."""
    table = _table()
    first = _device("device_a")
    second = _device("device_b")
    drivers: dict[str, SlowCloseDriver] = {}

    def factory(candidate: Device, _table: PointTable) -> ProtocolPort:
        driver = SlowCloseDriver()
        drivers[str(candidate.device_id)] = driver
        return cast(ProtocolPort, driver)

    runtime = CollectorAcquisition(factory, cast(Any, RecordingPublisher()))  # type: ignore[name-defined]
    both = AcquisitionPlan(
        "site",
        (
            DevicePlan(
                first,
                table,
                0.05,
                "START",
                "poll",
                device_type="device_type_component",
                point_table_id=table.point_table_id,
                task_id="task-component",
                device_config_id="device_farm-a.0.0",
            ),
            DevicePlan(
                second,
                table,
                0.05,
                "START",
                "poll",
                device_type="device_type_component",
                point_table_id=table.point_table_id,
                task_id="task-component",
                device_config_id="device_farm-a.0.0",
            ),
        ),
        0.5,
        0.5,
        0.05,
        shutdown_timeout=0.2,
    )
    await runtime.start(both, revision="r1")
    try:
        key = ("device_a", "task-component")
        drivers["device_a"].release.set()
        drivers["device_b"].release.set()
        await _wait_until(lambda: all(d.connects == 1 for d in drivers.values()))

        # Start a stop of device_a that cannot settle while its I/O is held.
        drivers["device_a"].release.clear()
        inflight = asyncio.create_task(runtime.workers[key].stop())
        runtime._stopping[key] = inflight
        await drivers["device_a"].close_started.wait()

        # Retire device_a through a reload while that stop is still running.
        # The reload must adopt the in-flight stop rather than open a second
        # close on a session whose I/O has not settled.
        with pytest.raises(RuntimeError, match="unsettled"):
            await runtime.switch_task_state(
                AcquisitionPlan("site", both.devices[1:], 0.5, 0.5, 0.05, shutdown_timeout=0.1),
                revision="r2",
            )
        assert drivers["device_a"].closes == 1
        assert runtime._stopping[key] is inflight
    finally:
        drivers["device_a"].release.set()
        drivers["device_b"].release.set()
        await inflight
        await runtime.stop()


@pytest.mark.asyncio
async def test_failed_runtime_policy_rolls_back_the_acquisition_plan() -> None:
    """A failed coupled policy apply must leave the old plan and old drivers live.

    apply_runtime runs publisher and telemetry retuning inside the commit
    barrier. If it raises, the stopped generation must be restored and the
    replacement discarded so the reload reports failure against the old
    active configuration rather than a half-applied one.
    """
    table = _table()
    old_device = _device("device_a")
    new_device = _device("device_b")
    drivers: list[FakeDriver] = []

    def factory(candidate: Device, _table: PointTable) -> ProtocolPort:
        driver = FakeDriver()
        drivers.append(driver)
        return cast(ProtocolPort, driver)

    publisher = RecordingPublisher()
    runtime = CollectorAcquisition(factory, cast(Any, publisher))  # type: ignore[name-defined]
    await runtime.start(_plan(table, old_device), revision="r1")
    try:
        old_key = (str(old_device.device_id), "task-component")
        old_worker = runtime.workers[old_key]
        await _wait_until(lambda: bool(drivers) and drivers[0].connects == 1)

        def _boom() -> None:
            raise RuntimeError("telemetry policy rejected")

        with pytest.raises(RuntimeError, match="telemetry policy rejected"):
            await runtime.switch_task_state(
                _plan(table, new_device), revision="r2", apply_runtime=_boom
            )

        # The old generation is still the owner of record and still running.
        assert set(runtime.workers) == {old_key}
        assert runtime.workers[old_key] is old_worker
        assert old_worker._monitor is not None
        await _wait_until(lambda: old_worker.actual_state == "RUNNING")
    finally:
        await runtime.stop()


@pytest.mark.asyncio
async def test_interval_reload_changes_schedule_but_preserves_receipts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    slots: list[tuple[float, float]] = []
    open_slot = DeviceWorker._open_slot

    def track(scheduled: float, now: float, interval: float) -> tuple[float, int]:
        slot, skipped = open_slot(scheduled, now, interval)
        slots.append((slot, interval))
        return slot, skipped

    monkeypatch.setattr(DeviceWorker, "_open_slot", staticmethod(track))
    receipts: list[datetime] = []
    stamps: list[datetime] = []

    class Publisher(RecordingPublisher):
        async def publish(self, *args: Any, **kwargs: Any) -> None:
            receipts.append(min(item.receive_time for item in args[1]))
            stamps.append(kwargs["sample_time"])

    driver = FakeDriver()
    runtime = CollectorAcquisition(lambda *_: driver, Publisher())
    table, device = _table(), _device()
    await runtime.start(_plan(table, device), revision="r1")
    try:
        await _wait_until(lambda: len(stamps) >= 2)
        await runtime.switch_task_state(_plan(table, device, interval=0.03), revision="r2")
        count = len(stamps)
        await _wait_until(lambda: len(stamps) >= count + 5)
        assert driver.connects == 1
        assert stamps == receipts
        assert all(a < b for a, b in zip(stamps, stamps[1:], strict=False))
        assert slots[0][1] == 0.05
        for (before, interval), (after, _) in zip(slots[-4:-1], slots[-3:], strict=True):
            assert interval == 0.03
            steps = round((after - before) / interval)
            assert steps >= 1 and after - before == pytest.approx(steps * interval)
    finally:
        await runtime.stop()


@pytest.mark.parametrize("count", [100, 200])
def test_poll_phase_is_stable_across_order_stop_and_reentry(count: int) -> None:
    from dataclasses import replace

    from core.application.cadence import first_tick_delay

    base = _plan(_table(), _device(), interval=0.1)
    items = tuple(
        replace(base.devices[0], device=_device(f"device_farm-a_{i:03d}"), task_id=f"task-{i%3}")
        for i in range(count)
    )
    other = replace(base.devices[0], mode="subscribe", phase_ns=12000000)
    plan = replace(base, devices=items + (other,))
    expected = {item.device.device_id: item.phase_ns for item in plan.devices}
    assert plan.devices[-1].phase_ns is None
    stopped = replace(items[0], desired_state="STOP")
    reverse = replace(base, devices=(*reversed(items[1:]), stopped, other))
    assert {d.device.device_id: d.phase_ns for d in reverse.devices} == expected
    ordered = sorted(plan.devices[:-1], key=lambda d: (d.task_id, str(d.device.device_id)))
    for now in (0, 76000000, 1299876543):
        phases = [
            (
                now
                + round(
                    first_tick_delay(now, d.interval, sampling=True, offset_ns=d.phase_ns) * 1e9
                )
            )
            % 100000000
            for d in ordered
        ]
        assert sorted(phases) == list(range(0, 100000000, 100000000 // count))
        for shard in (phases[::2], phases[1::2]):
            times = sorted(shard)
            assert all(b - a == 200000000 // count for a, b in zip(times, times[1:], strict=False))


@pytest.mark.asyncio
async def test_reload_rephases_existing_worker_without_reconnecting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from dataclasses import replace

    from core.application.cadence import first_tick_delay

    seen: list[int | None] = []

    def record(
        utc_ns: int, interval: float, *, sampling: bool, offset_ns: int | None = None
    ) -> float:
        seen.append(offset_ns)
        return first_tick_delay(utc_ns, interval, sampling=sampling, offset_ns=offset_ns)

    monkeypatch.setattr("collector.application.acquisition.first_tick_delay", record)
    plan = _plan(_table(), _device("device_farm-a_2"), interval=0.1)
    second = replace(plan.devices[0], device=_device("device_farm-a_1"))
    runtime = CollectorAcquisition(lambda *_: FakeDriver(), RecordingPublisher())
    await runtime.start(plan, revision="r1")
    try:
        existing = next(iter(runtime.workers.values()))
        await _wait_until(lambda: existing.actual_state == "RUNNING")
        await runtime.switch_task_state(
            replace(plan, devices=(*plan.devices, second)), revision="r2"
        )
        await _wait_until(lambda: 50000000 in seen and 0 in seen)
        assert existing in runtime.workers.values() and existing.plan.phase_ns == 50000000
        await runtime.switch_task_state(plan, revision="r3")
        await _wait_until(lambda: seen.count(None) >= 2)
        assert next(iter(runtime.workers.values())) is existing
        assert cast(FakeDriver, existing.driver).connects == 1
    finally:
        await runtime.stop()
