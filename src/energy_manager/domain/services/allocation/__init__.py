"""功率分配公开领域契约、算法实现、注册与统一验证。"""

from energy_manager.domain.services.allocation.contracts import (
    AllocationAlgorithm,
    AllocationProblem,
    AllocationSolution,
)
from energy_manager.domain.services.allocation.non_optimizing import (
    NonOptimizingAlgorithm,
)
from energy_manager.domain.services.allocation.objective import (
    ConfiguredObjective,
    OptimizationModel,
    OptimizationObjective,
)
from energy_manager.domain.services.allocation.optimizing import OptimizingAlgorithm
from energy_manager.domain.services.allocation.registry import (
    AllocationRegistry,
    default_allocation_registry,
)
from energy_manager.domain.services.allocation.solver import (
    ContinuousPowerSolver,
    OptimizationSolver,
)
from energy_manager.domain.services.allocation.validation import validate_allocation

__all__ = [
    "AllocationAlgorithm",
    "AllocationProblem",
    "AllocationRegistry",
    "AllocationSolution",
    "ConfiguredObjective",
    "ContinuousPowerSolver",
    "NonOptimizingAlgorithm",
    "OptimizationModel",
    "OptimizationObjective",
    "OptimizationSolver",
    "OptimizingAlgorithm",
    "default_allocation_registry",
    "validate_allocation",
]
