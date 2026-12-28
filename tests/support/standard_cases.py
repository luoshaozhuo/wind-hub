"""按现场能力和实际测点绑定标准输入。只用于隔离场景。"""

import csv
import hashlib
import json
import math
from copy import deepcopy
from pathlib import Path
from typing import Any

Row = dict[str, Any]


def _number(value: object) -> float:
    if type(value) not in (int, float) or not math.isfinite(float(value)):
        raise ValueError("BLOCKED: finite numeric parameter required")
    return float(value)


def _require(condition: bool) -> None:
    if not condition:
        raise ValueError("BLOCKED: invalid standard case binding")


def _check(row: Row) -> None:
    encoded = json.dumps(row, allow_nan=False)
    _require(
        not any(mark in encoded for mark in ("REPLACE_", "REAL_DEVICE", "REAL_POINT", "WHERE ..."))
    )


def record_case(path: Path, row: Row) -> None:
    raw = json.dumps(row, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    path.write_text(hashlib.sha256(raw).hexdigest() + "\n", encoding="ascii")


def control(case_id: str, raw: Row) -> Row:
    """共用测点和各阶段覆盖值分开。设备、控制点、响应判据均须来自本轮配置。"""
    case = deepcopy(raw)
    _check(case)
    _require(case["id"] == case_id and case.get("qualification_mode", "FORMAL") == "FORMAL")
    binding = case["standard"]
    stages = {phase["phase_kind"]: phase for phase in case["phases"]}
    _require(len(stages) == len(case["phases"]))
    grid = case_id in ("CTRL-05", "CTRL-06")
    if grid:
        f = _number(case["nominal_hz"])
        if case_id == "CTRL-05":
            band = _number(case["deadband_hz"])
            _require(0 < band < f / 4)
            values = {
                "deadband": f,
                "low_frequency": f - 4 * band,
                "high_frequency": f + 4 * band,
                "boundary": f + band,
                "recovery": f,
            }
        else:
            _require(_number(binding["step_s"]) > 0 and _number(case["threshold_hz_s"]) > 0)
            step = _number(binding["step_s"]) * _number(case["threshold_hz_s"])
            _require(0 < step < f / 8)
            values = {
                "rising_rocof": f + 8 * step,
                "falling_rocof": f - 8 * step,
                "threshold": f - 7 * step,
                "recovery": f,
            }
        _require(
            binding["grid_device"]
            and binding["grid_point"] in ("grid_frequency_input", "sim_grid_frequency_input")
        )
    else:
        order = {
            "CTRL-02": ("start_stop", "mode_change", "rate_limit", "inertia_setting"),
            "CTRL-03": ("nominal_agc", "unreachable_target", "disabled_unit"),
            "CTRL-04": ("q_positive", "q_negative", "voltage_mode"),
        }[case_id]
        values = {name: _number(stages[name]["control_value"]) for name in order}
        if case_id == "CTRL-03":
            _require(
                0
                <= values["nominal_agc"]
                <= _number(binding["available_power"])
                < values["unreachable_target"]
            )
        if case_id == "CTRL-04":
            _require(values["q_negative"] < 0 < values["q_positive"] and values["voltage_mode"] > 0)
    _require(set(stages) == set(values))
    phases = []
    for index, (kind, value) in enumerate(values.items()):
        phase = stages[kind]
        low, high = map(_number, phase["input_bounds"])
        _require(low <= value <= high and phase["dcems_device_id"] and phase["control_point"])
        _require(_number(phase["feedback_timeout_s"]) > 0 and bool(phase["measurements"]))
        _require((phase["expected_direction"] == "BASELINE") == (index == 0))
        for m in phase["measurements"]:
            _require(
                all(
                    m[k]
                    for k in (
                        "sql",
                        "dcems_device_id",
                        "dcems_point_id",
                        "source_device_id",
                        "source_point_id",
                    )
                )
            )
            _require(
                _number(m["lower"]) <= _number(m["upper"])
                and type(m["min_samples"]) is int
                and m["min_samples"] > 0
            )
        if case_id in ("CTRL-03", "CTRL-04"):
            a, b = map(_number, phase["total_bounds"])
            _require(a <= b)
        if kind == "disabled_unit":
            _require(
                binding["disabled_device"] in {m["dcems_device_id"] for m in phase["measurements"]}
            )
        phase.update(
            source="dg_disturbance" if grid else "dcems_web", control_value=value, input_updates=[]
        )
        if grid:
            phase["input_updates"] = [
                {
                    "device_id": binding["grid_device"],
                    "point_id": binding["grid_point"],
                    "value": value,
                }
            ]
        phases.append(phase)
    case["phases"] = phases
    return case


def scenarios(case_id: str, raw: Row) -> list[Row]:
    """每个返回项单独启动，steps 在同一代内按顺序执行。"""
    case = deepcopy(raw)
    _check(case)
    spec = case["standard"]
    device = case["source"]["device_id"]
    _require(bool(device and case["source"]["point_id"] and case["scenario_id"]))
    if case_id == "E2E-05":
        replay = spec["csv_scenario_id"]
        _require(type(spec["seed"]) is int and replay and replay != case["scenario_id"])
        path = Path(spec["csv_path"])
        _require(path.is_file() and not path.is_symlink() and path.stat().st_size > 0)
        with path.open("rb") as stream:
            _require(hashlib.file_digest(stream, "sha256").hexdigest() == spec["csv_sha256"])
        with path.open(encoding="utf-8", newline="") as stream:
            rows = csv.DictReader(stream)
            _require(
                rows.fieldnames
                == ["device_id", "point_id", "source_timestamp", "value", "quality", "record_id"]
            )
            _require(
                any(
                    row["device_id"] == device
                    and row["point_id"] == case["source"]["point_id"]
                    and row["record_id"]
                    for row in rows
                )
            )
        return [dict(case, scenario_id=name, steps=[[]]) for name in (case["scenario_id"], replay)]
    if case_id == "E2E-02":
        _require(spec["kind"] == "pv")
        keys = ("irradiance_input", "ambient_temperature_input")
        sequence = [(400.0, 20.0), (800.0, 20.0), (800.0, 35.0)]
    else:
        _require(
            case_id == "E2E-03"
            and spec["kind"] == "bess"
            and spec["control_strategy"] == "power_demand"
        )
        p = _number(spec["pcs_rated_active_power_w"]) / 4
        q = _number(spec["pcs_rated_apparent_power_va"]) / 4
        _require(
            0 < p <= q and _number(spec["soc_low_pct"]) < 40 < 60 < _number(spec["soc_high_pct"])
        )
        keys = ("soc_target", "active_power_setpoint", "reactive_power_setpoint")
        sequence = [(60.0, -p, q), (40.0, p, -q)]
    points = [spec["points"][k] for k in keys]
    _require(all(points) and len(set(points)) == len(keys))
    steps = []
    for values in sequence:
        updates = []
        for key, point, value in zip(keys, points, values, strict=True):
            lo, hi = map(_number, spec["limits"][key])
            _require(lo <= value <= hi)
            updates.append({"device_id": device, "point_id": point, "value": value})
        steps.append(updates)
    case["steps"] = steps
    return [case]


def verify_inputs(
    stub: Any, generation: str, updates: list[Row], metadata: tuple[tuple[str, str], ...]
) -> None:
    """写前按本次 DG 代次逐页检查全部输入，防止部分执行。"""
    from contracts import data_generator_pb2 as dg

    for device in sorted({row["device_id"] for row in updates}):
        points = {}
        cursor = ""
        tokens = set()
        version = ""
        for _ in range(100):
            page = stub.ListVariables(
                dg.ListVariablesRequest(
                    generation_id=generation, device_id=device, page_size=500, page_token=cursor
                ),
                metadata=metadata,
                timeout=10,
            )
            version = version or page.point_table_version
            _require(
                version
                and page.point_table_version == version
                and page.generation_state == "RUNNING"
            )
            for item in page.variables:
                _require(item.point_id and item.point_id not in points)
                points[item.point_id] = item
            cursor = page.next_page_token
            if not cursor:
                break
            _require(cursor not in tokens)
            tokens.add(cursor)
        else:
            raise ValueError("BLOCKED: incomplete DG variable list")
        for update in updates:
            if update["device_id"] != device:
                continue
            point = points.get(update["point_id"])
            _require(point is not None and point.writable and point.role == "INPUT")
            value = _number(update["value"])
            if point.HasField("minimum"):
                _require(point.minimum <= value)
            if point.HasField("maximum"):
                _require(value <= point.maximum)
