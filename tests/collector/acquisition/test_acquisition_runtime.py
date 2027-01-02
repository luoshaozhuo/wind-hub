"""Collector acquisition state and device isolation tests."""

from __future__ import annotations

import asyncio
import time
from dataclasses import replace
from datetime import UTC, datetime
from typing import cast

import pytest

from collector.application.acquisition import (
    AcquisitionPlan,
    CollectorAcquisition,
    DevicePlan,
    DeviceWorker,
)
from collector.application.telemetry import CollectorTelemetry
from core.application import (
    ConnectionHealth,
    InterrogationRequest,
    ProtocolCapability,
    ProtocolPort,
    ProtocolSample,
    Quality,
)
from core.application.sample_columns import SampleBatchInput, SampleColumns
from core.domain import (
    BusinessPointId,
    Device,
    DeviceGroupId,
    DeviceId,
    DeviceModelId,
    PointTable,
    PointTableId,
)
from core.domain.point import Point
from core.domain.value_objects import ConnectionEndpoint, PointAccess, Protocol
from tests.support.units import RPM_UNIT

pytestmark = [pytest.mark.module, pytest.mark.mock_service]


def _device() -> tuple[Device, PointTable, str, str]:
    # 旧 SharedConfigPaths/SharedDocumentLoader YAML 配置闭包已随统一
    # Configuration 设计退役；此处按现行 core.domain 契约直接构造等值夹具。
    table = PointTable(
        point_table_id=PointTableId("pt_component.0.0"),
        protocol=Protocol(name="modbus"),
        points={
            "p1": Point(
                point_id="p1",
                business_point_id=BusinessPointId("bp_p1"),
                source_unit=RPM_UNIT,
                access=PointAccess.READ,
            ),
        },
    )
    device = Device(
        device_id=DeviceId("device_farm-a_1"),
        device_model_id=DeviceModelId("model_component"),
        endpoint=ConnectionEndpoint(host="127.0.0.1", port=1502),
        device_group_ids=(DeviceGroupId("group_farm-a"),),
    )
    return device, table, "device_type_component", table.point_table_id


class FakeDriver:
    def __init__(self) -> None:
        self.open = False
        self.connects = 0
        self.reads = 0
        self.unhealthy = False
        self.slow_read: asyncio.Event | None = None

    def capabilities(self) -> frozenset[ProtocolCapability]:
        return frozenset({ProtocolCapability.READ_MANY})

    async def connect(self) -> None:
        self.connects += 1
        self.open = True

    async def close(self) -> None:
        self.open = False

    def is_open(self) -> bool:
        return self.open

    async def health(self) -> ConnectionHealth:
        return ConnectionHealth(not self.unhealthy)

    async def read_many(self, point_ids: tuple[str, ...]) -> tuple[ProtocolSample, ...]:
        self.reads += 1
        if self.slow_read is not None:
            await self.slow_read.wait()
        return tuple(
            ProtocolSample(point_id=point, value=1, timestamp=datetime.now(UTC))
            for point in point_ids
        )


class FakePublisher:
    def __init__(self) -> None:
        self.received: list[tuple[str, tuple[ProtocolSample, ...]]] = []
        self.stamps: list[datetime] = []

    def update_site(self, site_id: str) -> None:
        self.site_id = site_id

    async def start(self) -> None:
        return None

    async def stop(self) -> None:
        return None

    async def publish(
        self,
        device_id: str,
        samples: SampleBatchInput,
        *,
        device_type: str,
        point_table_id: str,
        task_id: str,
        device_config_id: str,
        sample_time: datetime,
        expected_point_ids: tuple[str, ...],
    ) -> None:
        self.expected_point_ids = expected_point_ids
        self.last_task_id = task_id
        self.stamps.append(sample_time)
        if isinstance(samples, SampleColumns):
            samples = tuple(samples.diagnostic(name) for name in samples.ids)
        self.received.append((device_id, tuple(samples)))
        self.last_device_type = device_type
        self.last_point_table_id = point_table_id


@pytest.mark.asyncio
async def test_poll_starts_and_stops_with_owned_session() -> None:
    device, table, device_type, point_table_id = _device()
    driver = FakeDriver()
    publisher = FakePublisher()
    worker = DeviceWorker(
        DevicePlan(
            device,
            table,
            0.02,
            "START",
            "poll",
            device_type=device_type,
            point_table_id=point_table_id,
            task_id="task-component",
            device_config_id="device_farm-a.0.0",
        ),
        cast(ProtocolPort, driver),
        publisher,
        timeout=0.2,
        connect_timeout=0.2,
        watchdog_interval=0.02,
    )
    await worker.start()
    try:
        await asyncio.sleep(0.12)
        assert driver.connects == 1
        assert driver.reads >= 1
        assert publisher.received
        assert publisher.last_task_id == "task-component"
        assert worker.actual_state == "RUNNING"
    finally:
        await worker.stop()
    assert not driver.open
    assert worker.actual_state == "STOPPED"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("needs_reconnect", "state"),
    [(True, "RECOVERING"), (False, "STOPPING"), (True, "ISOLATED")],
)
async def test_stale_callback_during_recovery_never_promotes_running(
    needs_reconnect: bool, state: str
) -> None:
    device, table, device_type, point_table_id = _device()
    publisher = FakePublisher()
    worker = DeviceWorker(
        DevicePlan(
            device,
            table,
            0.02,
            "START",
            "poll",
            device_type=device_type,
            point_table_id=point_table_id,
            task_id="task-component",
            device_config_id="device_farm-a.0.0",
        ),
        cast(ProtocolPort, FakeDriver()),
        publisher,
        timeout=0.2,
        connect_timeout=0.2,
        watchdog_interval=0.02,
    )
    point_id = next(
        point.point_id
        for point in table.points.values()
        if point.access.value in {"read", "read_write"}
    )
    samples = (ProtocolSample(point_id=point_id, value=1, timestamp=datetime.now(UTC)),)
    worker._needs_reconnect = needs_reconnect
    worker.actual_state = state
    await worker._on_samples(samples)
    assert worker.actual_state == state
    assert not publisher.received


