"""普通历史遥测的内存预算、回放调度与过载处置。"""

import hashlib
import logging
import time
from array import array
from collections import Counter, OrderedDict
from dataclasses import dataclass, field
from math import ceil
from typing import Any

from sink_service.application.ports.reliable import ReliableMessagePort


@dataclass(frozen=True, slots=True)
class Record:
    """保留已经投影的原始编码，回放时不重新解释点表。"""

    key: bytes
    stripe: int
    payload: bytes
    event: float
    device: str
    sample: str
    points: int
    source: ReliableMessagePort | None = None
    origin: tuple[str, int] | None = None
    queued_at: float = field(default_factory=time.monotonic, compare=False)

    @property
    def stream_sequence(self) -> int:
        return self.source.metadata.stream_sequence if self.source else 0

    @property
    def size(self) -> int:
        # 除载荷外，为记录对象、队列索引、时间与字符串保留空间。
        return (
            (len(self.source.data) if self.source else 0)
            + len(self.payload)
            + len(self.key)
            + 4 * (len(self.device) + len(self.sample))
            + 768
        )


FIELDS = (
    "buffer_seconds",
    "buffer_max_bytes",
    "max_age_seconds",
    "drain_timeout_ms",
)


@dataclass(frozen=True, slots=True)
class Budget:
    count: int
    memory: int
    age: int
    drain_ms: int
    rate: float

    @classmethod
    def allocate(cls, settings: dict[str, Any], demand: float, total: float) -> "Budget":
        """按有效记录速率分摊实例预算，不能给每个任务各发一份全额。"""
        for name in FIELDS:
            value = settings.get(name)
            if type(value) is not int or not 0 < value <= 2**53 - 1:
                raise ValueError(f"invalid serv_sink.{name}")
        if settings["max_age_seconds"] < settings["buffer_seconds"] or not 0 < demand <= total:
            raise ValueError("invalid Sink retention or task rate")
        share = demand / total
        memory = int(settings["buffer_max_bytes"] * share)
        if memory < 1024:
            raise ValueError("Sink cache cannot hold a record")
        return cls(
            ceil(demand * settings["buffer_seconds"]),
            memory,
            settings["max_age_seconds"],
            settings["drain_timeout_ms"],
            min(demand / 5, share * settings["replay_max_rate_per_second"]),
        )


class ProjectionPendingError(Exception):
    """相同投影还在等待第一次写入的结果。"""


# 按主题和十秒采样段分组，共用地址和容器；精确到微秒，保留整条投影摘要。
_GROUP_US = 10_000_000
_GROUP_BYTES = 896
_ENTRY_BYTES = 48


