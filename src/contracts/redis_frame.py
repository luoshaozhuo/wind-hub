"""实时设备帧。逻辑点引用与实际设备键分离，显式绑定分发任务。"""

from __future__ import annotations

import math
import struct
import time
from collections.abc import Callable, Mapping
from datetime import datetime
from functools import lru_cache
from hashlib import blake2b
from struct import Struct, calcsize
from types import MappingProxyType
from typing import Any, Literal, cast
from urllib.parse import quote, unquote

import msgspec

from contracts.acquisition_frame import origin, subject
from contracts.ordered_values import instant, micros

type Scalar = int | float | bool | str | None


class Cell(msgspec.Struct, frozen=True, array_like=True, forbid_unknown_fields=True):
    point: str
    index: int
    business: str | None
    unit: str | None
    value: Scalar
    quality: Literal["good", "bad", "uncertain", "not_collected"]
    source: int | None
    at: int
    published: int
    expiry: int
    watermark: int
    until: int


class Columns(msgspec.Struct, frozen=True, array_like=True, forbid_unknown_fields=True):
    names: tuple[str, ...]
    indexes: tuple[int, ...]
    business: tuple[str | None, ...]
    units: tuple[str | None, ...]


@lru_cache(maxsize=1024)
def columns(raw: bytes) -> Columns:
    c = msgspec.msgpack.decode(raw, type=Columns)
    n = len(c.names)
    if (
        not n
        or len(set(c.names)) != n
        or len(c.indexes) != n
        or len(set(c.indexes)) != n
        or min(c.indexes) < 0
        or len(c.business) != n
        or len(c.units) != n
    ):
        raise ValueError("无效设备布局")
    return c


class Block(msgspec.Struct, frozen=True, array_like=True, forbid_unknown_fields=True):
    layout: bytes
    values: tuple[Scalar, ...]
    at: int
    published: int
    expiry: int
    source: tuple[int | None, ...] | None

    def cell(self, i: int) -> Cell:
        c = columns(self.layout)
        return Cell(
            c.names[i],
            c.indexes[i],
            c.business[i],
            c.units[i],
            self.values[i],
            "good",
            self.source[i] if self.source else None,
            self.at,
            self.published,
            self.expiry,
            self.at,
            self.expiry,
        )


class Frame(msgspec.Struct, frozen=True, array_like=True, forbid_unknown_fields=True):
    delivery: str
    farm: str
    collector: str
    task: str
    device: str
    table: str
    level: Literal["business", "protocol", "raw"]
    cells: tuple[Cell, ...]

    block: Block | None = None

    @property
    def width(self) -> int:
        return len(self.block.values) if self.block else len(self.cells)

    def expanded(self) -> tuple[Cell, ...]:
        block = self.block
        return tuple(block.cell(i) for i in range(self.width)) if block else self.cells

    def key(self, prefix: str) -> str:
        return device_key(prefix, self.farm, self.collector, self.device, self.delivery)

    def route(self) -> str:
        return subject(self.farm, self.collector, self.task, self.device)


@lru_cache(maxsize=8192)
def device_key(prefix: str, farm: str, collector: str, device: str, delivery: str) -> str:
    if not all((prefix, farm, collector, device, delivery)):
        raise ValueError("无效 Redis 设备绑定")
    return f"{prefix}:{quote(delivery, safe='')}:{quote(device, safe='')}"


def reference(point_key: str, delivery: str) -> str:
    prefix, farm, collector, device, point = point_key.rsplit(":", 4)
    return device_key(prefix, farm, collector, device, delivery) + ":" + point


def physical(ref: str) -> str:
    return ref.rsplit(":", 1)[0]


HEADER_SIZE = 69
_CLOCK = Struct(">qB")
_TIME = Struct(">q")
_QUALITY = ("good", "bad", "uncertain", "not_collected")


class Definition(msgspec.Struct, frozen=True):
    """由不可变分发定义提供，格式依次为双精度、有符号、无符号、布尔或文本。"""

    delivery: str
    farm: str
    collector: str
    task: str
    device: str
    table: str
    level: Literal["business", "protocol", "raw"]
    fields: Columns
    types: str


