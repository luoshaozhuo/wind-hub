"""按设备冻结列序。读取与接纳各持有一块，异步通知独占批次。"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import datetime
from functools import lru_cache

from core.application.protocol_contract import ProtocolSample
from core.domain.sample_value import PointScalar, Quality


@lru_cache(maxsize=512)
def _layout(ids: tuple[str, ...]) -> tuple[tuple[str, ...], dict[str, int]]:
    names = tuple(sorted(ids, key=str.encode))
    positions = {name: i for i, name in enumerate(names)}
    if not names or len(names) != len(positions):
        raise ValueError("采集列为空或重复")
    return names, positions


class SampleColumns:
    """同一原始块只保留一个字节串，原始列由块内偏移量和长度定位。"""

    def __init__(self, ids: tuple[str, ...]):
        self.ids = ids
        self.names, self.positions = _layout(ids)
        n = len(ids)
        self.values: list[PointScalar] = [None] * n
        self.qualities = ["not_collected"] * n
        self.source: list[datetime | None] = [None] * n
        self.received: list[datetime | None] = [None] * n
        self.raw: list[bytes | None] = [None] * n
        self.device_clock = bytearray(n)
        self.starts = [0] * n
        self.sizes = [0] * n
        self.count = 0

    def __len__(self) -> int:
        return self.count

    def reset(self) -> None:
        """清除缺采位置，避免前一轮残值越过代际或采集槽。"""
        self.count = 0
        for i in range(len(self.names)):
            self.values[i] = self.raw[i] = self.source[i] = self.received[i] = None
            self.qualities[i] = "not_collected"
            self.device_clock[i] = 0
            self.starts[i] = self.sizes[i] = 0

    def put(
        self,
        name: str,
        value: PointScalar,
        quality: Quality,
        stamp: datetime,
        received: datetime,
        raw: bytes | None = None,
        start: int = 0,
        size: int = 0,
        *,
        replace: bool = False,
        device_clock: bool = False,
    ) -> None:
        i = self.positions[name]
        if self.received[i] is None:
            self.count += 1
        elif not replace:
            raise ValueError("duplicate point_id in acquisition batch")
        if raw is not None and (not 0 < size <= 2048 or start < 0 or start + size > len(raw)):
            raise ValueError("原始采集字节范围错误")
        self.values[i] = value
        self.qualities[i] = quality.value
        self.device_clock[i] = device_clock
        self.source[i] = stamp
        self.received[i] = received
        self.raw[i] = raw
        self.starts[i] = start
        self.sizes[i] = size

    def earliest(self, fallback: datetime) -> datetime:
        return min((t for t in self.received if t is not None), default=fallback)


SampleBatchInput = tuple[ProtocolSample, ...] | SampleColumns


class ColumnCallback:
    """提供批量列入口，同时满足通用驱动回调契约。"""

    def __init__(
        self, ids: tuple[str, ...], callback: Callable[[SampleBatchInput], Awaitable[None]]
    ):
        self.ids = ids
        self.callback = callback

    async def __call__(self, batch: SampleBatchInput) -> None:
        await self.callback(batch)
