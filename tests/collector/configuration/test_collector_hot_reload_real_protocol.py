"""UC-02-S03 real-protocol evidence: a PointTable change applies without restart.

The frozen Collector design (UC-02-S03) requires a PointTable change to come
back as APPLIED from a safe Reload, with a single atomic commit and no mixed
sample identity. These cases drive the real CollectorAcquisition.switch_task_state
path against a real Modbus TCP peer so the acceptance claim rests on an actual
protocol session, not a stub.
"""

from __future__ import annotations

import asyncio
import struct
from collections.abc import AsyncIterator
from datetime import datetime
from typing import Any, cast

import pytest

from collector.application.acquisition import (
    AcquisitionPlan,
    CollectorAcquisition,
    DevicePlan,
)
from core.application import ConnectionHealth, ProtocolPort, ProtocolSample, WatchdogUseCase
from core.domain import ConnectionEndpoint, Device, DeviceId, Point, PointAccess, PointTable
from core.domain.identities import BusinessPointId, PointTableId
from core.domain.value_objects import Protocol
from core.infrastructure.protocol.modbus.driver import ModbusDriver
from tests.fixtures.servers.modbus_server import ModbusMockServer
from tests.support.process import free_port
from tests.support.units import NONE_UNIT

pytestmark = [pytest.mark.module, pytest.mark.real_service, pytest.mark.modbus]


@pytest.fixture
async def modbus_server() -> AsyncIterator[ModbusMockServer]:
    server = ModbusMockServer(port=free_port())
    await server.start()
    try:
        yield server
    finally:
        await server.stop()


def _point(point_id: str, address: int) -> Point:
    return Point(
        point_id=point_id,
        business_point_id=BusinessPointId(point_id),
        source_unit=NONE_UNIT,
        access=PointAccess.READ,
        ext={
            "address": address,
            "register_type": "holding",
            "data_type": "float32",
            "slave_id": 1,
        },
    )


def _table(*points: Point, table_id: str) -> PointTable:
    return PointTable(
        PointTableId(table_id),
        Protocol("modbus"),
        {point.point_id: point for point in points},
    )


class RecordingPublisher:
    def __init__(self) -> None:
        self.samples: dict[str, tuple[ProtocolSample, ...]] = {}
        self.batches: list[tuple[str, str]] = []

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
        self.samples[point_table_id] = samples
        self.batches.append((point_table_id, str(device_id)))


async def _wait_until(predicate: object, *, timeout: float = 5.0) -> None:
    deadline = asyncio.get_running_loop().time() + timeout
    while not predicate():  # type: ignore[operator]
        if asyncio.get_running_loop().time() >= deadline:
            raise AssertionError("condition not met before deadline")
        await asyncio.sleep(0.02)


@pytest.mark.asyncio
async def test_point_table_change_is_applied_against_a_real_modbus_peer(
    modbus_server: ModbusMockServer,
) -> None:
    """A real protocol session is rebuilt and publishes under the new identity."""
    old_table = _table(_point("speed", 100), _point("power", 102), table_id="pt_old_table_v1")
    new_table = _table(_point("speed", 100), table_id="pt_new_table_v1")
    device = Device(
        device_id=DeviceId("device_farm-a_1"),
        device_model_id="model_component_v1",
        endpoint=ConnectionEndpoint(host="127.0.0.1", port=modbus_server.port),
        device_group_ids=("group_farm-a",),
    )
    drivers: list[ModbusDriver] = []

    def factory(candidate: Device, table: PointTable) -> ProtocolPort:
        driver = ModbusDriver(
            candidate.endpoint,
            table,
            {"word_order": "big_endian", "timeout": 2.0},
        )
        drivers.append(driver)
        return cast(ProtocolPort, driver)

    publisher = RecordingPublisher()
    runtime = CollectorAcquisition(factory, cast(Any, publisher))

    def _plan(table: PointTable) -> AcquisitionPlan:
        return AcquisitionPlan(
            "site",
            (
                DevicePlan(
                    device,
                    table,
                    0.05,
                    "START",
                    "poll",
                    device_type="device_type_component",
                    point_table_id=table.point_table_id,
                    task_id="task-component",
                    device_config_id="device_farm-a_v1.0.0",
                ),
            ),
            2.0,
            2.0,
            0.05,
        )

    await runtime.start(_plan(old_table), revision="r1")
    try:
        key = (str(device.device_id), "task-component")
        await _wait_until(lambda: bool(publisher.batches))
        assert publisher.batches[-1][0] == "pt_old_table_v1"
        first = drivers[0]

        # UC-02-S03: a PointTable change must come back APPLIED.
        await runtime.switch_task_state(_plan(new_table), revision="r2")

        assert runtime.workers[key].plan.point_table_id == "pt_new_table_v1"
        assert len(drivers) == 2
        assert not first.is_open()
        await _wait_until(
            lambda: any(identity == "pt_new_table_v1" for identity, _ in publisher.batches)
        )
        assert all(identity == str(device.device_id) for _, identity in publisher.batches)
        words = await modbus_server.read_holding(1, 100, 4)
        for table_id, ids in (
            ("pt_old_table_v1", ("speed", "power")),
            ("pt_new_table_v1", ("speed",)),
        ):
            samples = publisher.samples[table_id]
            assert tuple(item.point_id for item in samples) == ids
            for index, item in enumerate(samples):
                payload = struct.pack(">HH", *words[index * 2 : index * 2 + 2])
                assert item.raw_payload == payload
                assert item.value == pytest.approx(struct.unpack(">f", payload)[0])
                assert item.quality == "good"
                assert item.timestamp == item.receive_time
                assert item.timestamp_source == "local" and item.device_time is None
        assert modbus_server.write_count == 0
        # Every batch is bound to exactly one point table identity.
        assert {identity for identity, _ in publisher.batches} == {
            "pt_old_table_v1",
            "pt_new_table_v1",
        }
    finally:
        await runtime.stop()


