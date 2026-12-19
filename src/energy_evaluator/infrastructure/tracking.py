"""跟踪规则 v1 的设备采样、事件时间水位和可恢复窗口。"""

import json
from dataclasses import asdict, dataclass, field
from math import isfinite

from contracts import energy_evaluator_pb2 as rpc
from contracts.evaluation_policy import TRACKING_PARAMETERS
from core.domain.kafka_wire import ParsedWideEnvelope, decode_value
from energy_evaluator.domain.services.response import Sample, StepRule, evaluate_step
from energy_evaluator.infrastructure.adapters.outbound.conditions import (
    Group,
    Variable,
    compile_conditions,
)
from energy_evaluator.infrastructure.adapters.outbound.ledger import Fact, Snapshot, digest
from energy_evaluator.infrastructure.continuous import Continuous, Meter, Period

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
    options = snapshot.task.options
    if options.target_scope == "device":
        return target
    sources = {b.device_id for b in options.signal_bindings}
    if options.target_scope not in {"group", "farm"} or len(sources) != 1:
        raise ValueError("场或组需唯一明确的汇总测点来源")
    return next(iter(sources))


@dataclass(frozen=True)
class Tracking:
    snapshot: Snapshot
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
        """仅接受已实现且确有同一设备目标、实测、风速的内部跟踪策略。"""
        t = snapshot.task
        opts = snapshot.rule.options
        if (
            snapshot.basis.options.category != "internal"
            or snapshot.rule.algorithm_id != "tracking"
            or opts.algorithm_version != "1"
            or any(
                (
                    opts.HasField("settlement"),
                    opts.HasField("pricing_strategy"),
                )
            )
        ):
            raise ValueError("跟踪策略或结算条件未登记")
        source = source_device(snapshot, device)
        signals = {b.role: b for b in t.options.signal_bindings if b.device_id == source}
        if (
            len({b.business_point_id for b in signals.values()}) != len(signals)
            or device not in t.options.target_ids
            or set(signals) != {"target", "actual", "wind"}
            or len({b.period_ms for b in signals.values()}) != 1
        ):
            raise ValueError("跟踪任务须有同周期的设备目标、反馈和风速")
        unit = signals["actual"].unit
        if (
            not unit
            or signals["target"].unit != unit
            or signals["wind"].unit not in {"m/s", "meter_per_second"}
        ):
            raise ValueError("跟踪任务单位无效")
        params = {p.name: p for p in opts.parameters}
        if set(params) != TRACKING_PARAMETERS or len(params) != len(opts.parameters):
            raise ValueError("跟踪参数缺失或重复")
        for key, p in params.items():
            expected = {
                "wind_min": signals["wind"].unit,
                "wind_max": signals["wind"].unit,
                "trend_max": "m/s²",
                "ti_max": "1",
            }.get(key, "ms" if key.endswith("_ms") else unit)
            if (
                p.WhichOneof("value") != "number"
                or not isfinite(p.number)
                or p.unit != expected
                or (key.endswith("_ms") and not p.number.is_integer())
            ):
                raise ValueError("跟踪参数类型或单位无效")

        def duration(name: str) -> int:
            return int(params[name].number)

        limits = StepRule(
            duration("pre_ms"),
            duration("observe_ms"),
            duration("hold_ms"),
            duration("stable_ms"),
            duration("settling_ms"),
            duration("tail_ms"),
            min(b.max_gap_ms for b in signals.values()),
            params["step_min"].number,
            params["hold_band"].number,
            params["noise_band"].number,
            params["settling_band"].number,
            params["wind_min"].number,
            params["wind_max"].number,
            params["ti_max"].number,
            params["trend_max"].number,
        )
        period = signals["actual"].period_ms
        if (
            not period
            or period > limits.max_gap_ms
            or limits.pre_ms % period
            or limits.observe_ms % period
            or limits.pre_ms < period * 2
        ):
            raise ValueError("窗口与采样周期不匹配")
        units = dict(_UNITS, amplitude=unit, steady_error=unit, rate=unit + "/s")
        registry = {k: Variable("number", v) for k, v in units.items()}
        tree = compile_conditions(opts.thresholds, registry)
        return cls(
            snapshot,
            device,
            {b.business_point_id: k for k, b in signals.items()},
            limits,
            units,
            tree,
            source,
            compile_conditions(opts.entry_conditions, registry)
            if opts.HasField("entry_conditions")
            else None,
            compile_conditions(opts.exemptions, registry) if opts.HasField("exemptions") else None,
        )

    def fact(self, rows: list[Sample], start: int, refs: list[str]) -> Fact | None:
        response = evaluate_step(rows, start, self.limits)
        if response.status in {"NO_STEP", "UNSTABLE_BASELINE"}:
            return None
        detail = rpc.EventDetail(evidence_refs=refs)
        s = detail.summary
        s.key.farm_id = self.snapshot.basis.farm_id
        s.target_id = self.device
        s.target_scope = self.snapshot.task.options.target_scope.upper()
        s.event_type = "tracking"
        s.window.start.FromMilliseconds(start)
        end = start + self.limits.observe_ms
        s.window.end.FromMilliseconds(end)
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
                gap = detail.gaps.add()
                gap.start.FromMilliseconds(previous)
                gap.end.FromMilliseconds(at)
            previous = at
        if previous < end:
            gap = detail.gaps.add()
            gap.start.FromMilliseconds(previous)
            gap.end.FromMilliseconds(end)
        leaves: list[tuple[str, bool | None]] = []
        verdict = self.thresholds.test(response.metrics, leaves, response.failures)
        eligible = self.entry.test(response.metrics, leaves) if self.entry else True
        exempt = self.exempt.test(response.metrics, leaves) if self.exempt else False
        missing = {k for k, v in leaves if v is None}
        if eligible is False:
            s.original_verdict = "NOT_APPLICABLE"
        elif eligible is None or exempt is None:
            s.original_verdict = "INCOMPLETE"
        elif exempt:
            s.original_verdict = "EXEMPT"
        elif response.status == "INCOMPLETE" or detail.gaps or missing - response.failures:
            s.original_verdict = "INCOMPLETE"
        elif not response.selected:
            s.original_verdict = "NOT_APPLICABLE"
        else:
            s.original_verdict = "PASS" if verdict else "FAIL"
        s.reason = response.status
        for name, value in response.metrics.items():
            metric = s.metrics.add(name=name, unit=self.units[name])
            metric.observed_at.FromMilliseconds(end)
            if value is None:
                metric.reason = "TIMEOUT" if name in response.failures else "UNAVAILABLE"
                metric.quality = "unavailable"
            else:
                metric.value = value
                metric.quality = "good"
        for name, passed in leaves:
            item = detail.conditions.add(name=name, unit=self.units[name])
            item.observed_at.FromMilliseconds(end)
            if passed is None or name in response.failures:
                item.reason = "TIMEOUT" if name in response.failures else "MISSING"
                item.verdict = "FAIL" if name in response.failures else "INCOMPLETE"
                item.quality = "unavailable"
            else:
                item.value = float(response.metrics[name] or 0)
                item.verdict = "PASS" if passed else "FAIL"
                item.quality = "good"
        return Fact(
            self.snapshot,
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

    def _continuous(self, plan: Continuous, at: int, *, final: bool = False) -> list[Fact]:
        lateness = 0 if final else max(1, plan.snapshot.task.options.late_ms)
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

    def ingest(self, plan: Tracking | Continuous, row: ParsedWideEnvelope) -> list[Fact]:
        if self.device_config_id and self.device_config_id != row.identity.device_config_id:
            raise ValueError("未决窗口的设备配置发生变化")
        self.device_config_id = row.identity.device_config_id
        at, rem = divmod(row.sample_time_us, 1000)
        if rem:
            raise ValueError("跟踪窗口不接受非整毫秒时标")
        basis = plan.snapshot.basis
        if at < basis.effective_from_ms:
            return []
        ended = basis.HasField("effective_to_ms") and at >= basis.effective_to_ms
        if ended and not isinstance(plan, Continuous):
            return []
        if isinstance(plan, Continuous) and ended and at > basis.effective_to_ms:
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
                + plan.snapshot.task.options.late_ms
                + plan.limits.max_gap_ms
            )
            * 2
            // plan.snapshot.task.options.signal_bindings[0].period_ms
        ):
            raise RuntimeError("输入失活，未决窗口超限")
        if len(self.latest) < 3:
            return []
        self.watermark = max(
            self.watermark, min(self.latest.values()) - plan.snapshot.task.options.late_ms
        )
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
