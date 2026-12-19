"""评价窗口的输入参数和封窗结果，时标统一使用 Unix 毫秒。"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Timing:
    effective_from_ms: int
    effective_to_ms: int | None
    late_ms: int
    period_ms: int


@dataclass(frozen=True)
class Settlement:
    cycle: str
    period_edges_ms: tuple[int, ...]
    period_zone: str
    has_price_source: bool
    min_coverage: float
    pricing_strategy: str
    fixed_minor: int | None
    cap_minor: int | None
    currency: str
    boundary: str
    violation_ms: int
    recovery_ms: int
    direction: str
    evidence_roles: tuple[str, ...]


@dataclass
class Metric:
    name: str
    unit: str
    value: float | None = None
    quality: str = ""
    reason: str = ""
    verdict: str = ""


@dataclass
class Outcome:
    target_id: str
    event_type: str
    start_ms: int
    end_ms: int
    original_verdict: str = ""
    reason: str = ""
    gaps: list[tuple[int, int]] = field(default_factory=list)
    evidence_refs: list[str] = field(default_factory=list)
    metrics: list[Metric] = field(default_factory=list)
    conditions: list[Metric] = field(default_factory=list)
    currency: str = ""
    estimated_amount_decimal: str = ""


@dataclass(frozen=True)
class Event:
    source_key: str
    detail: Outcome
    members: tuple[tuple[str, str, str], ...] = ()
    intervals: tuple[tuple[int, int, int, float, float, str], ...] = ()
