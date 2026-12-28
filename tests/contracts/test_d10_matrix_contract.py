"""D10 acceptance matrix is complete, explicit and never silently skipped."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

pytestmark = pytest.mark.module
HERE = Path(__file__).resolve().parents[1] / "e2e"

E2E_COVERAGE = {
    "E2E-01": "test_scenario_matrix.py",
    "E2E-02": "test_scenario_matrix.py",
    "E2E-03": "test_scenario_matrix.py",
    "E2E-04": "test_scenario_matrix.py",
    "E2E-05": "test_scenario_matrix.py",
    "E2E-06": "test_scenario_matrix.py",
    "E2E-07": "test_full_chain_fault.py",
    "E2E-08": "test_runtime_reload.py",
    "E2E-09": "test_deployment_modes.py",
    "E2E-10": "test_capacity.py",
}
CONTROL_COVERAGE = {
    **{f"CTRL-{i:02d}": "test_control_matrix.py" for i in range(1, 7)},
    **{f"CTRL-{i:02d}": "test_control_safety.py" for i in range(7, 11)},
}


def _manifest() -> dict:
    return json.loads((HERE / "manifest.example.json").read_text(encoding="utf-8"))


def test_all_e2e_and_control_cases_have_real_test_entrypoints() -> None:
    assert len(E2E_COVERAGE) == 10
    assert len(CONTROL_COVERAGE) == 10
    manifest = _manifest()
    assert manifest["configuration"]["schema_version"] == "wind-hub"
    for name, path in E2E_COVERAGE.items():
        assert (HERE / path).is_file(), name
        if name <= "E2E-06":
            assert name in manifest["scenarios"]
    for name, path in CONTROL_COVERAGE.items():
        assert (HERE / path).is_file(), name
        assert name in (
            manifest["control_cases"] if name <= "CTRL-06" else manifest["control_safety"]
        )


def test_no_live_qualification_case_can_be_skipped_or_faked() -> None:
    for path in HERE.glob("test_*.py"):
        if path.name in {"test_reconcile_unit.py", "test_d10_matrix_contract.py"}:
            continue
        code = path.read_text(encoding="utf-8")
        assert "pytest.skip(" not in code, path
        assert "pytest.xfail(" not in code, path
        assert "fuser -k" not in code, path
        assert "docker rm -f" not in code, path
        assert "configuration_repository_pb2" not in code, path


def test_approved_faults_use_real_owner_isolation_and_current_contracts() -> None:
    manifest = _manifest()
    assert set(manifest["deployment_modes"]) == {"manual", "cli", "web"}
    modes = manifest["deployment_modes"]
    assert modes["cli"]["business_project"] == "windhub-d12-0123456789ab-cli"
    assert modes["cli"]["docker_host_env"] == modes["manual"]["docker_host_env"]
    assert manifest["deployment_modes"]["manual"]["business_project"].startswith("windhub-d12-")
    assert set(manifest["capacity"]) == {"30", "100", "300"}
    assert set(manifest["storage_levels"]) == {"RAW", "PROTOCOL", "BUSINESS"}
    assert set(manifest["storage_quality_cases"]) == {
        "BAD",
        "UNCERTAIN",
        "NOT_COLLECTED",
    }
    assert set(manifest["recovery"]["min_source_persisted_fraction"]) == {
        "nats",
        "kafka",
        "redis",
        "tdengine",
    }
    assert "run_id" in manifest and "source_sha" in manifest
    assert "first_party_image_id" in manifest and "vendor_image_id" in manifest
    assert "expected_config_hash" in manifest["configuration"]
    assert "password" not in manifest and "license_code" not in manifest


def test_control_matrix_requires_actual_agc_avc_and_frequency_phases() -> None:
    manifest = _manifest()
    actual = manifest["control_cases"]
    expected = {
        "CTRL-01": {"p_positive", "p_zero", "q_negative", "limit"},
        "CTRL-02": {"start_stop", "mode_change", "rate_limit", "inertia_setting"},
        "CTRL-03": {"nominal_agc", "unreachable_target", "disabled_unit"},
        "CTRL-04": {"q_positive", "q_negative", "voltage_mode"},
        "CTRL-05": {
            "deadband",
            "low_frequency",
            "high_frequency",
            "boundary",
            "recovery",
        },
        "CTRL-06": {"rising_rocof", "falling_rocof", "threshold", "recovery"},
    }
    assert set(actual) == set(expected)
    for name, kinds in expected.items():
        phases = actual[name]["phases"]
        assert {phase["phase_kind"] for phase in phases} >= kinds, name
        assert len(phases) >= len(kinds)
    for name in ("CTRL-03", "CTRL-04"):
        assert all(
            len({m["dcems_device_id"] for m in phase["measurements"]}) >= 10
            for phase in actual[name]["phases"]
        )
