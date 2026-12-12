"""Strict frozen Kafka JSON v3 complete-device producer contract."""

from __future__ import annotations

import hashlib
import json
import math
import struct
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Literal, cast

from contracts.sample_batch import SampleBatch, SampleItem
from sink_service.application.business_projection import BusinessValue

DataLevel = Literal["raw", "protocol", "business"]
_QUALITY = {"not_collected", "good", "bad", "uncertain"}


def _json_timestamp(value: datetime) -> str:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("wide timestamps must be timezone-aware")
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _encode(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def encode_kafka_wide_key(wind_farm_id: str, device_id: str) -> bytes:
    """Stable partition routing across all levels for one device."""
    for identity in (wind_farm_id, device_id):
        if (
            not isinstance(identity, str)
            or not identity
            or ":" in identity
            or len(identity.encode()) > 256
        ):
            raise ValueError("invalid Kafka source device identity")
    return f"{wind_farm_id}:{device_id}".encode()


def _typed_value(value: object, declared_type: str) -> tuple[str | None, object]:
    """Encode according to immutable PointTable type, never Python inference."""
    if value is None:
        return None, None
    if declared_type == "bool":
        if type(value) is not bool:
            raise ValueError("historical bool point requires boolean value")
        return "bool", value
    if declared_type == "str":
        if type(value) is not str:
            raise ValueError("historical text point requires string value")
        return "text", value
    if declared_type in ("float32", "float64"):
        if type(value) not in (float, int):
            raise ValueError("historical floating point requires finite numeric value")
        number = float(cast("float | int", value))
        if not math.isfinite(number):
            raise ValueError("historical floating point requires finite numeric value")
        if type(value) is int and abs(value) > 2**53:
            raise ValueError("historical floating point would lose integer precision")
        if declared_type == "float32":
            try:
                narrowed = struct.unpack(">f", struct.pack(">f", number))[0]
            except OverflowError as exc:
                raise ValueError("historical float32 point exceeds physical range") from exc
            if not math.isfinite(narrowed):
                raise ValueError("historical float32 point exceeds physical range")
        return "f64", number
    ranges = {
        "int8": (-(2**7), 2**7 - 1),
        "uint8": (0, 2**8 - 1),
        "int16": (-(2**15), 2**15 - 1),
        "uint16": (0, 2**16 - 1),
        "int32": (-(2**31), 2**31 - 1),
        "uint32": (0, 2**32 - 1),
        "int64": (-(2**63), 2**63 - 1),
        "uint64": (0, 2**64 - 1),
    }
    bounds = ranges.get(declared_type)
    if bounds is None or type(value) is not int or not bounds[0] <= value <= bounds[1]:
        raise ValueError("Kafka scalar conflicts with historical PointTable type")
    return ("u64" if declared_type.startswith("uint") else "i64"), str(value)


def encode_kafka_wide(
    batch: SampleBatch,
    items: tuple[SampleItem, ...],
    *,
    device_config_id: str,
    physical_points: tuple[str, ...],
    point_types: Mapping[str, str],
    data_level: DataLevel,
    business_values: Mapping[str, BusinessValue] | None = None,
) -> bytes:
    """One immutable device-cycle record; always retain original point IDs."""
    if data_level not in ("raw", "protocol", "business"):
        raise ValueError("unknown Kafka data level")
    if device_config_id != batch.device_config_id or not device_config_id:
        raise ValueError("source device configuration identity mismatch")
    encode_kafka_wide_key(batch.wind_farm_id, batch.device_id)
    if (
        not items
        or not physical_points
        or len(set(physical_points)) != len(physical_points)
        or items != batch.samples
    ):
        raise ValueError("Kafka requires one entire immutable device source batch")
    by_point = {item.point_id: item for item in items}
    if (
        len(by_point) != len(items)
        or set(by_point) != set(physical_points)
        or set(point_types) != set(physical_points)
    ):
        raise ValueError("Kafka point set incomplete or duplicated")
    if any(item.sample_time != batch.sample_time for item in items):
        raise ValueError("Kafka source samples have inconsistent timestamps")
    if data_level == "business":
        if business_values is None or set(business_values) != {item.sample_id for item in items}:
            raise ValueError("BUSINESS requires complete historical projection")
    elif business_values is not None:
        raise ValueError("RAW/PROTOCOL cannot include business projections")

    points: list[dict[str, object]] = []
    for point_id in sorted(physical_points, key=lambda name: name.encode()):
        sample = by_point[point_id]
        if sample.quality not in _QUALITY:
            raise ValueError("unsupported Kafka quality")
        missing = sample.quality == "not_collected"
        business_point_id: str | None = None
        unit: str | None = None
        value: object = sample.value
        if data_level == "raw":
            if not missing:
                value = sample.raw_payload_hex
                if value is not None and (
                    len(value) % 2 or not value or any(c not in "0123456789abcdef" for c in value)
                ):
                    raise ValueError("RAW requires canonical original bytes")
                if sample.quality == "good" and value is None:
                    raise ValueError("RAW good quality lacks original bytes")
            else:
                value = None
            value_type = "bytes" if value is not None else None
        else:
            if data_level == "business":
                assert business_values is not None
                projection = business_values[sample.sample_id]
                business_point_id = projection.business_point_id
                unit = projection.unit
                if not business_point_id or not unit:
                    raise ValueError("BUSINESS requires an identity and standard unit")
                value = projection.value
            value_type, value = _typed_value(value, point_types[point_id])
        if missing:
            if value is not None:
                raise ValueError("not_collected must have NULL data")
            value_type = None
        points.append(
            {
                "point_id": point_id,
                "sample_id": None if missing else sample.sample_id,
                "business_point_id": business_point_id,
                "unit": unit,
                "quality": sample.quality,
                "value_type": value_type,
                "value": value,
            }
        )

    identity = [
        3,
        batch.batch_id,
        data_level,
        batch.wind_farm_id,
        batch.device_id,
        device_config_id,
        batch.point_table_id,
    ]
    record_id = "rec_" + hashlib.sha256(_encode(identity)).hexdigest()
    return _encode(
        {
            "schema_version": 3,
            "record_id": record_id,
            "batch_id": batch.batch_id,
            "wind_farm_id": batch.wind_farm_id,
            "collector_id": batch.collector_id,
            "task_id": batch.task_id,
            "device_id": batch.device_id,
            "device_type": batch.device_type,
            "device_config_id": device_config_id,
            "point_table_id": batch.point_table_id,
            "data_level": data_level,
            "sample_time": _json_timestamp(batch.sample_time),
            "publish_time": _json_timestamp(batch.publish_time),
            "points": points,
        }
    )
