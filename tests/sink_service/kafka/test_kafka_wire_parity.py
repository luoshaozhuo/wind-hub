"""Independent Sink Kafka JSON v3 encoding parity with physical wide records."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta, timezone

import pytest

from contracts.sample_batch import SampleBatch, SampleItem
from core.domain.kafka_wire import parse_wide_envelope
from sink_service.application.business_projection import BusinessValue
from sink_service.application.delivery_point import project_cycle
from sink_service.infrastructure.adapters.outbound.kafka_wire import encode_kafka_wide
from storage_service.domain.wide_record import WideRecord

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
        device_config_id=CONFIG_ID,
        # point_id 始终是源物理点身份；BUSINESS 业务身份只进 business_point_id。
        physical_points=("p000",),
        point_types={"p000": declared_type},
    )


def _reference_typed(value: int | float | bool | str | None) -> tuple[str | None, object]:
    """独立于生产实现的冻结原生类型映射。"""
    if value is None:
        return None, None
    if type(value) is bool:
        return "bool", value
    if type(value) is int:
        return "i64", str(value)
    if type(value) is float:
        return "f64", value
    return "text", value


def _reference_record_id() -> str:
    identity = json.dumps(
        [3, "b-parity", "protocol", FARM, DEVICE, CONFIG_ID, POINT_TABLE],
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return "rec_" + hashlib.sha256(identity).hexdigest()


def _reference_timestamp(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


@pytest.mark.parametrize("value", VALUES)
@pytest.mark.parametrize("sample_time", TIMES)
def test_wide_protocol_bytes_match_independent_reference(
    value: int | float | bool | str | None,
    sample_time: datetime,
) -> None:
    batch = _batch(value, sample_time)
    decoded = SampleBatch.decode(batch.encode(), "reliable", subject=batch.subject())
    wire = _encode(decoded, declared_type=_declared_type(value))
    value_type, wire_value = _reference_typed(value)
    expected = {
        "schema_version": 3,
        "record_id": _reference_record_id(),
        "batch_id": "b-parity",
        "wind_farm_id": FARM,
        "collector_id": "collector-1",
        "task_id": "task-r9",
        "device_id": DEVICE,
        "device_type": "wind_turbine",
        "device_config_id": CONFIG_ID,
        "point_table_id": POINT_TABLE,
        "data_level": "protocol",
        "sample_time": _reference_timestamp(sample_time),
        "publish_time": _reference_timestamp(NOW),
        "points": [
            {
                "point_id": "p000",
                "sample_id": "s-parity-0",
                "business_point_id": None,
                "unit": None,
                "quality": "good",
                "value_type": value_type,
                "value": wire_value,
            }
        ],
    }
    reference = json.dumps(
        expected,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")
    assert wire == reference
    row = WideRecord.from_kafka_json(wire, physical_points=("p000",))
    assert row.values == (value,)


def test_wide_wire_has_the_frozen_fourteen_member_envelope() -> None:
    payload = json.loads(_encode(_batch(1.5, TIMES[0])))
    assert list(payload) == [
        "schema_version",
        "record_id",
        "batch_id",
        "wind_farm_id",
        "collector_id",
        "task_id",
        "device_id",
        "device_type",
        "device_config_id",
        "point_table_id",
        "data_level",
        "sample_time",
        "publish_time",
        "points",
    ]
    assert payload["schema_version"] == 3
    assert payload["record_id"] == _reference_record_id()
    assert payload["points"] == [
        {
            "point_id": "p000",
            "sample_id": "s-parity-0",
            "business_point_id": None,
            "unit": None,
            "quality": "good",
            "value_type": "f64",
            "value": 1.5,
        }
    ]


def test_protocol_rejects_business_projection() -> None:
    batch = _batch(1.0, TIMES[0])
    with pytest.raises(ValueError, match="RAW/PROTOCOL"):
        _encode(batch, projection={"s-parity-0": object()})  # type: ignore[dict-item]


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
        "s-parity-0": BusinessValue(
            business_point_id="bp.p000",
            unit="kilowatt",
            value=2.5,
        ),
    }
    raw = _encode(batch, level="business", projection=projection)
    parsed = parse_wide_envelope(raw)
    assert tuple(parsed.points) == ("p000",)
    entry = parsed.points["p000"]
    assert entry["point_id"] == "p000"
    assert entry["business_point_id"] == "bp.p000"
    assert entry["unit"] == "kilowatt"
    row = WideRecord.from_kafka_json(raw, physical_points=("p000",))
    assert row.values == (2.5,)
    assert row.point_ids == ("p000",)


@pytest.mark.parametrize("bad_payload", [b"not-json", b'{"schema_version":3,"points":NaN}'])
def test_invalid_sample_batch_is_rejected_upstream(bad_payload: bytes) -> None:
    with pytest.raises(Exception):  # noqa: BLE001, B017 - strict upstream payload boundary
        SampleBatch.decode(bad_payload, mode="reliable")


def test_sink_exposes_only_device_wide_history_encoder() -> None:
    from sink_service.application.reliable_engine import ReliableDeliveryEngine
    from sink_service.infrastructure.adapters.outbound import kafka_wire
    from sink_service.infrastructure.reliable_runtime import CurrentReliableDeliveryRuntime

    assert callable(kafka_wire.encode_kafka_wide)
    assert not hasattr(kafka_wire, "encode_kafka_points")
    assert not hasattr(ReliableDeliveryEngine, "_encode_kafka_points")
    assert hasattr(CurrentReliableDeliveryRuntime, "_encode_kafka_wide")
