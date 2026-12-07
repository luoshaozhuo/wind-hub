"""连续优化问题求解器协议及基础 LP/QP 实现。"""

from __future__ import annotations

from typing import Protocol

from energy_manager.domain.services.allocation.contracts import AllocationProblem
from energy_manager.domain.services.allocation.objective import OptimizationModel
from energy_manager.domain.services.optimization import (
    OptimizationResult,
    optimize_power,
)


class OptimizationSolver(Protocol):
    """求解器只接收已经编译的模型。"""

    def solve(
        self, model: OptimizationModel, problem: AllocationProblem
    ) -> OptimizationResult:
        """返回可验证的连续可行结果。"""
        ...


class ContinuousPowerSolver:
    """已验证的连续 LP/QP 实现，具有确定迭代上限。"""

    def solve(
        self, model: OptimizationModel, problem: AllocationProblem
    ) -> OptimizationResult:
        return optimize_power(
            problem.requested,
            problem.units,
            fixed_contribution=problem.fixed_contribution,
            objective=model.objective,
            weights=model.weights,
            eta=model.eta,
            tolerance=problem.tolerance,
            iteration_limit=problem.iteration_limit,
        )
