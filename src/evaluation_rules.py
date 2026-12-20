"""配置装配和在线评价共用的依据有效性与计量约束，不访问服务或生成消息。"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from contracts.evaluation_policy import EvaluationFields

TRACKING_PARAMETERS = {
    "pre_ms",
    "observe_ms",
    "hold_ms",
    "stable_ms",
    "settling_ms",
    "tail_ms",
    "step_min",
    "hold_band",
    "noise_band",
    "settling_band",
    "wind_min",
    "wind_max",
    "ti_max",
    "trend_max",
}


def check_evaluation(data: EvaluationFields) -> None:
    if data.algorithm not in {"tracking", "continuous"} or data.version != "1":
        raise ValueError("unsupported evaluation algorithm")
    evaluation_interval(data.start, data.end)
    devices = {s.device_id for s in data.signals}
    if not devices or (
        devices != set(data.targets) if data.scope == "device" else len(devices) != 1
    ):
        raise ValueError("ambiguous evaluation metering boundary")
    names = set(data.parameters)
    if len(names) != len(data.parameters):
        raise ValueError("duplicate evaluation parameter")
    if data.algorithm == "tracking":
        if (
            data.category != "internal"
            or names != TRACKING_PARAMETERS
            or data.pricing is not None
            or data.settlement
            or not data.thresholds
        ):
            raise ValueError("invalid tracking rule")
        required = {"target", "actual", "wind"}
    else:
        if (
            not data.zone
            or not data.settlement
            or not {"upper_band", "lower_band", "integration_mode", "recovery_band"} <= names
            or data.direction not in {"import", "export"}
            or data.cycle not in {"day", "month", "contract"}
            or not 0 < data.coverage <= 1
            or not data.gap
            or data.boundary in {"", "target"}
            or (
                data.pricing is not None
                and (
                    data.pricing not in {"fixed", "energy", "tiered"}
                    or not data.currency
                    or data.category == "internal"
                )
            )
        ):
            raise ValueError("invalid continuous assessment")
        required = {"target", data.boundary, *data.evidence}
    for device in devices:
        signals = [b for b in data.signals if b.device_id == device]
        roles = {b.role for b in signals}
        if (
            not required <= roles
            or (data.algorithm == "tracking" and roles != required)
            or len(roles) != len(signals)
            or len({b.period_ms for b in signals}) != 1
            or len({b.business_point_id for b in signals}) != len(signals)
            or any(not b.period_ms or b.period_ms > b.max_gap_ms for b in signals)
        ):
            raise ValueError("invalid evaluation sampling")


def evaluation_interval(start: int, end: int | None) -> tuple[int, int]:
    if end is not None and start >= end:
        raise ValueError("invalid evaluation period")
    return start, 2**63 if end is None else end


def register_interval(spans: list[tuple[int, int]], start: int, end: int | None) -> None:
    """同文档、条款、算法、范围及对象按左闭右开区间登记。"""
    left, right = evaluation_interval(start, end)
    if any(left < b and a < right for a, b in spans):
        raise ValueError("overlapping evaluation basis versions")
    spans.append((left, right))
