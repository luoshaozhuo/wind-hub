"""按单调时钟对齐绝对固定时槽，过期槽不补跑。"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SlotClaim:
    """本次允许执行的时槽；deadline 是单调时钟截止时间。"""

    index: int
    due_at: float
    deadline: float
    missed_before: int
    early: bool = False


class FixedSlotClock:
    """单任务固定时槽认领器；调用方负责互斥和任务执行。

    授权事件最多提前半周期消费下一槽。busy 时消耗到期槽，
    避免在旧周期执行结束后补跑已错过的工作。
    """

    def __init__(self, *, anchor: float, period: float) -> None:
        if not math.isfinite(anchor) or not math.isfinite(period) or period <= 0:
            raise ValueError("invalid monotonic clock anchor or period")
        self._anchor = anchor
        self._period = period
        self._last_seen = -1
        self._last_run = -math.inf
        self._missed_slots = 0

    @property
    def missed_slots(self) -> int:
        return self._missed_slots

    @property
    def period(self) -> float:
        return self._period

    def due(self, now: float) -> bool:
        return (
            now >= self._anchor
            and math.floor((now - self._anchor) / self._period) > self._last_seen
        )

    def claim(self, *, now: float, busy: bool, event: bool = False) -> SlotClaim | None:
        """消耗所有当前到期时槽；仅空闲时认领最新槽。"""
        if not math.isfinite(now):
            raise ValueError("monotonic time must be finite")
        if now < self._anchor:
            return None
        index = math.floor((now - self._anchor) / self._period)
        early = False
        if index <= self._last_seen:
            if (
                busy
                or not event
                or index != self._last_seen
                or now - self._last_run < self._period / 2
                or now < self._anchor + (index + 0.5) * self._period
            ):
                return None
            index += 1
            early = True
        skipped = index - self._last_seen - 1
        if busy:
            skipped += 1
        self._missed_slots += skipped
        self._last_seen = index
        if busy:
            return None
        self._last_run = now
        due_at = self._anchor + index * self._period
        return SlotClaim(
            index=index,
            due_at=due_at,
            deadline=due_at + self._period,
            missed_before=skipped,
            early=early,
        )

    def due_after(self, *, now: float) -> float:
        """下一绝对时槽，不能改为业务结束时间加周期。"""
        if not math.isfinite(now):
            raise ValueError("monotonic time must be finite")
        if now < self._anchor:
            return self._anchor
        next_index = max(
            self._last_seen + 1,
            math.floor((now - self._anchor) / self._period) + 1,
        )
        return self._anchor + next_index * self._period
