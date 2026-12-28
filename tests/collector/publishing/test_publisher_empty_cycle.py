"""Publisher entry: Reliable empty cycles must not be dropped before packing."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from collector.infrastructure.adapters.outbound.publisher import CollectorPublisher
from tests.support.frame import unpack

# 合成语义身份：线协议只接受内容哈希 ID，不使用已退役的版本字符串。
_POINT_TABLE_ID = "pt_" + "a" * 64
_DEVICE_CONFIG_ID = "dev_" + "b" * 64


pytestmark = [pytest.mark.module, pytest.mark.functional, pytest.mark.mock_service]


class _Connection:
    def __init__(self) -> None:
        self.published: list[tuple[str, bytes]] = []
        self.is_connected = True

    async def publish(self, subject: str, payload: bytes) -> None:
        self.published.append((subject, payload))

    async def drain(self) -> None:
        return None

    async def close(self) -> None:
        return None


def _publisher(delivery: str) -> CollectorPublisher:
    return CollectorPublisher(
        servers=["nats://127.0.0.1:4222"],
        site_id="farm-a",
        collector_id="collector-1",
        delivery=delivery,
        max_staleness_ms=500,
    )


async def test_reliable_empty_cycle_is_packed_as_not_collected() -> None:
    publisher = _publisher("reliable")
    publisher._connection = _Connection()
    await publisher.publish(
        device_id="wtg_001",
        samples=(),
        device_type="wind",
        point_table_id=_POINT_TABLE_ID,
        task_id="task01",
        device_config_id=_DEVICE_CONFIG_ID,
        sample_time=datetime(2026, 11, 25, 12, tzinfo=UTC),
        expected_point_ids=("wind_speed", "active_power"),
    )
    # The empty reliable cycle is admitted and packed, not silently dropped.
    batch = unpack(publisher._queue.get_nowait())
    assert [point.point_id for point in batch.samples] == ["active_power", "wind_speed"]
    assert all(point.quality == "not_collected" for point in batch.samples)


async def test_realtime_empty_cycle_produces_no_batch() -> None:
    publisher = _publisher("realtime")
    publisher._connection = _Connection()
    await publisher.publish(
        device_id="wtg_001",
        samples=(),
        device_type="wind",
        point_table_id=_POINT_TABLE_ID,
        task_id="task01",
        device_config_id=_DEVICE_CONFIG_ID,
        sample_time=datetime(2026, 11, 25, 12, tzinfo=UTC),
        expected_point_ids=("wind_speed", "active_power"),
    )
    assert publisher._queue.empty()
