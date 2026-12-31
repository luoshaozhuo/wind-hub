"""A validated source point projected into Sink-owned delivery context.

This is an output value object, not a second NATS wire protocol.
Contracts alone decode and validate acquisition frames.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from math import isfinite, pi
from typing import Literal, NamedTuple

from contracts.acquisition_frame import DeviceColumns, FrameItem
from contracts.redis_frame import Frame
from contracts.sample_batch import SampleBatch, SampleItem
from sink_service.application.business_projection import BusinessValue

Scalar = float | int | bool | str


@dataclass(frozen=True, slots=True)
class DeliveryPoint:
    """Source identity plus one validated measurement for output adapters."""

    wind_farm_id: str
    collector_id: str
    task_id: str
    device_type: str
    device_id: str
    point_table_id: str
    batch_id: str
    point_id: str
    sample_id: str
    value: float | int | bool | str | None
    quality: Literal["not_collected", "good", "bad", "uncertain"]
    sample_time: datetime
    publish_time: datetime
    receive_time: datetime | None
    max_staleness_ms: int | None

    source_time: datetime | None = None
    raw_payload_hex: str | None = None
    data_level: str = "protocol"
    business_point_id: str | None = None
    unit: str | None = None
    target_values: tuple[tuple[str, Scalar], ...] = ()

    frame: Frame | None = None
    redis_delivery: str = ""

    @property
    def width(self) -> int:
        return self.frame.width if self.frame else 1

    @classmethod
    def from_batch(
        cls,
        batch: SampleBatch | DeviceColumns,
        item: SampleItem | FrameItem,
        *,
        projected: DeliveryValue | None = None,
    ) -> DeliveryPoint:
        """Project an already validated point without another Pydantic validation."""
        return cls(
            wind_farm_id=batch.wind_farm_id,
            collector_id=batch.collector_id,
            task_id=batch.task_id,
            device_type=batch.device_type,
            device_id=batch.device_id,
            point_table_id=batch.point_table_id,
            batch_id=batch.batch_id,
            point_id=item.point_id,
            sample_id=item.sample_id,
            source_time=item.source_time,
            value=item.value if projected is None else projected.value,
            data_level="protocol" if projected is None else "business",
            unit=None if projected is None else projected.unit,
            business_point_id=None if projected is None else projected.business_point_id,
            raw_payload_hex=item.raw_payload_hex,
            quality=item.quality,
            sample_time=item.sample_time,
            publish_time=batch.publish_time,
            receive_time=item.receive_time,
            max_staleness_ms=item.max_staleness_ms,
        )


class DeliveryValue(NamedTuple):
    """已选择层级的单点值，保留独立的业务身份。"""

    value: Scalar | None
    business_point_id: str | None = None
    unit: str | None = None
    binary: bool = False


def project_value(
    sample: DeliveryPoint | SampleItem | FrameItem, level: str, business: BusinessValue | None
) -> DeliveryValue:
    """所有出口共用层级选择，缺失原始字节时不得回退为协议值。"""
    if level == "business":
        if business is None or not business.business_point_id or not business.unit:
            raise ValueError("BUSINESS requires an identity and standard unit")
        return DeliveryValue(business.value, business.business_point_id, business.unit)
    if level == "protocol":
        return DeliveryValue(sample.value)
    if level != "raw":
        raise ValueError("unknown Delivery data level")
    return DeliveryValue(original_payload(sample), binary=True)


def original_payload(sample: DeliveryPoint | SampleItem | FrameItem) -> str | None:
    """可靠入口可在访问归档前先校验原始字节。"""
    raw = sample.raw_payload_hex
    if raw is None:
        if sample.quality not in {"bad", "not_collected"} or sample.value is not None:
            raise ValueError("RAW sample lacks original bytes")
    elif (
        not isinstance(raw, str)
        or not 2 <= len(raw) <= 4096
        or len(raw) % 2
        or any(char not in "0123456789abcdef" for char in raw)
    ):
        raise ValueError("RAW requires canonical original bytes")
    return raw


@dataclass(frozen=True, slots=True)
class DeliveryCycle:
    """完整设备周期，源批次仅提供时标、质量和身份。"""

    batch: SampleBatch
    data_level: str
    business: Mapping[str, BusinessValue] | None


def project_cycle(
    batch: SampleBatch,
    items: tuple[SampleItem, ...],
    level: str,
    business_values: Mapping[str, BusinessValue] | None = None,
) -> DeliveryCycle:
    """可靠 Delivery 在编码前完成整批投影，失败时不交付部分列。"""
    if not items or items != batch.samples:
        raise ValueError("Kafka requires one entire immutable device source batch")
    if level == "business":
        if (
            business_values is None
            or len(business_values) != len(items)
            or any(item.point_id not in business_values for item in items)
        ):
            raise ValueError("BUSINESS requires complete historical projection")
    elif business_values is not None:
        raise ValueError("RAW/PROTOCOL cannot include business projections")
    elif level not in ("protocol", "raw"):
        raise ValueError("unknown Delivery data level")
    return DeliveryCycle(batch, level, business_values)


def target_value(value: Scalar, conversion: str, unit: str | None) -> Scalar:
    """在 Delivery 选值之后执行目标映射显式指定的格式转换。"""
    if not conversion:
        return value
    if conversion == "int01_to_bool":
        if type(value) is not int or value not in (0, 1):
            raise ValueError("int01_to_bool requires integer 0 or 1")
        return bool(value)
    if conversion == "rad_s_to_rpm":
        if (
            unit != "radian_per_second"
            or isinstance(value, bool)
            or not isinstance(value, int | float)
            or not isfinite(value)
        ):
            raise ValueError("expected finite generator speed in rad/s")
        return float(value) * (30.0 / pi)
    if conversion in {"w_to_kw", "var_to_kvar"}:
        if conversion == "w_to_kw" and unit not in {None, "watt", "W"}:
            raise ValueError("w_to_kw requires a watt business point")
        if conversion == "var_to_kvar" and unit not in {None, "var"}:
            raise ValueError("var_to_kvar requires a var business point")
        if isinstance(value, bool) or not isinstance(value, int | float) or not isfinite(value):
            raise ValueError(f"{conversion} requires a finite power measurement")
        return value / 1000.0
    raise ValueError(f"unsupported target conversion: {conversion}")
