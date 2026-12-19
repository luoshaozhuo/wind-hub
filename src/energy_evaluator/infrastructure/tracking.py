"""跟踪规则 v1 的设备采样、事件时间水位和可恢复窗口。"""

import json
from dataclasses import asdict, dataclass, field
from math import isfinite

from core.domain.kafka_wire import ParsedWideEnvelope, decode_value
from energy_evaluator.domain.services.response import Sample, StepRule, evaluate_step
from energy_evaluator.infrastructure.adapters.outbound.conditions import (
    Group,
)
from energy_evaluator.infrastructure.adapters.outbound.ledger import Snapshot, digest
from energy_evaluator.infrastructure.continuous import Continuous, Meter, Period
from energy_evaluator.infrastructure.events import Event, Metric, Outcome, Timing

_UNITS = {
    "delay_s": "s",
    "rise_time_s": "s",
    "settling_time_s": "s",
    "overshoot": "1",
    "oscillations": "1",
    "turbulence": "1",
    "wind_mean": "m/s",
    "wind_trend": "m/s²",
    "direction": "1",
    "resolution_limited": "1",
}


def source_device(snapshot: Snapshot, target: str) -> str:
    """场、组的总量来自明确绑定的计量设备，禁止自动累加不明边界。"""
    from energy_evaluator.infrastructure.adapters.inbound.plans import source_device as resolve

    return resolve(snapshot, target)


@dataclass(frozen=True)
class Tracking:
    snapshot: Snapshot
    timing: Timing
    device: str
    signals: dict[str, str]
    limits: StepRule
    units: dict[str, str]
    thresholds: Group
    source_device: str
    entry: Group | None
    exempt: Group | None

    @classmethod
    def prepare(cls, snapshot: Snapshot, device: str) -> "Tracking":
        from energy_evaluator.infrastructure.adapters.inbound.plans import prepare_tracking

        return prepare_tracking(snapshot, device)

    def fact(self, rows: list[Sample], start: int, refs: list[str]) -> Event | None:
        response = evaluate_step(rows, start, self.limits)
        if response.status in {"NO_STEP", "UNSTABLE_BASELINE"}:
            return None
        end = start + self.limits.observe_ms
        detail = Outcome(self.device, "tracking", start, end, evidence_refs=list(refs))
        # 只描述有证据的缺口，不把整个事件一概标为缺失。
        valid = [
            r.at
            for r in rows
            if start <= r.at <= end
            and r.target is not None
            and r.actual is not None
            and r.wind is not None
        ]
        invalid = {
            r.at for r in rows if start <= r.at <= end and None in (r.actual, r.target, r.wind)
        }
        previous = start
        for at in valid:
            if at > previous and (
                (previous == start and start not in valid)
                or at - previous > self.limits.max_gap_ms
                or any(previous <= v < at for v in invalid)
            ):
                detail.gaps.append((previous, at))
            previous = at
        if previous < end:
            detail.gaps.append((previous, end))
        leaves: list[tuple[str, bool | None]] = []
        verdict = self.thresholds.test(response.metrics, leaves, response.failures)
        eligible = self.entry.test(response.metrics, leaves) if self.entry else True
        exempt = self.exempt.test(response.metrics, leaves) if self.exempt else False
        missing = {k for k, v in leaves if v is None}
        if eligible is False:
            detail.original_verdict = "NOT_APPLICABLE"
        elif eligible is None or exempt is None:
            detail.original_verdict = "INCOMPLETE"
        elif exempt:
            detail.original_verdict = "EXEMPT"
        elif response.status == "INCOMPLETE" or detail.gaps or missing - response.failures:
            detail.original_verdict = "INCOMPLETE"
        elif not response.selected:
            detail.original_verdict = "NOT_APPLICABLE"
        else:
            detail.original_verdict = "PASS" if verdict else "FAIL"
        detail.reason = response.status
        for name, value in response.metrics.items():
            metric = Metric(name=name, unit=self.units[name])
            detail.metrics.append(metric)
            if value is None:
                metric.reason = "TIMEOUT" if name in response.failures else "UNAVAILABLE"
                metric.quality = "unavailable"
            else:
                metric.value = value
                metric.quality = "good"
        for name, passed in leaves:
            item = Metric(name=name, unit=self.units[name])
            detail.conditions.append(item)
            if passed is None or name in response.failures:
                item.reason = "TIMEOUT" if name in response.failures else "MISSING"
                item.verdict = "FAIL" if name in response.failures else "INCOMPLETE"
                item.quality = "unavailable"
            else:
                item.value = float(response.metrics[name] or 0)
                item.verdict = "PASS" if passed else "FAIL"
                item.quality = "good"
        return Event(
            digest(self.device, "tracking", str(start)),
            detail,
            ((self.source_device, "measurement", self.source_device),),
        )


