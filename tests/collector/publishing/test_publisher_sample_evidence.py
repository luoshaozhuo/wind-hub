"""用实际发布字节验证样本关联，无需生产端逐点历史副本。"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from collector.infrastructure.adapters.outbound.publisher import CollectorPublisher
from core.application import ProtocolSample
from tests.support.semantic_identity import (
    synthetic_device_config_id,
    synthetic_point_table_id,
)

pytestmark = [pytest.mark.module, pytest.mark.functional, pytest.mark.mock_service]


class _FakeConnection:
    def __init__(self) -> None:
        self.published: list[tuple[str, bytes]] = []
        self.is_connected = True

    async def publish(self, subject: str, payload: bytes) -> None:
        self.published.append((subject, payload))

    async def drain(self) -> None:
        return None

    async def close(self) -> None:
        return None


def _publisher() -> CollectorPublisher:
    return CollectorPublisher(
        servers=["nats://127.0.0.1:4222"],
        site_id="farm-a",
        collector_id="collector-rt",
        delivery="realtime",
    )


def _sample(point_id: str) -> ProtocolSample:
    return ProtocolSample(point_id=point_id, value=1.0, timestamp=datetime.now(UTC))


# 合成语义身份：每类设备保持互不相同的点表内容哈希，不使用已退役的版本字符串。
_IDENTITY = {
    "WTG": ("wind_turbine", synthetic_point_table_id("point-table-wtg")),
    "PV": ("photovoltaic", synthetic_point_table_id("point-table-pv")),
    "BESS": ("battery_energy_storage", synthetic_point_table_id("point-table-bess")),
}


def _identity(device_id: str) -> dict[str, str]:
    for prefix, (device_type, point_table_id) in _IDENTITY.items():
        if device_id.startswith(prefix):
            return {"device_type": device_type, "point_table_id": point_table_id}
    return {
        "device_type": "wind_turbine",
        "point_table_id": synthetic_point_table_id("point-table-wtg"),
    }


def _pack(builder, device_id: str, samples: tuple[ProtocolSample, ...]):
    return builder.pack(
        device_id,
        samples,
        task_id=f"{device_id}-task",
        device_config_id=synthetic_device_config_id(f"device-{device_id.lower()}"),
        sample_time=datetime.now(UTC),
        expected_point_ids=tuple(sample.point_id for sample in samples),
        **_identity(device_id),
    )


@pytest.mark.parametrize("device", ["WTG01", "PV01", "BESS01"])
async def test_confirmed_frame_has_reconstructible_sample_ids(device):
    from contracts import acquisition_frame as frame
    from tests.support.frame import unpack

    publisher = _publisher()
    conn = _FakeConnection()
    publisher._connection = conn
    samples = (_sample("z"), _sample("a"))
    (first,) = _pack(publisher._builder, device, samples)
    (second,) = _pack(publisher._builder, device, samples)
    assert first.layout is second.layout
    assert not hasattr(first, "samples")
    publisher._queue.put_nowait(first)
    await publisher.start()
    await publisher._queue.join()
    assert conn.published == [(first.route.replace("wh.hist.", "wh.live."), first.payload)]
    decoded = unpack(first)
    assert [s.point_id for s in decoded.samples] == ["a", "z"]
    assert [s.sample_id for s in decoded.samples] == [first.batch_id + ".0", first.batch_id + ".1"]
    assert decoded.device_id == device
    assert frame.encode(decoded, max_samples=500, max_bytes=1048576, ttl=500) == first.payload
    assert publisher.published_samples == 2
    assert not hasattr(publisher, "_evidence")
    await publisher.stop()
