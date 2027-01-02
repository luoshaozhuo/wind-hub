"""按任务点序编码 NATS 帧，主题限定任务与设备，配置提供风场与采集服务。"""

from __future__ import annotations

import hashlib
import math
import struct
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from typing import Literal, NamedTuple, cast

from contracts.ordered_values import decode_values, encode_values, instant, micros
from contracts.sample_batch import SampleBatch, SampleItem, validate_subject_token

_HEADER = struct.Struct(">qqI")
_SIZE = struct.Struct(">I")
_TIME = struct.Struct(">q")
_ABSENT = -(1 << 63)


@dataclass(frozen=True, slots=True)
class Layout:
    """从配置事务固定的设备语义，禁止从线上值推断点表。"""

    device_type: str
    device_config_id: str
    point_table_id: str
    names: tuple[str, ...]
    farm: str
    collector: str

    def __post_init__(self) -> None:
        validate_subject_token(self.farm)
        validate_subject_token(self.collector)
        if not self.names or self.names != tuple(sorted(set(self.names), key=str.encode)):
            raise ValueError("点序不唯一或未按物理列排序")


@lru_cache(maxsize=8192)
def subject(farm: str, collector: str, task: str, device: str) -> str:
    validate_subject_token(farm)
    validate_subject_token(collector)
    return f"wh.hist.batch.{validate_subject_token(task)}.{validate_subject_token(device)}"


def origin(route: str, at: int) -> str:
    return hashlib.sha256(route.encode() + _TIME.pack(at)).hexdigest()


@lru_cache(maxsize=8192)
def binding(farm: str, collector: str, revision: str) -> str:
    """短主题省去的来源仍参与帧校验，拒绝交叉配置。"""
    return "\0".join((farm, collector, revision))


def _seal(route: str, revision: str, payload: bytes) -> bytes:
    """检测配置交叉及误路由。访问授权由 NATS 负责。"""
    return hashlib.blake2s(
        route.encode() + b"\0" + revision.encode() + payload, digest_size=16
    ).digest()


def encode(batch: SampleBatch, *, max_samples: int, max_bytes: int, ttl: int) -> bytes:
    """同一帧只携带一次共同时间，独立时标和原始字节按需追加。"""
    items = batch.samples
    if not 0 < len(items) <= max_samples or not 0 < ttl <= 2**31 - 1:
        raise ValueError("采集帧容量或有效期无效")
    if any(a.point_id >= b.point_id for a, b in zip(items, items[1:], strict=False)):
        raise ValueError("采集列错序")
    route = subject(batch.wind_farm_id, batch.collector_id, batch.task_id, batch.device_id)
    return encode_columns(
        route,
        binding(batch.wind_farm_id, batch.collector_id, batch.device_config_id),
        micros(batch.sample_time),
        micros(batch.publish_time),
        values=[i.value for i in items],
        qualities=[i.quality for i in items],
        source=[i.source_time for i in items],
        received=[i.receive_time for i in items],
        raw=[bytes.fromhex(i.raw_payload_hex) if i.raw_payload_hex else None for i in items],
        max_bytes=max_bytes,
        ttl=ttl,
    )


@lru_cache(maxsize=256)
def _float_plan(size: int) -> tuple[bytes, struct.Struct]:
    return struct.pack(">IB", size, 0) + b"\x05" * size, struct.Struct(f">{size}d")


def encode_good_floats(
    route: str,
    revision: str,
    at: int,
    published: int,
    ttl: int,
    values: Sequence[float],
    max_bytes: int,
) -> bytes:
    """同步同源、无原始字节的全好浮点列，与通用编码逐字节一致。"""
    if not 0 < len(values) <= 100000 or not 0 < ttl <= 2**31 - 1:
        raise ValueError("采集帧列数或有效期无效")
    tags, codec = _float_plan(len(values))
    body = (
        _HEADER.pack(at, published, ttl)
        + struct.pack(">BqBqB", 1, at, 1, at, 0)
        + tags
        + codec.pack(*values)
    )
    if len(body) + 16 > max_bytes:
        raise ValueError("采集帧超过字节预算")
    return _seal(route, revision, body) + body


