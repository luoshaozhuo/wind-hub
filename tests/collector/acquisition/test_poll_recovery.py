"""轮询故障后的监督恢复。"""

import asyncio
from typing import cast

import pytest

from collector.application.acquisition import DevicePlan, DeviceWorker
from core.application import ProtocolPort, ProtocolSample, Quality
from tests.collector.acquisition.test_acquisition_runtime import FakeDriver, FakePublisher, _device

pytestmark = [pytest.mark.module, pytest.mark.reliability]


@pytest.mark.asyncio
@pytest.mark.parametrize("persistent", [False, True])
async def test_poll_failure_reconnects_once_before_next_watchdog(persistent: bool) -> None:
    """单次协议异常后会话仍开，不能空等整个巡检周期。"""

    class FailingDriver(FakeDriver):
        async def read_many(self, point_ids: tuple[str, ...]) -> tuple[ProtocolSample, ...]:
            samples = await super().read_many(point_ids)
            if self.reads == 2 or (persistent and self.reads > 2):
                raise OSError("read failed")
            return samples

    device, table, device_type, point_table_id = _device()
    driver = FailingDriver()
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
        watchdog_interval=5.0,
    )
    await worker.start()
    try:
        async with asyncio.timeout(1):
            if persistent:
                while len(publisher.received) < 3 or driver.open:
                    await asyncio.sleep(0.005)
                await asyncio.sleep(0.08)
                assert driver.connects == 2
                assert not driver.open
                assert [items[0].quality for _, items in publisher.received] == [
                    Quality.GOOD,
                    Quality.BAD,
                    Quality.BAD,
                ]
                return
            while len(publisher.received) < 4:
                await asyncio.sleep(0.005)
        assert [items[0].quality for _, items in publisher.received[:4]] == [
            Quality.GOOD,
            Quality.BAD,
            Quality.GOOD,
            Quality.GOOD,
        ]
        assert driver.connects == 2
        assert worker.actual_state == "RUNNING"
    finally:
        await worker.stop()
    assert not driver.open
