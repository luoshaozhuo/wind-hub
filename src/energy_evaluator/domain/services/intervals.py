"""按外部计量时间确认连续越限，账期切换不重置状态。"""

from dataclasses import dataclass

from transitions import Machine


@dataclass(frozen=True, slots=True)
class Segment:
    """已封存的候选或违规区间，缺口封存不等于正常恢复。"""

    start_ms: int
    end_ms: int
    confirmed: bool
    interrupted: bool


class ViolationWindow:
    """输入已按阈值交点切分的连续区间，只有可证的时长才参与确认。"""

    state: str

    def __init__(self, entry_ms: int, recovery_ms: int) -> None:
        if min(entry_ms, recovery_ms) < 0:
            raise ValueError("确认时长不得为负")
        self.entry_ms = entry_ms
        self.recovery_ms = recovery_ms
        self.until: int | None = None
        self.start = 0
        self.recovery = 0
        self._machine = Machine(
            model=self,
            states=["normal", "candidate", "active", "recovering"],
            initial="normal",
            auto_transitions=False,
            transitions=[
                ["enter", "normal", "candidate"],
                ["confirm", "candidate", "active"],
                ["recover", "active", "recovering"],
                ["resume", "recovering", "active"],
                ["close_window", ["candidate", "active", "recovering"], "normal"],
            ],
        )

    def _move(self, name: str) -> None:
        """仅允许状态机已登记的迁移。"""
        self._machine.events[name].trigger(self)

    def _finish(self, end: int, interrupted: bool) -> Segment:
        result = Segment(self.start, end, self.state != "candidate", interrupted)
        self._move("close_window")
        return result

    def append(
        self, start: int, end: int, *, triggered: bool, recovered: bool, valid: bool = True
    ) -> Segment | None:
        """每次传入左闭右开的证据区间，缺口必须显式传入。"""
        if (
            end <= start
            or (self.until is not None and self.until != start)
            or (triggered and recovered)
        ):
            raise ValueError("区间不连续或触发与恢复条件冲突")
        self.until = end
        if not valid:
            return None if self.state == "normal" else self._finish(start, True)
        if self.state == "normal" and triggered:
            self.start = start
            self._move("enter")
        if self.state == "candidate":
            if not triggered:
                return self._finish(start, False)
            if end - self.start >= self.entry_ms:
                self._move("confirm")
        if self.state == "active" and recovered:
            self.recovery = start
            self._move("recover")
        if self.state == "recovering":
            if not recovered:
                self._move("resume")
            elif end - self.recovery >= self.recovery_ms:
                return self._finish(self.recovery, False)
        return None
