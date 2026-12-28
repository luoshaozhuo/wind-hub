"""按任务冻结的物理点序生成 Kafka 完整设备记录。"""

from __future__ import annotations

import math
import struct
from collections.abc import Mapping
from operator import attrgetter
from typing import cast

from contracts.ordered_values import Scalar, micros
from core.domain.kafka_wire import WideDataLevel, WideIdentity
from core.domain.ordered_record import ordered_payload
from sink_service.application.delivery_point import DeliveryCycle, original_payload

_RANGES = {
    "int8": (-(2**7), 2**7 - 1),
    "uint8": (0, 2**8 - 1),
    "int16": (-(2**15), 2**15 - 1),
    "uint16": (0, 2**16 - 1),
    "int32": (-(2**31), 2**31 - 1),
    "uint32": (0, 2**32 - 1),
    "int64": (-(2**63), 2**63 - 1),
    "uint64": (0, 2**64 - 1),
}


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


def _typed_value(value: float | int | bool | str | None, declared_type: str) -> Scalar:
    """Encode according to immutable PointTable type, never Python inference."""
    if value is None:
        return None
    if declared_type == "bool":
        if type(value) is not bool:
            raise ValueError("historical bool point requires boolean value")
        return value
    if declared_type == "str":
        if type(value) is not str:
            raise ValueError("historical text point requires string value")
        return value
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
        return number
    bounds = _RANGES.get(declared_type)
    if bounds is None or type(value) is not int or not bounds[0] <= value <= bounds[1]:
        raise ValueError("Kafka scalar conflicts with historical PointTable type")
    return value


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
    names = set(physical_points)
    if not items or len(names) != len(physical_points) or len(items) != len(names):
        raise ValueError("Kafka requires one entire immutable device source batch")
    if point_types.keys() != names:
        raise ValueError("Kafka point set incomplete or duplicated")
    if not delivery_id.strip():
        raise ValueError("缺少分发任务")
    ordered: list[Scalar] = []
    qualities: list[str] = []
    for item in sorted(items, key=attrgetter("point_id")):
        name = item.point_id
        if name not in names:
            raise ValueError("Kafka point set incomplete or duplicated")
        names.remove(name)
        if item.sample_time != batch.sample_time:
            raise ValueError("Kafka source samples have inconsistent timestamps")
        if data_level == "raw":
            raw = original_payload(item)
            ordered.append(None if raw is None else bytes.fromhex(raw))
        elif data_level == "business":
            value = cycle.business.get(name) if cycle.business is not None else None
            if value is None or not value.business_point_id or not value.unit:
                raise ValueError("BUSINESS requires an identity and standard unit")
            ordered.append(_typed_value(value.value, point_types[name]))
        elif data_level == "protocol":
            ordered.append(_typed_value(item.value, point_types[name]))
        else:
            raise ValueError("unknown Delivery data level")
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
