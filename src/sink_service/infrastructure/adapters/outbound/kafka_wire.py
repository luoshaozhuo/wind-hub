"""按任务冻结的物理点序生成 Kafka 完整设备记录。"""

from __future__ import annotations

import math
import struct
from collections.abc import Mapping
from typing import cast

from contracts.ordered_values import Scalar, micros
from core.domain.kafka_wire import WideDataLevel, WideIdentity
from core.domain.ordered_record import ordered_payload
from sink_service.application.delivery_point import DeliveryCycle

_QUALITY = {"not_collected", "good", "bad", "uncertain"}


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
    cycle: DeliveryCycle,
    *,
    device_config_id: str,
    physical_points: tuple[str, ...],
    point_types: Mapping[str, str],
    delivery_id: str,
) -> bytes:
    """One immutable device-cycle record; always retain original point IDs."""
    batch = cycle.batch
    items = batch.samples
    data_level = cycle.data_level
    if device_config_id != batch.device_config_id or not device_config_id:
        raise ValueError("source device configuration identity mismatch")
    encode_kafka_wide_key(batch.wind_farm_id, batch.device_id)
    if (
        not items
        or not physical_points
        or len(set(physical_points)) != len(physical_points)
        or set(cycle.values) != set(physical_points)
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
    if not delivery_id.strip():
        raise ValueError("缺少分发任务")
    ordered: list[Scalar] = []
    qualities: list[str] = []
    for name in sorted(physical_points, key=str.encode):
        item = by_point[name]
        projected = cycle.values[name]
        scalar = projected.value
        if projected.binary != (data_level == "raw"):
            raise ValueError("原始负载与数据等级冲突")
        if projected.binary:
            ordered.append(None if scalar is None else bytes.fromhex(cast(str, scalar)))
        else:
            tag, checked = _typed_value(scalar, point_types[name])
            ordered.append(cast(float, checked) if tag == "f64" else scalar)
        qualities.append(item.quality)
    return ordered_payload(
        WideIdentity(
            batch.wind_farm_id, device_config_id, batch.device_id, WideDataLevel(data_level)
        ),
        delivery_id,
        batch.collector_id,
        batch.task_id,
        micros(batch.sample_time),
        ordered,
        qualities,
    )
