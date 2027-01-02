"""有序测点值与质量位图。点名、单位及映射由调用方的不可变任务提供。"""

from __future__ import annotations

import math
import struct
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import cast

from contracts.quality_bitmap import pack_quality_bitmap, unpack_quality_bitmap

Scalar = bool | int | float | str | bytes | None
QUALITIES = ("not_collected", "good", "bad", "uncertain")
_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
_HEADER = struct.Struct(">IB")
_FIXED = {3: struct.Struct(">q"), 4: struct.Struct(">Q"), 5: struct.Struct(">d")}
_LENGTH = struct.Struct(">I")


def micros(value: datetime) -> int:
    """精确转换到 UTC 微秒，避免浮点舍入。"""
    if value.utcoffset() is None:
        raise ValueError("缺少时区")
    delta = value - _EPOCH
    return (delta.days * 86400 + delta.seconds) * 1000000 + delta.microseconds


def instant(value: int) -> datetime:
    if type(value) is not int:
        raise ValueError("无效微秒时间")
    try:
        return _EPOCH + timedelta(microseconds=value)
    except OverflowError as exc:
        raise ValueError("时间超出范围") from exc


def encode_values(values: Sequence[Scalar], qualities: Sequence[str]) -> bytes:
    """每列一字节类型标志，连续浮点列使用批量编码。"""
    count = len(values)
    if not 0 < count <= 100000 or count != len(qualities):
        raise ValueError("测点数量不匹配")
    if (
        qualities.count("good") == count
        and tuple(map(type, values)).count(float) == count
        and all(map(math.isfinite, cast("Sequence[float]", values)))
    ):
        return _HEADER.pack(count, False) + b"\x05" * count + struct.pack(f">{count}d", *values)
    codes = [QUALITIES.index(q) for q in qualities]
    quality_bitmap = b"" if all(q == 1 for q in codes) else pack_quality_bitmap(codes)
    head = _HEADER.pack(count, bool(quality_bitmap)) + quality_bitmap
    if 0 not in codes and all(type(v) is float and math.isfinite(v) for v in values):
        return head + b"\x05" * count + struct.pack(f">{count}d", *values)
    tags = bytearray(count)
    body = bytearray()
    for i, v in enumerate(values):
        if v is None:
            continue
        if codes[i] == 0:
            raise ValueError("未采集位置必须为空")
        if isinstance(v, bool):
            tags[i] = 1 + int(v)
        elif isinstance(v, int):
            if not -(1 << 63) <= v < 1 << 64:
                raise ValueError("整数超出范围")
            tags[i] = 3 if v < 0 else 4
            body.extend(_FIXED[tags[i]].pack(v))
        elif isinstance(v, float) and math.isfinite(v):
            tags[i] = 5
            body.extend(_FIXED[5].pack(v))
        elif isinstance(v, str | bytes):
            tags[i] = 6 if isinstance(v, str) else 7
            raw = v.encode() if isinstance(v, str) else v
            body.extend(_LENGTH.pack(len(raw)))
            body.extend(raw)
        else:
            raise ValueError("无效数值")
    return head + tags + body


def decode_values(payload: bytes, count: int) -> tuple[tuple[Scalar, ...], tuple[str, ...]]:
    """解码前校验列数、填充位及长度，不接受尾随数据。"""
    if not 0 < count <= 100000 or len(payload) < _HEADER.size:
        raise ValueError("无效帧长度")
    size, flag = _HEADER.unpack_from(payload)
    if size != count or flag > 1:
        raise ValueError("任务点数与帧不符")
    pos = _HEADER.size
    if flag:
        end = pos + (count + 3) // 4
        codes = unpack_quality_bitmap(payload[pos:end], count)
        quality = tuple(QUALITIES[q] for q in codes)
        pos = end
    else:
        quality = ("good",) * count
    tags = payload[pos : pos + count]
    pos += count
    if len(tags) != count:
        raise ValueError("类型数组截断")
    if tags == b"\x05" * count and len(payload) - pos == 8 * count:
        floats = struct.unpack_from(f">{count}d", payload, pos)
        if "not_collected" in quality or not all(map(math.isfinite, floats)):
            raise ValueError("无效浮点列")
        return floats, quality
    # 传感量前缀和一组状态位，保留每个状态的真实类型。
    if not flag and 1 < len(tags) == count and tags[0] == 5:
        suffix = tags.lstrip(b"\x05")
        width = count - len(suffix)
        if suffix and not suffix.strip(b"\x01\x02") and len(payload) - pos == 8 * width:
            numbers = struct.unpack_from(f">{width}d", payload, pos)
            if not all(map(math.isfinite, numbers)):
                raise ValueError("非有限数值")
            return numbers + tuple(v == 2 for v in suffix), quality
    values: list[Scalar] = []
    try:
        for i, tag in enumerate(tags):
            if tag and quality[i] == "not_collected":
                raise ValueError("未采集列包含值")
            if tag <= 2:
                values.append((None, False, True)[tag])
            elif tag in _FIXED:
                value = _FIXED[tag].unpack_from(payload, pos)[0]
                if tag == 5 and not math.isfinite(value):
                    raise ValueError("非有限数值")
                values.append(value)
                pos += 8
            elif tag in (6, 7):
                length = _LENGTH.unpack_from(payload, pos)[0]
                pos += 4
                if length > len(payload) - pos:
                    raise ValueError("变长列截断")
                field = payload[pos : pos + length]
                values.append(field.decode() if tag == 6 else field)
                pos += length
            else:
                raise ValueError("未知列类型")
    except struct.error as exc:
        raise ValueError("数值列截断") from exc
    if pos != len(payload):
        raise ValueError("帧存在尾随字节")
    return tuple(values), quality
