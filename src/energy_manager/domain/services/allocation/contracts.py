"""功率分配问题、候选及算法协议。"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

from energy_manager.domain.services.power_allocation import AllocationUnit, WeightBasis


@dataclass(frozen=True, slots=True)
class AllocationProblem:
    """同一控制快照中已完成设备准入的单通道计算问题。"""

    requested: float
    fixed_contribution: float
    units: tuple[AllocationUnit, ...]
    tolerance: float
    weight_basis: WeightBasis
    mixed_weights: Mapping[WeightBasis, float] | None
    optimizer_weights: Mapping[str, float] | None
    eta: float | None
    iteration_limit: int
    redistribute_enabled: bool
    time_budget_s: float | None


@dataclass(frozen=True, slots=True)
class AllocationSolution:
    """尚未取得设备提交许可的算法候选。"""

    values: Mapping[str, float]
    feasible: float
    unmet: float
    diagnostics: tuple[str, ...]


class AllocationAlgorithm(Protocol):
    """已注册的连续分配算法契约。"""

    def solve(self, problem: AllocationProblem) -> AllocationSolution:
        """生成候选，不接触设备、网络和其他控制通道。"""
        ...