def encode_columns(
    route: str,
    revision: str,
    at: int,
    published: int,
    *,
    values: list[float | int | bool | str | None],
    qualities: list[str],
    source: list[datetime | None],
    received: list[datetime | None],
    raw: list[bytes | None],
    raw_starts: list[int] | None = None,
    raw_sizes: list[int] | None = None,
    max_bytes: int,
    ttl: int,
) -> bytes:
    """按已校验布局直接编码，发布方无需生成逐点文本身份。"""
    if not 0 < ttl <= 2**31 - 1 or not len(values) == len(source) == len(received) == len(
        raw
    ) == len(qualities):
        raise ValueError("采集帧列数或有效期无效")
    count = len(values)
    if (raw_starts is None) != (raw_sizes is None) or (
        raw_starts is not None
        and raw_sizes is not None
        and (len(raw_starts) != count or len(raw_sizes) != count)
    ):
        raise ValueError("原始列布局错误")
    floats = (
        qualities.count("good") == count
        and tuple(map(type, values)).count(float) == count
        and all(map(math.isfinite, cast("Sequence[float]", values)))
    )
    if (
        floats
        and count
        and not any(raw)
        and source[0] is not None
        and micros(source[0]) == at
        and source.count(source[0]) == count
        and received.count(source[0]) == count
    ):
        return encode_good_floats(
            route, revision, at, published, ttl, cast("Sequence[float]", values), max_bytes
        )
    output = bytearray(_HEADER.pack(at, published, ttl))
    clocks_at = len(output)
    for second, times in enumerate((source, received)):
        if second and source == received:
            output.extend(output[clocks_at:])
        elif not times or times.count(None) == count:
            output.append(0)
        elif times.count(times[0]) == count:
            output.append(1)
            assert times[0] is not None
            output.extend(_TIME.pack(micros(times[0])))
        else:
            output.append(2)
            # 同组寄存器共享接收时刻，按连续时标处理。
            first = 0
            while first < count:
                t = times[first]
                stop = first + 1
                while stop < count and times[stop] is t:
                    stop += 1
                output.extend(_TIME.pack(_ABSENT if t is None else micros(t)) * (stop - first))
                first = stop
    has_raw = any(raw)
    output.append(int(has_raw))
    if has_raw:
        if raw_starts is not None and raw_sizes is not None:
            # 直接从接收块拷贝到目标帧，避免先构造逐点字节串。
            pos = len(output)
            total = 4 * len(raw) + sum(raw_sizes)
            if total < 0 or pos + total + 16 > max_bytes:
                raise ValueError("采集帧超过字节预算")
            if count and raw_sizes.count(4) == count and raw.count(None) == 0:
                # 将连续的四字节原文整块交错复制，长度头仍为网络序。只搬运字节，不做数值转换。
                output.extend(b"\x00\x00\x00\x04\x00\x00\x00\x00" * count)
                dest = memoryview(output)[pos:].cast("I")
                i = 0
                while i < count:
                    block = raw[i]
                    start = raw_starts[i]
                    j = i + 1
                    end = start + 4
                    while j < count and raw[j] is block and raw_starts[j] == end:
                        j += 1
                        end += 4
                    if block is None or start < 0 or end > len(block):
                        raise ValueError("原始采集字节范围错误")
                    dest[2 * i + 1 : 2 * j : 2] = memoryview(block)[start:end].cast("I")
                    i = j
                dest.release()
            else:
                output.extend(bytes(total))
                for i, block in enumerate(raw):
                    length = raw_sizes[i]
                    start = raw_starts[i]
                    if (block is None and length != 0) or (
                        block is not None
                        and (not 0 < length <= 2048 or start < 0 or start + length > len(block))
                    ):
                        raise ValueError("原始采集字节范围错误")
                    _SIZE.pack_into(output, pos, length)
                    pos += 4
                    if block is not None:
                        # 原始字节直接落入目标位置，无逐点 bytes 切片。
                        end = start + length
                        while start < end:
                            output[pos] = block[start]
                            pos += 1
                            start += 1
        else:
            for data in raw:
                output.extend(_SIZE.pack(len(data) if data else 0))
                if data:
                    output.extend(data)
    if floats and 0 < count <= 100000:
        tags, codec = _float_plan(count)
        output.extend(tags)
        output.extend(codec.pack(*values))
    else:
        output.extend(encode_values(values, qualities))
    if len(output) + 16 > max_bytes:
        raise ValueError("采集帧超过字节预算")
    body = bytes(output)
    return _seal(route, revision, body) + body


