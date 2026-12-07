"""受限功率分配算法注册、优化建模与统一候选校核。

Planner 负责设备筛选和共同能力证明；算法只计算单通道候选。
不允许未知算法、数值失败或后验越界的候选进入待提交队列。
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping, Protocol

from energy_manager.domain.services.optimization import (
    Objective,
    OptimizationResult,
    optimize_power,
)
from energy_manager.domain.services.power_allocation import (
    AllocationStrategy,
    AllocationUnit,
    WeightBasis,
    allocate_power,
)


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


AlgorithmId = AllocationStrategy | Objective


class AllocationRegistry:
    """封闭的、显式注入的算法映射；无反射和运行时插件加载。"""

    def __init__(self, algorithms: Mapping[AlgorithmId, AllocationAlgorithm]):
        self._algorithms = MappingProxyType(dict(algorithms))

    def resolve(self, identifier: AlgorithmId) -> AllocationAlgorithm:
        if not isinstance(identifier, (AllocationStrategy, Objective)):
            raise ValueError("allocation identifier must be a validated enum")
        try:
            return self._algorithms[identifier]
        except (KeyError, TypeError) as exc:
            raise ValueError("unregistered allocation algorithm") from exc


def default_allocation_registry() -> AllocationRegistry:
    """使用正式设计允许的非优化策略和三个基础优化目标。"""
    solver = ContinuousPowerSolver()
    algorithms: dict[AlgorithmId, AllocationAlgorithm] = {
        strategy: NonOptimizingAlgorithm(strategy)
        for strategy in AllocationStrategy
    }
    algorithms.update({
        objective: OptimizingAlgorithm(ConfiguredObjective(objective), solver)
        for objective in Objective
    })
    return AllocationRegistry(algorithms)


def validate_allocation(
    problem: AllocationProblem, candidate: AllocationSolution
) -> None:
    """校核算法候选的全部单通道硬约束及功率守恒。"""
    if not all(math.isfinite(v) for v in (
        problem.requested, problem.fixed_contribution,
        problem.tolerance, candidate.feasible, candidate.unmet,
    )) or problem.tolerance <= 0:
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
        minimum = problem.fixed_contribution + math.fsum(
            unit.bounds()[0] for unit in problem.units
        )
        maximum = problem.fixed_contribution + math.fsum(
            unit.bounds()[1] for unit in problem.units
        )
        expected = min(max(problem.requested, minimum), maximum)
        if abs(total - expected) > tolerance:
            raise ValueError("allocation result not nearest feasible total")
