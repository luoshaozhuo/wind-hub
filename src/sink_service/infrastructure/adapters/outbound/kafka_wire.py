"""Strict frozen Kafka JSON v3 complete-device producer contract."""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Literal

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


def _typed_value(value: object) -> tuple[str | None, object]:
    if value is None:
        return None, None
    if type(value) is bool:
        return "bool", value
    if type(value) is int:
        if -(2**63) <= value <= 2**63 - 1:
            return "i64", str(value)
        if 0 <= value <= 2**64 - 1:
            return "u64", str(value)
        raise ValueError("integer exceeds frozen 64-bit Kafka range")
    if type(value) is float:
        if not math.isfinite(value):
            raise ValueError("non-finite Kafka numeric payload")
        return "f64", value
    if type(value) is str:
        return "text", value
    raise ValueError("unsupported Kafka scalar value type")


def encode_kafka_wide(
    batch: SampleBatch,
    items: tuple[SampleItem, ...],
    *,
    device_config_id: str,
    physical_points: tuple[str, ...],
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
    if len(by_point) != len(items) or set(by_point) != set(physical_points):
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
            value_type, value = _typed_value(value)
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
