"""将生效快照编译为评价计算参数。"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from itertools import pairwise
from math import isfinite
from zoneinfo import ZoneInfo

from contracts.evaluation_policy import TRACKING_PARAMETERS
from energy_evaluator.domain.services.continuous import Continuous
from energy_evaluator.domain.services.energy import Price
from energy_evaluator.domain.services.events import Settlement, Timing
from energy_evaluator.domain.services.response import StepRule
from energy_evaluator.domain.services.tracking import _UNITS, Tracking
from energy_evaluator.infrastructure.adapters.outbound.conditions import (
    Group,
    Variable,
    compile_conditions,
)
from energy_evaluator.infrastructure.adapters.outbound.ledger import CURRENCY_DIGITS, Snapshot


@dataclass(frozen=True, kw_only=True)
class BoundTracking(Tracking):
    snapshot: Snapshot


@dataclass(frozen=True, kw_only=True)
class BoundContinuous(Continuous):
    snapshot: Snapshot


def timing(snapshot: Snapshot) -> Timing:
    basis = snapshot.basis
    options = snapshot.task.options
    return Timing(
        basis.effective_from_ms,
        basis.effective_to_ms if basis.HasField("effective_to_ms") else None,
        options.late_ms,
        options.signal_bindings[0].period_ms,
    )


def prepare_continuous(snapshot: Snapshot, target: str, source: str) -> BoundContinuous:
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
    high, low, recovery = (params[k].number for k in ("upper_band", "lower_band", "recovery_band"))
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

    return BoundContinuous(
        timing(snapshot),
        Settlement(
            cfg.cycle,
            tuple(cfg.period_edges_ms),
            task.period_zone,
            bool(task.price_source),
            cfg.min_coverage,
            opts.pricing_strategy,
            cfg.fixed_minor if cfg.HasField("fixed_minor") else None,
            cfg.cap_minor if cfg.HasField("cap_minor") else None,
            cfg.currency,
            cfg.boundary,
            cfg.violation_ms,
            cfg.recovery_ms,
            cfg.direction,
            tuple(cfg.evidence_roles),
        ),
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
        snapshot=snapshot,
    )


def source_device(snapshot: Snapshot, target: str) -> str:
    """场、组的总量来自明确绑定的计量设备，禁止自动累加不明边界。"""
    options = snapshot.task.options
    if options.target_scope == "device":
        return target
    sources = {b.device_id for b in options.signal_bindings}
    if options.target_scope not in {"group", "farm"} or len(sources) != 1:
        raise ValueError("场或组需唯一明确的汇总测点来源")
    return next(iter(sources))


def prepare_tracking(snapshot: Snapshot, device: str) -> BoundTracking:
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
    return BoundTracking(
        timing(snapshot),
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
        snapshot=snapshot,
    )
