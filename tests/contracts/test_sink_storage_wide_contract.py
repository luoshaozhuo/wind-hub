"""Sink Kafka device record round trips through Storage's strict decoder."""

from datetime import UTC, datetime

import pytest

from contracts.sample_batch import SampleBatch, SampleItem
from sink_service.application.delivery_point import project_cycle
from sink_service.infrastructure.adapters.outbound.kafka_wire import encode_kafka_wide
from storage_service.domain.quality_bitmap import unpack_quality_bitmap
from storage_service.domain.wide_record import WideRecord
from tests.support.kafka_wire import decoded

pytestmark = [pytest.mark.module, pytest.mark.functional]

# 合成语义身份：线协议只接受内容哈希 ID，不使用已退役的版本字符串。
_POINT_TABLE_ID = "pt_" + "a" * 64
_DEVICE_CONFIG_ID = "dev_" + "b" * 64


def test_sink_storage_wide_contract() -> None:
    now = datetime(2026, 11, 25, 12, 0, 0, 100000, tzinfo=UTC)
    batch = SampleBatch(
        batch_id="batch_01",
        mode="reliable",
        wind_farm_id="farm_a",
        collector_id="collector_a",
        task_id="task_a",
        device_type="wind",
        device_id="wtg_001",
        point_table_id=_POINT_TABLE_ID,
        device_config_id=_DEVICE_CONFIG_ID,
        sample_time=now,
        publish_time=now,
        samples=(
            SampleItem(
                point_id="wind_speed",
                sample_id="s1",
                value=8.2,
                quality="good",
                sample_time=now,
            ),
            SampleItem(
                point_id="active_power",
                sample_id="s2",
                value=None,
                quality="bad",
                sample_time=now,
            ),
        ),
    )
    columns = ("active_power", "wind_speed")
    wire = encode_kafka_wide(
        project_cycle(batch, batch.samples, "protocol"),
        delivery_id="history",
        device_index=0,
        device_config_id=_DEVICE_CONFIG_ID,
        physical_points=columns,
        point_types={"active_power": "float64", "wind_speed": "float64"},
    )
    row = WideRecord.from_ordered(decoded(wire, batch), columns)
    assert row.values == (None, 8.2)
    assert row.point_ids == columns
    assert row.sample_time_us == 1795608000100000
    assert tuple(unpack_quality_bitmap(row.quality_bitmap, 2)) == (2, 1)
    assert row.device_config_id == _DEVICE_CONFIG_ID
