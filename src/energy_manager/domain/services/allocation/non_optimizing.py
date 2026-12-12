"""基础等量、比例与优先级连续分配适配。"""

from __future__ import annotations

from dataclasses import dataclass

from energy_manager.domain.services.allocation.contracts import (
    AllocationProblem,
    AllocationSolution,
)
from energy_manager.domain.services.power_allocation import AllocationStrategy, allocate_power


@dataclass(frozen=True, slots=True)
class NonOptimizingAlgorithm:
    """复用已验证的等量、比例、优先级有限区间算法。"""

    strategy: AllocationStrategy

    def solve(self, problem: AllocationProblem) -> AllocationSolution:
        result = allocate_power(
            problem.requested,
            problem.units,
            fixed_contribution=problem.fixed_contribution,
            strategy=self.strategy,
            weight_basis=problem.weight_basis,
            tolerance=problem.tolerance,
            redistribute_enabled=problem.redistribute_enabled,
            mixed_weights=problem.mixed_weights,
        )
        return AllocationSolution(
            result.setpoints,
            result.feasible,
            result.unmet,
            ("WEIGHT_FALLBACK",) if result.weight_fallback else (),
        )
