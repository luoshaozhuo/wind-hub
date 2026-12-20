"""按事件时间推进窗口，生成同一提交批次的结果和未决状态。"""

from dataclasses import dataclass, field

from core.domain.kafka_wire import ParsedWideEnvelope
from energy_evaluator.domain.services.continuous import Continuous
from energy_evaluator.domain.services.events import Event
from energy_evaluator.domain.services.tracking import Tracking, Window


@dataclass
class Batch:
    key: str
    start: int
    end: int
    progress: dict[str, int] = field(default_factory=dict)

    def advance(
        self,
        task: str,
        plan: Tracking | Continuous,
        row: ParsedWideEnvelope,
        previous: bytes | None,
    ) -> tuple[list[Event], int, bytes]:
        window = Window.restore(previous) if previous is not None else Window()
        window.batch = self.key
        events = window.ingest(plan, row)
        for event in events:
            self.start = min(self.start, event.detail.start_ms)
            self.end = max(self.end, event.detail.end_ms)
        if window.watermark >= 0:
            self.progress[task] = window.watermark
        gap = plan.gap if isinstance(plan, Continuous) else plan.limits.max_gap_ms
        return events, row.sample_time_us // 1000 + gap, window.dump()

    def watermark(self, committed: int) -> int:
        return max(committed, min(self.progress.values(), default=-1))
