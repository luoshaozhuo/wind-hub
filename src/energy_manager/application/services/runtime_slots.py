"""控制和结果回查共用单调时基，各自认领时槽。"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from threading import RLock

from energy_manager.domain.services.fixed_slots import FixedSlotClock, SlotClaim


@dataclass(frozen=True, slots=True)
class TaskSchedule:
    control_period_s: float
    query_period_s: float

    def periods(self) -> dict[str, float]:
        return {"control": self.control_period_s, "query": self.query_period_s}


class RuntimeSlots:
    """单调时钟代际管理；同一任务槽仅能认领一次。"""

    def __init__(self, *, anchor: float, schedule: TaskSchedule) -> None:
        self._lock = RLock()
        self._generation = 1
        self._clocks = {
            name: FixedSlotClock(anchor=anchor, period=period)
            for name, period in schedule.periods().items()
        }

    @property
    def generation(self) -> int:
        with self._lock:
            return self._generation

    def claim(self, task: str, *, now: float, busy: bool) -> tuple[int, SlotClaim] | None:
        with self._lock:
            clock = self._clocks.get(task)
            if clock is None:
                raise ValueError("unconfigured runtime task")
            claimed = clock.claim(now=now, busy=busy)
            if claimed is None:
                return None
            return self._generation, claimed

    def control_deadline(self, now: float) -> float | None:
        with self._lock:
            return self._clocks["control"].pending_deadline(now)

    def next_due(self, *, now: float) -> float:
        with self._lock:
            return min(clock.due_after(now=now) for clock in self._clocks.values())

    def missed(self) -> Mapping[str, int]:
        with self._lock:
            return {name: clock.missed_slots for name, clock in self._clocks.items()}

    def reconfigure(self, *, anchor: float, schedule: TaskSchedule) -> int:
        """外部应用事务在安全周期边界调用；旧代际由调用方失效处理。"""
        if not math.isfinite(anchor):
            raise ValueError("invalid scheduler anchor")
        clocks = {
            name: FixedSlotClock(anchor=anchor, period=period)
            for name, period in schedule.periods().items()
        }
        with self._lock:
            self._generation += 1
            self._clocks = clocks
            return self._generation
