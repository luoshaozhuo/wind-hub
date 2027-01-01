"""十机仿真跟踪回放的只读供数检查。计量窗固定，辅助样本不延长事件归属。"""

from __future__ import annotations

import math
import time
from collections.abc import Sequence
from dataclasses import dataclass

from energy_evaluator.application.use_cases.replay import bounds, required_watermark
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
