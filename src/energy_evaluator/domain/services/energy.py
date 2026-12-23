"""在同一计量边界内积分，费用仅在完整账期上结算。"""

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN, Decimal, localcontext
from itertools import pairwise
from math import fsum, isfinite
from zoneinfo import ZoneInfo

from energy_evaluator.domain.services.events import Settlement, Timing
from energy_evaluator.domain.services.identity import CURRENCY_DIGITS


@dataclass(frozen=True, slots=True)
class Power:
    """毫秒采样点。无效计量统一使用空值。"""

    at_ms: int
    kw: float | None


@dataclass(frozen=True, slots=True)
class Energy:
    """功率估算量，正负方向分开保存，不抵消。"""

    actual_kwh: float
    positive_kwh: float
    negative_kwh: float
    above_kwh: float
    below_kwh: float
    gaps: tuple[tuple[int, int], ...]


def _positive_mean(left: float, right: float) -> float:
    """跨零时仅保留交点一侧的三角形面积。"""
    low, high = sorted((left, right))
    if high <= 0:
        return 0.0
    if low >= 0:
        return low / 2 + high / 2
    return high / 2 * (high / (high - low))


def integrate(
    samples: Iterable[Power],
    *,
    target_kw: float,
    upper_kw: float,
    lower_kw: float,
    mode: str,
    max_gap_ms: int,
    ticks_per_ms: int = 1,
) -> Energy:
    """目标或边界切换前由调用方分段，末样本不外推。"""
    if (
        mode not in {"HOLD", "LINEAR"}
        or max_gap_ms <= 0
        or min(upper_kw, lower_kw) < 0
        or not all(map(isfinite, (target_kw, upper_kw, lower_kw)))
    ):
        raise ValueError("积分参数无效")
    gaps: list[tuple[int, int]] = []
    parts: list[tuple[float, ...]] = []
    for first, last in pairwise(samples):
        dt = last.at_ms - first.at_ms
        if dt <= 0:
            raise ValueError("计量时刻必须严格递增")
        a, b = first.kw, last.kw
        if (
            dt > max_gap_ms * ticks_per_ms
            or a is None
            or b is None
            or not isfinite(a)
            or not isfinite(b)
        ):
            if gaps and gaps[-1][1] == first.at_ms:
                gaps[-1] = (gaps[-1][0], last.at_ms)
            else:
                gaps.append((first.at_ms, last.at_ms))
            continue
        if mode == "HOLD":
            b = a
        x, y = a - target_kw, b - target_kw
        means = (
            a / 2 + b / 2,
            _positive_mean(x, y),
            _positive_mean(-x, -y),
            _positive_mean(x - upper_kw, y - upper_kw),
            _positive_mean(-x - lower_kw, -y - lower_kw),
        )
        parts.append(tuple(value * (dt / (3_600_000 * ticks_per_ms)) for value in means))
    totals = [fsum(part[i] for part in parts) for i in range(5)]
    if not all(map(isfinite, totals)):
        raise ValueError("电量超出范围")
    return Energy(totals[0], totals[1], totals[2], totals[3], totals[4], gaps=tuple(gaps))


@dataclass(frozen=True, slots=True)
class Price:
    """同一价窗的分档起点及每千瓦时单价。"""

    lower_wh: int
    micro_minor: int


def tier_charges(wh: int, prices: tuple[Price, ...]) -> tuple[Decimal, ...]:
    """按同一价窗汇总的电量计算各档未舍入金额，缺价不可按零价处理。"""
    if (
        wh < 0
        or not prices
        or prices[0].lower_wh != 0
        or any(a.lower_wh >= b.lower_wh for a, b in pairwise(prices))
    ):
        raise ValueError("电量或价格档位无效")
    with localcontext() as ctx:
        ctx.prec = 60
        return tuple(
            Decimal(
                (min(wh, prices[i + 1].lower_wh) if i + 1 < len(prices) else wh) - price.lower_wh
            )
            * price.micro_minor
            / 1_000_000_000
            for i, price in enumerate(prices)
            if wh > price.lower_wh
        )


def settle_period(charges: Iterable[Decimal], cap_minor: int | None) -> int:
    """单币种账期先合计、再封顶，最后一次半偶舍入。"""
    if cap_minor is not None and cap_minor < 0:
        raise ValueError("费用上限无效")
    with localcontext() as ctx:
        ctx.prec = 60
        total = sum(charges, Decimal(0))
        if not total.is_finite():
            raise ValueError("账期金额无效")
        if cap_minor is not None:
            total = min(total, Decimal(cap_minor))
        return int(total.to_integral_value(rounding=ROUND_HALF_EVEN))


def price_windows(
    clock: Timing, settlement: Settlement, priced: bool, bands: Iterable[tuple[int, int, int, int]]
) -> dict[tuple[int, int], tuple[Price, ...]]:
    """按合同有效期核对半开价窗，保留同窗原始分档次序。"""
    if not settlement.period_zone:
        raise ValueError("账期未绑定时区")
    ZoneInfo(settlement.period_zone)
    edges = settlement.period_edges_ms
    if (settlement.cycle == "contract" and len(edges) < 2) or any(
        a >= b for a, b in pairwise(edges)
    ):
        raise ValueError("账期边界无效")
    if settlement.cycle == "contract" and (
        edges[0] > clock.effective_from_ms
        or clock.effective_to_ms is None
        or edges[-1] < clock.effective_to_ms
    ):
        raise ValueError("合同账期未覆盖依据有效期")
    if priced and (
        settlement.pricing_strategy not in {"energy", "fixed", "tiered"}
        or settlement.currency not in CURRENCY_DIGITS
        or (settlement.fixed_minor is not None and settlement.fixed_minor < 0)
    ):
        raise ValueError("计价方式或币种无效")
    tiers: dict[tuple[int, int], list[Price]] = {}
    for start, end, lower, price in bands:
        if start >= end or price < 0:
            raise ValueError("价窗或价格无效")
        group = tiers.setdefault((start, end), [])
        if (not group and lower) or (group and lower <= group[-1].lower_wh):
            raise ValueError("分档下界无效")
        group.append(Price(lower, price))
    if any(a[1] > b[0] for a, b in pairwise(sorted(tiers))):
        raise ValueError("价窗重叠")
    if settlement.pricing_strategy == "energy" and any(len(v) != 1 for v in tiers.values()):
        raise ValueError("单价策略不能使用阶梯价格")
    return {key: tuple(group) for key, group in tiers.items()}


def validate_meter(
    cfg: Settlement,
    mode: str,
    signals: set[str],
    high: float,
    low: float,
    recovery: float,
    durations: dict[str, tuple[float, str]],
) -> None:
    if (
        mode not in {"HOLD", "LINEAR"}
        or cfg.direction not in {"import", "export"}
        or cfg.cycle not in {"day", "month", "contract"}
        or not 0 < cfg.min_coverage <= 1
        or cfg.boundary not in signals
        or cfg.boundary == "target"
        or "target" not in signals
        or not set(cfg.evidence_roles) <= signals
    ):
        raise ValueError("连续评价参数、计量边界或采样不一致")
    if not 0 <= recovery <= min(high, low):
        raise ValueError("恢复带越界")
    for k, duration in (("entry_ms", cfg.violation_ms), ("recovery_ms", cfg.recovery_ms)):
        if k in durations and durations[k] != (duration, "ms"):
            raise ValueError("确认时长冲突")