@pytest.mark.asyncio
async def test_transient_isolation_with_healthy_io_still_promotes_running() -> None:
    device, table, device_type, point_table_id = _device()
    publisher = FakePublisher()
    worker = DeviceWorker(
        DevicePlan(
            device,
            table,
            0.02,
            "START",
            "poll",
            device_type=device_type,
            point_table_id=point_table_id,
            task_id="task-component",
            device_config_id="device_farm-a.0.0",
        ),
        cast(ProtocolPort, FakeDriver()),
        publisher,
        timeout=0.2,
        connect_timeout=0.2,
        watchdog_interval=0.02,
    )
    point_id = next(
        point.point_id
        for point in table.points.values()
        if point.access.value in {"read", "read_write"}
    )
    samples = (ProtocolSample(point_id=point_id, value=1, timestamp=datetime.now(UTC)),)
    # The supervisor briefly reports ISOLATED while the owned poll read is
    # in flight; that read's own good samples must still advance the state.
    worker._needs_reconnect = False
    worker.actual_state = "ISOLATED"
    await worker._on_samples(samples)
    assert worker.actual_state == "RUNNING"
    assert publisher.received


@pytest.mark.asyncio
async def test_stop_intent_does_not_start_protocol_session() -> None:
    device, table, device_type, point_table_id = _device()
    driver = FakeDriver()
    worker = DeviceWorker(
        DevicePlan(
            device,
            table,
            0.02,
            "STOP",
            "poll",
            device_type=device_type,
            point_table_id=point_table_id,
            task_id="task-component",
            device_config_id="device_farm-a.0.0",
        ),
        cast(ProtocolPort, driver),
        FakePublisher(),
        timeout=0.2,
        connect_timeout=0.2,
        watchdog_interval=0.02,
    )
    await worker.start()
    await asyncio.sleep(0.06)
    await worker.stop()
    assert driver.connects == 0


@pytest.mark.asyncio
async def test_unsettled_read_is_not_overlapped_by_reconnect() -> None:
    device, table, device_type, point_table_id = _device()
    driver = FakeDriver()
    release = asyncio.Event()
    driver.slow_read = release
    worker = DeviceWorker(
        DevicePlan(
            device,
            table,
            0.02,
            "START",
            "poll",
            device_type=device_type,
            point_table_id=point_table_id,
            task_id="task-component",
            device_config_id="device_farm-a.0.0",
        ),
        cast(ProtocolPort, driver),
        FakePublisher(),
        timeout=0.03,
        connect_timeout=0.2,
        watchdog_interval=0.02,
    )
    await worker.start()
    try:
        await asyncio.sleep(0.12)
        assert driver.connects == 1
        assert driver.reads == 1
        assert worker.actual_state in {"ISOLATED", "FAULTED"}
    finally:
        release.set()
        await worker.stop()


@pytest.mark.asyncio
async def test_device_reconfigure_replaces_only_changed_worker() -> None:
    device, table, device_type, point_table_id = _device()
    drivers: list[FakeDriver] = []

    def factory(_device: Device, _table: PointTable) -> ProtocolPort:
        driver = FakeDriver()
        drivers.append(driver)
        return cast(ProtocolPort, driver)

    runtime = CollectorAcquisition(factory, FakePublisher())
    plan = AcquisitionPlan(
        "site",
        (
            DevicePlan(
                device,
                table,
                0.1,
                "STOP",
                "poll",
                device_type=device_type,
                point_table_id=point_table_id,
                task_id="task-component",
                device_config_id="device_farm-a.0.0",
            ),
        ),
        1,
        1,
        0.02,
    )
    await runtime.start(plan)
    try:
        key = (str(device.device_id), "task-component")
        before = runtime.workers[key]
        await runtime.reconfigure(plan)
        assert runtime.workers[key] is before
        changed = AcquisitionPlan(
            "site",
            (
                DevicePlan(
                    device,
                    table,
                    0.1,
                    "START",
                    "poll",
                    device_type=device_type,
                    point_table_id=point_table_id,
                    task_id="task-component",
                    device_config_id="device_farm-a.0.0",
                ),
            ),
            1,
            1,
            0.02,
        )
        await runtime.reconfigure(changed)
        assert runtime.workers[key] is not before
        assert len(drivers) == 2
    finally:
        await runtime.stop()


class FakeSubscription:
    def __init__(self) -> None:
        self.started = False
        self.stopped = False

    async def start(self) -> None:
        self.started = True

    async def stop(self) -> None:
        self.stopped = True


class FakeListener:
    def __init__(self) -> None:
        self.closed = False

    async def close(self) -> None:
        self.closed = True


