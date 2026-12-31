"""按任务点序编码 NATS 帧，主题承载风场、采集服务、任务与设备。"""

from __future__ import annotations

import hashlib
import struct
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from contracts.ordered_values import decode_values, encode_values, instant, micros
from contracts.sample_batch import SampleBatch, validate_subject_token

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

    def __post_init__(self) -> None:
        if not self.names or self.names != tuple(sorted(set(self.names), key=str.encode)):
            raise ValueError("点序不唯一或未按物理列排序")


def subject(farm: str, collector: str, task: str, device: str) -> str:
    return "wh.hist.batch." + ".".join(
        validate_subject_token(x) for x in (farm, collector, task, device)
    )


def origin(route: str, at: int) -> str:
    return hashlib.sha256(route.encode() + _TIME.pack(at)).hexdigest()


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
        batch.device_config_id,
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
    max_bytes: int,
    ttl: int,
) -> bytes:
    """按已校验布局直接编码，发布方无需生成逐点文本身份。"""
    if not 0 < ttl <= 2**31 - 1 or not len(values) == len(source) == len(received) == len(raw):
        raise ValueError("采集帧列数或有效期无效")
    output = bytearray(_HEADER.pack(at, published, ttl))
    for times in (source, received):
        if all(t is None for t in times):
            output.append(0)
        elif all(t == times[0] for t in times):
            output.append(1)
            assert times[0] is not None
            output.extend(_TIME.pack(micros(times[0])))
        else:
            output.append(2)
            for t in times:
                output.extend(_TIME.pack(_ABSENT if t is None else micros(t)))
    has_raw = any(raw)
    output.append(int(has_raw))
    if has_raw:
        for data in raw:
            output.extend(_SIZE.pack(len(data) if data else 0))
            if data:
                output.extend(data)
    output.extend(encode_values(values, qualities))
    if len(output) + 16 > max_bytes:
        raise ValueError("采集帧超过字节预算")
    body = bytes(output)
    return _seal(route, revision, body) + body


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
    n = len(layout.names)
    if n > max_samples or not 16 + _HEADER.size < len(payload) <= max_bytes:
        raise ValueError("帧长度或点数越界")
    parts = route.split(".")
    if len(parts) != 7 or parts[:3] != ["wh", "hist", "batch"]:
        raise ValueError("采集主题无效")
    farm, collector, task, device = parts[3:]
    data = payload[16:]
    if _seal(route, layout.device_config_id, data) != payload[:16]:
        raise ValueError("设备配置或帧校验失败")
    at, published, ttl = _HEADER.unpack_from(data)
    if not 0 < ttl <= 2**31 - 1:
        raise ValueError("有效期无效")
    pos = _HEADER.size
    clocks = []
    raw: list[str | None] = [None] * n
    try:
        for _ in range(2):
            flag = data[pos]
            pos += 1
            if flag > 2:
                raise ValueError("未知时标类型")
            count = n if flag == 2 else flag
            times = struct.unpack_from(f">{count}q", data, pos)
            pos += 8 * count
            clocks.append(
                [None] * n
                if not flag
                else [None if v == _ABSENT else instant(v) for v in times] * (n if flag == 1 else 1)
            )
        flag = data[pos]
        pos += 1
        if flag > 1:
            raise ValueError("未知 RAW 标记")
        if flag:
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
    samples = []
    for i, name in enumerate(layout.names):
        value = values[i]
        if isinstance(value, bytes):
            raise ValueError("RAW 仅允许在扩展中出现")
        samples.append(
            {
                "point_id": name,
                "sample_id": f"{identity}.{i}",
                "value": value,
                "quality": quality[i],
                "sample_time": stamp,
                "source_time": clocks[0][i],
                "receive_time": clocks[1][i],
                "raw_payload_hex": raw[i],
                "max_staleness_ms": ttl if mode == "realtime" else None,
            }
        )
    return SampleBatch.model_validate(
        {
            "batch_id": identity,
            "mode": mode,
            "wind_farm_id": farm,
            "collector_id": collector,
            "task_id": task,
            "device_type": layout.device_type,
            "device_id": device,
            "point_table_id": layout.point_table_id,
            "device_config_id": layout.device_config_id,
            "sample_time": stamp,
            "publish_time": instant(published),
            "samples": tuple(samples),
        }
    )
