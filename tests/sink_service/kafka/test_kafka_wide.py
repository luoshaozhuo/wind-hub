"""Strict synchronized Sink Kafka binary wide-record encoding."""

from datetime import UTC, datetime, timedelta

import pytest

from contracts.sample_batch import SampleBatch, SampleItem
from core.domain.identities import BusinessPointId, PointTableId
from core.domain.point import Point, PointTable
from core.domain.value_objects import PointAccess, Protocol
from sink_service.application.business_projection import BusinessValue
from sink_service.application.delivery_point import project_cycle
from sink_service.infrastructure.adapters.outbound.kafka_wire import (
    encode_kafka_wide,
)
from tests.support.kafka_wire import decoded
from tests.support.units import KILOWATT_UNIT

# 合成语义身份：线协议只接受内容哈希 ID，不使用已退役的版本字符串。
_POINT_TABLE_ID = "pt_" + "a" * 64
_DEVICE_CONFIG_ID = "dev_" + "b" * 64
_OTHER_DEVICE_CONFIG_ID = "dev_" + "c" * 64
_POINT_TYPES = {"active_power": "float64", "wind_speed": "float64"}


pytestmark = [pytest.mark.unit, pytest.mark.functional]


def _batch() -> SampleBatch:
    stamp = datetime(2026, 11, 25, 12, tzinfo=UTC)
    return SampleBatch(
        batch_id="b1",
        mode="reliable",
        wind_farm_id="farm_a",
        collector_id="collector_a",
        task_id="task_a",
        device_type="wind_turbine",
        device_id="wtg_001",
        point_table_id=_POINT_TABLE_ID,
        device_config_id=_DEVICE_CONFIG_ID,
        sample_time=stamp,
        publish_time=stamp,
        samples=(
            SampleItem(
                point_id="wind_speed",
                sample_id="s1",
                value=8.2,
                quality="good",
                sample_time=stamp,
            ),
            SampleItem(
                point_id="active_power",
                sample_id="s2",
                value=None,
                quality="bad",
                sample_time=stamp,
            ),
        ),
    )


def test_one_device_record_with_complete_points() -> None:
    batch = _batch()
    raw = encode_kafka_wide(
        project_cycle(batch, batch.samples, "protocol"),
        delivery_id="history",
        device_index=0,
        device_config_id=_DEVICE_CONFIG_ID,
        physical_points=("active_power", "wind_speed"),
        point_types=_POINT_TYPES,
    )
    data = decoded(raw, batch)
    assert data.identity.device_config_id == _DEVICE_CONFIG_ID and data.delivery == "history"
    assert data.values(2) == ((None, 8.2), ("bad", "good"))
    assert b"active_power" not in raw and b"wind_speed" not in raw


def test_partial_device_record_is_rejected() -> None:
    batch = _batch()
    with pytest.raises(ValueError, match="immutable device source batch"):
        encode_kafka_wide(
            project_cycle(batch, batch.samples[:1], "protocol"),
            delivery_id="history",
            device_index=0,
            device_config_id=_DEVICE_CONFIG_ID,
            physical_points=("active_power", "wind_speed"),
            point_types=_POINT_TYPES,
        )


def test_mixed_logical_times_are_rejected() -> None:
    batch = _batch()
    delayed = batch.samples[1].model_copy(
        update={"sample_time": batch.samples[1].sample_time + timedelta(milliseconds=1)}
    )
    mixed = batch.model_copy(update={"samples": (batch.samples[0], delayed)})
    with pytest.raises(ValueError, match="inconsistent timestamps"):
        encode_kafka_wide(
            project_cycle(mixed, mixed.samples, "protocol"),
            delivery_id="history",
            device_index=0,
            device_config_id=_DEVICE_CONFIG_ID,
            physical_points=("active_power", "wind_speed"),
            point_types=_POINT_TYPES,
        )


def test_raw_requires_original_capture() -> None:
    batch = _batch()
    with pytest.raises(ValueError, match="original bytes"):
        encode_kafka_wide(
            project_cycle(batch, batch.samples, "raw"),
            delivery_id="history",
            device_index=0,
            device_config_id=_DEVICE_CONFIG_ID,
            physical_points=("active_power", "wind_speed"),
            point_types=_POINT_TYPES,
        )


def test_business_columns_keep_source_point_id_with_business_identity() -> None:
    batch = _batch()
    projected = {
        "wind_speed": BusinessValue("hub_wind_speed", "m_per_s", 8.2),
        "active_power": BusinessValue("grid_active_power", "kw", None),
    }
    raw = encode_kafka_wide(
        project_cycle(batch, batch.samples, "business", projected),
        delivery_id="history",
        device_index=0,
        device_config_id=_DEVICE_CONFIG_ID,
        # point_id 保持源物理点身份；业务身份进入 business_point_id/unit。
        physical_points=("active_power", "wind_speed"),
        point_types=_POINT_TYPES,
    )
    points = list(
        decoded(raw, batch, "business")
        .business(
            {
                "active_power": ("grid_active_power", "kw"),
                "wind_speed": ("hub_wind_speed", "m_per_s"),
            },
            _POINT_TABLE_ID,
            batch.device_type,
        )
        .points.values()
    )
    assert [entry["point_id"] for entry in points] == ["active_power", "wind_speed"]
    by_point = {entry["point_id"]: entry for entry in points}
    assert by_point["wind_speed"]["business_point_id"] == "hub_wind_speed"
    assert by_point["wind_speed"]["unit"] == "m_per_s"
    assert by_point["wind_speed"]["value_type"] == "f64"
    assert by_point["active_power"]["business_point_id"] == "grid_active_power"
    assert by_point["active_power"]["unit"] == "kw"
    assert by_point["active_power"]["value_type"] is None


