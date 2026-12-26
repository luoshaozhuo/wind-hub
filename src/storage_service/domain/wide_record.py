"""按物理点表顺序投影 Kafka 记录并编码 Storage 质量位图。"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from core.domain.kafka_wire import (
    QUALITY_BITS,
    WideDataLevel,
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
    def from_wire(cls, raw: bytes, *, physical_points: Sequence[str]) -> WideRecord:
        return cls.from_ordered(OrderedRecord.decode(raw), tuple(physical_points))
