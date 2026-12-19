"""连续偏差评价。只按有后继证据的计量区间累计，不依赖阶跃出现。"""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from itertools import pairwise
from math import isfinite
from zoneinfo import ZoneInfo

from contracts import energy_evaluator_pb2 as rpc
from energy_evaluator.domain.services.energy import (
    Power,
    Price,
    integrate,
    settle_period,
    tier_charges,
)
from energy_evaluator.domain.services.intervals import ViolationWindow
from energy_evaluator.infrastructure.adapters.outbound.conditions import (
    Group,
    Variable,
    compile_conditions,
)
from energy_evaluator.infrastructure.adapters.outbound.ledger import (
    CURRENCY_DIGITS,
    Fact,
    Snapshot,
    digest,
)


@dataclass(frozen=True)
class Continuous:
    """A single explicit metering boundary per assessment target."""

    snapshot: Snapshot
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

    @classmethod
    def prepare(cls, snapshot: Snapshot, target: str, source: str) -> Continuous:
        """Reject unregistered calculations instead of substituting a price or meter."""
        opts = snapshot.rule.options
        task = snapshot.task.options
        cfg = opts.settlement
        params = {p.name: p for p in opts.parameters}
        signals = {b.role: b for b in task.signal_bindings if b.device_id == source}
        needed = {"upper_band", "lower_band", "recovery_band", "integration_mode"}
        if (
            opts.algorithm_version != "1"
            or not opts.HasField("settlement")
            or not needed <= params.keys()
            or len(signals) != sum(b.device_id == source for b in task.signal_bindings)
            or any(b.period_ms > min(cfg.max_gap_ms, b.max_gap_ms) for b in signals.values())
            or params.keys() - needed - {"entry_ms", "recovery_ms"}
            or len(params) != len(opts.parameters)
            or params["integration_mode"].text not in {"HOLD", "LINEAR"}
            or cfg.direction not in {"import", "export"}
            or cfg.cycle not in {"day", "month", "contract"}
            or not 0 < cfg.min_coverage <= 1
            or not cfg.max_gap_ms
            or cfg.boundary not in signals
            or cfg.boundary == "target"
            or "target" not in signals
            or not set(cfg.evidence_roles) <= signals.keys()
            or len({b.business_point_id for b in signals.values()}) != len(signals)
            or any(signals[k].unit not in {"kW", "kilowatt"} for k in (cfg.boundary, "target"))
            or any(not b.period_ms or not b.max_gap_ms for b in signals.values())
            or len({b.period_ms for b in signals.values()}) != 1
        ):
            raise ValueError("连续评价参数、计量边界或采样不一致")
        if not task.period_zone:
            raise ValueError("账期未绑定时区")
        ZoneInfo(task.period_zone)
        for name in ("upper_band", "lower_band", "recovery_band"):
            p = params[name]
            if p.WhichOneof("value") != "number" or p.unit != "kW" or not isfinite(p.number):
                raise ValueError("偏差带须使用有限 kW 数值")
        high, low, recovery = (
            params[k].number for k in ("upper_band", "lower_band", "recovery_band")
        )
        if not 0 <= recovery <= min(high, low):
            raise ValueError("恢复带越界")
        for k, duration in (("entry_ms", cfg.violation_ms), ("recovery_ms", cfg.recovery_ms)):
            if k in params and (params[k].number != duration or params[k].unit != "ms"):
                raise ValueError("确认时长冲突")
        edges = cfg.period_edges_ms
        if (cfg.cycle == "contract" and len(edges) < 2) or any(a >= b for a, b in pairwise(edges)):
            raise ValueError("账期边界无效")
        if cfg.cycle == "contract" and (
            edges[0] > snapshot.basis.effective_from_ms
            or not snapshot.basis.HasField("effective_to_ms")
            or edges[-1] < snapshot.basis.effective_to_ms
        ):
            raise ValueError("合同账期未覆盖依据有效期")
        if opts.HasField("pricing_strategy") and (
            opts.pricing_strategy not in {"energy", "fixed", "tiered"}
            or cfg.currency not in CURRENCY_DIGITS
            or (cfg.HasField("fixed_minor") and cfg.fixed_minor < 0)
        ):
            raise ValueError("计价方式或币种无效")
        tiers: dict[tuple[int, int], list[Price]] = defaultdict(list)
        for band in cfg.bands:
            key = (band.from_ms, band.to_ms)
            if band.from_ms >= band.to_ms or band.price_micro_minor < 0:
                raise ValueError("价窗或价格无效")
            group = tiers[key]
            if (not group and band.lower_wh) or (group and band.lower_wh <= group[-1].lower_wh):
                raise ValueError("分档下界无效")
            group.append(Price(band.lower_wh, band.price_micro_minor))
        if any(a[1] > b[0] for a, b in pairwise(sorted(tiers))):
            raise ValueError("价窗重叠")
        if opts.pricing_strategy == "energy" and any(len(v) != 1 for v in tiers.values()):
            raise ValueError("单价策略不能使用阶梯价格")
        registry = {k: Variable("number", s.unit) for k, s in signals.items()}
        registry["deviation"] = Variable("number", "kW")

        from typing import Literal

        def condition(
            name: Literal["entry_conditions", "exemptions", "thresholds"],
        ) -> Group | None:
            if not opts.HasField(name):
                return None
            return compile_conditions(getattr(opts, name), registry)

        return cls(
            snapshot,
            target,
            source,
            {s.business_point_id: k for k, s in signals.items()},
            min(cfg.max_gap_ms, *(b.max_gap_ms for b in signals.values())),
            params["integration_mode"].text,
            high,
            low,
            recovery,
            condition("entry_conditions"),
            condition("exemptions"),
            condition("thresholds"),
            {k: tuple(v) for k, v in tiers.items()},
        )

    def period(self, at: int) -> tuple[int, int]:
        """Calendar boundaries follow local wall time, including DST changes."""
        cfg = self.snapshot.rule.options.settlement
        if cfg.cycle == "contract":
            for a, b in pairwise(cfg.period_edges_ms):
                if a <= at < b:
                    return a, b
            raise ValueError("超出已发布的合同计量边界")
        zone = ZoneInfo(self.snapshot.task.options.period_zone)
        day = datetime.fromtimestamp(at // 1000, zone).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        if cfg.cycle == "day":
            end = day + timedelta(days=1)
        else:
            day = day.replace(day=1)
            end = (day + timedelta(days=32)).replace(day=1)
        return int(day.timestamp()) * 1000, int(end.timestamp()) * 1000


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
    first_ref: str = ""
    last_ref: str = ""

    def add_gap(self, left: int, right: int) -> None:
        if self.gaps and self.gaps[-1][1] == left:
            self.gaps[-1][1] = right
        else:
            self.gaps.append([left, right])

    def finish(self, plan: Continuous, until: int, partial: bool = False) -> Fact:
        """Only complete periods with a known basis are eligible for an estimate."""
        opts = plan.snapshot.rule.options
        cfg = opts.settlement
        detail = rpc.EventDetail()
        summary = detail.summary
        summary.key.farm_id = plan.snapshot.basis.farm_id
        summary.target_id = plan.device
        summary.target_scope = plan.snapshot.task.options.target_scope.upper()
        summary.event_type = "continuous"
        summary.window.start.FromMilliseconds(self.start)
        summary.window.end.FromMilliseconds(until)
        if self.first > self.start:
            self.gaps.insert(0, [self.start, self.first])
        for a, b in self.gaps:
            gap = detail.gaps.add()
            gap.start.FromMilliseconds(a)
            gap.end.FromMilliseconds(b)
        duration = until - self.start
        coverage = (self.valid + self.exempt + self.excluded) / duration
        if partial or coverage < cfg.min_coverage:
            verdict = "INCOMPLETE"
        elif not self.valid:
            verdict = "EXEMPT" if self.exempt else "NOT_APPLICABLE"
        else:
            verdict = "FAIL" if self.violation else "PASS"
        summary.original_verdict = verdict
        summary.reason = "PARTIAL_PERIOD" if partial else "POWER_INTEGRAL"
        for name, value, unit in (
            ("coverage", coverage, "1"),
            ("valid_ms", self.valid, "ms"),
            ("eligible_ms", duration - self.exempt - self.excluded, "ms"),
            ("missing_ms", duration - self.valid - self.exempt - self.excluded, "ms"),
            ("compliant_ms", self.valid - self.violation, "ms"),
            ("violation_energy_kwh", sum(y - x for x, y in self.endpoints), "kWh"),
            ("exempt_ms", self.exempt, "ms"),
            ("excluded_ms", self.excluded, "ms"),
            ("duration_s", self.violation / 1000, "s"),
            ("actual_energy_kwh", self.actual, "kWh"),
            ("positive_deviation_kwh", self.positive, "kWh"),
            ("negative_deviation_kwh", self.negative, "kWh"),
            ("above_band_kwh", self.above, "kWh"),
            ("below_band_kwh", self.below, "kWh"),
        ):
            m = summary.metrics.add(name=name, unit=unit)
            m.observed_at.FromMilliseconds(until)
            if unit == "kWh" and not self.valid:
                m.quality, m.reason = "unavailable", "NO_MEASUREMENTS"
            else:
                m.value, m.quality = value, "estimated" if unit == "kWh" else "good"
        assessed = summary.metrics.add(name="assessed_energy_kwh", unit="kWh")
        assessed.observed_at.FromMilliseconds(until)
        if opts.pricing_strategy in {"energy", "tiered"} and verdict in {"PASS", "FAIL"}:
            assessed.value = sum(self.prices.values())
            assessed.quality = "estimated"
        else:
            assessed.quality = "unavailable"
            assessed.reason = "NO_ENERGY_BASIS" if not partial else "PARTIAL_PERIOD"
        fee = None
        if opts.pricing_strategy and verdict in {"PASS", "FAIL"}:
            if self.gaps or not plan.snapshot.task.options.price_source:
                summary.reason = "INCOMPLETE_PRICE_OR_METER"
            elif opts.pricing_strategy == "fixed" and cfg.HasField("fixed_minor"):
                fee = cfg.fixed_minor if self.violation else 0
                detail.evidence_refs.append(f"fixed_minor:{cfg.fixed_minor}")
            elif opts.pricing_strategy != "fixed" and not self.missing_price:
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
                summary.reason = "MISSING_PRICE"
        if fee is not None:
            if cfg.HasField("cap_minor"):
                fee = min(fee, cfg.cap_minor)
            detail.currency = cfg.currency
            detail.estimated_amount_decimal = format(
                Decimal(fee).scaleb(-CURRENCY_DIGITS[cfg.currency]), "f"
            )
        detail.evidence_refs.extend(dict.fromkeys(r for r in (self.first_ref, self.last_ref) if r))
        return Fact(
            plan.snapshot,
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
    ) -> list[Fact]:
        """Split before integration. Confirmation may arrive after a period boundary."""
        cfg = plan.snapshot.rule.options.settlement
        machine = ViolationWindow(cfg.violation_ms, cfg.recovery_ms)
        machine.state, machine.start, machine.recovery = self.phase, self.start, self.recovery
        target = first.get("target")
        a, b = first.get(cfg.boundary), last.get(cfg.boundary)
        valid = (
            a is not None
            and b is not None
            and target is not None
            and end - start <= plan.gap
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
                meter_increment = (x / 2 + y / 2) * ((right - left) / 3_600_000)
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