class FrameItem(NamedTuple):
    """从已校验的列按索引取出的单点视图。"""

    point_id: str
    sample_id: str
    value: float | int | bool | str | None
    quality: Literal["not_collected", "good", "bad", "uncertain"]
    sample_time: datetime
    source_time: datetime | None
    receive_time: datetime | None
    raw_payload_hex: str | None
    max_staleness_ms: int | None


@dataclass(frozen=True, slots=True)
class DeviceColumns:
    """单设备不可变帧，实时分发只提取已授权的列。"""

    wind_farm_id: str
    collector_id: str
    task_id: str
    device_id: str
    layout: Layout
    batch_id: str
    sample_time: datetime
    publish_time: datetime
    ttl: int | None
    values: tuple[float | int | bool | str | None, ...]
    qualities: tuple[str, ...]
    source: tuple[datetime | None, ...]
    received: tuple[datetime | None, ...]
    raw: tuple[str | None, ...]

    @property
    def device_type(self) -> str:
        return self.layout.device_type

    @property
    def device_config_id(self) -> str:
        return self.layout.device_config_id

    @property
    def point_table_id(self) -> str:
        return self.layout.point_table_id

    def item(self, index: int) -> FrameItem:
        """点序属于完整采集帧，选择子集时不重编号。"""
        return FrameItem(
            self.layout.names[index],
            f"{self.batch_id}.{index}",
            self.values[index],
            cast(Literal["not_collected", "good", "bad", "uncertain"], self.qualities[index]),
            self.sample_time,
            self.source[index],
            self.received[index],
            self.raw[index],
            self.ttl,
        )


@lru_cache(maxsize=4096)
def _validate_layout(layout: Layout) -> None:
    """复用规范契约对配置身份和点名的约束，不缓存采集值。"""
    validate_subject_token(layout.device_type)
    SampleBatch._device_semantics(layout.device_config_id)
    SampleBatch._point_table_identity(layout.point_table_id)
    for name in layout.names:
        SampleItem._point_token(name)


