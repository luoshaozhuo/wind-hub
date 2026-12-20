"""冻结重算输入，不接触在线游标。"""

from dataclasses import dataclass

from energy_evaluator.application.use_cases.ingest import replay_period
from energy_evaluator.domain.services.continuous import Continuous
from energy_evaluator.domain.services.events import Event
from energy_evaluator.domain.services.response import Sample
from energy_evaluator.domain.services.tracking import Tracking


@dataclass(frozen=True)
class Evidence:
    plan: Tracking
    start: int
    samples: list[Sample]
    refs: list[str]


@dataclass(frozen=True)
class PeriodEvidence:
    plan: Continuous
    start: int
    end: int
    samples: list[tuple[int, dict[str, float | None], str]]


def recompute(job: Evidence | PeriodEvidence) -> Event | None:
    if isinstance(job, PeriodEvidence):
        return replay_period(job.plan, job.start, job.end, job.samples)
    return job.plan.fact(job.samples, job.start, job.refs)


def matches_version(
    target: str, scope: str, rule: str, version: str, candidate: tuple[str, str, str, str]
) -> bool:
    return (target, scope, rule, version) == candidate
