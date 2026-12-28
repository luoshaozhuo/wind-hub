"""普通历史遥测的内存预算、回放调度与过载处置。"""

import logging
from collections import Counter, OrderedDict
from dataclasses import dataclass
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
    unconfirmed: bool = False
    source: ReliableMessagePort | None = None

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
    "snapshot_max_bytes",
    "drain_timeout_ms",
)


@dataclass(frozen=True, slots=True)
class Budget:
    count: int
    memory: int
    disk: int
    age: int
    drain_ms: int
    rate: float

    @classmethod
    def allocate(cls, settings: dict[str, Any], demand: float, total: float) -> "Budget":
        """按有效记录速率分摊实例预算，不能给每个任务各发一份全额。"""
        for field in FIELDS:
            value = settings.get(field)
            if type(value) is not int or not 0 < value <= 2**53 - 1:
                raise ValueError(f"invalid serv_sink.{field}")
        if settings["max_age_seconds"] < settings["buffer_seconds"] or not 0 < demand <= total:
            raise ValueError("invalid Sink retention or task rate")
        share = demand / total
        memory = int(settings["buffer_max_bytes"] * share)
        disk = int(settings["snapshot_max_bytes"] * share)
        if memory < 1024 or disk < 1024:
            raise ValueError("Sink cache cannot hold a record")
        return cls(
            ceil(demand * settings["buffer_seconds"]),
            memory,
            disk,
            settings["max_age_seconds"],
            settings["drain_timeout_ms"],
            min(demand / 5, share * settings["replay_max_rate_per_second"]),
        )


class HistoryBuffer:
    """只由所属事件循环操作。取出后仍为在途记录保留额度。"""

    def __init__(self, budget: Budget) -> None:
        self.budget = budget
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

    def check_resize(self, budget: Budget) -> None:
        if self.used > budget.memory or len(self) > budget.count:
            raise ValueError("历史缓存正在使用，排空后再缩容")

    def __len__(self) -> int:
        return len(self.current) + len(self.history) + len(self.flight)

    def drop(self, r: Record, reason: str) -> None:
        self.sources.discard(r.stream_sequence)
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
        self.used += r.size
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
            # 磁盘快照未核销前按原键回放。正常供数按窗口并行。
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
        if self.offline:
            self.history.update(self.current)
            self.current.clear()
            self.live_bytes = 0
