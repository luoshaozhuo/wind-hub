"""Strict frozen Kafka JSON v3 record, bound to an immutable physical schema."""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, cast

from storage_service.domain.quality_bitmap import pack_quality_bitmap


class WideDataLevel(StrEnum):
    RAW = "raw"
    PROTOCOL = "protocol"
    BUSINESS = "business"


_QUALITY_BITS = {"not_collected": 0, "good": 1, "bad": 2, "uncertain": 3}
_TOP_FIELDS = frozenset(
    {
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
    }
)
_POINT_FIELDS = frozenset(
    {
        "point_id",
        "sample_id",
        "business_point_id",
        "unit",
        "quality",
        "value_type",
        "value",
    }
)


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON member: {key}")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise ValueError(f"invalid JSON numeric constant: {value}")


def _wire_timestamp(text: object) -> int:
    if not isinstance(text, str) or not re.fullmatch(
        r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?Z", text
    ):
        raise ValueError("wide timestamp requires UTC RFC3339 with Z")
    try:
        instant = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("invalid Kafka wire timestamp") from exc
    delta = instant - datetime(1970, 1, 1, tzinfo=UTC)
    return (delta.days * 86400 + delta.seconds) * 1_000_000 + delta.microseconds


def _decode_value(value_type: object, value: object) -> int | float | bool | str | None:
    if value is None:
        if value_type is not None:
            raise ValueError("NULL point must have NULL value_type")
        return None
    if value_type in ("i64", "u64"):
        if not isinstance(value, str) or not re.fullmatch(r"-?(?:0|[1-9]\d*)", value):
            raise ValueError("Kafka integer requires canonical decimal string")
        decoded = int(value)
        lower, upper = (-(2**63), 2**63 - 1) if value_type == "i64" else (0, 2**64 - 1)
        if not lower <= decoded <= upper:
            raise ValueError("Kafka integer exceeds its declared 64-bit type")
        return decoded
    if value_type == "f64":
        if type(value) not in (float, int):
            raise ValueError("Kafka f64 must be finite JSON number")
        number = float(cast("float | int", value))
        if not math.isfinite(number):
            raise ValueError("Kafka f64 must be finite JSON number")
        return number
    if value_type == "bool":
        if type(value) is not bool:
            raise ValueError("Kafka bool must be JSON boolean")
        return value
    if value_type == "text":
        if not isinstance(value, str):
            raise ValueError("Kafka text must be JSON string")
        return value
    if value_type == "bytes":
        if (
            not isinstance(value, str)
            or len(value) % 2 != 0
            or not value
            or re.fullmatch(r"[0-9a-f]+", value) is None
        ):
            raise ValueError("Kafka bytes must be canonical lowercase hex")
        return value
    raise ValueError("invalid Kafka point value_type")


@dataclass(frozen=True, slots=True)
class WideIdentity:
    wind_farm_id: str
    device_config_id: str
    device_id: str
    data_level: WideDataLevel


@dataclass(frozen=True, slots=True)
class ParsedWideEnvelope:
    identity: WideIdentity
    sample_time_us: int
    points: dict[str, dict[str, Any]]
    record_id: str
    point_table_id: str
    device_type: str


