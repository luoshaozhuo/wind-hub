"""Independent Sink Kafka binary encoding parity with physical wide records."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone

import pytest

from contracts import acquisition_frame as frame
from contracts.sample_batch import SampleBatch, SampleItem
from sink_service.application.business_projection import BusinessValue
from sink_service.application.delivery_point import project_cycle
from sink_service.infrastructure.adapters.outbound.kafka_wire import encode_kafka_wide
from storage_service.domain.wide_record import WideRecord
from tests.support.frame import layout, roundtrip, route
from tests.support.kafka_wire import binary_record, decoded, single

pytestmark = [pytest.mark.unit, pytest.mark.functional]

FARM = "farm-a"
DEVICE = "WT001"
# 合成语义身份：线协议只接受内容哈希 ID，不使用已退役的版本字符串。
POINT_TABLE = "pt_" + "a" * 64
CONFIG_ID = "dev_" + "b" * 64
NOW = datetime(2026, 11, 9, 8, 30, 1, 123456, tzinfo=UTC)

VALUES: list[int | float | bool | str | None] = [
    0,
    1,
    -17,
    2**53,
    0.0,
    1.5,
    -3.14e-9,
    1e308,
    True,
    False,
    None,
    "中文，标点·测试",
    'quote"back\\slash',
    "tab\there\nnewline\r",
    "emoji😀unicodeé",
    "{}[]:,",
    "",
    " " * 200,
]
TIMES = [
    datetime(2026, 11, 9, 8, 30, tzinfo=UTC),
    datetime(2026, 11, 9, 8, 30, 1, 120000, tzinfo=UTC),
    datetime(2026, 11, 9, 16, 30, 1, tzinfo=timezone(timedelta(hours=8))),
]


def _batch(value: int | float | bool | str | None, sampled: datetime) -> SampleBatch:
    item = SampleItem(
        point_id="p000",
        sample_id="s-parity-0",
        value=value,
        quality="good",
        sample_time=sampled,
    )
    return SampleBatch(
        batch_id="b-parity",
        mode="reliable",
        wind_farm_id=FARM,
        collector_id="collector-1",
        task_id="task-r9",
        device_type="wind_turbine",
        device_id=DEVICE,
        point_table_id=POINT_TABLE,
        device_config_id=CONFIG_ID,
        sample_time=sampled,
        publish_time=NOW,
        samples=(item,),
    )


def _declared_type(value: int | float | bool | str | None) -> str:
    """历史 PointTable 声明类型必须与样本标量一致。"""
    if type(value) is bool:
        return "bool"
    if type(value) is int:
        return "int64"
    if type(value) is float:
        return "float64"
    if type(value) is str:
        return "str"
    return "float64"


def _encode(
    batch: SampleBatch,
    *,
    level: str = "protocol",
    projection: dict[str, BusinessValue] | None = None,
    declared_type: str = "float64",
) -> bytes:
    return encode_kafka_wide(
        project_cycle(batch, batch.samples, level, projection),
        delivery_id="history",
        device_index=0,
        device_config_id=CONFIG_ID,
        # point_id 始终是源物理点身份；BUSINESS 业务身份只进 business_point_id。
        physical_points=("p000",),
        point_types={"p000": declared_type},
    )


@pytest.mark.parametrize("value", VALUES)
@pytest.mark.parametrize("sample_time", TIMES)
def test_wide_protocol_bytes_match_independent_reference(
    value: int | float | bool | str | None,
    sample_time: datetime,
) -> None:
    batch = _batch(value, sample_time)
    source = roundtrip(batch)
    data = _encode(source, declared_type=_declared_type(value))
    delta = sample_time - datetime(1970, 1, 1, tzinfo=UTC)
    assert single(data) == binary_record(
        farm=FARM,
        device=DEVICE,
        config=CONFIG_ID,
        level="protocol",
        delivery="history",
        collector="collector-1",
        task="task-r9",
        at=delta // timedelta(microseconds=1),
        values=[value],
        qualities=["good"],
    )
    row = WideRecord.from_ordered(decoded(data, batch), ("p000",))
    assert row.values == (value,)
    assert type(row.values[0]) is type(value)


def test_header_does_not_repeat_point_metadata() -> None:
    data = _encode(_batch(1.5, NOW))
    assert b"p000" not in data and b"s-parity" not in data
    h = decoded(data, _batch(1.5, NOW))
    assert h.delivery == "history" and h.task == "task-r9" and h.collector == "collector-1"
    assert h.identity.device_id == DEVICE and h.identity.device_config_id == CONFIG_ID
    assert CONFIG_ID.encode() not in data and DEVICE.encode() not in data


def test_protocol_rejects_business_projection() -> None:
    batch = _batch(1.0, TIMES[0])
    with pytest.raises(ValueError, match="RAW/PROTOCOL"):
        _encode(batch, projection={"p000": object()})  # type: ignore[dict-item]


def test_raw_requires_original_bytes() -> None:
    with pytest.raises(ValueError, match="original bytes"):
        _encode(_batch(1.0, TIMES[0]), level="raw", declared_type="float64")


def test_business_requires_complete_projection() -> None:
    batch = _batch(1.0, TIMES[0])
    with pytest.raises(ValueError, match="complete historical projection"):
        _encode(batch, level="business")
    with pytest.raises(ValueError, match="complete historical projection"):
        _encode(batch, level="business", projection={"different-id": object()})  # type: ignore[dict-item]


def test_business_projection_uses_business_point_identity() -> None:
    batch = _batch(1.0, TIMES[0])
    projection = {
        "p000": BusinessValue(
            business_point_id="bp.p000",
            unit="kilowatt",
            value=2.5,
        ),
    }
    raw = _encode(batch, level="business", projection=projection)
    parsed = decoded(raw, batch, "business").business(
        {"p000": ("bp.p000", "kilowatt")}, POINT_TABLE, "wind_turbine"
    )
    assert tuple(parsed.points) == ("p000",)
    entry = parsed.points["p000"]
    assert entry["point_id"] == "p000"
    assert entry["business_point_id"] == "bp.p000"
    assert entry["unit"] == "kilowatt"
    row = WideRecord.from_ordered(decoded(raw, batch, "business"), ("p000",))
    assert row.values == (2.5,)
    assert row.point_ids == ("p000",)


@pytest.mark.parametrize("bad_payload", [b"not-json", b'{"schema_version":3,"points":NaN}'])
def test_invalid_sample_batch_is_rejected_upstream(bad_payload: bytes) -> None:
    with pytest.raises(Exception):  # noqa: BLE001, B017 - strict upstream payload boundary
        frame.decode(
            route(_batch(1, NOW)),
            bad_payload,
            layout(_batch(1, NOW)),
            mode="reliable",
            max_samples=500,
            max_bytes=1048576,
        )


def test_sink_exposes_only_device_wide_history_encoder() -> None:
    from sink_service.application.reliable_engine import ReliableDeliveryEngine
    from sink_service.infrastructure.adapters.outbound import kafka_wire
    from sink_service.infrastructure.reliable_runtime import CurrentReliableDeliveryRuntime

    assert callable(kafka_wire.encode_kafka_wide)
    assert not hasattr(kafka_wire, "encode_kafka_points")
    assert not hasattr(ReliableDeliveryEngine, "_encode_kafka_points")
    assert hasattr(CurrentReliableDeliveryRuntime, "_encode_kafka_wide")
