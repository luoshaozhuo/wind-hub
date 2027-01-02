"""仿真场跟踪回放的只读供数检查。计量窗固定，辅助样本不延长事件归属。"""

from __future__ import annotations

import math
import time
from bisect import bisect_left, bisect_right
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from itertools import pairwise

from contracts import energy_evaluator_pb2 as ee
from energy_evaluator.application.use_cases.replay import bounds, required_watermark
from energy_evaluator.domain.services.response import Sample, StepRule, evaluate_step
from energy_evaluator.domain.services.tracking import Tracking
from energy_evaluator.infrastructure.adapters.inbound.business import DeviceSource
from energy_evaluator.infrastructure.adapters.outbound.history import History
from energy_evaluator.infrastructure.bindings import Binding
from energy_evaluator.infrastructure.storage_scan import read


@dataclass(frozen=True)
class Coverage:
    device: str
    first_us: int
    last_us: int
    required_us: int
    watermark_us: int | None
    status: str


def check(
    history: History, binding: Binding, source: DeviceSource, left: int, right: int
) -> Coverage:
    """取同一设备的实际业务列；正式回放仍需逐段验证并计算事件。"""
    plan = binding.plan
    if not isinstance(plan, Tracking) or left >= right:
        raise ValueError("仅支持非空跟踪计量区间")
    first, last = bounds(plan, left, right)
    required = required_watermark(plan, right)
    rows = read(history, binding, source, first, last)
    roles = set(plan.signals.values())
    gap = plan.limits.max_gap_ms * 1000
    watermark = rows[-1][0] - plan.timing.late_ms * 1000 if rows else None
    if not rows:
        status = "NO_DATA"
    elif any(values.keys() != roles or None in values.values() for _, values, _ in rows):
        status = "BAD_QUALITY"
    elif rows[0][0] > first + gap:
        status = "MISSING_PREDECESSOR"
    elif any(not 0 < b[0] - a[0] <= gap for a, b in zip(rows, rows[1:], strict=False)):
        status = "SAMPLE_GAP"
    elif watermark is None or watermark < required:
        status = "PENDING_TAIL"
    else:
        status = "READY"
    return Coverage(plan.device, first, last, required, watermark, status)


def wait_history(
    history: History,
    tasks: Sequence[tuple[Binding, DeviceSource]],
    left: int,
    right: int,
    *,
    timeout_s: float,
    interval_s: float = 1.0,
) -> list[Coverage]:
    """供数结束前等待后台历史追平。返回逐机结果，未全就绪不得启动整场回放。"""
    if (
        not tasks
        or not math.isfinite(timeout_s)
        or not math.isfinite(interval_s)
        or timeout_s < 0
        or interval_s <= 0
        or len({b.plan.device for b, _ in tasks}) != len(tasks)
    ):
        raise ValueError("设备清单或等待参数无效")
    deadline = time.monotonic() + timeout_s
    results: dict[str, Coverage] = {}
    while True:
        for binding, device in tasks:
            key = binding.plan.device
            if key not in results or results[key].status != "READY":
                results[key] = check(history, binding, device, left, right)
        remaining = deadline - time.monotonic()
        if remaining <= 0 or all(r.status == "READY" for r in results.values()):
            return list(results.values())
        time.sleep(min(interval_s, remaining))


def event_pages(
    fetch: Callable[[ee.EventQuery], ee.EventPage], device: str, left_us: int, right_us: int
) -> list[ee.EventPage]:
    """查询仿真场单机半开触发窗口，拒绝交叉快照、重复事件和截断页。"""
    if not device or left_us >= right_us:
        raise ValueError("无效的评价事件范围")
    query = ee.EventQuery(page_size=100)
    query.scope.farm_id = "simulation"
    query.scope.target_scope = "DEVICE"
    query.scope.target_ids.append(device)
    query.scope.window.start.FromMicroseconds(left_us)
    query.scope.window.end.FromMicroseconds(right_us)
    pages: list[ee.EventPage] = []
    seen: set[str] = set()
    tokens: set[str] = set()
    while True:
        page = fetch(query)
        if not page.snapshot or (
            pages and (page.snapshot != pages[0].snapshot or page.total != pages[0].total)
        ):
            raise ValueError("评价分页快照改变")
        pages.append(page)
        for item in page.items:
            key = item.key.result_id
            if (
                item.key.farm_id != "simulation"
                or item.target_id != device
                or not key
                or key in seen
                or not item.window.HasField("start")
                or not left_us <= item.window.start.ToMicroseconds() < right_us
            ):
                raise ValueError("重复或越界的评价事件")
            seen.add(key)
        token = page.next_page_token
        if not token:
            if len(seen) != page.total:
                raise ValueError("评价事件未读全")
            return pages
        if token in tokens or not page.items or len(seen) >= page.total:
            raise ValueError("评价分页游标无效")
        tokens.add(token)
        query.page_token = token


def discover_steps(
    rows: Sequence[Sample], rule: StepRule, left_us: int, right_us: int
) -> dict[int, str]:
    """按冷读目标独立发现触发点。保留缺失、截断和冲突，不从在线事件反推分母。"""
    times = [s.at for s in rows]
    if left_us >= right_us or not rows or any(a >= b for a, b in pairwise(times)):
        raise ValueError("历史区间为空或时标未严格递增")
    result = {}
    for previous, current in pairwise(rows):
        if (
            not left_us <= current.at < right_us
            or previous.target is None
            or current.target is None
        ):
            continue
        if abs(current.target - previous.target) <= rule.step_min:
            continue
        start = current.at
        first = start - rule.pre_ms * 1000
        last = start + rule.observe_ms * 1000
        if first < times[0] or last > times[-1]:
            result[start] = "MISSING_PREDECESSOR" if first < times[0] else "PENDING_TAIL"
            continue
        segment = list(rows[bisect_left(times, first) : bisect_right(times, last)])
        for edge in (first, last):
            i = bisect_left(times, edge)
            if times[i] == edge:
                continue
            a, b = rows[i - 1], rows[i]
            if b.at - a.at <= rule.max_gap_ms * 1000 and all(
                None not in (sample.target, sample.actual, sample.wind) for sample in (a, b)
            ):
                segment.insert(
                    0 if edge == first else len(segment), Sample(edge, a.target, a.actual, a.wind)
                )
        result[start] = evaluate_step(segment, start, rule, ticks_per_ms=1000).status
    return result