def parse_wide_envelope(raw: bytes) -> ParsedWideEnvelope:
    """Validate full identity and every point before schema allocation."""
    if len(raw) > 16 * 1024 * 1024:
        raise ValueError("Kafka wide record exceeds 16 MiB")
    try:
        data = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_unique_object,
            parse_constant=_reject_constant,
        )
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("invalid Kafka JSON v3") from exc
    if not isinstance(data, dict) or set(data) != _TOP_FIELDS:
        raise ValueError("Kafka JSON v3 envelope mismatch")
    if type(data["schema_version"]) is not int or data["schema_version"] != 3:
        raise ValueError("Kafka JSON v3 envelope required")
    for field in _TOP_FIELDS - {"schema_version", "points"}:
        value = data[field]
        if not isinstance(value, str) or not value:
            raise ValueError(f"missing Kafka identity {field}")
    if any(
        ":" in data[field] or len(data[field].encode("utf-8")) > 256
        for field in ("wind_farm_id", "device_id")
    ):
        raise ValueError("Kafka device routing identity invalid")
    try:
        level = WideDataLevel(data["data_level"])
    except ValueError as exc:
        raise ValueError("unsupported device-wide data level") from exc
    identity_parts = [
        3,
        data["batch_id"],
        data["data_level"],
        data["wind_farm_id"],
        data["device_id"],
        data["device_config_id"],
        data["point_table_id"],
    ]
    canonical = json.dumps(identity_parts, ensure_ascii=False, separators=(",", ":")).encode(
        "utf-8"
    )
    expected_id = "rec_" + hashlib.sha256(canonical).hexdigest()
    if data["record_id"] != expected_id:
        raise ValueError("Kafka record_id does not match immutable source identity")
    sampled_us = _wire_timestamp(data["sample_time"])
    _wire_timestamp(data["publish_time"])
    records = data["points"]
    if not isinstance(records, list) or not records:
        raise ValueError("Kafka points must be a nonempty JSON array")
    by_point: dict[str, dict[str, Any]] = {}
    for entry in records:
        if not isinstance(entry, dict) or set(entry) != _POINT_FIELDS:
            raise ValueError("Kafka point must match the seven-field contract")
        point_id = entry["point_id"]
        quality = entry["quality"]
        sample_id = entry["sample_id"]
        business_id = entry["business_point_id"]
        unit = entry["unit"]
        if not isinstance(point_id, str) or not point_id or point_id in by_point:
            raise ValueError("missing or duplicate Kafka point_id")
        if quality not in _QUALITY_BITS:
            raise ValueError("unknown Kafka point quality")
        if quality == "not_collected":
            if sample_id is not None or entry["value"] is not None:
                raise ValueError("NOT_COLLECTED must have NULL sample_id/value")
        elif not isinstance(sample_id, str) or not sample_id:
            raise ValueError("collected point must have sample_id")
        if level == WideDataLevel.BUSINESS:
            if not isinstance(business_id, str) or not business_id:
                raise ValueError("BUSINESS point needs business_point_id")
            if not isinstance(unit, str) or not unit:
                raise ValueError("BUSINESS point needs standard unit")
        elif business_id is not None or unit is not None:
            raise ValueError("RAW/PROTOCOL must not invent business metadata")
        if level == WideDataLevel.RAW and entry["value"] is not None:
            if entry["value_type"] != "bytes":
                raise ValueError("RAW must preserve original byte representation")
        elif level != WideDataLevel.RAW and entry["value_type"] == "bytes":
            raise ValueError("non-RAW cannot impersonate original bytes")
        _decode_value(entry["value_type"], entry["value"])
        by_point[point_id] = entry
    ordered = sorted(by_point, key=lambda point: point.encode("utf-8"))
    if [entry["point_id"] for entry in records] != ordered:
        raise ValueError("Kafka points must be ordered by UTF-8 point_id")
    return ParsedWideEnvelope(
        WideIdentity(
            data["wind_farm_id"],
            data["device_config_id"],
            data["device_id"],
            level,
        ),
        sampled_us,
        by_point,
        expected_id,
        data["point_table_id"],
        data["device_type"],
    )


@dataclass(frozen=True, slots=True)
class WideRecord:
    wind_farm_id: str
    device_config_id: str
    device_id: str
    data_level: WideDataLevel
    sample_time_us: int
    point_ids: tuple[str, ...]
    values: tuple[int | float | bool | str | None, ...]
    quality_bitmap: bytes

    @classmethod
    def from_kafka_json(cls, raw: bytes, *, physical_points: Sequence[str]) -> WideRecord:
        return cls.from_parsed(parse_wide_envelope(raw), physical_points=physical_points)

    @classmethod
    def from_parsed(
        cls, parsed: ParsedWideEnvelope, *, physical_points: Sequence[str]
    ) -> WideRecord:
        ordered = tuple(physical_points)
        if (
            not ordered
            or len(set(ordered)) != len(ordered)
            or any(not isinstance(point, str) or not point for point in ordered)
        ):
            raise ValueError("physical schema requires unique nonempty point IDs")
        if set(parsed.points) != set(ordered):
            raise ValueError("wide record must contain complete physical point set")
        values: list[int | float | bool | str | None] = []
        qualities: list[int] = []
        for point in ordered:
            entry = parsed.points[point]
            values.append(_decode_value(entry["value_type"], entry["value"]))
            qualities.append(_QUALITY_BITS[entry["quality"]])
        return cls(
            wind_farm_id=parsed.identity.wind_farm_id,
            device_config_id=parsed.identity.device_config_id,
            device_id=parsed.identity.device_id,
            data_level=parsed.identity.data_level,
            sample_time_us=parsed.sample_time_us,
            point_ids=ordered,
            values=tuple(values),
            quality_bitmap=pack_quality_bitmap(qualities),
        )
