"""独立构建设备记录，点名和业务元数据只用于安排测试输入。"""

import hashlib
import json
import struct
from datetime import UTC, datetime, timedelta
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


def binary_record(
    *,
    farm: str,
    device: str,
    config: str,
    level: str,
    delivery: str,
    collector: str,
    task: str,
    at: int,
    values: list[object],
    qualities: list[str],
) -> bytes:
    """独立实现记录契约，禁止调用被测编码器。"""
    header = json.dumps(
        [farm, device, config, level, delivery, collector, task, at],
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode()
    count = len(values)
    if not 0 < count == len(qualities):
        raise ValueError("invalid column count")
    bits = bytearray((count + 3) // 4)
    for index, q in enumerate(qualities):
        code = ("not_collected", "good", "bad", "uncertain").index(q)
        bits[index // 4] |= code << (2 * (index % 4))
    if all(q == "good" for q in qualities):
        bits.clear()
    prefix = (
        b"WHKR"
        + struct.pack(">H", len(header))
        + header
        + struct.pack(">IB", count, bool(bits))
        + bits
    )
    if all(type(v) is float for v in values):
        return prefix + bytes([5]) * count + struct.pack(f">{count}d", *values)
    tags = bytearray()
    body = bytearray()
    for v in values:
        if v is None:
            tags.append(0)
        elif type(v) is bool:
            tags.append(2 if v else 1)
        elif type(v) is int:
            tags.append(3 if v < 0 else 4)
            body.extend(v.to_bytes(8, "big", signed=v < 0))
        elif type(v) is float:
            tags.append(5)
            body.extend(struct.pack(">d", v))
        elif isinstance(v, str | bytes):
            data = v.encode() if isinstance(v, str) else v
            tags.append(6 if isinstance(v, str) else 7)
            body.extend(struct.pack(">I", len(data)) + data)
        else:
            raise ValueError("invalid scalar")
    return prefix + tags + body


def encode_record(record: dict[str, Any]) -> bytes:
    delta = datetime.fromisoformat(record["sample_time"]) - datetime(1970, 1, 1, tzinfo=UTC)
    points = record["points"]
    values = []
    for p in points:
        value = p["value"]
        if p["value_type"] in ("i64", "u64"):
            value = int(value)
        if p["value_type"] == "bytes":
            value = bytes.fromhex(value)
        values.append(value)
    return binary_record(
        farm=record["wind_farm_id"],
        device=record["device_id"],
        config=record["device_config_id"],
        level=record["data_level"],
        delivery=record.get(
            "delivery_id", "k" if record["data_level"] == "business" else "history"
        ),
        collector=record["collector_id"],
        task=record["task_id"],
        at=delta // timedelta(microseconds=1),
        values=values,
        qualities=[p["quality"] for p in points],
    )
