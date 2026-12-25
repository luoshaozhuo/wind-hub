"""按物理点表顺序投影 Kafka 记录并编码 Storage 质量位图。"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from core.domain.kafka_wire import (
    QUALITY_BITS,
    ParsedWideEnvelope,
    WideDataLevel,
    decode_value,
    parse_wide_envelope,
)
from core.domain.ordered_record import OrderedRecord
from storage_service.domain.quality_bitmap import pack_quality_bitmap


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
    def from_ordered(cls, record: OrderedRecord, ordered: tuple[str, ...]) -> WideRecord:
        """按归档点表绑定整行，不创建逐点字典。"""
        if not ordered or any(a >= b for a, b in zip(ordered, ordered[1:], strict=False)):
            raise ValueError("物理列顺序无效")
        values, qualities = record.values(len(ordered))
        h = record.identity
        return cls(
            h.wind_farm_id,
            h.device_config_id,
            h.device_id,
            h.data_level,
            record.at,
            ordered,
            tuple(v.hex() if isinstance(v, bytes) else v for v in values),
            pack_quality_bitmap([QUALITY_BITS[q] for q in qualities]),
        )

    @classmethod
    def from_kafka_json(cls, raw: bytes, *, physical_points: Sequence[str]) -> WideRecord:
        return cls.from_parsed(parse_wide_envelope(raw), physical_points=physical_points)

    @classmethod
    def from_parsed(
        cls, parsed: ParsedWideEnvelope, *, physical_points: Sequence[str]
    ) -> WideRecord:
        ordered = tuple(physical_points)
        physical_ids = set(ordered)
        if (
            not ordered
            or len(physical_ids) != len(ordered)
            or any(not isinstance(point, str) or not point for point in ordered)
        ):
            raise ValueError("physical schema requires unique nonempty point IDs")
        if parsed.points.keys() != physical_ids:
            raise ValueError("wide record must contain complete physical point set")
        values: list[int | float | bool | str | None] = []
        qualities: list[int] = []
        for point in ordered:
            entry = parsed.points[point]
            values.append(decode_value(entry["value_type"], entry["value"]))
            qualities.append(QUALITY_BITS[entry["quality"]])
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