@dataclass
class Window:
    """持久化同一设备的预触发、迟到缓冲、去重和未封存证据。"""

    points: dict[str, dict[str, float | None]] = field(default_factory=dict)
    latest: dict[str, int] = field(default_factory=dict)
    ids: dict[str, tuple[int, str]] = field(default_factory=dict)
    refs: dict[str, list[str]] = field(default_factory=dict)
    watermark: int = -1
    examined: int = -1
    device_config_id: str = ""
    batch: str = ""
    meter: Meter | None = None

    @classmethod
    def restore(cls, state: bytes) -> "Window":
        """Recover both the uncommitted samples and the cross-period timer."""
        obj = json.loads(state)
        meter = obj.get("meter")
        if meter:
            meter["periods"] = [Period(**p) for p in meter["periods"]]
            obj["meter"] = Meter(**meter)
        return cls(**obj)

    def _continuous(self, plan: Continuous, at: int, *, final: bool = False) -> list[Event]:
        lateness = 0 if final else max(1, plan.timing.late_ms)
        self.watermark = max(self.watermark, at - lateness)
        times = sorted(int(t) for t in self.points if int(t) <= self.watermark)
        if self.meter is None:
            self.meter = Meter()
        if final and times and times[-1] < at:
            # 到期缺少末端实测值。空边界只封存缺口，不作功率外推。
            self.points[str(at)] = {}
            self.refs[str(at)] = [self.refs[str(times[-1])][-1]]
            times.append(at)
        facts = []
        for left, right in zip(times[:-1], times[1:], strict=True):
            a, b = str(left), str(right)
            facts.extend(
                self.meter.advance(
                    plan,
                    left,
                    right,
                    self.points[a],
                    self.points[b],
                    self.refs[a][0],
                    self.refs[b][-1],
                )
            )
            del self.points[a], self.refs[a]
            self.examined = right
        if final:
            for period in self.meter.periods:
                until = min(period.end, at)
                if until > period.first:
                    facts.append(period.finish(plan, until, partial=True))
            self.meter = Meter()
            self.points.clear()
            self.refs.clear()
        self.ids = {k: v for k, v in self.ids.items() if v[0] > self.watermark}
        if len(self.points) > 65536:
            raise RuntimeError("连续评价乱序缓冲超限")
        return facts

    def dump(self) -> bytes:
        return json.dumps(asdict(self), separators=(",", ":"), allow_nan=False).encode()

    def ingest(self, plan: Tracking | Continuous, row: ParsedWideEnvelope) -> list[Event]:
        if self.device_config_id and self.device_config_id != row.identity.device_config_id:
            raise ValueError("未决窗口的设备配置发生变化")
        self.device_config_id = row.identity.device_config_id
        at, rem = divmod(row.sample_time_us, 1000)
        if rem:
            raise ValueError("跟踪窗口不接受非整毫秒时标")
        basis = plan.timing
        if at < basis.effective_from_ms:
            return []
        ended = basis.effective_to_ms is not None and at >= basis.effective_to_ms
        if ended and not isinstance(plan, Continuous):
            return []
        if (
            isinstance(plan, Continuous)
            and basis.effective_to_ms is not None
            and at > basis.effective_to_ms
        ):
            if not self.points or self.watermark >= basis.effective_to_ms:
                return []
            return self._continuous(plan, basis.effective_to_ms, final=True)
        key = str(at)
        for point, entry in row.points.items():
            role = plan.signals.get(entry["business_point_id"])
            if not role or entry["quality"] == "not_collected":
                continue
            value = decode_value(entry["value_type"], entry["value"])
            fingerprint = digest(key, entry["quality"], repr(value))
            ids = [digest(point, i) for i in (row.record_id, entry["sample_id"])]
            if any(i in self.ids and self.ids[i][1] != fingerprint for i in ids):
                raise ValueError("重复样本内容冲突")
            if at <= self.watermark or any(i in self.ids for i in ids):
                continue
            for i in ids:
                self.ids[i] = (at, fingerprint)
            data = self.points.setdefault(key, {})
            reading = None
            if (
                entry["quality"] == "good"
                and type(value) in (int, float)
                and isinstance(value, int | float)
                and isfinite(value)
            ):
                reading = float(value)
            if role in data and data[role] != reading:
                reading = None
            data[role] = reading
            if reading is not None:
                self.latest[role] = max(self.latest.get(role, -1), at)
            refs = self.refs.setdefault(key, [])
            if row.record_id not in refs:
                refs.append(row.record_id)
        if isinstance(plan, Continuous):
            return self._continuous(plan, at, final=ended)
        if (
            len(self.points)
            > 2
            + (
                plan.limits.pre_ms
                + plan.limits.observe_ms
                + plan.timing.late_ms
                + plan.limits.max_gap_ms
            )
            * 2
            // plan.timing.period_ms
        ):
            raise RuntimeError("输入失活，未决窗口超限")
        if len(self.latest) < 3:
            return []
        self.watermark = max(self.watermark, min(self.latest.values()) - plan.timing.late_ms)
        last = self.watermark - plan.limits.observe_ms
        times = sorted(int(t) for t in self.points if int(t) <= self.watermark)
        facts = []
        for start in times:
            if not self.examined < start <= last:
                continue
            self.examined = start
            if start - plan.limits.pre_ms < times[0]:
                continue
            current = self.points[str(start)].get("target")
            prev = self.points.get(str(start - plan.limits.pre_ms), {}).get("target")
            if current is None or prev is None or abs(current - prev) <= plan.limits.step_min:
                continue
            segment = [
                t
                for t in times
                if start - plan.limits.pre_ms <= t <= start + plan.limits.observe_ms
            ]
            rows = [
                Sample(t, **self.points[str(t)])
                if len(self.points[str(t)]) == 3
                else Sample(t, None, None, None)
                for t in segment
            ]
            fact = plan.fact(rows, start, [ref for t in segment for ref in self.refs[str(t)]])
            if fact:
                facts.append(fact)
        floor = last - plan.limits.pre_ms
        for t in times:
            if t < floor:
                del self.points[str(t)]
                self.refs.pop(str(t), None)
        self.ids = {k: v for k, v in self.ids.items() if v[0] >= floor}
        return facts
