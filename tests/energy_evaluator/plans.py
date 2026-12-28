"""Storage 业务测量的评价规则和任务供给。"""

from contracts import energy_evaluator_config_pb2 as cfg

POINTS = {"target": ("target", "kW"), "actual": ("actual", "kW"), "wind": ("wind", "m/s")}


def setup_config() -> cfg.EnergyEvaluatorServiceConfig:
    c = cfg.EnergyEvaluatorServiceConfig(service_id="ee", farm_id="farm", enabled=True)
    c.options.queue_limit = 32
    c.sources.add(delivery_id="k")
    c.bases.add(id="b", farm_id="farm", version="v1").options.category = "internal"
    rule = c.rules.add(id="r", basis_id="b", algorithm_id="tracking")
    rule.options.algorithm_version = "1"
    params = {
        "pre_ms": 200,
        "observe_ms": 500,
        "hold_ms": 200,
        "stable_ms": 200,
        "settling_ms": 100,
        "tail_ms": 100,
        "step_min": 5,
        "hold_band": 1,
        "noise_band": 1,
        "settling_band": 2,
        "wind_min": 5,
        "wind_max": 15,
        "ti_max": 0.1,
        "trend_max": 0.1,
    }
    for k, v in params.items():
        unit = {"wind_min": "m/s", "wind_max": "m/s", "ti_max": "1", "trend_max": "m/s²"}.get(
            k, "ms" if k.endswith("_ms") else "kW"
        )
        rule.options.parameters.add(name=k, unit=unit, number=v)
    pred = rule.options.thresholds.predicate
    pred.variable = "settling_time_s"
    pred.comparison = "LE"
    pred.threshold.number = 0.2
    pred.threshold.unit = "s"
    # 两项独立考核使用不同条款，同一条款的重叠依据在发布时必须拒绝。
    rule.clause_id = "first"
    other = c.rules.add()
    other.CopyFrom(rule)
    other.id = "r2"
    other.clause_id = "second"
    for name in ("a", "b"):
        task = c.tasks.add(
            id=name,
            service_id="ee",
            rule_id="r" if name == "a" else "r2",
            enabled=True,
            start_on_boot=True,
            kafka_delivery_id="k",
        )
        task.options.target_scope = "device"
        task.options.target_ids.append("wtg_001")
        task.options.late_ms = 100
        for role, (_, unit) in POINTS.items():
            task.options.signal_bindings.add(
                role=role,
                device_id="wtg_001",
                business_point_id=role,
                unit=unit,
                period_ms=100,
                max_gap_ms=100,
            )
    return c
