"""Device-wide Kafka JSON v3 validation and physical column ordering."""

import json

import pytest

from core.domain.kafka_wire import WideDataLevel
from storage_service.domain.quality_bitmap import unpack_quality_bitmap
from storage_service.domain.wide_record import WideRecord
from tests.support.kafka_wire_v3 import build_record, point_entry

_COLUMNS = ("active_power", "wind_speed", "rotor_speed")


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
        device_config_id="device_prod-a_v1.0.1",
        device_id="wtg_001",
        data_level="protocol",
        sample_time="2026-11-25T12:00:00.100000Z",
        publish_time="2026-11-25T12:00:01Z",
    )


def _decode(value: dict[str, object], columns: tuple[str, ...]) -> WideRecord:
    return WideRecord.from_kafka_json(json.dumps(value).encode("utf-8"), physical_points=columns)


def test_record_is_one_complete_device_row_in_physical_column_order() -> None:
    row = _decode(_payload(), _COLUMNS)
    assert row.data_level is WideDataLevel.PROTOCOL
    assert row.point_ids == _COLUMNS
    assert row.values == (None, 8.2, 12.3)
    assert unpack_quality_bitmap(row.quality_bitmap, 3) == (2, 1, 1)
    assert row.sample_time_us == 1795608000100000


@pytest.mark.parametrize("missing", ["active_power", "wind_speed"])
def test_missing_point_is_not_interpolated(missing: str) -> None:
    payload = _payload()
    points = payload["points"]
    assert isinstance(points, list)
    payload["points"] = [entry for entry in points if entry["point_id"] != missing]
    with pytest.raises(ValueError, match="complete physical point set"):
        _decode(payload, _COLUMNS)


def test_unknown_point_is_rejected() -> None:
    payload = _payload()
    points = payload["points"]
    assert isinstance(points, list)
    points.append(point_entry("extraneous", 0.0))
    points.sort(key=lambda entry: str(entry["point_id"]).encode("utf-8"))
    with pytest.raises(ValueError, match="complete physical point set"):
        _decode(payload, _COLUMNS)


def test_duplicate_json_members_are_rejected() -> None:
    wire = (
        b'{"schema_version":3,"schema_version":3,'
        b'"record_id":"rec_' + b"a" * 64 + b'",'
        b'"batch_id":"b","wind_farm_id":"farm","collector_id":"c","task_id":"t",'
        b'"device_id":"d","device_type":"wind_turbine","device_config_id":"dev",'
        b'"point_table_id":"pt","data_level":"raw","sample_time":"2026-11-25T00:00:00Z",'
        b'"publish_time":"2026-11-25T00:00:01Z",'
        b'"points":[{"point_id":"p","sample_id":null,"business_point_id":null,'
        b'"unit":null,"quality":"not_collected","value_type":null,"value":null}]}'
    )
    with pytest.raises(ValueError, match="duplicate JSON member"):
        WideRecord.from_kafka_json(wire, physical_points=("p",))


def test_invalid_point_value_or_quality_is_rejected() -> None:
    cases = (
        point_entry("wind_speed", 8.2, quality="excellent"),
        point_entry("wind_speed", 8.2, quality=True),  # type: ignore[arg-type]
        {
            "point_id": "wind_speed",
            "sample_id": "s-wind_speed",
            "business_point_id": None,
            "unit": None,
            "quality": "good",
            "value_type": "f64",
            "value": float("nan"),
        },
        {
            "point_id": "wind_speed",
            "sample_id": "s-wind_speed",
            "business_point_id": None,
            "unit": None,
            "quality": "good",
            "value_type": "f64",
            "value": [1],
        },
    )
    for entry in cases:
        payload = _payload()
        points = payload["points"]
        assert isinstance(points, list)
        payload["points"] = [
            entry if existing["point_id"] == "wind_speed" else existing for existing in points
        ]
        with pytest.raises(ValueError):
            _decode(payload, _COLUMNS)


def test_not_collected_requires_null_value() -> None:
    payload = _payload()
    points = payload["points"]
    assert isinstance(points, list)
    for entry in points:
        if entry["point_id"] == "wind_speed":
            entry["quality"] = "not_collected"
            entry["sample_id"] = None
            entry["value_type"] = "f64"
            entry["value"] = 8.2
    with pytest.raises(ValueError, match="NOT_COLLECTED must have NULL"):
        _decode(payload, _COLUMNS)


@pytest.mark.parametrize("version", [1, 2, "3", None])
def test_legacy_point_json_versions_are_never_upgraded(version: object) -> None:
    payload = _payload()
    payload["schema_version"] = version
    with pytest.raises(ValueError, match="Kafka JSON v3 envelope"):
        _decode(payload, _COLUMNS)


@pytest.mark.parametrize("level", ["engineering", "PROTOCOL"])
def test_wide_device_level_rejects_legacy_aliases(level: str) -> None:
    payload = _payload()
    payload["data_level"] = level
    with pytest.raises(ValueError, match="unsupported device-wide data level"):
        _decode(payload, _COLUMNS)


def test_empty_data_level_is_rejected() -> None:
    payload = _payload()
    payload["data_level"] = ""
    with pytest.raises(ValueError, match="missing Kafka identity data_level"):
        _decode(payload, _COLUMNS)


def test_duplicate_nested_wire_member_rejected() -> None:
    from core.domain.kafka_wire import parse_wide_envelope

    with pytest.raises(ValueError, match="duplicate JSON member: value"):
        parse_wide_envelope(b'{"points":[{"value":1,"value":2}]}')


def test_point_member_order_does_not_change_contract() -> None:
    payload = _payload()
    points = payload["points"]
    assert isinstance(points, list)
    expected = _decode(payload, _COLUMNS)
    payload["points"] = [dict(reversed(tuple(point.items()))) for point in points]
    assert _decode(payload, _COLUMNS) == expected
    reordered = payload["points"]
    assert isinstance(reordered, list)
    reordered[0]["extra"] = reordered[0].pop("unit")
    with pytest.raises(ValueError, match="seven-field"):
        _decode(payload, _COLUMNS)
