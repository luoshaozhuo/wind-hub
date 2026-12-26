"""Device-wide Kafka binary validation and physical column ordering."""

import pytest

from core.domain.kafka_wire import WideDataLevel
from storage_service.domain.quality_bitmap import unpack_quality_bitmap
from storage_service.domain.wide_record import WideRecord
from tests.support.kafka_wire import build_record, encode_record, point_entry

_COLUMNS = ("active_power", "rotor_speed", "wind_speed")


pytestmark = [pytest.mark.unit, pytest.mark.functional]


def _payload() -> dict[str, object]:
    return build_record(
        [
            point_entry("active_power", None, quality="bad"),
            point_entry("rotor_speed", 12.3),
            point_entry("wind_speed", 8.2),
        ],
        batch_id="batch-record",
        wind_farm_id="farm_a",
        device_config_id="device_prod-a.0.1",
        device_id="wtg_001",
        data_level="protocol",
        sample_time="2026-11-25T12:00:00.100000Z",
        publish_time="2026-11-25T12:00:01Z",
    )


def test_record_is_one_complete_device_row_in_physical_column_order() -> None:
    row = WideRecord.from_wire(encode_record(_payload()), physical_points=_COLUMNS)
    assert row.data_level is WideDataLevel.PROTOCOL
    assert row.point_ids == _COLUMNS and row.values == (None, 12.3, 8.2)
    assert unpack_quality_bitmap(row.quality_bitmap, 3) == (2, 1, 1)
    assert row.sample_time_us == 1795608000100000


@pytest.mark.parametrize(
    "columns", [(), ("p",), ("a", "b"), ("a", "a", "b"), ("a", "b", "c", "d"), ("c", "b", "a")]
)
def test_inconsistent_physical_layout(columns: tuple[str, ...]) -> None:
    with pytest.raises(ValueError):
        WideRecord.from_wire(encode_record(_payload()), physical_points=columns)


@pytest.mark.parametrize(
    "bad",
    [
        b"",
        b"{}",
        b"[]",
        b'{"points":[{"value":1,"value":2}]}',
        b"WHKR",
        b"WHKR\xff\xff{}",
        b"WHKR\0\2[]",
    ],
)
def test_reject_unbound_payload(bad: bytes) -> None:
    with pytest.raises(ValueError):
        WideRecord.from_wire(bad, physical_points=_COLUMNS)


@pytest.mark.parametrize("level", ["engineering", "", None, "Protocol", 1, False])
def test_invalid_level(level: object) -> None:
    record = _payload()
    record["data_level"] = level
    with pytest.raises(ValueError):
        WideRecord.from_wire(encode_record(record), physical_points=_COLUMNS)


@pytest.mark.parametrize(
    "change", ["tail", "short", "quality", "nan", "infinite", "tag", "bad-null", "mask"]
)
def test_invalid_body(change: str) -> None:
    raw = bytearray(encode_record(_payload()))
    pos = 6 + int.from_bytes(raw[4:6], "big")
    if change == "tail":
        raw.extend(b"x")
    elif change == "short":
        raw.pop()
    elif change == "quality":
        raw[pos + 4] = 2
    elif change == "mask":
        raw[pos + 5] |= 192
    elif change == "bad-null":
        raw[pos + 5] &= 3
    elif change == "tag":
        raw[pos + 6] = 255
    else:
        import struct

        raw[-8:] = struct.pack(">d", float("nan" if change == "nan" else "inf"))
    with pytest.raises(ValueError):
        WideRecord.from_wire(bytes(raw), physical_points=_COLUMNS)