class HistoryBuffer:
    """只由所属事件循环操作。取出后仍为在途记录保留额度。"""

    def __init__(self, budget: Budget) -> None:
        self._budget = budget
        self._pending: dict[tuple[str, int], bytes] = {}
        self._confirmed: OrderedDict[tuple[str, int], tuple[array[int], bytearray]] = OrderedDict()
        self.index_bytes = 0
        self.duplicate_hits = 0
        self.identity_conflicts = 0
        self.evictions = 0
        self.current: OrderedDict[int, Record] = OrderedDict()
        self.history: OrderedDict[int, Record] = OrderedDict()
        self.flight: dict[int, Record] = {}
        self.used = 0
        self.sequence = 0
        self.sources: set[int] = set()
        self.returned: Counter[str] = Counter()
        self.loss: Counter[str] = Counter()
        self.dropped_points = 0
        self.replayed = 0
        self.paused = False
        self.next_replay = 0.0
        self.offline = False
        self.live_bytes = 0
        self.mean_bytes = 0.0

    @property
    def budget(self) -> Budget:
        return self._budget

    @budget.setter
    def budget(self, value: Budget) -> None:
        self.check_resize(value)
        self._budget = value
        self._trim()

    def _trim(self) -> None:
        """只借用至多三分之一的空闲配额，先淘汰确认索引，绝不挤出在途数据。"""
        limit = min(self.budget.memory // 3, self.budget.memory - self.used)
        while self._confirmed and self.index_bytes > limit:
            _, (times, _) = self._confirmed.popitem(last=False)
            self.index_bytes -= _GROUP_BYTES + len(times) * _ENTRY_BYTES
            self.evictions += len(times)

    def _remember(self, origin: tuple[str, int], payload: bytes) -> None:
        subject, stamp = origin
        key = subject, stamp // _GROUP_US
        group = self._confirmed.get(key)
        if group is None:
            group = (array("q"), bytearray())
            self._confirmed[key] = group
            self.index_bytes += _GROUP_BYTES
        times, digests = group
        times.append(stamp)
        digests.extend(hashlib.sha256(payload).digest())
        self.index_bytes += _ENTRY_BYTES

    def duplicate(self, r: Record) -> bool:
        """每个任务只认本站本主题同一采样时刻的投影。迟到不能按高水位过滤。"""
        if r.origin is None:
            return False
        pending = self._pending.get(r.origin)
        if pending is not None:
            if pending == r.payload:
                raise ProjectionPendingError
        else:
            subject, stamp = r.origin
            group = self._confirmed.get((subject, stamp // _GROUP_US))
            if group is None:
                return False
            times, digests = group
            if stamp not in times:
                return False
            offset = times.index(stamp) * 32
            if digests[offset : offset + 32] == hashlib.sha256(r.payload).digest():
                self.duplicate_hits += 1
                return True
        self.identity_conflicts += 1
        raise ValueError("same history identity with conflicting projection")

    def check_resize(self, budget: Budget) -> None:
        if self.used > budget.memory or len(self) > budget.count:
            raise ValueError("历史缓存正在使用，排空后再缩容")

    def __len__(self) -> int:
        return len(self.current) + len(self.history) + len(self.flight)

    def drop(self, r: Record, reason: str) -> None:
        self.sources.discard(r.stream_sequence)
        if r.origin:
            self._pending.pop(r.origin, None)
        counters = self.returned if r.source is not None else self.loss
        counters[reason] += 1
        if r.source is None:
            self.dropped_points += r.points
        # 持续过载时按二次幂抽样，准确总量仍由逐原因计数器提供。
        count = counters[reason]
        if count & (count - 1) == 0:
            logging.getLogger(__name__).warning(
                "history %s reason=%s count=%d device=%s sample=%s pending=%d bytes=%d",
                "source unacknowledged" if r.source is not None else "loss",
                reason,
                count,
                r.device,
                r.sample,
                len(self),
                self.used,
            )

    def admit(self, r: Record, now: float, *, late: bool = False) -> bool:
        if now - r.event >= self.budget.age:
            self.drop(r, "expired")
            return False
        if r.size > self.budget.memory:
            self.drop(r, "oversize")
            return False
        if r.source and (len(self) >= self.budget.count or self.used + r.size > self.budget.memory):
            # 不驱逐已接纳的源消息，未接纳仍归原 Durable。
            return False
        while len(self) >= self.budget.count or self.used + r.size > self.budget.memory:
            if not self.history and not self.current:
                self.drop(r, "inflight")
                return False
            pending = self.history if self.history else self.current
            first = next(iter(pending.values()))
            if late and first.event > r.event:
                self.drop(r, "overflow")
                return False
            pending.popitem(last=False)
            if pending is self.current:
                self.live_bytes -= first.size
            self.used -= first.size
            self.drop(first, "overflow")
        self.mean_bytes = (self.mean_bytes * 0.9 + r.size * 0.1) if self.mean_bytes else r.size
        self.sequence += 1
        if r.source:
            self.sources.add(r.stream_sequence)
        if late or self.offline:
            self.history[self.sequence] = r
        else:
            self.current[self.sequence] = r
            self.live_bytes += r.size
        if r.origin:
            self._pending[r.origin] = r.payload
        self.used += r.size
        self._trim()
        return True

    def replay_ready(self, now: float) -> bool:
        pressure = max(self.live_bytes / self.budget.memory, len(self.current) / self.budget.count)
        if pressure >= 0.7:
            self.paused = True
        elif pressure <= 0.3:
            self.paused = False
        return not (self.paused or self.current or self.flight) and now >= self.next_replay

    def take(self, now: float, wall: float, *, draining: bool = False) -> bool:
        """返回是否选取了积压。新数据优先，单次补发不累积突发额度。"""
        if self.flight:
            raise RuntimeError("previous native write is still active")
        replay = not self.current
        if replay and not draining and not self.replay_ready(now):
            return False
        pending = self.history if replay else self.current
        limit = min(16, max(1, int(self.budget.rate / 10))) if replay and not draining else 128
        while pending and len(self.flight) < limit:
            seq, r = next(iter(pending.items()))
            # 积压按目标分区分批，正常供数按窗口并行。
            if replay and self.flight and r.key != next(iter(self.flight.values())).key:
                break
            pending.popitem(last=False)
            if pending is self.current:
                self.live_bytes -= r.size
            if wall - r.event >= self.budget.age:
                self.used -= r.size
                self.drop(r, "expired")
                continue
            self.flight[seq] = r
        if replay and self.flight:
            self.next_replay = now + len(self.flight) / self.budget.rate
        return replay

    def finish(
        self,
        delivered: set[int],
        *,
        replay: bool,
        discard: str = "",
        rejected: dict[int, str] | None = None,
    ) -> None:
        for index, (seq, r) in reversed(list(enumerate(self.flight.items()))):
            if index in delivered:
                self.sources.discard(r.stream_sequence)
                if r.origin:
                    self._pending.pop(r.origin)
                    self._remember(r.origin, r.payload)
                self.used -= r.size
                self.replayed += int(replay)
            elif discard or (rejected and index in rejected):
                self.drop(r, discard or (rejected or {})[index])
                self.used -= r.size
            else:
                self.history[seq] = r
                self.history.move_to_end(seq, last=False)
        self.offline = not delivered and not discard
        self.flight.clear()
        self._trim()
        if self.offline:
            self.history.update(self.current)
            self.current.clear()
            self.live_bytes = 0