class FakeSubscribeDriver(FakeDriver):
    def __init__(self) -> None:
        super().__init__()
        self.subscription = FakeSubscription()

    def capabilities(self) -> frozenset[ProtocolCapability]:
        return frozenset({ProtocolCapability.SUBSCRIBE})

    def subscribe(self, *args: object, **kwargs: object) -> FakeSubscription:
        return self.subscription


class FakeListenDriver(FakeDriver):
    def __init__(self) -> None:
        super().__init__()
        self.listener = FakeListener()

    def capabilities(self) -> frozenset[ProtocolCapability]:
        return frozenset({ProtocolCapability.LISTEN})

    async def listen(self, *args: object, **kwargs: object) -> FakeListener:
        return self.listener


@pytest.mark.asyncio
async def test_subscribe_mode_owns_remote_notification_handle() -> None:
    device, table, device_type, point_table_id = _device()
    driver = FakeSubscribeDriver()
    worker = DeviceWorker(
        DevicePlan(
            device,
            table,
            0.02,
            "START",
            "subscribe",
            device_type=device_type,
            point_table_id=point_table_id,
            task_id="task-component",
            device_config_id="device_farm-a.0.0",
        ),
        cast(ProtocolPort, driver),
        FakePublisher(),
        timeout=0.2,
        connect_timeout=0.2,
        watchdog_interval=0.04,
    )
    await worker.start()
    try:
        await asyncio.sleep(0.10)
        assert driver.subscription.started
    finally:
        await worker.stop()
    assert driver.subscription.stopped
    assert driver.reads == 0


@pytest.mark.asyncio
async def test_listen_mode_owns_local_listener_handle() -> None:
    device, table, device_type, point_table_id = _device()
    driver = FakeListenDriver()
    worker = DeviceWorker(
        DevicePlan(
            device,
            table,
            0.02,
            "START",
            "listen",
            device_type=device_type,
            point_table_id=point_table_id,
            task_id="task-component",
            device_config_id="device_farm-a.0.0",
        ),
        cast(ProtocolPort, driver),
        FakePublisher(),
        timeout=0.2,
        connect_timeout=0.2,
        watchdog_interval=0.04,
    )
    await worker.start()
    try:
        await asyncio.sleep(0.10)
        assert worker.actual_state == "STARTING"
    finally:
        await worker.stop()
    assert driver.listener.closed
    assert driver.reads == 0


class FakeReadOneDriver(FakeDriver):
    def __init__(self) -> None:
        super().__init__()
        self.read_one_count = 0

    def capabilities(self) -> frozenset[ProtocolCapability]:
        return frozenset({ProtocolCapability.READ})

    async def read_one(self, point_id: str) -> SampleColumns:
        self.read_one_count += 1
        result = SampleColumns((point_id,))
        now = datetime.now(UTC)
        result.put(point_id, 3, Quality.GOOD, now, now)
        return result


class FakeInterrogationDriver(FakeDriver):
    def capabilities(self) -> frozenset[ProtocolCapability]:
        return frozenset({ProtocolCapability.INTERROGATE})

    async def interrogate(self, request: InterrogationRequest) -> tuple[ProtocolSample, ...]:
        assert request.kind == "station"
        return (ProtocolSample(point_id="active_power", value=3, timestamp=datetime.now(UTC)),)


@pytest.mark.asyncio
async def test_active_read_falls_back_to_serial_read_one() -> None:
    device, table, device_type, point_table_id = _device()
    driver = FakeReadOneDriver()
    driver.open = True
    worker = DeviceWorker(
        DevicePlan(
            device,
            table,
            1.0,
            "STOP",
            "poll",
            device_type=device_type,
            point_table_id=point_table_id,
            task_id="task-component",
            device_config_id="device_farm-a.0.0",
        ),
        cast(ProtocolPort, driver),
        FakePublisher(),
        timeout=0.2,
        connect_timeout=0.2,
        watchdog_interval=1,
    )
    ids = tuple(
        point.point_id
        for point in table.points.values()
        if point.access.value in {"read", "read_write"}
    )
    received = await worker.read(ids, deadline=time.monotonic() + worker.timeout)
    assert tuple(item.point_id for item in received) == ids
    assert driver.read_one_count == len(ids)
    assert driver.reads == 0


@pytest.mark.asyncio
async def test_interrogation_requires_protocol_capability() -> None:
    device, table, device_type, point_table_id = _device()
    unsupported = FakeDriver()
    unsupported.open = True
    worker = DeviceWorker(
        DevicePlan(
            device,
            table,
            1.0,
            "STOP",
            "poll",
            device_type=device_type,
            point_table_id=point_table_id,
            task_id="task-component",
            device_config_id="device_farm-a.0.0",
        ),
        cast(ProtocolPort, unsupported),
        FakePublisher(),
        timeout=0.2,
        connect_timeout=0.2,
        watchdog_interval=1,
    )
    with pytest.raises(ValueError, match="interrogation not supported"):
        await worker.interrogate(InterrogationRequest(), deadline=time.monotonic() + worker.timeout)


class FakeBlockedHealthDriver(FakeDriver):
    def __init__(self) -> None:
        super().__init__()
        self.release_probe = asyncio.Event()
        self.probes = 0

    async def read_many(self, point_ids: tuple[str, ...]) -> tuple[ProtocolSample, ...]:
        from dataclasses import replace

        from core.application.protocol_contract import Quality

        return tuple(
            replace(item, quality=Quality.BAD) for item in await super().read_many(point_ids)
        )

    async def health(self) -> ConnectionHealth:
        self.probes += 1
        if self.probes == 1:
            await self.release_probe.wait()
            return ConnectionHealth(False)
        return ConnectionHealth(True)


