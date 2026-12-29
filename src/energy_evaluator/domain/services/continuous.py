"""连续偏差评价。只按有后继证据的计量区间累计，不依赖阶跃出现。"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from itertools import pairwise
from zoneinfo import ZoneInfo

from energy_evaluator.domain.services.energy import (
    Power,
    Price,
    integrate,
    settle_period,
    tier_charges,
)
from energy_evaluator.domain.services.events import (
    Event,
    Metric,
    Outcome,
    Settlement,
    Timing,
    sampling_metrics,
)
from energy_evaluator.domain.services.identity import (
    CURRENCY_DIGITS,
    digest,
)
from energy_evaluator.domain.services.intervals import ViolationWindow
from energy_evaluator.domain.value_objects.condition import (
    Group,
)


@dataclass(frozen=True)
class Continuous:
    """A single explicit metering boundary per assessment target."""

    timing: Timing
    settlement: Settlement
    device: str
    source_device: str
    signals: dict[str, str]
    gap: int
    mode: str
    upper: float
    lower: float
    recovery: float
    entry: Group | None
    exempt: Group | None
    qualification: Group | None
    tariffs: dict[tuple[int, int], tuple[Price, ...]]

    def period(self, at: int) -> tuple[int, int]:
        """Calendar boundaries follow local wall time, including DST changes."""
        cfg = self.settlement
        if cfg.cycle == "contract":
            for a, b in pairwise(t * 1000 for t in cfg.period_edges_ms):
                if a <= at < b:
                    return a, b
            raise ValueError("超出已发布的合同计量边界")
        zone = ZoneInfo(cfg.period_zone)
        day = datetime.fromtimestamp(at // 1_000_000, zone).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        if cfg.cycle == "day":
            end = day + timedelta(days=1)
        else:
            day = day.replace(day=1)
            end = (day + timedelta(days=32)).replace(day=1)
        return int(day.timestamp()) * 1_000_000, int(end.timestamp()) * 1_000_000


@dataclass
class Period:
    """Serializable accumulation for the current local billing period."""

    start: int
    end: int
    first: int
    valid: int = 0
    exempt: int = 0
    excluded: int = 0
    violation: int = 0
    actual: float = 0
    positive: float = 0
    negative: float = 0
    above: float = 0
    below: float = 0
    gaps: list[list[int]] = field(default_factory=list)
    prices: dict[str, float] = field(default_factory=dict)
    pending: dict[str, float] = field(default_factory=dict)
    intervals: list[list[int]] = field(default_factory=list)
    meter_kwh: float = 0
    meter_digest: str = ""
    pending_start_kwh: float | None = None
    endpoints: list[list[float]] = field(default_factory=list)
    missing_price: bool = False
    interval_counts: dict[str, int] = field(default_factory=dict)
    first_ref: str = ""
    last_ref: str = ""

    def add_gap(self, left: int, right: int) -> None:
        if self.gaps and self.gaps[-1][1] == left:
            self.gaps[-1][1] = right
        else:
            self.gaps.append([left, right])

    def finish(self, plan: Continuous, until: int, partial: bool = False) -> Event:
        """Only complete periods with a known basis are eligible for an estimate."""
        cfg = plan.settlement
        detail = Outcome(plan.device, "continuous", self.start, until)
        detail.sample_count = sum(self.interval_counts.values())
        if self.first > self.start:
            self.gaps.insert(0, [self.start, self.first])
        for a, b in self.gaps:
            detail.gaps.append((a, b))
        duration = until - self.start
        coverage = (self.valid + self.exempt + self.excluded) / duration
        if partial or coverage < cfg.min_coverage:
            verdict = "INCOMPLETE"
        elif not self.valid:
            verdict = "EXEMPT" if self.exempt else "NOT_APPLICABLE"
        else:
            verdict = "FAIL" if self.violation else "PASS"
        detail.original_verdict = verdict
        detail.reason = "PARTIAL_PERIOD" if partial else "POWER_INTEGRAL"
        for name, value, unit in (
            ("coverage", coverage, "1"),
            ("valid_ms", self.valid, "ms"),
            ("eligible_ms", duration - self.exempt - self.excluded, "ms"),
            ("missing_ms", duration - self.valid - self.exempt - self.excluded, "ms"),
            ("compliant_ms", self.valid - self.violation, "ms"),
            ("violation_energy_kwh", sum(y - x for x, y in self.endpoints), "kWh"),
            ("exempt_ms", self.exempt, "ms"),
            ("excluded_ms", self.excluded, "ms"),
            ("duration_s", self.violation / 1_000_000, "s"),
            ("actual_energy_kwh", self.actual, "kWh"),
            ("positive_deviation_kwh", self.positive, "kWh"),
            ("negative_deviation_kwh", self.negative, "kWh"),
            ("above_band_kwh", self.above, "kWh"),
            ("below_band_kwh", self.below, "kWh"),
        ):
            m = Metric(name=name, unit=unit)
            detail.metrics.append(m)
            if unit == "kWh" and not self.valid:
                m.quality, m.reason = "unavailable", "NO_MEASUREMENTS"
            else:
                m.value, m.quality = (
                    value / 1000 if unit == "ms" else value,
                    "estimated" if unit == "kWh" else "good",
                )
        assessed = Metric(name="assessed_energy_kwh", unit="kWh")
        detail.metrics.append(assessed)
        if cfg.pricing_strategy in {"energy", "tiered"} and verdict in {"PASS", "FAIL"}:
            assessed.value = sum(self.prices.values())
            assessed.quality = "estimated"
        else:
            assessed.quality = "unavailable"
            assessed.reason = "NO_ENERGY_BASIS" if not partial else "PARTIAL_PERIOD"
        detail.metrics.extend(sampling_metrics(self.interval_counts))
        fee = None
        if cfg.pricing_strategy and verdict in {"PASS", "FAIL"}:
            if self.gaps or not cfg.has_price_source:
                detail.reason = "INCOMPLETE_PRICE_OR_METER"
            elif cfg.pricing_strategy == "fixed" and cfg.fixed_minor is not None:
                fee = cfg.fixed_minor if self.violation else 0
                detail.evidence_refs.append(f"fixed_minor:{cfg.fixed_minor}")
            elif cfg.pricing_strategy != "fixed" and not self.missing_price:
                charges = []
                for (a, _), prices in plan.tariffs.items():
                    wh = int((Decimal(str(self.prices.get(str(a), 0))) * 1000).to_integral_value())
                    for band, amount in zip(prices, tier_charges(wh, prices), strict=False):
                        charges.append(amount)
                        detail.evidence_refs.append(
                            "tariff:"
                            + json.dumps(
                                {
                                    "start_ms": a,
                                    "lower_wh": band.lower_wh,
                                    "price_micro_minor": band.micro_minor,
                                    "window_wh": wh,
                                    "charge_minor": format(amount, "f"),
                                },
                                sort_keys=True,
                                separators=(",", ":"),
                            )
                        )
                fee = settle_period(charges, None)
            else:
                detail.reason = "MISSING_PRICE"
        if fee is not None:
            if cfg.cap_minor is not None:
                fee = min(fee, cfg.cap_minor)
            detail.currency = cfg.currency
            detail.estimated_amount_decimal = format(
                Decimal(fee).scaleb(-CURRENCY_DIGITS[cfg.currency]), "f"
            )
        detail.evidence_refs.extend(dict.fromkeys(r for r in (self.first_ref, self.last_ref) if r))
        return Event(
            digest(plan.device, "continuous", str(self.start), str(self.first)),
            detail,
            ((plan.source_device, "boundary", cfg.boundary),),
            tuple(
                (a, b, origin, x, y, self.meter_digest)
                for (a, b, origin), (x, y) in zip(self.intervals, self.endpoints, strict=True)
            ),
        )


@dataclass
class Meter:
    """Persist confirmation clocks independently of tariff and calendar splits."""

    phase: str = "normal"
    start: int = 0
    recovery: int = 0
    counted: int = 0
    periods: list[Period] = field(default_factory=list)

    def _credit(self, start: int, end: int) -> None:
        for period in self.periods:
            left, right = max(start, self.counted, period.first), min(end, period.end)
            if right > left:
                period.violation += right - left
                if period.intervals and period.intervals[-1][1:] == [left, start]:
                    period.intervals[-1][1] = right
                    period.endpoints[-1][1] = period.meter_kwh
                else:
                    if period.pending_start_kwh is None:
                        raise ValueError("缺少确认段起始电量")
                    period.intervals.append([left, right, start])
                    period.endpoints.append([period.pending_start_kwh, period.meter_kwh])
                period.pending_start_kwh = None
                for key, value in period.pending.items():
                    period.prices[key] = period.prices.get(key, 0.0) + value
                period.pending.clear()
        self.counted = max(end, self.counted)

    def advance(
        self,
        plan: Continuous,
        start: int,
        end: int,
        first: dict[str, float | None],
        last: dict[str, float | None],
        first_ref: str,
        last_ref: str,
    ) -> list[Event]:
        """Split before integration. Confirmation may arrive after a period boundary."""
        cfg = plan.settlement
        machine = ViolationWindow(cfg.violation_ms * 1000, cfg.recovery_ms * 1000)
        machine.state, machine.start, machine.recovery = self.phase, self.start, self.recovery
        target = first.get("target")
        a, b = first.get(cfg.boundary), last.get(cfg.boundary)
        valid = (
            a is not None
            and b is not None
            and target is not None
            and end - start <= plan.gap * 1000
            and all(first.get(k) is not None for k in cfg.evidence_roles)
        )
        edges = {start, end}
        for tariff in plan.tariffs:
            edges.update(t for t in tariff if start < t < end)
        if valid and plan.mode == "LINEAR" and a != b:
            assert target is not None and a is not None and b is not None
            for threshold in (-plan.lower, -plan.recovery, plan.recovery, plan.upper):
                crossing = (target + threshold - a) / (b - a)
                if 0 < crossing < 1:
                    edges.add(start + round((end - start) * crossing))
        cursor = start
        while cursor < end:
            left, right = plan.period(cursor)
            if not self.periods or self.periods[-1].end <= cursor:
                self.periods.append(Period(left, right, cursor))
            if len(self.periods) > 512:
                raise ValueError("账期跨度超过未决窗口上限")
            cursor = right
            if cursor < end:
                edges.add(cursor)
        for period in self.periods:
            if period.start < end and period.end > start:
                if valid and period.start <= start < period.end:
                    interval_key = str(end - start)
                    period.interval_counts[interval_key] = (
                        period.interval_counts.get(interval_key, 0) + 1
                    )
                period.meter_digest = digest(
                    period.meter_digest,
                    plan.source_device,
                    plan.mode,
                    next(p for p, role in plan.signals.items() if role == cfg.boundary),
                    str(period.start),
                    str(period.end),
                    str(start),
                    str(end),
                    repr(a),
                    repr(b),
                    str(valid),
                )
        for left, right in pairwise(sorted(edges)):
            period = next(p for p in self.periods if p.start <= left < p.end)
            period.first_ref = period.first_ref or first_ref
            period.last_ref = last_ref
            meter_increment = 0.0
            usable = valid
            outside = recovered = False
            if valid:
                assert target is not None and a is not None and b is not None
                slope = (b - a) / (end - start) if plan.mode == "LINEAR" else 0.0
                x, y = a + slope * (left - start), a + slope * (right - start)
                if period.pending_start_kwh is None:
                    period.pending_start_kwh = period.meter_kwh
                meter_increment = (x / 2 + y / 2) * ((right - left) / 3_600_000_000)
                delta = x / 2 + y / 2 - target
                variables = dict(first, deviation=delta)
                allowed = plan.entry.test(variables, []) if plan.entry else True
                waived = plan.exempt.test(variables, []) if plan.exempt else False
                inside = (
                    plan.qualification.test(variables, [])
                    if plan.qualification
                    else -plan.lower <= delta <= plan.upper
                )
                if allowed is False:
                    period.excluded += right - left
                    usable = False
                elif allowed is None or waived is None or inside is None:
                    period.add_gap(left, right)
                    usable = False
                elif waived:
                    period.exempt += right - left
                    usable = False
                else:
                    outside = not inside
                    recovered = inside and abs(delta) <= plan.recovery
                    period.valid += right - left
                    energy = integrate(
                        (Power(left, x), Power(right, y)),
                        target_kw=target,
                        upper_kw=plan.upper,
                        lower_kw=plan.lower,
                        mode=plan.mode,
                        max_gap_ms=plan.gap,
                        ticks_per_ms=1000,
                    )
                    period.actual += energy.actual_kwh
                    period.positive += energy.positive_kwh
                    period.negative += energy.negative_kwh
                    period.above += energy.above_kwh
                    period.below += energy.below_kwh
                    amount = energy.above_kwh if cfg.direction == "export" else energy.below_kwh
                    for lo, hi in plan.tariffs:
                        if lo <= left < hi:
                            period.pending[str(lo)] = period.pending.get(str(lo), 0) + amount
                            break
                    else:
                        period.pending["unpriced"] = period.pending.get("unpriced", 0) + amount
                        period.missing_price = True
            else:
                period.add_gap(left, right)
            closed = machine.append(
                left, right, triggered=outside, recovered=recovered, valid=usable
            )
            if closed and closed.confirmed:
                self._credit(closed.start_ms, closed.end_ms)
            period.meter_kwh += meter_increment
            if machine.state == "normal":
                for pending in self.periods:
                    pending.pending.clear()
                    pending.pending_start_kwh = None
            if machine.state == "active":
                self._credit(machine.start, right)
        self.phase, self.start, self.recovery = machine.state, machine.start, machine.recovery
        frozen = {"candidate": self.start, "recovering": self.recovery}.get(self.phase, end)
        result = []
        while self.periods and self.periods[0].end <= frozen:
            period = self.periods.pop(0)
            result.append(period.finish(plan, period.end))
        return result
