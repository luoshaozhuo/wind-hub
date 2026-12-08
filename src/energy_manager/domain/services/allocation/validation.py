"""统一检验算法候选的设备可行域与功率守恒。"""

from __future__ import annotations

import math

from energy_manager.domain.services.allocation.contracts import (
    AllocationProblem,
    AllocationSolution,
)


def validate_allocation(problem: AllocationProblem, candidate: AllocationSolution) -> None:
    """校核算法候选的全部单通道硬约束及功率守恒。"""
    if (
        not all(
            math.isfinite(v)
            for v in (
                problem.requested,
                problem.fixed_contribution,
                problem.tolerance,
                candidate.feasible,
                candidate.unmet,
            )
        )
        or problem.tolerance <= 0
    ):
        raise ValueError("nonfinite allocation input or result")
    identifiers = {unit.device_id for unit in problem.units}
    if len(identifiers) != len(problem.units) or set(candidate.values) != identifiers:
        raise ValueError("allocation result device identities mismatch")
    verified: list[float] = []
    for unit in problem.units:
        value = candidate.values[unit.device_id]
        low, high = unit.bounds()
        if not math.isfinite(value) or not low <= value <= high:
            raise ValueError("allocation result violates device limits")
        verified.append(value)
    total = problem.fixed_contribution + math.fsum(verified)
    tolerance = problem.tolerance
    if (
        abs(candidate.feasible - total) > tolerance
        or abs(candidate.unmet - (problem.requested - total)) > tolerance
    ):
        raise ValueError("allocation result violates power balance")
    if problem.units:
        minimum = problem.fixed_contribution + math.fsum(unit.bounds()[0] for unit in problem.units)
        maximum = problem.fixed_contribution + math.fsum(unit.bounds()[1] for unit in problem.units)
        expected = min(max(problem.requested, minimum), maximum)
        if abs(total - expected) > tolerance:
            raise ValueError("allocation result not nearest feasible total")