@pytest.mark.asyncio
async def test_health_timeout_never_reopens_unsettled_session() -> None:
    """An unsettled health probe must isolate the device and never reopen the session.

    The probe budget is independent of the active read timeout (design table 1-30
    baselines health_timeout_s at 1 s), so this case pins its own short
    health_timeout to keep the observation window tight. All three invariants are
    unchanged: no reopen while I/O is unsettled, ISOLATED once the probe deadline
    leaves I/O unsettled, and a reopen only after the probe settles.
    """
    device, table, device_type, point_table_id = _device()
    driver = FakeBlockedHealthDriver()
    worker = DeviceWorker(
        DevicePlan(
            device,
            table,
            0.02,
            "START",
            "poll",
            device_type=device_type,
            point_table_id=point_table_id,
            task_id="task-component",
            device_config_id="device_farm-a.0.0",
        ),
        cast(ProtocolPort, driver),
        FakePublisher(),
        timeout=0.03,
        connect_timeout=0.1,
        watchdog_interval=0.02,
        health_timeout=0.03,
    )
    await worker.start()
    try:
        await asyncio.sleep(0.16)
        assert driver.connects == 1
        assert worker.actual_state == "ISOLATED"
        driver.release_probe.set()
        await asyncio.sleep(0.12)
        assert driver.connects >= 2
    finally:
        driver.release_probe.set()
        await worker.stop()


@pytest.mark.asyncio
async def test_long_unsettled_health_probe_never_reopens_session() -> None:
    """A probe held open past the design-baseline budget still must not reopen.

    health_timeout defaults to the design baseline of 1 s. While that probe is
    unsettled the worker owns the only session, so a second connect would be a
    conflicting acquisition owner. Reopening is allowed only after the probe
    settles and the old I/O is released.
    """
    device, table, device_type, point_table_id = _device()
    driver = FakeBlockedHealthDriver()
    worker = DeviceWorker(
        DevicePlan(
            device,
            table,
            0.02,
            "START",
            "poll",
            device_type=device_type,
            point_table_id=point_table_id,
            task_id="task-component",
            device_config_id="device_farm-a.0.0",
        ),
        cast(ProtocolPort, driver),
        FakePublisher(),
        timeout=0.03,
        connect_timeout=0.1,
        watchdog_interval=0.02,
    )
    await worker.start()
    try:
        await asyncio.sleep(0.16)
        assert driver.connects == 1
        driver.release_probe.set()
        await asyncio.sleep(0.12)
        assert driver.connects >= 2
    finally:
        driver.release_probe.set()
        await worker.stop()


@pytest.mark.asyncio
async def test_one_device_factory_failure_does_not_disrupt_other_devices() -> None:
    device, table, device_type, point_table_id = _device()
    second = replace(device, device_id=DeviceId("broken"))

    def factory(candidate: Device, _table: PointTable) -> ProtocolPort:
        if candidate.device_id == "broken":
            raise ValueError("driver options invalid")
        return cast(ProtocolPort, FakeDriver())

    runtime = CollectorAcquisition(factory, FakePublisher())
    plan = AcquisitionPlan(
        "site",
        (
            DevicePlan(
                device,
                table,
                0.1,
                "STOP",
                "poll",
                device_type=device_type,
                point_table_id=point_table_id,
                task_id="task-component",
                device_config_id="device_farm-a.0.0",
            ),
            DevicePlan(
                second,
                table,
                0.1,
                "STOP",
                "poll",
                device_type=device_type,
                point_table_id=point_table_id,
                task_id="task-component",
                device_config_id="device_farm-a.0.0",
            ),
        ),
        0.5,
        0.5,
        0.05,
    )
    await runtime.start(plan)
    try:
        assert (str(device.device_id), "task-component") in runtime.workers
        assert runtime.errors == {("broken", "task-component"): "driver options invalid"}
    finally:
        await runtime.stop()


@pytest.mark.asyncio
async def test_blocked_device_does_not_block_other_incremental_updates() -> None:
    device, table, device_type, point_table_id = _device()
    second = replace(device, device_id=DeviceId("second"))
    gate = asyncio.Event()
    created: dict[str, list[FakeDriver]] = {}

    def factory(candidate: Device, _table: PointTable) -> ProtocolPort:
        driver = FakeDriver()
        if candidate.device_id == device.device_id and not created.get(str(candidate.device_id)):
            driver.slow_read = gate
        created.setdefault(str(candidate.device_id), []).append(driver)
        return cast(ProtocolPort, driver)

    runtime = CollectorAcquisition(factory, FakePublisher())
    first = AcquisitionPlan(
        "site",
        (
            DevicePlan(
                device,
                table,
                0.02,
                "START",
                "poll",
                device_type=device_type,
                point_table_id=point_table_id,
                task_id="task-component",
                device_config_id="device_farm-a.0.0",
            ),
            DevicePlan(
                second,
                table,
                0.02,
                "START",
                "poll",
                device_type=device_type,
                point_table_id=point_table_id,
                task_id="task-component",
                device_config_id="device_farm-a.0.0",
            ),
        ),
        read_timeout=0.03,
        connect_timeout=0.2,
        watchdog_interval=0.02,
        shutdown_timeout=0.04,
    )
    await runtime.start(first)
    try:
        await asyncio.sleep(0.12)
        changed = AcquisitionPlan(
            "site",
            (
                DevicePlan(
                    device,
                    table,
                    0.03,
                    "START",
                    "poll",
                    device_type=device_type,
                    point_table_id=point_table_id,
                    task_id="task-component",
                    device_config_id="device_farm-a.0.0",
                ),
                DevicePlan(
                    second,
                    table,
                    0.03,
                    "START",
                    "poll",
                    device_type=device_type,
                    point_table_id=point_table_id,
                    task_id="task-component",
                    device_config_id="device_farm-a.0.0",
                ),
            ),
            0.03,
            0.2,
            0.02,
            0.04,
        )
        failures = await runtime.reconfigure(changed)
        assert (str(device.device_id), "task-component") in failures
        assert len(created["second"]) == 2
        gate.set()
        await asyncio.sleep(0.04)
        failures = await runtime.reconfigure(changed)
        assert failures == {}
    finally:
        gate.set()
        await runtime.stop()


