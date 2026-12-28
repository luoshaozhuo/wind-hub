"""标准工况仅在能力及映射可核对时生成。"""

import hashlib

import pytest

from tests.e2e.test_control_matrix import REQUIRED_PHASE_KINDS, _response_limit, _validate_phases
from tests.support.standard_cases import control, record_case, scenarios

pytestmark = pytest.mark.module


def _binding(key):
    channels = [
        {
            "sql": "SELECT 1",
            "dcems_device_id": f"unit{i}",
            "dcems_point_id": "output",
            "source_device_id": f"src{i}",
            "source_point_id": "power",
            "lower": -500,
            "upper": 500,
            "min_samples": 5,
        }
        for i in range(10)
    ]
    defaults = {
        "input_bounds": [-2000, 2000],
        "dcems_device_id": "farm",
        "control_point": "test",
        "feedback_timeout_s": 10,
        "measurements": channels,
        "total_bounds": [-5000, 5000],
        "control_value": 1,
        "minimum_delta": 1,
        "expected_direction": "UP",
    }
    base = {
        "CTRL-02": "start_stop",
        "CTRL-03": "nominal_agc",
        "CTRL-04": "q_positive",
        "CTRL-05": "deadband",
        "CTRL-06": "rising_rocof",
    }[key]
    stages = {k: {"control_value": 1} for k in REQUIRED_PHASE_KINDS[key]}
    stages[base]["expected_direction"] = "BASELINE"
    for name, value in (("nominal_agc", 500), ("unreachable_target", 1000), ("q_negative", -100)):
        if name in stages:
            stages[name]["control_value"] = value
    if "recovery" in stages:
        stages["recovery"] = {"expected_direction": "RECOVER", "maximum_recovery_error": 1}
    return {
        "id": key,
        "phases": [{**defaults, **stage, "phase_kind": name} for name, stage in stages.items()],
        "nominal_hz": 50,
        "deadband_hz": 0.05,
        "threshold_hz_s": 0.5,
        "standard": {
            "step_s": 0.05,
            "grid_device": "grid",
            "grid_point": "grid_frequency_input",
            "disabled_device": "unit1",
            "available_power": 800,
        },
    }


@pytest.mark.parametrize("key", list(REQUIRED_PHASE_KINDS)[1:])
def test_standard_controls(key, tmp_path):
    raw = _binding(key)
    case = control(key, raw)
    _validate_phases(case)
    for phase in case["phases"][1:]:
        _response_limit(phase)
    if key == "CTRL-06":
        assert [p["input_updates"][0]["value"] for p in case["phases"]] == [
            50.2,
            49.8,
            49.825,
            50.0,
        ]
    record_case(tmp_path / "digest", case)
    assert len((tmp_path / "digest").read_text().strip()) == 64
    for phase in raw["phases"]:
        phase["input_bounds"] = [0, 0]
    with pytest.raises(ValueError):
        control(key, raw)


def test_reject_invalid_case():
    raw = _binding("CTRL-03")
    raw["standard"]["available_power"] = 1000
    with pytest.raises(ValueError):
        control("CTRL-03", raw)
    raw = _binding("CTRL-05")
    raw["qualification_mode"] = "MEASURED"
    with pytest.raises(ValueError):
        control("CTRL-05", raw)


@pytest.mark.parametrize(
    ("key", "kind", "points", "size"),
    [
        ("E2E-02", "pv", ("irradiance_input", "ambient_temperature_input"), 3),
        ("E2E-03", "bess", ("soc_target", "active_power_setpoint", "reactive_power_setpoint"), 2),
    ],
)
def test_equipment_steps(key, kind, points, size):
    spec = {
        "kind": kind,
        "control_strategy": "power_demand",
        "pcs_rated_active_power_w": 4000,
        "pcs_rated_apparent_power_va": 5000,
        "soc_low_pct": 10,
        "soc_high_pct": 90,
        "points": {p: p for p in points},
        "limits": {p: [-2000, 2000] for p in points},
    }
    raw = {
        "standard": spec,
        "source": {"device_id": "sim", "point_id": "output"},
        "scenario_id": "test",
    }
    steps = scenarios(key, raw)[0]["steps"]
    assert len(steps) == size
    assert (
        steps[0][1]["value"] < steps[1][1]["value"]
        if size == 2
        else steps[0][0]["value"] < steps[1][0]["value"]
    )
    spec["points"][points[0]] = points[1]
    with pytest.raises(ValueError):
        scenarios(key, raw)


def test_both_sources_and_csv_digest(tmp_path):
    path = tmp_path / "history.csv"
    path.write_bytes(
        b"device_id,point_id,source_timestamp,value,quality,record_id\nsim,output,2026-12-01T00:00:00Z,1,GOOD,1\n"
    )
    spec = {
        "csv_scenario_id": "replay",
        "csv_path": str(path),
        "seed": 0,
        "csv_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }
    raw = {
        "standard": spec,
        "source": {"device_id": "sim", "point_id": "output"},
        "scenario_id": "seeded",
    }
    assert [row["scenario_id"] for row in scenarios("E2E-05", raw)] == ["seeded", "replay"]
    path.write_bytes(b"changed")
    with pytest.raises(ValueError):
        scenarios("E2E-05", raw)


def test_live_variable_bounds_and_permissions():
    from unittest.mock import Mock

    from contracts import data_generator_pb2 as dg
    from tests.support.standard_cases import verify_inputs

    stub = Mock()
    page = dg.ListVariablesResponse(point_table_version="v", generation_state="RUNNING")
    point = page.variables.add(point_id="p", role="INPUT", writable=True, minimum=1, maximum=10)
    stub.ListVariables.return_value = page
    updates = [{"device_id": "pv", "point_id": "p", "value": 3.0}]
    verify_inputs(stub, "g", updates, ())
    for value in (0.0, 11.0, float("nan")):
        with pytest.raises(ValueError):
            verify_inputs(stub, "g", [{**updates[0], "value": value}], ())
    point.writable = False
    with pytest.raises(ValueError):
        verify_inputs(stub, "g", updates, ())
