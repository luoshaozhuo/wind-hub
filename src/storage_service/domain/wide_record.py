"""按物理点表顺序投影 Kafka 记录并编码 Storage 质量位图。"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import cast

from core.domain.kafka_wire import (
    QUALITY_BITS,
    WideDataLevel,
)
from core.domain.ordered_record import OrderedRecord
from storage_service.domain.quality_bitmap import pack_quality_bitmap


@lru_cache(maxsize=256)
def _good_bitmap(ordered: tuple[str, ...]) -> bytes:
    """按不可变点序校验一次，复用全好质量位图。"""
    if not ordered or any(a >= b for a, b in zip(ordered, ordered[1:], strict=False)):
        raise ValueError("物理列顺序无效")
    return pack_quality_bitmap([QUALITY_BITS["good"]] * len(ordered))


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
        bitmap = _good_bitmap(ordered)
        values, qualities = record.values(len(ordered))
        if qualities.count("good") != len(ordered):
            bitmap = pack_quality_bitmap([QUALITY_BITS[q] for q in qualities])
        # OrderedRecord 已确认只有 RAW 等级能出现 bytes。
        if record.identity.data_level == WideDataLevel.RAW:
            values = tuple(v.hex() if isinstance(v, bytes) else v for v in values)
        h = record.identity
        return cls(
            h.wind_farm_id,
            h.device_config_id,
            h.device_id,
            h.data_level,
            record.at,
            ordered,
            cast("tuple[int | float | bool | str | None, ...]", values),
            bitmap,
        )
