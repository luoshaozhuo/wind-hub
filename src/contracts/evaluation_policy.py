"""将评价协议字段投影为不可变的配置事实，并检查条件树结构。"""

from math import isfinite
from typing import NamedTuple

from contracts import energy_evaluator_config_pb2 as cfg


class Signal(NamedTuple):
    device_id: str
    role: str
    period_ms: int
    max_gap_ms: int
    business_point_id: str


class EvaluationFields(NamedTuple):
    algorithm: str
    version: str
    start: int
    end: int | None
    category: str
    scope: str
    targets: tuple[str, ...]
    signals: tuple[Signal, ...]
    parameters: tuple[str, ...]
    pricing: str | None
    settlement: bool
    thresholds: bool
    zone: str
    direction: str
    cycle: str
    coverage: float
    gap: int
    boundary: str
    currency: str
    evidence: tuple[str, ...]


def evaluation_fields(
    basis: cfg.Basis, rule: cfg.Rule, task: cfg.EvaluationTask
) -> EvaluationFields:
    opts, target = rule.options, task.options
    policy = opts.settlement
    for name in ("entry_conditions", "thresholds", "exemptions"):
        if opts.HasField(name):
            _validate_tree(getattr(opts, name))
    return EvaluationFields(
        rule.algorithm_id,
        opts.algorithm_version,
        basis.effective_from_ms,
        basis.effective_to_ms if basis.HasField("effective_to_ms") else None,
        basis.options.category,
        target.target_scope,
        tuple(target.target_ids),
        tuple(
            Signal(b.device_id, b.role, b.period_ms, b.max_gap_ms, b.business_point_id)
            for b in target.signal_bindings
        ),
        tuple(p.name for p in opts.parameters),
        opts.pricing_strategy if opts.HasField("pricing_strategy") else None,
        opts.HasField("settlement"),
        opts.HasField("thresholds"),
        target.period_zone,
        policy.direction,
        policy.cycle,
        policy.min_coverage,
        policy.max_gap_ms,
        policy.boundary,
        policy.currency,
        tuple(policy.evidence_roles),
    )


def _validate_tree(root: cfg.Condition) -> None:
    stack = [(root, 1)]
    count = 0
    while stack:
        node, depth = stack.pop()
        if depth > 8:
            raise ValueError("condition depth exceeds limit")
        if node.HasField("group"):
            if not node.group.terms or node.group.mode not in {"ALL", "ANY"}:
                raise ValueError("invalid condition group")
            stack.extend((term, depth + 1) for term in node.group.terms)
            continue
        count += 1
        pred = node.predicate
        if (
            count > 64
            or not pred.variable.strip()
            or pred.comparison not in {"LE", "LT", "GT", "GE", "EQ", "NE"}
            or pred.threshold.WhichOneof("value") != "number"
            or not isfinite(pred.threshold.number)
        ):
            raise ValueError("invalid numeric condition")
