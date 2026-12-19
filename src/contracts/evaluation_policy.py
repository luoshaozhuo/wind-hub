"""Configuration 和 EE 共用的评价规则注册项及装配约束。"""

from math import isfinite

from contracts import energy_evaluator_config_pb2 as cfg

TRACKING_PARAMETERS = {
    "pre_ms",
    "observe_ms",
    "hold_ms",
    "stable_ms",
    "settling_ms",
    "tail_ms",
    "step_min",
    "hold_band",
    "noise_band",
    "settling_band",
    "wind_min",
    "wind_max",
    "ti_max",
    "trend_max",
}


def check_evaluation(basis: cfg.Basis, rule: cfg.Rule, task: cfg.EvaluationTask) -> None:
    """停用草稿可保留不完整选项。启用后禁止静默切换算法、信号或收费依据。"""
    opts = rule.options
    target = task.options
    if rule.algorithm_id not in {"tracking", "continuous"} or opts.algorithm_version != "1":
        raise ValueError("unsupported evaluation algorithm")
    if basis.HasField("effective_to_ms") and basis.effective_from_ms >= basis.effective_to_ms:
        raise ValueError("invalid evaluation period")
    devices = {b.device_id for b in target.signal_bindings}
    if not devices or (
        devices != set(target.target_ids) if target.target_scope == "device" else len(devices) != 1
    ):
        raise ValueError("ambiguous evaluation metering boundary")
    names = {p.name for p in opts.parameters}
    if len(names) != len(opts.parameters):
        raise ValueError("duplicate evaluation parameter")
    if rule.algorithm_id == "tracking":
        if (
            basis.options.category != "internal"
            or names != TRACKING_PARAMETERS
            or opts.HasField("pricing_strategy")
            or opts.HasField("settlement")
            or not opts.HasField("thresholds")
        ):
            raise ValueError("invalid tracking rule")
        required = {"target", "actual", "wind"}
    else:
        policy = opts.settlement
        if (
            not target.period_zone
            or not opts.HasField("settlement")
            or not {"upper_band", "lower_band", "integration_mode", "recovery_band"} <= names
            or policy.direction not in {"import", "export"}
            or policy.cycle not in {"day", "month", "contract"}
            or not 0 < policy.min_coverage <= 1
            or not policy.max_gap_ms
            or policy.boundary in {"", "target"}
            or (
                opts.HasField("pricing_strategy")
                and (
                    opts.pricing_strategy not in {"fixed", "energy", "tiered"}
                    or not policy.currency
                    or basis.options.category == "internal"
                )
            )
        ):
            raise ValueError("invalid continuous assessment")
        required = {"target", policy.boundary, *policy.evidence_roles}
    for device in devices:
        signals = [b for b in target.signal_bindings if b.device_id == device]
        roles = {b.role for b in signals}
        if (
            not required <= roles
            or (rule.algorithm_id == "tracking" and roles != required)
            or len(roles) != len(signals)
            or len({b.period_ms for b in signals}) != 1
            or len({b.business_point_id for b in signals}) != len(signals)
            or any(not b.period_ms or b.period_ms > b.max_gap_ms for b in signals)
        ):
            raise ValueError("invalid evaluation sampling")
    for name in ("entry_conditions", "thresholds", "exemptions"):
        if opts.HasField(name):
            _validate_tree(getattr(opts, name))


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
