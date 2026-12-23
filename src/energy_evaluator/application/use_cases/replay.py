"""历史证据按时间顺序推进与在线相同的事件识别器。"""

from collections.abc import Iterable

from energy_evaluator.domain.services.continuous import Continuous, Meter
from energy_evaluator.domain.services.events import Event
from energy_evaluator.domain.services.tracking import Tracking, Window

type Reading = tuple[int, dict[str, float | None], str]


def bounds(plan: Tracking | Continuous, left: int, right: int) -> tuple[int, int]:
    """辅助证据只用于封窗，事件归属由开始时刻决定。"""
    if isinstance(plan, Continuous):
        if plan.period(left)[0] != left or plan.period(right - 1)[1] != right:
            raise ValueError("须选择完整账期")
        # 从规则生效时刻恢复跨期超限计时，不能假设区间起点为正常状态。
        return plan.timing.effective_from_ms * 1000, right
    return max(0, left - (plan.limits.pre_ms + plan.limits.max_gap_ms) * 1000), right + (
        plan.limits.observe_ms + plan.timing.late_ms + plan.limits.max_gap_ms
    ) * 1000


def calculate(
    plan: Tracking | Continuous, left: int, right: int, readings: Iterable[Reading]
) -> list[Event]:
    first, last = bounds(plan, left, right)
    gap = (plan.gap if isinstance(plan, Continuous) else plan.limits.max_gap_ms) * 1000
    window = Window()
    meter = Meter()
    previous: Reading | None = None
    output = []
    expected = set(plan.signals.values())
    for index, row in enumerate(readings):
        at, values, ref = row
        if not first <= at <= last:
            raise ValueError(f"历史越界 at_us={at} expected_us=[{first},{last}]")
        if values.keys() != expected or None in values.values():
            missing = sorted(expected - values.keys())
            extra = sorted(values.keys() - expected)
            invalid = sorted(k for k, v in values.items() if v is None)
            raise ValueError(
                f"历史数据质量或边界不满足覆盖条件 at_us={at} valid_rows={index} "
                f"missing={missing} extra={extra} invalid={invalid}"
            )
        if previous is not None and not 0 < at - previous[0] <= gap:
            raise ValueError(
                f"历史时标不连续 previous_us={previous[0]} at_us={at} max_gap_us={gap}"
            )
        if isinstance(plan, Continuous):
            if previous is None and at != first:
                raise ValueError("缺少账期初始状态")
            events = (
                []
                if previous is None
                else meter.advance(plan, previous[0], at, previous[1], values, previous[2], ref)
            )
        else:
            if previous is None and at > first + gap:
                raise ValueError(f"缺少前置数据 first_us={at} latest_allowed_us={first+gap}")
            window.points[str(at)] = values
            window.refs[str(at)] = [ref]
            window.latest = dict.fromkeys(values, at)
            events = window.advance(plan, at)
        previous = row
        for event in events:
            if left <= event.detail.start_us < right:
                output.append(event)
        if len(output) > 512:
            raise ValueError("分段结果过多，需缩短区间")
    if previous is None:
        raise ValueError("历史数据为空")
    if isinstance(plan, Continuous):
        if previous[0] != right or not output or output[-1].detail.end_us != right:
            raise ValueError("跨期状态未闭合")
    elif window.watermark < right + plan.limits.observe_ms * 1000:
        raise ValueError(
            f"缺少尾部数据 watermark_us={window.watermark} "
            f"required_us={right + plan.limits.observe_ms * 1000}"
        )
    return output
