"""固定时槽执行计划：状态、目标、P/Q 分配与命令阶段分频运行。"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from threading import RLock

from energy_manager.domain.services.fixed_slots import FixedSlotClock, SlotClaim


@dataclass(frozen=True, slots=True)
class TaskSchedule:
    state_s: float
    target_p_s: float
    target_q_s: float
    allocation_p_s: float
    allocation_q_s: float
    send_s: float
    query_s: float
    mode_target_s: Mapping[str, float] = field(default_factory=dict)
    mode_allocation_s: Mapping[str, float] = field(default_factory=dict)

    triggers: Mapping[str, frozenset[str]] = field(default_factory=dict)

    def periods(self) -> dict[str, float]:
        clocks = {
            "state": self.state_s,
            "send": self.send_s,
            "query": self.query_s,
        }
        if self.mode_target_s:
            clocks.update({f"target_{mode}": period for mode, period in self.mode_target_s.items()})
        else:
            clocks.update(target_p=self.target_p_s, target_q=self.target_q_s)
        if self.mode_allocation_s:
            clocks.update(
                {f"allocation_{mode}": period for mode, period in self.mode_allocation_s.items()}
            )
        else:
            clocks.update(
                allocation_p=self.allocation_p_s,
                allocation_q=self.allocation_q_s,
            )
        return clocks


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

    def due(self, task: str, now: float) -> bool:
        with self._lock:
            return self._clocks[task].due(now)

    def claim(
        self, task: str, *, now: float, busy: bool, event: bool = False
    ) -> tuple[int, SlotClaim] | None:
        with self._lock:
            clock = self._clocks.get(task)
            if clock is None:
                raise ValueError("unconfigured runtime task")
            claimed = clock.claim(now=now, busy=busy, event=event)
            if claimed is None:
                return None
            return self._generation, claimed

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