@pytest.mark.asyncio
async def test_timed_out_active_rpc_keeps_device_session_owned() -> None:
    device, table, device_type, point_table_id = _device()
    driver = FakeDriver()
    gate = asyncio.Event()
    driver.slow_read = gate
    driver.open = True
    worker = DeviceWorker(
        DevicePlan(
            device,
            table,
            0.1,
            "STOP",
            "poll",
            device_type=device_type,
            point_table_id=point_table_id,
            task_id="task-component",
            device_config_id="device_farm-a.0.0",
        ),
        cast(ProtocolPort, driver),
        FakePublisher(),
        timeout=2.0,
        connect_timeout=0.1,
        watchdog_interval=0.1,
    )
    point_ids = tuple(table.points)
    with pytest.raises(TimeoutError):
        await asyncio.wait_for(
            worker.read(point_ids, deadline=time.monotonic() + worker.timeout), timeout=0.05
        )
    task = worker._operation
    assert task is not None and not task.done() and driver.reads == 1
    stopping = asyncio.create_task(worker.stop())
    await asyncio.sleep(0.02)
    assert not stopping.done()
    assert driver.open
    gate.set()
    await stopping
    assert not driver.open
    assert task.done()


@pytest.mark.asyncio
async def test_failed_device_close_preserves_old_worker_for_retry() -> None:
    device, table, device_type, point_table_id = _device()

    # One transient close failure across the whole factory: the replacement
    # worker's later close (and process stop) must succeed.
    failure_budget = {"remaining": 1}

    class CloseFailsOnceDriver(FakeDriver):
        def __init__(self) -> None:
            super().__init__()
            self.closes = 0

        async def close(self) -> None:
            self.closes += 1
            if failure_budget["remaining"]:
                failure_budget["remaining"] -= 1
                raise RuntimeError("device close failed")
            await super().close()

    created: list[CloseFailsOnceDriver] = []

    def factory(_device: Device, _table: PointTable) -> ProtocolPort:
        driver = CloseFailsOnceDriver()
        created.append(driver)
        return cast(ProtocolPort, driver)

    acquisition = CollectorAcquisition(factory, FakePublisher())
    initial = AcquisitionPlan(
        "site",
        (
            DevicePlan(
                device,
                table,
                1.0,
                "STOP",
                "poll",
                device_type=device_type,
                point_table_id=point_table_id,
                task_id="task-component",
                device_config_id="device_farm-a.0.0",
            ),
        ),
        0.2,
        0.2,
        0.02,
        0.2,
    )
    await acquisition.start(initial, revision="revision-1")
    key = (str(device.device_id), "task-component")
    original = acquisition.workers[key]
    changed = AcquisitionPlan(
        "site",
        (
            DevicePlan(
                device,
                table,
                0.5,
                "STOP",
                "poll",
                device_type=device_type,
                point_table_id=point_table_id,
                task_id="task-component",
                device_config_id="device_farm-a.0.0",
            ),
        ),
        0.2,
        0.2,
        0.02,
        0.2,
    )
    try:
        failed = await acquisition.reconfigure(changed, revision="revision-2")
        assert key in failed
        assert acquisition.workers[key] is original
        assert original.applied_revision == "revision-1"
        assert len(created) == 1
        recovered = await acquisition.reconfigure(changed, revision="revision-2")
        assert recovered == {}
        assert acquisition.workers[key] is not original
        assert acquisition.workers[key].applied_revision == "revision-2"
        assert len(created) == 2
    finally:
        await acquisition.stop()


