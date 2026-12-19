"""将受限的配置树编译为比较操作，不向规则暴露数据路径。"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from math import isfinite

from jsonlogic import JSONLogicExpression
from jsonlogic.core import Operator
from jsonlogic.evaluation import evaluate
from jsonlogic.operators import operator_registry

from contracts.energy_evaluator_config_pb2 import Condition

_COMPARISONS = {"LE": "<=", "LT": "<", "GT": ">", "GE": ">=", "EQ": "==", "NE": "!="}
type Scalar = bool | str | float


@dataclass(frozen=True, slots=True)
class Variable:
    """算法登记的变量类型及标准单位。"""

    kind: str
    unit: str


@dataclass(frozen=True, slots=True)
class Comparison:
    """内部表达式只能读取当前叶节点已验证的值。"""

    name: str
    kind: str
    operator: Operator

    def test(self, values: Mapping[str, Scalar | None]) -> bool | None:
        """缺失、质量无效或类型错误均不参与布尔计算。"""
        value = values.get(self.name)
        if self.kind == "number":
            if isinstance(value, bool) or not isinstance(value, int | float) or not isfinite(value):
                return None
        elif type(value) is not (bool if self.kind == "flag" else str):
            return None
        return bool(evaluate(self.operator, {"value": value}, None, settings={"literal_casts": []}))


@dataclass(frozen=True, slots=True)
class Group:
    """展开全部叶节点保留解释，任一缺证使整组不可判。"""

    mode: str
    terms: tuple[Comparison | Group, ...]

    def test(
        self,
        values: Mapping[str, Scalar | None],
        leaves: list[tuple[str, bool | None]],
        failures: frozenset[str] = frozenset(),
    ) -> bool | None:
        results = []
        for term in self.terms:
            if isinstance(term, Comparison):
                result = False if term.name in failures else term.test(values)
                leaves.append((term.name, result))
            else:
                result = term.test(values, leaves, failures)
            results.append(result)
        if None in results:
            return None
        return all(results) if self.mode == "ALL" else any(results)


def compile_conditions(root: Condition, registry: Mapping[str, Variable]) -> Group:
    """只从登记项和强类型阈值生成表达式，禁止用户表达式和空组。"""

    leaves = 0

    def visit(node: Condition, depth: int = 1) -> Comparison | Group:
        nonlocal leaves
        if depth > 8:
            raise ValueError("条件深度超过 8 层")
        if node.HasField("group"):
            group = node.group
            if group.mode not in {"ALL", "ANY"} or not group.terms:
                raise ValueError("无效条件组")
            return Group(group.mode, tuple(visit(child, depth + 1) for child in group.terms))
        leaves += 1
        if leaves > 64:
            raise ValueError("条件叶节点超过 64 个")
        pred = node.predicate
        spec = registry.get(pred.variable)
        threshold = pred.threshold
        kind = threshold.WhichOneof("value")
        if (
            not spec
            or not kind
            or kind != spec.kind
            or spec.unit != threshold.unit
            or pred.comparison not in _COMPARISONS
        ):
            raise ValueError("条件变量、类型、单位或比较符无效")
        if (kind == "number" and not isfinite(threshold.number)) or (
            kind != "number" and pred.comparison not in {"EQ", "NE"}
        ):
            raise ValueError("阈值或比较方式无效")
        expression = JSONLogicExpression.from_json(
            {_COMPARISONS[pred.comparison]: [{"var": "/value"}, getattr(threshold, kind)]}
        )
        return Comparison(pred.variable, kind, expression.as_operator_tree(operator_registry))

    return Group("ALL", (visit(root),))
