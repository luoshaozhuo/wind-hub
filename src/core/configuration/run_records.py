"""运行记录的不可变布局、配置身份和小端数值编码。"""

from __future__ import annotations

import hashlib
import json
import math
import struct
from dataclasses import dataclass
from functools import cached_property
from typing import Any

HEADER = struct.Struct("<qqhiiqq")
SIZE = struct.Struct("<I")
LIMIT = 60000
BATCH = 256 * 1024


def identity(value: object, bits: int = 63) -> int:
    """按规范 JSON 生成正整数引用，发布端另行检查碰撞。"""
    data = json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()
    return int.from_bytes(hashlib.sha256(data).digest()[:8], "big") % ((1 << bits) - 1) + 1


@dataclass(frozen=True)
class Field:
    """维度为上限，二维数组按行编码，每行可有不同长度。"""

    name: str
    kind: str
    shape: tuple[int, ...] = ()

    @cached_property
    def maximum(self) -> int:
        if (
            not self.name.isidentifier()
            or self.kind not in ("B", "i", "I", "q", "d")
            or len(self.shape) > 2
            or any(not 1 <= x <= 65535 for x in self.shape)
        ):
            raise ValueError("非法记录字段")
        rows = self.shape[0] if len(self.shape) == 2 else 1
        count = self.shape[-1] if self.shape else 1
        return (2 if len(self.shape) == 2 else 0) + rows * (
            (2 if self.shape else 0) + (count + 7) // 8 + count * struct.calcsize("<" + self.kind)
        )

    def write(self, buf: bytearray, value: Any) -> None:
        rows = (value,)
        if len(self.shape) == 2:
            if len(value) > self.shape[0]:
                raise ValueError(self.name)
            buf.extend(struct.pack("<H", len(value)))
            rows = value
        for row in rows:
            values = row if self.shape else (row,)
            n = len(values)
            if self.shape:
                if n > self.shape[-1]:
                    raise ValueError(self.name)
                buf.extend(struct.pack("<H", n))
            if self.kind == "B" and isinstance(values, bytes):
                buf.extend(bytes((n + 7) // 8))
                buf.extend(values)
                continue
            if self.kind != "d" and None not in values:
                buf.extend(bytes((n + 7) // 8))
                buf.extend(struct.pack(f"<{n}{self.kind}", *values))
                continue
            if n and values.count(None) == n:
                buf.extend(b"\xff" * (n // 8))
                if n % 8:
                    buf.append((1 << (n % 8)) - 1)
                buf.extend(bytes(n * struct.calcsize("<" + self.kind)))
                continue
            bitmap = bytearray((n + 7) // 8)
            clean = list(values)
            for i, x in enumerate(values):
                if x is None:
                    bitmap[i // 8] |= 1 << (i % 8)
                    clean[i] = 0
                elif self.kind == "d" and (not math.isfinite(x) or float(x) != x):
                    raise ValueError(self.name)
            buf.extend(bitmap)
            buf.extend(struct.pack(f"<{n}{self.kind}", *clean))

    def read(self, data: bytes, pos: int) -> tuple[Any, int]:
        def count(limit: int) -> int:
            nonlocal pos
            n = int(struct.unpack_from("<H", data, pos)[0])
            pos += 2
            if n > limit:
                raise ValueError(self.name)
            return n

        rows = []
        for _ in range(count(self.shape[0]) if len(self.shape) == 2 else 1):
            n = count(self.shape[-1]) if self.shape else 1
            size = (n + 7) // 8
            bitmap = data[pos : pos + size]
            pos += size
            fmt = struct.Struct(f"<{n}{self.kind}")
            values = list(fmt.unpack_from(data, pos))
            pos += fmt.size
            if n % 8 and bitmap[-1] >> (n % 8):
                raise ValueError("空值位图越界")
            for i, x in enumerate(values):
                if bitmap[i // 8] & (1 << (i % 8)):
                    if x != 0:
                        raise ValueError("空值编码错误")
                    values[i] = None
                elif self.kind == "d" and not math.isfinite(x):
                    raise ValueError(self.name)
            rows.append(tuple(values) if self.shape else values[0])
        return (tuple(rows) if len(self.shape) == 2 else rows[0]), pos


@dataclass(frozen=True)
class Layout:
    module: int
    task: int
    fields: tuple[Field, ...]
    devices: tuple[str, ...]
    revision: str

    def __post_init__(self) -> None:
        if (
            not 0 < self.module < 32768
            or not 0 < self.task < 2**31
            or not self.revision
            or not self.fields
            or len(set(self.devices)) != len(self.devices)
            or any(not d for d in self.devices)
            or len({x.name for x in self.fields}) != len(self.fields)
            or self.maximum > LIMIT
        ):
            raise ValueError("记录定义无效或超过容量")
        _ = self.key

    @cached_property
    def maximum(self) -> int:
        return sum(f.maximum for f in self.fields)

    @cached_property
    def reservation(self) -> int:
        """按 CPython 数值、元组及其引用保守预留，包含编码临时空间。"""
        cells = sum(
            math.prod(f.shape) + (f.shape[0] if len(f.shape) == 2 else 0) for f in self.fields
        )
        return 768 + 64 * (cells + len(self.fields)) + 3 * (self.maximum + HEADER.size)

    @cached_property
    def key(self) -> tuple[int, int, int, int]:
        schema = [(f.name, f.kind, f.shape) for f in self.fields]
        return self.module, self.task, identity(schema, 31), identity((self.devices, self.revision))

    def encode(self, start: int, rid: int, end: int, values: tuple[Any, ...]) -> bytes:
        if min(start, rid) <= 0 or end < start:
            raise ValueError("非法记录身份或时间")
        buf = bytearray(HEADER.pack(start, rid, *self.key, end))
        for field, value in zip(self.fields, values, strict=True):
            field.write(buf, value)
        if len(buf) > HEADER.size + self.maximum:
            raise ValueError("载荷过长")
        return bytes(buf)

    def decode(self, data: bytes) -> dict[str, Any]:
        start, rid, module, task, schema, config, end = HEADER.unpack_from(data)
        if (
            (module, task, schema, config) != self.key
            or min(start, rid) <= 0
            or end < start
            or len(data) > HEADER.size + self.maximum
        ):
            raise ValueError("身份或长度错误")
        pos = HEADER.size
        result: dict[str, Any] = {}
        for field in self.fields:
            result[field.name], pos = field.read(data, pos)
        if pos != len(data):
            raise ValueError("非法尾部")
        return result


def frames(batch: bytes) -> list[bytes]:
    """整批验证后才允许下游提交。"""
    if not 0 < len(batch) <= BATCH:
        raise ValueError("批次大小错误")
    result: list[bytes] = []
    pos = 0
    while pos < len(batch):
        n = SIZE.unpack_from(batch, pos)[0]
        pos += SIZE.size
        if (
            not HEADER.size <= n <= HEADER.size + LIMIT
            or pos + n > len(batch)
            or len(result) >= 128
        ):
            raise ValueError("帧错误")
        result.append(batch[pos : pos + n])
        pos += n
    return result