@pytest.mark.asyncio
async def test_connection_failure_publishes_bad_cycle_without_crashing_supervisor(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from unittest.mock import AsyncMock

    from core.application import Quality

    device, table, device_type, point_table_id = _device()
    driver = FakeDriver()
    monkeypatch.setattr(
        driver, "connect", AsyncMock(side_effect=ConnectionError("injected connection failure"))
    )
    sink = AsyncMock()
    worker = DeviceWorker(
        DevicePlan(
            device,
            table,
            0.02,
            "START",
            "poll",
            device_type=device_type,
            point_table_id=point_table_id,
            task_id="d5-failed-cycle",
            device_config_id="device_farm-a.0.0",
        ),
        cast(ProtocolPort, driver),
        sink,
        timeout=0.2,
        connect_timeout=0.2,
        watchdog_interval=0.02,
    )
    await worker.start()
    try:
        for _ in range(100):
            if sink.publish.await_count:
                break
            await asyncio.sleep(0.01)
        assert sink.publish.await_count >= 1
        call = sink.publish.await_args
        columns = call.args[1]
        assert isinstance(columns, SampleColumns)
        samples = tuple(columns.diagnostic(name) for name in columns.ids)
        assert samples
        assert all(sample.value is None and sample.quality is Quality.BAD for sample in samples)
        assert all(sample.timestamp == call.kwargs["sample_time"] for sample in samples)
        assert worker._monitor is not None and not worker._monitor.done()
        assert worker.last_error == "injected connection failure"
    finally:
        await worker.stop()


class FakeIEC104HistoryDriver(FakeDriver):
    def __init__(self, returned: tuple[str, ...]) -> None:
        super().__init__()
        self.returned = returned
        self.open = True

    def capabilities(self) -> frozenset[ProtocolCapability]:
        return frozenset(
            {
                ProtocolCapability.READ,
                ProtocolCapability.INTERROGATE,
                ProtocolCapability.LISTEN,
            }
        )

    async def interrogate(self, request: InterrogationRequest) -> tuple[ProtocolSample, ...]:
        assert request.kind == "station" and request.common_address is None
        self.reads += 1
        return tuple(
            ProtocolSample(
                point_id=point_id,
                value=index + 1,
                timestamp=datetime.now(UTC),
                protocol_metadata=(("ca", index + 1), ("ioa", 101)),
            )
            for index, point_id in enumerate(self.returned)
        )


def _iec104_history_worker(
    returned: tuple[str, ...],
) -> tuple[DeviceWorker, FakeIEC104HistoryDriver, FakePublisher]:
    device, old_table, device_type, point_table_id = _device()
    first = old_table.points["p1"]
    table = PointTable(
        point_table_id=old_table.point_table_id,
        protocol=Protocol(name="iec104"),
        points={
            "p1": first,
            "p2": Point(
                point_id="p2",
                business_point_id=BusinessPointId("bp_p2"),
                source_unit=RPM_UNIT,
                access=PointAccess.READ,
            ),
        },
    )
    driver = FakeIEC104HistoryDriver(returned)
    publisher = FakePublisher()
    worker = DeviceWorker(
        DevicePlan(
            device,
            table,
            1.0,
            "START",
            "poll",
            device_type=device_type,
            point_table_id=point_table_id,
            task_id="task-iec104",
            device_config_id="device-iec104-v1",
        ),
        cast(ProtocolPort, driver),
        publisher,
        timeout=0.2,
        connect_timeout=0.2,
        watchdog_interval=1.0,
    )
    return worker, driver, publisher


@pytest.mark.asyncio
async def test_iec104_complete_interrogation_publishes_one_ordered_history_cycle() -> None:
    worker, driver, publisher = _iec104_history_worker(("p2", "p1"))
    task = asyncio.create_task(worker._poll_loop(("p1", "p2")))
    try:
        await asyncio.sleep(0.05)
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    assert driver.reads == 1
    assert publisher.received
    assert tuple(row.point_id for row in publisher.received[0][1]) == ("p1", "p2")


@pytest.mark.asyncio
@pytest.mark.parametrize("returned", [("p1",), ()])
async def test_iec104_normal_termination_preserves_missing_points(
    returned: tuple[str, ...],
) -> None:
    worker, driver, publisher = _iec104_history_worker(returned)
    task = asyncio.create_task(worker._poll_loop(("p1", "p2")))
    try:
        async with asyncio.timeout(0.5):
            while not publisher.received:
                await asyncio.sleep(0.001)
        assert driver.reads == 1
        assert publisher.expected_point_ids == ("p1", "p2")
        assert tuple(row.point_id for row in publisher.received[0][1]) == returned
        assert worker.actual_state != "FAULTED"
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "returned",
    [
        ("p1", "p1"),
        ("p1", "p2", "foreign"),
    ],
)
async def test_iec104_ambiguous_interrogation_never_publishes_history(
    returned: tuple[str, ...],
) -> None:
    worker, driver, publisher = _iec104_history_worker(returned)
    await asyncio.wait_for(worker._poll_loop(("p1", "p2")), timeout=0.5)
    assert driver.reads == 1
    assert worker.actual_state == "FAULTED"
    assert "duplicate or foreign points" in worker.last_error
    assert not publisher.received


def test_overrun_preserves_open_slot_without_replaying_expired_cycles() -> None:
    assert DeviceWorker._open_slot(10, 10.099999999, 0.1) == (10, 0)
    assert DeviceWorker._open_slot(10, 10.1, 0.1) == (10.1, 1)
    assert DeviceWorker._open_slot(10, 10.2, 0.1) == (10.2, 2)
    assert DeviceWorker._open_slot(10, 10.001, 0.1) == (10, 0)
    assert DeviceWorker._open_slot(10, 10.245, 0.1) == (10.2, 2)
    assert DeviceWorker._open_slot(10, 10.5, 0.125) == (10.5, 4)