def decode_columns(
    route: str,
    payload: bytes,
    layout: Layout,
    *,
    mode: Literal["realtime", "reliable"],
    max_samples: int,
    max_bytes: int,
) -> DeviceColumns:
    """校验不可变绑定和全帧边界后再提供业务值。"""
    n = len(layout.names)
    if n > max_samples or not 16 + _HEADER.size < len(payload) <= max_bytes:
        raise ValueError("帧长度或点数越界")
    parts = route.split(".")
    if len(parts) != 5 or parts[:3] != ["wh", "hist", "batch"]:
        raise ValueError("采集主题无效")
    farm, collector = layout.farm, layout.collector
    task, device = parts[3:]
    _validate_layout(layout)
    for token in parts[3:]:
        validate_subject_token(token)
    data = payload[16:]
    if _seal(route, binding(farm, collector, layout.device_config_id), data) != payload[:16]:
        raise ValueError("设备配置或帧校验失败")
    at, published, ttl = _HEADER.unpack_from(data)
    if not 0 < ttl <= 2**31 - 1:
        raise ValueError("有效期无效")
    pos = _HEADER.size
    clocks: list[list[datetime | None]] = []
    raw: list[str | None] = [None] * n
    try:
        # 相同寄存器块共享时标，按帧去重，禁止跨帧保留动态时间。
        previous: tuple[int, ...] | None = None
        for _ in range(2):
            flag = data[pos]
            pos += 1
            if flag > 2:
                raise ValueError("未知时标类型")
            count = n if flag == 2 else flag
            times = struct.unpack_from(f">{count}q", data, pos)
            pos += 8 * count
            if not flag:
                clocks.append([None] * n)
            elif previous == times:
                clocks.append(clocks[0])
            else:
                stamps = {v: None if v == _ABSENT else instant(v) for v in dict.fromkeys(times)}
                clocks.append(
                    [stamps[times[0]]] * n if flag == 1 else list(map(stamps.__getitem__, times))
                )
            previous = times
        flag = data[pos]
        pos += 1
        if flag > 1:
            raise ValueError("未知 RAW 标记")
        # 固定四字节原文可整块验证长度头，非等长列继续逐项核验。
        end = pos + 8 * n
        if (
            flag
            and end <= len(data)
            and memoryview(data)[pos:end].cast("I")[::2].tobytes() == _SIZE.pack(4) * n
        ):
            raw = [word.hex() for (word,) in struct.iter_unpack(">4x4s", data[pos:end])]
            pos = end
        elif flag:
            for i in range(n):
                length = _SIZE.unpack_from(data, pos)[0]
                pos += 4
                if length > 2048 or pos + length > len(data):
                    raise ValueError("RAW 列越界")
                raw[i] = data[pos : pos + length].hex() or None
                pos += length
    except (IndexError, struct.error) as exc:
        raise ValueError("帧扩展截断") from exc
    values, quality = decode_values(data[pos:], n)
    identity = origin(route, at)
    stamp = instant(at)
    if bytes in map(type, values):
        raise ValueError("RAW 仅允许在扩展中出现")
    if (
        flag
        and "not_collected" in quality
        and any(q == "not_collected" and r is not None for q, r in zip(quality, raw, strict=True))
    ):
        raise ValueError("未采集列不能携带原始字节")
    if mode not in ("realtime", "reliable"):
        raise ValueError("无效的采集模式")
    return DeviceColumns(
        farm,
        collector,
        task,
        device,
        layout,
        identity,
        stamp,
        instant(published),
        ttl if mode == "realtime" else None,
        cast(tuple[float | int | bool | str | None, ...], values),
        quality,
        tuple(clocks[0]),
        tuple(clocks[1]),
        tuple(raw),
    )


def decode(
    route: str,
    payload: bytes,
    layout: Layout,
    *,
    mode: Literal["realtime", "reliable"],
    max_samples: int,
    max_bytes: int,
) -> SampleBatch:
    """校验不可变绑定和全帧边界后再提供业务值。"""
    columns = decode_columns(
        route, payload, layout, mode=mode, max_samples=max_samples, max_bytes=max_bytes
    )
    return materialize(columns)


def materialize(columns: DeviceColumns) -> SampleBatch:
    """仅为需要逐点对象的消费者展开已校验的整帧，保留原始点序。"""
    layout = columns.layout
    mode: Literal["realtime", "reliable"] = "realtime" if columns.ttl is not None else "reliable"
    return SampleBatch(
        batch_id=columns.batch_id,
        mode=mode,
        wind_farm_id=columns.wind_farm_id,
        collector_id=columns.collector_id,
        task_id=columns.task_id,
        device_type=columns.device_type,
        device_id=columns.device_id,
        point_table_id=columns.point_table_id,
        device_config_id=columns.device_config_id,
        sample_time=columns.sample_time,
        publish_time=columns.publish_time,
        samples=tuple(
            SampleItem.model_validate(columns.item(i)._asdict()) for i in range(len(layout.names))
        ),
    )