class Layout:
    """预分配写缓冲只在同步编码期间占用，返回前复制为独立快照。"""

    def __init__(self, d: Definition):
        self.d = d
        self.schema = msgspec.msgpack.encode(d.fields)
        self.fields = columns(self.schema)
        self.n = len(self.fields.names)
        ident = d.delivery.encode()
        if (
            not d.task
            or not d.table
            or len(ident) > 65535
            or len(d.types) != self.n
            or set(d.types) - set("dqQ?s")
        ):
            raise ValueError("冻结定义无效")
        self.prefix = len(ident).to_bytes(2, "big") + ident
        self.digest = blake2b(msgspec.msgpack.encode(d), digest_size=16).digest()
        self.positions = {name: i for i, name in enumerate(d.fields.names)}
        self.types = tuple(
            {"d": float, "q": int, "Q": int, "?": bool, "s": str}[c] for c in d.types
        )
        self.fixed = "s" not in d.types
        self.offsets: list[int] = []
        offset = 0
        for tag in d.types:
            self.offsets.append(offset)
            offset += calcsize(">" + tag.replace("s", "x"))
        self.bools = tuple(self.offsets[i] for i, tag in enumerate(d.types) if tag == "?")
        self.values = Struct(">" + d.types.replace("s", "x"))
        self.times = Struct(f">{self.n}q")
        self.rows: list[list[Any]] = (
            [] if self.fixed else [[i, None, 0, None, 0, 0, 0, 0, 0] for i in range(self.n)]
        )
        self.start = len(self.prefix) + _CLOCK.size
        self.end = self.start + self.values.size
        if self.end + 8 * self.n + HEADER_SIZE > 1048576:
            raise ValueError("布局过大")
        self.buffer = bytearray(self.end + 8 * self.n)
        self.buffer[: len(self.prefix)] = self.prefix
        self.route = subject(d.farm, d.collector, d.task, d.device)

    def validate(self, i: int, v: Scalar) -> None:
        if type(v) is not self.types[i] or (isinstance(v, float) and not math.isfinite(v)):
            raise ValueError("设备列类型错误")
        if type(v) is int and not (
            0 <= v < 2**64 if self.d.types[i] == "Q" else -(2**63) <= v < 2**63
        ):
            raise ValueError("整数越界")

    def encode(self, f: Frame) -> bytes:
        b = f.block
        if b and (
            f.cells
            or b.layout != self.schema
            or len(b.values) != self.n
            or (b.source is not None and len(b.source) != self.n)
        ):
            raise ValueError("整帧布局错误")
        if b and not self.fixed:
            # 可变长布局沿用 P 帧格式，复用行缓冲，不展开为逐点 Cell。
            try:
                for i, row in enumerate(self.rows):
                    self.validate(i, b.values[i])
                    row[1] = b.values[i]
                    row[3] = b.source[i] if b.source else None
                    row[4] = row[7] = b.at
                    row[5] = b.published
                    row[6] = row[8] = b.expiry
                body = self.prefix + msgspec.msgpack.encode(self.rows)
            finally:
                for row in self.rows:
                    row[1] = None
            t, expiry, kind = b.at, b.expiry, b"P"
        elif b:
            if tuple(map(type, b.values)) != self.types or not all(
                map(math.isfinite, cast(tuple[float | int, ...], b.values))
            ):
                raise ValueError("整帧列类型错误")
            buf = self.buffer
            _CLOCK.pack_into(buf, len(self.prefix), b.published, int(b.source is not None))
            try:
                self.values.pack_into(buf, self.start, *b.values)
            except struct.error as exc:
                raise ValueError("值域越界") from exc
            stop = self.end
            if b.source is not None:
                if None in b.source:
                    for src in b.source:
                        _TIME.pack_into(buf, stop, -1 if src is None else src)
                        stop += 8
                else:
                    self.times.pack_into(buf, stop, *b.source)
                    stop += self.times.size
            body = bytes(memoryview(buf)[:stop])
            t, expiry, kind = b.at, b.expiry, b"F"
        else:
            rows = []
            seen = set()
            for c in f.cells:
                i = self.positions.get(c.point, -1)
                if (
                    i < 0
                    or i in seen
                    or (c.index, c.business, c.unit)
                    != (self.fields.indexes[i], self.fields.business[i], self.fields.units[i])
                ):
                    raise ValueError("异常列身份错误")
                seen.add(i)
                if c.value is not None:
                    self.validate(i, c.value)
                elif c.quality == "good":
                    raise ValueError("良好值缺失")
                rows.append(
                    (
                        i,
                        c.value,
                        _QUALITY.index(c.quality),
                        c.source,
                        c.at,
                        c.published,
                        c.expiry,
                        c.watermark,
                        c.until,
                    )
                )
            body = self.prefix + msgspec.msgpack.encode(sorted(rows))
            t = max(c.watermark for c in f.cells)
            expiry = max(c.until for c in f.cells)
            kind = b"P"
        return self._finish(kind, t, expiry, body)

    def encode_numeric(
        self,
        at: int,
        published: int,
        source: list[datetime | None],
        sampled: datetime,
        numeric: memoryview,
    ) -> bytes:
        """将同序、已验证全好浮点区复制到同一设备的预分配缓冲中。"""
        if (
            len(numeric) != self.values.size
            or self.d.types.count("d") != self.n
            or len(source) != self.n
        ):
            raise ValueError("数值区布局错误")
        buf = self.buffer
        _CLOCK.pack_into(buf, len(self.prefix), published, 1)
        buf[self.start : self.end] = numeric
        if source.count(sampled) == self.n:
            buf[self.end :] = _TIME.pack(at) * self.n
        else:
            # 同一寄存器块共享接收时刻，按连续时标写入，保留异时标和缺测。
            first = 0
            while first < self.n:
                stamp = source[first]
                stop = first + 1
                while stop < self.n and source[stop] is stamp:
                    stop += 1
                encoded = micros(stamp) if stamp is not None else -1
                buf[self.end + 8 * first : self.end + 8 * stop] = _TIME.pack(encoded) * (
                    stop - first
                )
                first = stop
        return self._finish(b"F", at, at // 1000 + 500, bytes(buf))

    def _finish(self, kind: bytes, t: int, expiry: int, body: bytes) -> bytes:
        if not 0 < t < 10**20 or not 0 < expiry < 10**16 or len(body) + HEADER_SIZE > 1048576:
            raise ValueError("设备帧越界")
        return (
            kind
            + f"{t:020d}{expiry:016d}".encode()
            + self.digest
            + blake2b(body, digest_size=16).digest()
            + body
        )

    def check(self, raw: bytes) -> tuple[int, int]:
        if (
            not HEADER_SIZE < len(raw) <= 1048576
            or raw[37:53] != self.digest
            or not raw.startswith(self.prefix, HEADER_SIZE)
            or raw[53:69] != blake2b(memoryview(raw)[69:], digest_size=16).digest()
            or not raw[1:37].isdigit()
        ):
            raise ValueError("设备帧身份或摘要错误")
        at, expiry = int(raw[1:21]), int(raw[21:37])
        if not at or not expiry:
            raise ValueError("缺少有效时标")
        if raw[0] == 70:
            has = raw[HEADER_SIZE + self.start - 1] if len(raw) >= HEADER_SIZE + self.start else 2
            if not self.fixed or has > 1 or len(raw) != HEADER_SIZE + self.end + has * 8 * self.n:
                raise ValueError("固定列长度错误")
            if any(raw[69 + self.start + i] > 1 for i in self.bools):
                raise ValueError("非法布尔数据")
        elif raw[0] != 80:
            raise ValueError("未知帧类型")
        return at, expiry

    def frame(self, raw: bytes) -> Frame:
        at, expiry = self.check(raw)
        d = self.d
        block = None
        cells: list[Cell] = []
        if raw[0] == 70:
            pub, has = _CLOCK.unpack_from(raw, 69 + len(self.prefix))
            vals = self.values.unpack_from(raw, 69 + self.start)
            for i, v in enumerate(vals):
                self.validate(i, v)
            src = tuple(self.source(raw, i) for i in range(self.n)) if has else None
            block = Block(self.schema, vals, at, pub, expiry, src)
        else:
            rows = _rows.decode(raw[69 + len(self.prefix) :])
            prev = -1
            for i, v, q, source, t, pub, exp, mark, until in rows:
                if (
                    not prev < i < self.n
                    or not 0 <= q < 4
                    or t > mark
                    or exp > until
                    or (q == 0 and (v is None or t != mark))
                ):
                    raise ValueError("失效水位错误")
                if v is not None:
                    self.validate(i, v)
                prev = i
                c = d.fields
                cells.append(
                    Cell(
                        c.names[i],
                        c.indexes[i],
                        c.business[i],
                        c.units[i],
                        v,
                        cast(Any, _QUALITY[q]),
                        source,
                        t,
                        pub,
                        exp,
                        mark,
                        until,
                    )
                )
            if (
                not cells
                or at != max(x.watermark for x in cells)
                or expiry != max(x.until for x in cells)
            ):
                raise ValueError("异常帧头冲突")
        return Frame(
            d.delivery, d.farm, d.collector, d.task, d.device, d.table, d.level, tuple(cells), block
        )

    def source(self, raw: bytes, i: int) -> int | None:
        value = int(_TIME.unpack_from(raw, 69 + self.end + 8 * i)[0])
        return None if value == -1 else value


_rows = msgspec.msgpack.Decoder(list[tuple[int, Scalar, int, int | None, int, int, int, int, int]])
_catalog: dict[str, dict[str, Layout]] = {}


def install(definitions: tuple[Definition, ...]) -> None:
    """配置事务先独立构建完整代，成功后一次替换。"""
    global _catalog
    fresh: dict[str, dict[str, Layout]] = {}
    for d in definitions:
        k = device_key("_", d.farm, d.collector, d.device, d.delivery)[1:]
        group = fresh.setdefault(d.delivery, {})
        if k in group:
            raise ValueError("重复设备")
        old = _catalog.get(d.delivery, {}).get(k)
        if old and old.d != d:
            raise ValueError("不可覆盖已有分发定义")
        group[k] = Layout(d)
    for ident, g in fresh.items():
        if ident in _catalog and g.keys() != _catalog[ident].keys():
            raise ValueError("设备集合改变")
    _catalog = fresh
    prepare.cache_clear()


def lookup(key: str) -> Layout:
    pre, ident, device = key.rsplit(":", 2)
    sep, suffix = ":", ident + ":" + device
    if not pre or not sep:
        raise ValueError("无效物理键")
    try:
        return _catalog[unquote(suffix.split(":", 1)[0])][sep + suffix]
    except KeyError as e:
        raise ValueError("未知分发定义") from e


def pack(f: Frame) -> bytes:
    try:
        layout = _catalog[f.delivery][
            device_key("_", f.farm, f.collector, f.device, f.delivery)[1:]
        ]
    except KeyError as e:
        raise ValueError("未冻结分发") from e
    if (layout.d.task, layout.d.table, layout.d.level) != (f.task, f.table, f.level):
        raise ValueError("分发来源冲突")
    return layout.encode(f)


def decode(raw: bytes, key: str) -> Frame:
    return lookup(key).frame(raw)


@lru_cache(maxsize=256)
def plan(
    refs: tuple[str, ...],
) -> tuple[tuple[str, ...], tuple[tuple[tuple[int, ...], tuple[str, ...]], ...]]:
    if not refs or len(set(refs)) != len(refs):
        raise ValueError("空或重复 Redis 绑定")
    groups: dict[str, list[tuple[int, str]]] = {}
    for i, ref in enumerate(refs):
        key, point = ref.rsplit(":", 1)
        groups.setdefault(key, []).append((i, point))
    return tuple(groups), tuple(
        (tuple(i for i, _ in v), tuple(p for _, p in v)) for v in groups.values()
    )


class PointView(msgspec.Struct, frozen=True):
    """每次仅持有动态值及共享元数据引用，不拷贝点表。"""

    meta: Mapping[str, Any]
    value: Scalar
    at: int
    stamp: datetime
    published_us: int
    batch_id: str
    sample_id: str
    source_us: int | None
    expiry_ms: int

    @property
    def sample_time(self) -> str:
        return self.stamp.isoformat()

    @property
    def publish_time(self) -> str:
        return instant(self.published_us).isoformat()

    @property
    def source_time(self) -> str | None:
        return instant(self.source_us).isoformat() if self.source_us is not None else None

    def __getitem__(self, key: str) -> Any:
        if key in self.meta:
            return self.meta[key]
        if key in ("value", "sample_time", "publish_time", "batch_id", "sample_id", "source_time"):
            return getattr(self, key)
        raise KeyError(key)

    def get(self, key: str, default: Any = None) -> Any:
        try:
            return self[key]
        except KeyError:
            return default


type Result = PointView | dict[str, Any] | None


class Selection:
    """只编译请求列；间隔用填充跳过，不创建未订阅值。"""

    def __init__(self, layout: Layout, dest: tuple[int, ...], wanted: tuple[str, ...]):
        self.layout = layout
        self.source_index: int | None = None
        self.convert: Callable[[str, Any], Any] | None = None
        items = sorted((layout.positions[w], t) for t, w in zip(dest, wanted, strict=True))
        self.items = items
        used = 0
        fmt = ">"
        for i, _ in items:
            offset = layout.offsets[i]
            if offset > used:
                fmt += str(offset - used) + "x"
            fmt += layout.d.types[i].replace("s", "x")
            used = offset + calcsize(">" + layout.d.types[i].replace("s", "x"))
        self.decoder = Struct(fmt)
        self.meta = tuple(
            MappingProxyType(
                {
                    "wind_farm_id": layout.d.farm,
                    "collector_id": layout.d.collector,
                    "device_id": layout.d.device,
                    "point_id": layout.fields.names[i],
                    "point_table_id": layout.d.table,
                    "data_level": layout.d.level,
                    "business_point_id": layout.fields.business[i],
                    "unit": layout.fields.units[i],
                    "delivery_id": layout.d.delivery,
                    "task_id": layout.d.task,
                    "quality": "good",
                }
            )
            for i, _ in items
        )


@lru_cache(maxsize=512)
def prepare(refs: tuple[str, ...]) -> tuple[tuple[str, ...], tuple[Selection, ...]]:
    keys, groups = plan(refs)
    try:
        return keys, tuple(
            Selection(lookup(k), d, w) for k, (d, w) in zip(keys, groups, strict=True)
        )
    except KeyError as exc:
        raise ValueError("未授权的分发列") from exc


def project(
    refs: tuple[str, ...],
    blobs: list[bytes | None],
    selections: tuple[Selection, ...] | None = None,
) -> list[Result]:
    if selections is None:
        _, selections = prepare(refs)
    out: list[Result] = [None] * len(refs)
    now = time.time_ns() // 1000000
    for position, sel in enumerate(selections):
        raw = blobs[position if sel.source_index is None else sel.source_index]
        if raw is None:
            continue
        layout = sel.layout
        route = layout.route
        if raw[0:1] == b"F":
            at, expiry = layout.check(raw)
            if expiry <= now:
                continue
            pub, has = _CLOCK.unpack_from(raw, 69 + len(layout.prefix))
            vs = sel.decoder.unpack_from(raw, 69 + layout.start)
            bid = origin(route, at)
            stamp = instant(at)
            for (i, target), v, meta in zip(sel.items, vs, sel.meta, strict=True):
                if isinstance(v, float) and not math.isfinite(v):
                    raise ValueError("无效设备列")
                src = layout.source(raw, i) if has else None
                out[target] = PointView(
                    meta,
                    sel.convert(layout.fields.names[i], v) if sel.convert else v,
                    at,
                    stamp,
                    pub,
                    bid,
                    f"{bid}.{layout.fields.indexes[i]}",
                    src,
                    expiry,
                )
            continue
        f = layout.frame(raw)
        by_name = {c.point: c for c in f.cells}
        stamps: dict[int, tuple[str, str]] = {}
        for (i, target), meta in zip(sel.items, sel.meta, strict=True):
            c = by_name.get(layout.fields.names[i])
            if c is None:
                continue
            if c.expiry <= now:
                continue
            if (
                c.index < 0
                or c.at > c.watermark
                or c.expiry > c.until
                or (isinstance(c.value, float) and not math.isfinite(c.value))
                or (c.quality == "good" and (c.at != c.watermark or c.value is None))
            ):
                raise ValueError("无效设备列")
            if c.at not in stamps:
                stamps[c.at] = (origin(route, c.at), instant(c.at).isoformat())
            bid, ts = stamps[c.at]
            row = {
                "wind_farm_id": f.farm,
                "collector_id": f.collector,
                "device_id": f.device,
                "point_id": c.point,
                "point_table_id": f.table,
                "data_level": f.level,
                "business_point_id": c.business,
                "unit": c.unit,
                "sample_time": ts,
                "batch_id": bid,
                "sample_id": f"{bid}.{c.index}",
                "quality": c.quality,
                "value": c.value,
                "source_time": instant(c.source).isoformat() if c.source is not None else None,
                "publish_time": instant(c.published).isoformat(),
                "delivery_id": f.delivery,
                "task_id": f.task,
            }
            for field in ("data_level", "business_point_id", "unit", "delivery_id"):
                row[field] = meta[field]
            if sel.convert:
                row["value"] = sel.convert(c.point, c.value)
            if c.watermark != c.at:
                row["quality_time"] = instant(c.watermark).isoformat()
                row["quality_sample_id"] = f"{origin(route, c.watermark)}.{c.index}"
            out[target] = row
    return out