@pytest.mark.asyncio
async def test_poll_overlaps_one_admission_without_unbounded_prefetch(monkeypatch):
    worker, driver, publisher = _iec104_history_worker(("p2", "p1"))
    worker.plan = replace(worker.plan, interval=0.02)
    release = asyncio.Event()
    entered = asyncio.Event()
    publish = publisher.publish

    async def stalled(*args, **kwargs):
        entered.set()
        await release.wait()
        await publish(*args, **kwargs)

    monkeypatch.setattr(publisher, "publish", stalled)
    task = asyncio.create_task(worker._poll_loop(("p1", "p2")))
    try:
        await asyncio.wait_for(entered.wait(), 1)
        async with asyncio.timeout(1):
            while driver.reads < 2:
                await asyncio.sleep(0.005)
        await asyncio.sleep(0.06)
        assert driver.reads == 2 and not publisher.received
    finally:
        task.cancel()
        release.set()
        await asyncio.gather(task, return_exceptions=True)
    assert len(publisher.received) == 1


@pytest.mark.parametrize("late_driver", [False, True])
async def test_poll_keeps_original_reception_across_slot_boundary(late_driver: bool) -> None:
    device, table, device_type, point_table_id = _device()

    class DelayedDriver(FakeDriver):
        async def read_many(self, point_ids: tuple[str, ...]) -> tuple[ProtocolSample, ...]:
            result = await super().read_many(point_ids)
            if self.reads == 1:
                if late_driver:
                    await asyncio.sleep(0.08)
                else:
                    # 驱动已返回，阻塞外层轮询恢复，不延迟本次读取。
                    asyncio.get_running_loop().call_soon(time.sleep, 0.08)
            return result

    publisher = FakePublisher()
    worker = DeviceWorker(
        DevicePlan(
            device,
            table,
            0.05,
            "START",
            "poll",
            device_type,
            point_table_id,
            "task-component",
            "device_farm-a.0.0",
        ),
        cast(ProtocolPort, DelayedDriver()),
        publisher,
        1,
        1,
        1,
    )
    worker.telemetry = CollectorTelemetry()
    await worker.start()
    try:
        async with asyncio.timeout(1):
            while not publisher.received:
                await asyncio.sleep(0.005)
        (sample,) = publisher.received[0][1]
        assert sample.value == 1 and sample.quality is Quality.GOOD
        assert publisher.stamps[0] == sample.receive_time
        if late_driver:
            assert worker.telemetry.metrics()["collector.poll.late_reads"] >= 1
    finally:
        await worker.stop()


async def test_late_interrogation_preserves_oldest_receipt_and_quality(monkeypatch) -> None:
    worker, driver, publisher = _iec104_history_worker(("p2", "p1"))
    worker.plan = replace(worker.plan, interval=0.02)
    first = datetime.now(UTC)

    async def read(request):
        await asyncio.sleep(0.055)
        last = datetime.now(UTC)
        return (
            ProtocolSample("p2", 42, first, receive_time=first),
            ProtocolSample("p1", None, last, receive_time=last, quality=Quality.BAD),
        )

    monkeypatch.setattr(driver, "interrogate", read)
    task = asyncio.create_task(worker._poll_loop(("p1", "p2")))
    try:
        async with asyncio.timeout(1):
            while not publisher.received:
                await asyncio.sleep(0.002)
        assert publisher.stamps[0] == first
        bad, good = publisher.received[0][1]
        assert bad.quality is Quality.BAD and bad.receive_time > first
        assert good.quality is Quality.GOOD and good.value == 42
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        await worker._settle()


@pytest.mark.parametrize("inline", [False, True])
async def test_communication_timeout_never_admits_unsettled_read(monkeypatch, inline: bool) -> None:
    worker, driver, publisher = _iec104_history_worker(("p1", "p2"))
    monkeypatch.setattr(publisher, "inline_admission", inline, raising=False)
    worker.timeout = 0.02
    release = asyncio.Event()
    read = driver.interrogate

    async def blocked(request):
        await release.wait()
        return await read(request)

    monkeypatch.setattr(driver, "interrogate", blocked)
    try:
        await asyncio.wait_for(worker._poll_loop(("p1", "p2")), 1)
        assert worker.actual_state == "FAULTED"
        assert worker._inflight is not None
    finally:
        release.set()
        await worker._settle()
    assert driver.reads == 1 and not publisher.received


@pytest.mark.parametrize("cancel", [False, True])
async def test_queued_rpc_cannot_start_after_expiry_or_cancellation(cancel: bool) -> None:
    worker, driver, _ = _iec104_history_worker(("p1", "p2"))
    async with worker._lock:
        deadline = time.monotonic() + (1 if cancel else 0.01)
        task = asyncio.create_task(worker.interrogate(InterrogationRequest(), deadline=deadline))
        await asyncio.sleep(0.02)
        if cancel:
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
    if not cancel:
        with pytest.raises(TimeoutError):
            await task
    await asyncio.sleep(0)
    assert driver.reads == 0 and worker._operation is None


