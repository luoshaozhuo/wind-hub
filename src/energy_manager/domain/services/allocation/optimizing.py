"""优化算法的目标/求解器编排与限时门禁。"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass

from energy_manager.domain.services.allocation.contracts import (
    AllocationProblem,
    AllocationSolution,
)
from energy_manager.domain.services.allocation.objective import OptimizationObjective
from energy_manager.domain.services.allocation.solver import OptimizationSolver


@dataclass(frozen=True, slots=True)
class OptimizingAlgorithm:
    """分离目标和求解器，拒绝超时及非最优的未验证结果。"""

    objective: OptimizationObjective
    solver: OptimizationSolver

    def solve(self, problem: AllocationProblem) -> AllocationSolution:
        if (
            problem.time_budget_s is None
            or not math.isfinite(problem.time_budget_s)
            or problem.time_budget_s <= 0
        ):
            raise ValueError("optimization requires finite time budget")
        started = time.monotonic()
        model = self.objective.build(problem)
        result = self.solver.solve(model, problem)
        if time.monotonic() - started > problem.time_budget_s:
            raise ValueError("optimizer exceeded time budget")
        if not result.optimal:
            raise ValueError("optimizer did not verify optimum")
        return AllocationSolution(
            result.values,
            result.feasible,
            result.residual,
            (result.limitation,) if result.limitation else (),
        )
