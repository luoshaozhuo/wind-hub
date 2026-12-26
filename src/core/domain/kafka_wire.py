"""Decoded business values, bound to an immutable physical schema."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, cast


class WideDataLevel(StrEnum):
    RAW = "raw"
    PROTOCOL = "protocol"
    BUSINESS = "business"


QUALITY_BITS = {"not_collected": 0, "good": 1, "bad": 2, "uncertain": 3}


def decode_value(value_type: object, value: object) -> int | float | bool | str | None:
    if value_type == "f64" and type(value) is float and math.isfinite(value):
        return value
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
    collector_id: str
    task_id: str