async def test_poll_skips_slots_closed_while_waiting_for_device(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    worker, driver, publisher = _iec104_history_worker(("p1", "p2"))
    worker.plan = replace(worker.plan, interval=0.05)
    worker.telemetry = CollectorTelemetry()
    monkeypatch.setattr("collector.application.acquisition.first_tick_delay", lambda *a, **k: 0.0)
    original = worker._open_slot
    openings = []

    def observe(scheduled, now, interval):
        openings.append((scheduled, now))
        return original(scheduled, now, interval)

    monkeypatch.setattr(DeviceWorker, "_open_slot", staticmethod(observe))
    async with worker._lock:
        task = asyncio.create_task(worker._poll_loop(("p1", "p2")))
        await asyncio.sleep(0.125)
        release = time.monotonic()
    try:
        async with asyncio.timeout(1):
            while not publisher.received:
                await asyncio.sleep(0.001)
        assert openings[0][1] >= release
        assert worker.telemetry.metrics()["collector.poll.skipped_slots"] >= 2
        assert driver.reads == len(openings)
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        await worker._settle()


async def test_lost_session_marks_device_bad_once_before_reconnect() -> None:
    device, table, kind, identity = _device()
    driver = FakeDriver()
    sink = FakePublisher()
    worker = DeviceWorker(
        DevicePlan(device, table, 0.02, "START", "poll", kind, identity, "task", "dev"),
        cast(ProtocolPort, driver),
        sink,
        0.2,
        0.2,
        0.02,
    )
    await driver.connect()
    good = await driver.read_many(("p1",))
    await worker._on_samples(good)
    await worker._recover()
    await worker._on_event(good)
    assert len(sink.received) == 2
    assert all(x.quality == Quality.BAD and x.value is None for x in sink.received[-1][1])
    await worker.stop()


async def test_poll_exception_invalidates_then_recovers_under_supervisor() -> None:
    class FailOnce(FakeDriver):
        async def read_many(self, point_ids: tuple[str, ...]) -> tuple[ProtocolSample, ...]:
            if self.reads == 1:
                self.reads += 1
                raise ConnectionError("lost during poll")
            return await super().read_many(point_ids)

    device, table, kind, identity = _device()
    driver = FailOnce()
    sink = FakePublisher()
    worker = DeviceWorker(
        DevicePlan(device, table, 0.02, "START", "poll", kind, identity, "task", "dev"),
        cast(ProtocolPort, driver),
        sink,
        0.2,
        0.2,
        0.02,
    )
    await worker.start()
    try:
        async with asyncio.timeout(2):
            while len(sink.received) < 3:
                await asyncio.sleep(0.005)
        assert [samples[0].quality for _, samples in sink.received[:3]] == [
            Quality.GOOD,
            Quality.BAD,
            Quality.GOOD,
        ]
        assert driver.connects >= 2
    finally:
        await worker.stop()


@pytest.mark.parametrize("cancel", [False, True])
async def test_inline_admission_is_owned_by_read_until_cancel(monkeypatch, cancel: bool) -> None:
    worker, driver, publisher = _iec104_history_worker(("p1", "p2"))
    monkeypatch.setattr(publisher, "inline_admission", True, raising=False)
    entered = asyncio.Event()
    release = asyncio.Event()
    owners = []
    read = driver.interrogate
    publish = publisher.publish

    async def capture(request):
        owners.append(asyncio.current_task())
        entered.set()
        await release.wait()
        return await read(request)

    async def accept(*a, **kw):
        owners.append(asyncio.current_task())
        await publish(*a, **kw)

    monkeypatch.setattr(driver, "interrogate", capture)
    monkeypatch.setattr(publisher, "publish", accept)
    task = asyncio.create_task(worker._poll_loop(("p1", "p2")))
    try:
        await asyncio.wait_for(entered.wait(), 1)
        if cancel:
            task.cancel()
        release.set()
        if not cancel:
            async with asyncio.timeout(1):
                while not publisher.received:
                    await asyncio.sleep(0)
    finally:
        task.cancel()
        release.set()
        await asyncio.gather(task, return_exceptions=True)
        await worker._settle()
    if cancel:
        assert not publisher.received and len(owners) == 1
    else:
        assert len(owners) == 2 and owners[0] is owners[1]


@pytest.mark.asyncio
async def test_early_timer_does_not_open_future_slot(monkeypatch: pytest.MonkeyPatch) -> None:
    """模拟首次定时器提前返回，未到计划时刻禁止访问设备。"""
    from collector.application import acquisition

    worker, driver, _ = _iec104_history_worker(("p1", "p1"))
    waits: list[float] = []
    sleep = asyncio.sleep

    async def early(delay: float) -> None:
        waits.append(delay)
        if len(waits) > 1:
            assert driver.reads == 0
            await sleep(delay)

    monkeypatch.setattr(acquisition, "first_tick_delay", lambda *a, **kw: 0.02)
    monkeypatch.setattr(asyncio, "sleep", early)
    await asyncio.wait_for(worker._poll_loop(("p1", "p2")), timeout=0.5)
    assert len(waits) >= 2 and driver.reads == 1


@pytest.mark.asyncio
async def test_watchdog_rechecks_poll_after_lock(monkeypatch: pytest.MonkeyPatch) -> None:
    """等待设备锁期间完成好帧后不再插入一次协议读，主动诊断仍实际探测。"""
    worker, driver, _ = _iec104_history_worker(("p1", "p2"))
    probes = 0

    async def health() -> ConnectionHealth:
        nonlocal probes
        probes += 1
        return ConnectionHealth(True)

    monkeypatch.setattr(driver, "health", health)
    poll = asyncio.create_task(asyncio.sleep(5))
    worker._poll = poll
    try:
        async with worker._lock:
            waiting = asyncio.create_task(worker._check_health())
            await asyncio.sleep(0)
            assert not waiting.done()
            worker._good_until = time.monotonic() + 1
        assert await waiting
        assert probes == 0
        assert await worker.probe_health(deadline=time.monotonic() + 1)
        assert probes == 1
        worker._good_until = 0
        assert await worker._check_health()
        assert probes == 2
    finally:
        poll.cancel()
        await asyncio.gather(poll, return_exceptions=True)
