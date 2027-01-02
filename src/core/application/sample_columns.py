"""按设备冻结列序。读取与接纳各持有一块，异步通知独占批次。"""

from __future__ import annotations

from collections import deque
from collections.abc import Awaitable, Callable, Sequence
from datetime import datetime
from functools import lru_cache
from typing import cast, overload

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
        self.metadata: dict[str, tuple[tuple[str, int | str], ...]] = {}
        self._empty = (None,) * n
        self._uncaptured = ("not_collected",) * n
        self._zeros = (0,) * n
        self._clock_reset = bytes(n)
        self.count = 0

    def __len__(self) -> int:
        return self.count

    def reset(self) -> None:
        """清除缺采位置，避免前一轮残值越过代际或采集槽。"""
        self.count = 0
        self.metadata.clear()
        self.values[:] = self.raw[:] = self.source[:] = self.received[:] = self._empty
        self.qualities[:] = self._uncaptured
        self.device_clock[:] = self._clock_reset
        self.starts[:] = self.sizes[:] = self._zeros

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
        first = self.received[0]
        if first is not None and None not in self.received:
            return min(cast("list[datetime]", self.received))
        return min((t for t in self.received if t is not None), default=fallback)

    def diagnostic(self, name: str) -> ProtocolSample:
        """只由主动诊断或 RPC 消费者索引时生成不可变外部 DTO。"""
        i = self.positions[name]
        stamp, received = self.source[i], self.received[i]
        if stamp is None or received is None:
            raise ValueError("请求的诊断点没有有效时标")
        block = self.raw[i]
        start = self.starts[i]
        return ProtocolSample(
            point_id=name,
            value=self.values[i],
            quality=Quality(self.qualities[i]),
            timestamp=stamp,
            receive_time=received,
            timestamp_source="device" if self.device_clock[i] else "local",
            protocol_metadata=self.metadata.get(name, ()),
            raw_payload=block[start : start + self.sizes[i]] if block is not None else None,
        )


class DiagnosticRows(Sequence[ProtocolSample]):
    """独占诊断列，按请求顺序、重复位置或总召响应顺序延迟取值。"""

    def __init__(self, columns: SampleColumns, names: tuple[str, ...]):
        self.columns = columns
        self.names = names

    def __len__(self) -> int:
        return len(self.names)

    @overload
    def __getitem__(self, i: int) -> ProtocolSample: ...
    @overload
    def __getitem__(self, i: slice) -> DiagnosticRows: ...
    def __getitem__(self, i: int | slice) -> ProtocolSample | DiagnosticRows:
        if isinstance(i, slice):
            return DiagnosticRows(self.columns, self.names[i])
        return self.columns.diagnostic(self.names[i])


SampleBatchInput = Sequence[ProtocolSample] | SampleColumns


class ColumnCallback:
    """提供批量列入口，同时满足通用驱动回调契约。"""

    def __init__(
        self, ids: tuple[str, ...], callback: Callable[[SampleBatchInput], Awaitable[None]]
    ):
        self.ids = ids
        self.callback = callback
        self._free = deque((SampleColumns(ids), SampleColumns(ids)), maxlen=4)

    def acquire(self) -> SampleColumns:
        """独占至回调返回。线程只原子取还，突发由所属订阅的队列容量限制。"""
        try:
            return self._free.pop()
        except IndexError:
            return SampleColumns(self.ids)

    def release(self, batch: SampleColumns) -> None:
        batch.reset()
        self._free.append(batch)

    async def __call__(self, batch: SampleBatchInput) -> None:
        await self.callback(batch)
