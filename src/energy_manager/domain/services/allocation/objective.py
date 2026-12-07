"""优化目标模型及其强类型编译。"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Protocol

from energy_manager.domain.services.allocation.contracts import AllocationProblem
from energy_manager.domain.services.optimization import Objective


@dataclass(frozen=True, slots=True)
class OptimizationModel:
    """优化目标独立编译的可执行模型。"""

    objective: Objective
    weights: tuple[float, ...]
    eta: float | None


class OptimizationObjective(Protocol):
    """不直接调用求解器的优化目标接口。"""

    def build(self, problem: AllocationProblem) -> OptimizationModel:
        """验证目标参数并建立模型。"""
        ...


@dataclass(frozen=True, slots=True)
class ConfiguredObjective:
    """正式设计中三个已支持的 LP/QP 目标。"""

    objective: Objective

    def build(self, problem: AllocationProblem) -> OptimizationModel:
        weights = problem.optimizer_weights or {}
        if set(weights) != {
            unit.device_id for unit in problem.units
        }:
            raise ValueError("optimizer weights must match participants")
        ordered = tuple(weights[unit.device_id] for unit in problem.units)
        if not all(math.isfinite(weight) and weight >= 0 for weight in ordered):
            raise ValueError("invalid optimizer weights")
        if self.objective is Objective.BALANCED_LOADING and (
            problem.eta is None or not math.isfinite(problem.eta)
        ):
            raise ValueError("balanced loading requires finite eta")
        return OptimizationModel(self.objective, ordered, problem.eta)