def test_business_mapping_rejects_non_bijective_point_identities() -> None:
    # 冻结设计表 8-22：协议点与业务点唯一性必须可证明，否则拒绝 BUSINESS 投递。
    # 该唯一性在受管映射构建边界证明：PointTable 拒绝重复 business_point_id，
    # 经 HistoricalPointTable.project() 派生的 BusinessValue 因而不可能非单射。
    def _point(point_id: str, business_id: str) -> Point:
        return Point(
            point_id=point_id,
            business_point_id=BusinessPointId(business_id),
            source_unit=KILOWATT_UNIT,
            access=PointAccess.READ,
        )

    with pytest.raises(ValueError, match="duplicate business_point_id"):
        PointTable(
            PointTableId("pt_non_bijective"),
            Protocol("modbus"),
            {
                "wind_speed": _point("wind_speed", "bp.shared"),
                "active_power": _point("active_power", "bp.shared"),
            },
        )


def test_partition_uses_framed_farm_and_device() -> None:
    from zlib import crc32

    from core.domain.history_batch import partition

    assert partition("farm_a", "wtg_001", 8) == crc32(b"\x00\x06farm_a\x00\x07wtg_001") % 8
    with pytest.raises(ValueError):
        partition("", "wtg_001", 3)


@pytest.mark.parametrize("invalid", ["", "0", "123", "AA", "0g"])
def test_raw_encoder_rejects_noncanonical_source_bytes(invalid: str) -> None:
    # 冻结设计 §8.10.1.6：bytes 为小写偶数位十六进制；绕过 SampleItem 校验后
    # 设备级编码器仍拒绝非规范原始字节。
    batch = _batch()
    altered = batch.samples[0].model_copy(update={"raw_payload_hex": invalid})
    corrupted = batch.model_copy(update={"samples": (altered, batch.samples[1])})
    with pytest.raises(ValueError, match="canonical original bytes"):
        encode_kafka_wide(
            project_cycle(corrupted, corrupted.samples, "raw"),
            delivery_id="history",
            device_index=0,
            device_config_id=batch.device_config_id,
            physical_points=("active_power", "wind_speed"),
            point_types=_POINT_TYPES,
        )


def test_raw_payload_oversized_is_rejected_at_sample_batch_contract() -> None:
    # 冻结设计表 7-7：Item.raw_payload_hex 提供时 1～2048B、长度偶数；
    # 该长度上限属于 SampleBatch 契约边界，Kafka bytes 值只规定十六进制形态。
    stamp = datetime(2026, 11, 25, 12, tzinfo=UTC)
    with pytest.raises(ValueError, match="1..2048 bytes"):
        SampleItem(
            point_id="wind_speed",
            sample_id="s1",
            value=None,
            quality="good",
            sample_time=stamp,
            raw_payload_hex="aa" * 2049,
        )


def test_wide_encoder_rejects_unpinned_device_version() -> None:
    batch = _batch()
    with pytest.raises(ValueError, match="device configuration identity mismatch"):
        encode_kafka_wide(
            project_cycle(batch, batch.samples, "protocol"),
            delivery_id="history",
            device_index=0,
            device_config_id=_OTHER_DEVICE_CONFIG_ID,
            physical_points=("active_power", "wind_speed"),
            point_types=_POINT_TYPES,
        )


def test_wide_encoder_rejects_timestamp_mismatch_with_batch() -> None:
    batch = _batch()
    shifted = tuple(
        item.model_copy(update={"sample_time": batch.sample_time + timedelta(seconds=1)})
        for item in batch.samples
    )
    inconsistent = batch.model_copy(update={"samples": shifted})
    with pytest.raises(ValueError, match="inconsistent timestamps"):
        encode_kafka_wide(
            project_cycle(inconsistent, inconsistent.samples, "protocol"),
            delivery_id="history",
            device_index=0,
            device_config_id=batch.device_config_id,
            physical_points=("active_power", "wind_speed"),
            point_types=_POINT_TYPES,
        )


def test_business_uses_physical_columns_across_sample_ids() -> None:
    batch = _batch()
    values = {i.point_id: BusinessValue(i.point_id, "kW", i.value) for i in batch.samples}

    def wire(source: SampleBatch) -> bytes:
        return encode_kafka_wide(
            project_cycle(source, source.samples, "business", values),
            delivery_id="history",
            device_index=0,
            device_config_id=_DEVICE_CONFIG_ID,
            physical_points=tuple(_POINT_TYPES),
            point_types=_POINT_TYPES,
        )

    changed = tuple(
        i.model_copy(update={"sample_id": "new." + i.sample_id}) for i in reversed(batch.samples)
    )
    assert wire(batch.model_copy(update={"samples": changed})) == wire(batch)
    with pytest.raises(ValueError, match="complete historical projection"):
        project_cycle(
            batch,
            batch.samples,
            "business",
            {i.sample_id: values[i.point_id] for i in batch.samples},
        )
