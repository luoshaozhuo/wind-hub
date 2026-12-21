"""配置值域、采样预算及跨版本依赖约束。"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from graphlib import CycleError, TopologicalSorter


def parameter(unit: str, minimum: float, maximum: float, value: float) -> None:
    if (
        not unit
        or not all(map(math.isfinite, [minimum, maximum, value]))
        or not minimum <= value <= maximum
    ):
        raise ValueError("invalid parameter bounds")


def curve(
    x_unit: str, y_unit: str, x: Sequence[float], y: Sequence[float], interpolation: str, kind: str
) -> None:
    if (
        not x_unit
        or not y_unit
        or len(x) < 2
        or len(x) != len(y)
        or not all(map(math.isfinite, [*x, *y]))
        or any(a >= b for a, b in zip(x, x[1:], strict=False))
        or interpolation not in {"linear", "step", "loglog"}
        or (interpolation == "loglog" and (kind != "S-N" or min(*x, *y) <= 0))
    ):
        raise ValueError("invalid curve")


def binding(consumer: str, purpose: str, access: str) -> None:
    if not consumer or not purpose or access not in {"read", "write", "publish", "subscribe"}:
        raise ValueError("invalid resource binding")


def recording(
    roles: bool,
    sample_ms: int,
    max_ms: int,
    pre_ms: int,
    post_ms: int,
    retain_days: int,
    quota_bytes: int,
) -> None:
    if not (
        roles
        and sample_ms
        and max_ms >= pre_ms + post_ms
        and max_ms
        and retain_days
        and quota_bytes
    ):
        raise ValueError("invalid recording limits")


def quality(window_ms: int, limit: float, action: str) -> None:
    if not window_ms or not math.isfinite(limit) or action not in {"mark", "exclude", "block"}:
        raise ValueError("invalid quality policy")


def operation(
    action: str,
    timeout_ms: int,
    tolerance: float,
    output_role: str,
    feedback_role: str,
    value: float,
    minimum: float,
    maximum: float,
    has_min: bool,
    has_max: bool,
    has_value: bool,
    target: bool,
) -> None:
    if (
        action not in {"start", "stop", "reset", "restart", "mode", "limit", "release"}
        or not timeout_ms
        or tolerance < 0
        or output_role == feedback_role
        or not all(map(math.isfinite, [value, minimum, maximum, tolerance]))
        or has_min != has_max
        or has_value == has_min
        or minimum > maximum
        or not target
    ):
        raise ValueError("invalid operation target or limits")


def add_interval(intervals: list[tuple[int, int]], start: int, end: int) -> None:
    if any(start < b and a < end for a, b in intervals):
        raise ValueError("overlapping policy versions")
    intervals.append((start, end))


def require_parent(
    kind: str,
    farm: str,
    enabled: bool,
    start: int,
    end: int,
    parent: tuple[str, str, bool, int, int] | None,
) -> None:
    if (
        not parent
        or parent[:2] != (kind, farm)
        or (enabled and (not parent[2] or parent[3] > start or parent[4] < end))
    ):
        raise ValueError("invalid policy dependency")


@dataclass(frozen=True, slots=True)
class RedisRange:
    """某一基础设施、逻辑库及有效期内独占的键前缀。"""

    infrastructure: str
    database: int
    prefix: str
    start: int
    end: int

    def overlaps(self, other: "RedisRange") -> bool:
        return (
            self.infrastructure == other.infrastructure
            and self.database == other.database
            and self.start < other.end
            and other.start < self.end
            and (self.prefix.startswith(other.prefix) or other.prefix.startswith(self.prefix))
        )


def dependency_order(
    graph: dict[str, dict[str, str]],
    versions: dict[str, tuple[str, str, bool, int, int]],
) -> tuple[str, ...]:
    """按同一快照核对每条依赖的类型、归属及生效区间，再检查环。"""
    for ident, parents in graph.items():
        _, farm, enabled, start, end = versions[ident]
        for parent, kind in parents.items():
            require_parent(kind, farm, enabled, start, end, versions.get(parent))
    try:
        return tuple(TopologicalSorter(graph).static_order())
    except CycleError as exc:
        raise ValueError("cyclic policy dependencies") from exc
