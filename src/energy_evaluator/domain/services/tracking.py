"""跟踪规则 v1 的设备采样、事件时间水位和可恢复窗口。"""

import json
from dataclasses import dataclass, field, fields
from math import isfinite

from core.domain.kafka_wire import ParsedWideEnvelope, decode_value
from energy_evaluator.domain.services.continuous import Continuous, Meter, Period
from energy_evaluator.domain.services.events import Event, Metric, Outcome, Timing
from energy_evaluator.domain.services.identity import digest
from energy_evaluator.domain.services.response import Sample, StepRule, evaluate_step
from energy_evaluator.domain.value_objects.condition import (
    Group,
)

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


@dataclass(frozen=True)
class Tracking:
    timing: Timing
    device: str
    signals: dict[str, str]
    limits: StepRule
    units: dict[str, str]
    thresholds: Group
    source_device: str
    entry: Group | None
    exempt: Group | None

    def fact(self, rows: list[Sample], start: int, refs: list[str]) -> Event | None:
        response = evaluate_step(rows, start, self.limits, ticks_per_ms=1000)
        if response.status in {"NO_STEP", "UNSTABLE_BASELINE"}:
            return None
        end = start + self.limits.observe_ms * 1000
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
        detail.sample_count = sum(None not in (r.wind, r.target, r.actual) for r in rows)
        detail.expected_count = (
            self.limits.pre_ms + self.limits.observe_ms
        ) // self.timing.period_ms + 1
        invalid = {
            r.at for r in rows if start <= r.at <= end and None in (r.actual, r.target, r.wind)
        }
        previous = start
        for at in valid:
            if at > previous and (
                (previous == start and start not in valid)
                or at - previous > self.limits.max_gap_ms * 1000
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
        lateness = 0 if final else max(1, plan.timing.late_ms * 1000)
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
        """同步编码持久字段，避免对窗口中每条历史采样递归深复制。"""

        def state(value: object) -> dict[str, object]:
            if not isinstance(value, Window | Meter | Period):
                raise TypeError(f"unsupported window state: {type(value).__name__}")
            return {item.name: getattr(value, item.name) for item in fields(value)}

        return json.dumps(self, default=state, separators=(",", ":"), allow_nan=False).encode()

    def ingest(
        self,
        plan: Tracking | Continuous,
        row: ParsedWideEnvelope,
        *,
        late: dict[str, str] | None = None,
    ) -> list[Event]:
        if self.device_config_id and self.device_config_id != row.identity.device_config_id:
            raise ValueError("未决窗口的设备配置发生变化")
        self.device_config_id = row.identity.device_config_id
        at = row.sample_time_us
        basis = plan.timing
        if at < basis.effective_from_ms * 1000:
            return []
        ended = basis.effective_to_ms is not None and at >= basis.effective_to_ms * 1000
        if ended and not isinstance(plan, Continuous):
            return []
        if (
            isinstance(plan, Continuous)
            and basis.effective_to_ms is not None
            and at > basis.effective_to_ms * 1000
        ):
            if not self.points or self.watermark >= basis.effective_to_ms * 1000:
                return []
            return self._continuous(plan, basis.effective_to_ms * 1000, final=True)
        key = str(at)
        for point, entry in row.points.items():
            role = plan.signals.get(entry["business_point_id"])
            if not role:
                continue
            if entry["quality"] == "not_collected":
                if isinstance(plan, Tracking) and at > self.watermark:
                    # 显式缺采只推进到达边界，不构造数值，不覆盖同刻已有的有效点。
                    self.points.setdefault(key, {})
                    refs = self.refs.setdefault(key, [])
                    if row.record_id not in refs:
                        refs.append(row.record_id)
                continue
            value = decode_value(entry["value_type"], entry["value"])
            fingerprint = digest(key, entry["quality"], repr(value))
            ids = [digest(point, i) for i in (row.record_id, entry["sample_id"])]
            if any(i in self.ids and self.ids[i][1] != fingerprint for i in ids):
                raise ValueError("重复样本内容冲突")
            if any(i in self.ids for i in ids):
                continue
            if at <= self.watermark:
                if late is not None:
                    late[point] = fingerprint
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
        return self.advance(plan, at, ended)

    def advance(self, plan: Tracking | Continuous, at: int, ended: bool = False) -> list[Event]:
        """在线与历史按同一个微秒水位封窗，边界由相邻的有效观测包围。"""
        if isinstance(plan, Continuous):
            return self._continuous(plan, at, final=ended)
        # 角色完全断流时仅在越过允许迟到和最大间隔后按缺口封存。
        # 单条远未来异常不能提前结算，仍要求有足够多的不同采样时刻。
        horizon = (
            plan.limits.pre_ms
            + plan.limits.observe_ms
            + plan.timing.late_ms
            + plan.limits.max_gap_ms
        )
        if len(self.latest) == 3:
            self.watermark = max(
                self.watermark, min(self.latest.values()) - plan.timing.late_ms * 1000
            )
        if len(self.points) > 1 + horizon // plan.timing.period_ms:
            # 两个独立时刻均超出容差才推进缺证边界。正常水位不承担额外排序。
            allowance = (plan.limits.max_gap_ms + plan.timing.late_ms) * 1000
            if at > self.watermark + allowance:
                edge = sorted(map(int, self.points))[-2] - allowance
                self.watermark = max(self.watermark, edge)
        if self.watermark < 0:
            return []
        last = self.watermark - plan.limits.observe_ms * 1000
        times = sorted(int(t) for t in self.points if int(t) <= self.watermark)
        facts = []
        for i, start in enumerate(times):
            if not self.examined < start <= last:
                continue
            self.examined = start
            left = start - plan.limits.pre_ms * 1000
            right = start + plan.limits.observe_ms * 1000
            if left < times[0] or not i:
                continue
            current = self.points[str(start)].get("target")
            prev = self.points[str(times[i - 1])].get("target")
            if current is None or prev is None or abs(current - prev) <= plan.limits.step_min:
                continue
            segment = [t for t in times if left <= t <= right]
            rows = [
                Sample(t, **self.points[str(t)])
                if len(self.points[str(t)]) == 3
                else Sample(t, None, None, None)
                for t in segment
            ]
            refs = [ref for t in segment for ref in self.refs[str(t)]]
            # 仅对有双侧观测、间隔合规的边界采用前值保持，不外推、不制造有效样本数。
            measured = sum(None not in (r.wind, r.target, r.actual) for r in rows)
            for boundary in (left, right):
                if boundary in segment:
                    continue
                a = max(t for t in times if t < boundary)
                if times[-1] < boundary:
                    continue
                b = min(t for t in times if t > boundary)
                if b - a > plan.limits.max_gap_ms * 1000 or any(
                    len(self.points[str(t)]) != 3 or None in self.points[str(t)].values()
                    for t in (a, b)
                ):
                    continue
                rows.insert(
                    0 if boundary == left else len(rows), Sample(boundary, **self.points[str(a)])
                )
                refs.extend(self.refs[str(a if boundary == left else b)])
            fact = plan.fact(rows, start, refs)
            if fact:
                fact.detail.sample_count = measured
                facts.append(fact)
        floor = last - (plan.limits.pre_ms + plan.limits.max_gap_ms) * 1000
        for t in times:
            if t < floor:
                del self.points[str(t)]
                self.refs.pop(str(t), None)
        if len(self.points) > 2 + horizon * 2 // plan.timing.period_ms:
            raise RuntimeError("输入失活，未决窗口超限")
        self.ids = {k: v for k, v in self.ids.items() if v[0] >= floor}
        return facts
