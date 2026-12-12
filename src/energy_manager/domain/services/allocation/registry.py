"""显式策略注册与冻结算法装配。"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType

from energy_manager.domain.services.allocation.contracts import AllocationAlgorithm
from energy_manager.domain.services.allocation.non_optimizing import (
    NonOptimizingAlgorithm,
)
from energy_manager.domain.services.allocation.objective import ConfiguredObjective
from energy_manager.domain.services.allocation.optimizing import OptimizingAlgorithm
from energy_manager.domain.services.allocation.solver import ContinuousPowerSolver
from energy_manager.domain.services.optimization import Objective
from energy_manager.domain.services.power_allocation import AllocationStrategy

AlgorithmId = AllocationStrategy | Objective


class AllocationRegistry:
    """封闭的、显式注入的算法映射；无反射和运行时插件加载。"""

    def __init__(self, algorithms: Mapping[AlgorithmId, AllocationAlgorithm]):
        self._algorithms = MappingProxyType(dict(algorithms))

    def resolve(self, identifier: AlgorithmId) -> AllocationAlgorithm:
        if not isinstance(identifier, AllocationStrategy | Objective):
            raise ValueError("allocation identifier must be a validated enum")
        try:
            return self._algorithms[identifier]
        except (KeyError, TypeError) as exc:
            raise ValueError("unregistered allocation algorithm") from exc


def default_allocation_registry() -> AllocationRegistry:
    """使用正式设计允许的非优化策略和三个基础优化目标。"""
    solver = ContinuousPowerSolver()
    algorithms: dict[AlgorithmId, AllocationAlgorithm] = {
        strategy: NonOptimizingAlgorithm(strategy) for strategy in AllocationStrategy
    }
    algorithms.update(
        {
            objective: OptimizingAlgorithm(ConfiguredObjective(objective), solver)
            for objective in Objective
        }
    )
    return AllocationRegistry(algorithms)