@pytest.mark.asyncio
async def test_unchanged_plan_keeps_the_live_real_session(
    modbus_server: ModbusMockServer,
) -> None:
    """An APPLIED reload of an identical plan must not rebuild the protocol session."""
    table = _table(_point("speed", 100), table_id="pt_stable_v1")
    device = Device(
        device_id=DeviceId("device_farm-a_1"),
        device_model_id="model_component_v1",
        endpoint=ConnectionEndpoint(host="127.0.0.1", port=modbus_server.port),
        device_group_ids=("group_farm-a",),
    )
    drivers: list[ModbusDriver] = []

    def factory(candidate: Device, candidate_table: PointTable) -> ProtocolPort:
        driver = ModbusDriver(
            candidate.endpoint,
            candidate_table,
            {"word_order": "big_endian", "timeout": 2.0},
        )
        drivers.append(driver)
        return cast(ProtocolPort, driver)

    publisher = RecordingPublisher()
    runtime = CollectorAcquisition(factory, cast(Any, publisher))
    plan = AcquisitionPlan(
        "site",
        (
            DevicePlan(
                device,
                table,
                0.05,
                "START",
                "poll",
                device_type="device_type_component",
                point_table_id=table.point_table_id,
                task_id="task-component",
                device_config_id="device_farm-a_v1.0.0",
            ),
        ),
        2.0,
        2.0,
        0.05,
    )
    await runtime.start(plan, revision="r1")
    try:
        key = (str(device.device_id), "task-component")
        await _wait_until(lambda: bool(publisher.batches))
        original = runtime.workers[key]

        await runtime.switch_task_state(plan, revision="r2")

        assert runtime.workers[key] is original
        assert len(drivers) == 1
        await _wait_until(lambda: len(publisher.batches) >= 2)
    finally:
        await runtime.stop()


@pytest.mark.asyncio
async def test_watchdog_reconnect_preserves_modbus_read_plan(
    modbus_server: ModbusMockServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    table = _table(_point("speed", 100), table_id="pt_watchdog_v1")
    driver = ModbusDriver(ConnectionEndpoint("127.0.0.1", modbus_server.port), table, {})

    async def health() -> ConnectionHealth:
        return ConnectionHealth(healthy=driver.is_open())

    async def forbidden(*args: object, **kwargs: object) -> None:
        pytest.fail("重连不得重装点表")

    monkeypatch.setattr(ModbusDriver, "update_point_table", forbidden)
    watchdog = WatchdogUseCase(
        health=health,
        close=driver.close,
        connect=driver.connect,
        interval=1,
        health_timeout=2,
        connect_timeout=5,
    )
    await driver.connect()
    try:
        keys = ("speed",)
        original = await driver.read_many(keys)
        plan = driver._read_plan_cache[keys]
        previous = driver._session
        generation = driver._active_version
        await watchdog.reconnect()
        assert driver.is_open() and driver._session is not previous
        assert driver._read_plan_cache[keys] is plan
        assert driver._active_version == generation
        assert driver._point_table is table
        assert (await driver.read_many(keys))[0].value == original[0].value
    finally:
        await driver.close()
