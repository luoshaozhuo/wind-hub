"""Sink Kafka binary complete-device encoding matches Storage's wide decoder."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from collector.application.batch_builder import BatchBuilder
from contracts.sample_batch import SampleBatch, SampleItem
from core.application.protocol_contract import ProtocolSample
from core.domain.kafka_wire import WideDataLevel
from core.domain.ordered_record import OrderedRecord
from sink_service.application.business_projection import BusinessValue
from sink_service.application.delivery_point import project_cycle
from sink_service.infrastructure.adapters.outbound.kafka_wire import encode_kafka_wide
from storage_service.domain.wide_record import WideRecord
from storage_service.domain.wide_row import bind_wide_row
from storage_service.domain.wide_schema import PhysicalPoint, WideSchema
from tests.support.frame import unpack
from tests.support.kafka_wire import decoded
from tests.support.semantic_identity import synthetic_device_config_id, synthetic_point_table_id

pytestmark = [pytest.mark.module, pytest.mark.functional]

_MOMENT = datetime(2026, 11, 22, 1, 2, 3, 456789, tzinfo=UTC)
_DEVICE_ID = synthetic_device_config_id("device_farm-f6")
_POINT = "point.active_power"


def _batch(raw_payload_hex: str | None = None) -> SampleBatch:
    item = SampleItem(
        point_id=_POINT,
        sample_id="sample-f6-0001",
        value=12.5,
        quality="good",
        sample_time=_MOMENT,
        receive_time=_MOMENT,
        raw_payload_hex=raw_payload_hex,
    )
    return SampleBatch(
        batch_id="batch-f6",
        mode="reliable",
        wind_farm_id="farm-f6",
        collector_id="collector-f6",
        task_id="task-f6",
        device_type="WTG",
        device_id="WTG-f6",
        point_table_id=synthetic_point_table_id("point_table_storage-points.0.0"),
        device_config_id=_DEVICE_ID,
        sample_time=_MOMENT,
        publish_time=_MOMENT,
        samples=(item,),
    )


def _wire(
    batch: SampleBatch,
    items: tuple[SampleItem, ...],
    *,
    level: str,
    projection: dict[str, BusinessValue] | None = None,
) -> bytes:
    return encode_kafka_wide(
        project_cycle(batch, items, level, projection),
        delivery_id="history",
        device_index=0,
        device_config_id=_DEVICE_ID,
        # point_id 保持源物理点身份；BUSINESS 业务身份只进 business_point_id。
        physical_points=(_POINT,),
        point_types={_POINT: "float64"},
    )


def _decode(wire: bytes, *, level: WideDataLevel) -> WideRecord:
    row = WideRecord.from_ordered(decoded(wire, _batch(), level.value), (_POINT,))
    assert row.data_level is level
    assert row.device_config_id == _DEVICE_ID
    assert row.device_id == "WTG-f6"
    assert row.wind_farm_id == "farm-f6"
    return row


def test_protocol_roundtrip_uses_complete_device_row() -> None:
    batch = _batch()
    row = _decode(_wire(batch, batch.samples, level="protocol"), level=WideDataLevel.PROTOCOL)
    assert row.values == (12.5,)
    assert row.sample_time_us == 1_795_309_323_456_789


def test_business_roundtrip_requires_verified_projection() -> None:
    batch = _batch()
    projection = {
        _POINT: BusinessValue(
            business_point_id="bp.active_power",
            unit="kW",
            value=25.0,
        )
    }
    wire = _wire(batch, batch.samples, level="business", projection=projection)
    entry = (
        decoded(wire, batch, "business")
        .business({_POINT: ("bp.active_power", "kW")}, batch.point_table_id, batch.device_type)
        .points[_POINT]
    )
    assert entry["point_id"] == _POINT
    assert entry["business_point_id"] == "bp.active_power"
    assert entry["unit"] == "kW"
    row = _decode(wire, level=WideDataLevel.BUSINESS)
    assert row.point_ids == (_POINT,)
    assert row.values == (25.0,)
    with pytest.raises(ValueError, match="BUSINESS requires"):
        _wire(batch, batch.samples, level="business")


def test_raw_roundtrip_preserves_original_bytes() -> None:
    original = b"\x00\x2a\xff\x80"
    batch = _batch(raw_payload_hex=original.hex())
    row = _decode(_wire(batch, batch.samples, level="raw"), level=WideDataLevel.RAW)
    schema = WideSchema.build(
        point_table_id=batch.point_table_id,
        data_level=WideDataLevel.RAW,
        points=(PhysicalPoint(_POINT, "VARBINARY(4)"),),
        max_row_bytes=65536,
    )
    bound = bind_wide_row(row, schema)
    assert bound.values == (original,)


def test_missing_raw_source_bytes_cannot_be_fabricated() -> None:
    batch = _batch()
    with pytest.raises(ValueError, match="original bytes"):
        _wire(batch, batch.samples, level="raw")


def test_collector_preserves_driver_payload_through_wide_wire() -> None:
    original = b"\x00\x01\xff\x80"
    sample = ProtocolSample(
        point_id=_POINT,
        value=12.5,
        timestamp=_MOMENT,
        receive_time=_MOMENT,
        raw_payload=original,
    )
    builder = BatchBuilder(
        site_id="farm-f6",
        collector_id="collector-f6",
        delivery="reliable",
        max_staleness_ms=500,
        max_samples_per_batch=500,
        max_batch_bytes=1048576,
    )
    built = builder.pack(
        "WTG-f6",
        (sample,),
        device_type="WTG",
        point_table_id=synthetic_point_table_id("point_table_storage-points.0.0"),
        task_id="collector-task-f6",
        device_config_id=_DEVICE_ID,
        sample_time=_MOMENT,
        expected_point_ids=(_POINT,),
    )
    assert len(built) == 1
    decoded = unpack(built[0])
    row = _decode(_wire(decoded, decoded.samples, level="raw"), level=WideDataLevel.RAW)
    assert row.values == (original.hex(),)


def test_old_point_record_and_engineering_level_are_rejected() -> None:
    batch = _batch()
    with pytest.raises(ValueError, match="data level"):
        _wire(batch, batch.samples, level="engineering")
    with pytest.raises(ValueError, match="历史批次"):
        OrderedRecord.decode_batch(b'{"schema_version":2,"wind_farm_id":"farm"}', {}, 0)
