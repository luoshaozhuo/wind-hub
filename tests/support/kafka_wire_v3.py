"""测试专用的冻结 Kafka JSON v3 设备级完整 Record 构造器。

字段、类型、编码与 record_id 公式来自冻结设计：
- docs/design/Sink_Service_软件设计_v2_29.md §8.10.1.6
- docs/design/Storage_Service_软件设计_v2_18.md §8.6.1

本模块只实现设计规定的线格式形状，不调用任何生产编码/解码实现；
测试可以用它独立构造合法或被刻意破坏的 Record。
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

#: 传入该哨兵表示按冻结规则自动推导 sample_id / value_type。
AUTO: Any = object()

_POINT_FIELDS = (
    "point_id",
    "sample_id",
    "business_point_id",
    "unit",
    "quality",
    "value_type",
    "value",
)


def wire_record_id(
    *,
    batch_id: str,
    data_level: str,
    wind_farm_id: str,
    device_id: str,
    device_config_id: str,
    point_table_id: str,
) -> str:
    """record_id = "rec_" + SHA-256 小写 hex，输入为紧凑 JSON 数组 [3, ...]。"""
    identity = json.dumps(
        [3, batch_id, data_level, wind_farm_id, device_id, device_config_id, point_table_id],
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return "rec_" + hashlib.sha256(identity).hexdigest()


def typed_value(value: object) -> tuple[str | None, object]:
    """按冻结原生类型规则编码标量：i64/u64 为无损十进制字符串，f64 为有限 JSON 数。"""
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
        return "f64", value
    if type(value) is str:
        return "text", value
    raise ValueError("unsupported frozen wire scalar")


def point_entry(
    point_id: str,
    value: object = None,
    *,
    quality: str = "good",
    sample_id: Any = AUTO,
    business_point_id: str | None = None,
    unit: str | None = None,
    value_type: Any = AUTO,
) -> dict[str, Any]:
    """构造一个七成员逐点对象；未采集点自动满足 NULL 形态。"""
    if quality == "not_collected":
        if sample_id is AUTO:
            sample_id = None
        if value_type is AUTO:
            value_type = None
        if value is not None:
            raise ValueError("not_collected test point must carry NULL value")
    elif sample_id is AUTO:
        sample_id = f"s-{point_id}"
    if value_type is AUTO:
        value_type, value = typed_value(value)
    return {
        "point_id": point_id,
        "sample_id": sample_id,
        "business_point_id": business_point_id,
        "unit": unit,
        "quality": quality,
        "value_type": value_type,
        "value": value,
    }


def build_record(
    points: list[dict[str, Any]],
    *,
    batch_id: str = "batch-test",
    wind_farm_id: str = "farm",
    collector_id: str = "collector",
    task_id: str = "task",
    device_id: str = "wtg_001",
    device_type: str = "wind_turbine",
    device_config_id: str = "dev_" + "b" * 64,
    point_table_id: str = "pt_" + "a" * 64,
    data_level: str = "protocol",
    sample_time: str = "2026-11-25T12:00:00Z",
    publish_time: str = "2026-11-25T12:00:01Z",
    record_id: str | None = None,
) -> dict[str, Any]:
    """构造完整 14 成员顶层 Record；points 按 UTF-8 point_id 升序。"""
    if any(set(entry) != set(_POINT_FIELDS) for entry in points):
        raise ValueError("test wire point must carry exactly seven members")
    ordered = sorted(points, key=lambda entry: str(entry["point_id"]).encode("utf-8"))
    if record_id is None:
        record_id = wire_record_id(
            batch_id=batch_id,
            data_level=data_level,
            wind_farm_id=wind_farm_id,
            device_id=device_id,
            device_config_id=device_config_id,
            point_table_id=point_table_id,
        )
    return {
        "schema_version": 3,
        "record_id": record_id,
        "batch_id": batch_id,
        "wind_farm_id": wind_farm_id,
        "collector_id": collector_id,
        "task_id": task_id,
        "device_id": device_id,
        "device_type": device_type,
        "device_config_id": device_config_id,
        "point_table_id": point_table_id,
        "data_level": data_level,
        "sample_time": sample_time,
        "publish_time": publish_time,
        "points": ordered,
    }


def encode_record(record: dict[str, Any]) -> bytes:
    """冻结编码：UTF-8 紧凑 JSON，保留非 ASCII，拒绝 NaN/Inf。"""
    return json.dumps(record, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode(
        "utf-8"
    )
