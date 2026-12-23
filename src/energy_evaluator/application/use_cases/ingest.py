"""按事件时间推进窗口，生成同一提交批次的结果和未决状态。"""

from collections.abc import Iterator
from dataclasses import dataclass, field

from core.domain.kafka_wire import ParsedWideEnvelope
from energy_evaluator.domain.services.continuous import Continuous, Meter
from energy_evaluator.domain.services.events import Event, Outcome
from energy_evaluator.domain.services.identity import digest
from energy_evaluator.domain.services.tracking import Tracking, Window


@dataclass
class Batch:
    key: str
    start: int
    end: int
    progress: dict[str, int] = field(default_factory=dict)

    late: dict[str, str] = field(default_factory=dict)
    sealed_us: int = -1

    def advance(
        self,
        task: str,
        plan: Tracking | Continuous,
        row: ParsedWideEnvelope,
        previous: bytes | None,
    ) -> tuple[list[Event], int, bytes]:
        window = Window.restore(previous) if previous is not None else Window()
        window.batch = self.key
        self.late.clear()
        self.sealed_us = window.watermark
        events = window.ingest(plan, row, late=self.late)
        for event in events:
            self.start = min(self.start, event.detail.start_us)
            self.end = max(self.end, event.detail.end_us)
        if window.watermark >= 0:
            self.progress[task] = window.watermark
        gap = plan.gap if isinstance(plan, Continuous) else plan.limits.max_gap_ms
        return events, row.sample_time_us + gap * 1000, window.dump()

    def watermark(self, committed: int) -> int:
        return max(committed, min(self.progress.values(), default=-1))


def replay_period(
    plan: Continuous, start: int, end: int, samples: list[tuple[int, dict[str, float | None], str]]
) -> Event | None:
    """仅复算有完整起止证据和可判定初态的账期。"""
    meter = Meter()
    if not samples or samples[0][0] != start or samples[-1][0] != end:
        return None
    for first, last in zip(samples[:-1], samples[1:], strict=True):
        facts = meter.advance(plan, first[0], last[0], first[1], last[1], first[2], last[2])
        if facts:
            return facts[0]
    return None


def seal_meter(window: Window, continuous: Continuous) -> Iterator[tuple[int, int, Event]]:
    meter = window.meter
    if meter:
        for period in meter.periods:
            until = min(window.examined, period.end)
            if until > period.first:
                yield period.start, until, period.finish(continuous, until, partial=True)


def seal_tracking(window: Window, plan: Tracking) -> Iterator[tuple[int, int, Event]]:
    times = sorted(map(int, window.points))
    for i, start in enumerate(times):
        if i == 0 or start <= window.examined:
            continue
        previous = window.points[str(times[i - 1])].get("target")
        current = window.points[str(start)].get("target")
        if current is None or previous is None or abs(current - previous) <= plan.limits.step_min:
            continue
        end = start + plan.limits.observe_ms * 1000
        detail = Outcome(plan.device, "tracking", start, end, "INCOMPLETE", "TASK_STOPPED")
        for t in times[i:]:
            if t <= end:
                detail.evidence_refs.extend(window.refs[str(t)])
        if times[-1] < end:
            detail.gaps.append((times[-1], end))
        yield start, end, Event(digest(plan.device, "tracking", str(start)), detail)
