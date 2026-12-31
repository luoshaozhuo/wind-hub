"""历史分发批次。设备索引只在所属不可变分发任务中有效。"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from struct import Struct
from zlib import crc32

from contracts.ordered_values import instant

_SHORT = Struct("!H")
_MEMBER = Struct("!IqI")
_MAX_BYTES = 16 * 1024 * 1024


def _name(value: str) -> bytes:
    raw = value.encode()
    if not value.strip() or len(raw) > 256 or any(b < 32 for b in raw):
        raise ValueError("无效历史路由身份")
    return _SHORT.pack(len(raw)) + raw


def partition(farm: str, device: str, partitions: int) -> int:
    """在预加载时确定分区，数据等级及任务身份不参与路由。"""
    if type(partitions) is not int or not 1 <= partitions <= 65535:
        raise ValueError("无效 Kafka 分区数")
    return crc32(_name(farm) + _name(device)) % partitions


@dataclass(frozen=True, slots=True)
class Member:
    """一台设备一次同步采集的有序值及质量。"""

    index: int
    at: int
    body: bytes

    def encode(self) -> bytes:
        instant(self.at)
        if type(self.index) is not int or not 0 <= self.index < 2**32:
            raise ValueError("无效设备索引")
        if not 0 < len(self.body) <= _MAX_BYTES:
            raise ValueError("无效历史值段")
        return _MEMBER.pack(self.index, self.at, len(self.body)) + self.body


def batches(
    delivery: str, members: Sequence[bytes], batch: int, max_bytes: int
) -> Iterator[tuple[bytes, range]]:
    """仅合并已经就绪的同分区成员，保留物理消息到源消息的结算关系。"""
    if not 1 <= batch <= 65535 or not 1 <= max_bytes <= _MAX_BYTES:
        raise ValueError("无效历史批次上限")
    name = _name(delivery)
    header = len(name) + _SHORT.size
    start = 0
    size = header
    for i, member in enumerate(members):
        if len(member) <= _MEMBER.size or header + len(member) > max_bytes:
            raise ValueError("历史成员超限或为空")
        if i - start >= batch or size + len(member) > max_bytes:
            yield name + _SHORT.pack(i - start) + b"".join(members[start:i]), range(start, i)
            start, size = i, header
        size += len(member)
    if start < len(members):
        count = len(members) - start
        yield name + _SHORT.pack(count) + b"".join(members[start:]), range(start, len(members))


def unpack(data: bytes) -> tuple[str, list[Member]]:
    """先验证完整消息边界，任何成员损坏均不得提交该位点。"""
    if not 4 < len(data) <= _MAX_BYTES:
        raise ValueError("历史批次长度无效")
    end = _SHORT.unpack_from(data)[0] + 2
    if end + 2 > len(data):
        raise ValueError("历史批次头截断")
    delivery = data[2:end].decode()
    _name(delivery)
    count = _SHORT.unpack_from(data, end)[0]
    pos = end + 2
    if not count or pos + count * (_MEMBER.size + 1) > len(data):
        raise ValueError("历史成员数量无效")
    result = []
    for _ in range(count):
        if pos + _MEMBER.size > len(data):
            raise ValueError("历史成员头截断")
        index, at, length = _MEMBER.unpack_from(data, pos)
        pos += _MEMBER.size
        instant(at)
        if not length or pos + length > len(data):
            raise ValueError("历史值段截断或为空")
        result.append(Member(index, at, data[pos : pos + length]))
        pos += length
    if pos != len(data):
        raise ValueError("历史批次尾部存在额外内容")
    return delivery, result
