"""门禁编排只验证实际事件和拒绝路径，不产生正式签发记录。"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from scripts import ci_gate, gate_run
from tests.support import qualification_prepare as prep
from tests.support.qualification_preflight import _dynamic_issues
from tests.support.qualification_vendor import project_scope

pytestmark = [pytest.mark.unit, pytest.mark.functional]


def test_planning_scope(tmp_path: Path) -> None:
    nodes = {k: ["tests/test_probe.py::test_unit"] for k in gate_run.KEYS}
    data = {
        "nodes": nodes,
        "SOURCE_SHA": "diagnostic",
        "author": "a",
        "reviewer": "b",
        "runner": "c",
    }
    plan = gate_run.make_plan(tmp_path, "diagnostic", data)
    assert len(plan["runs"]) == 29 and not list(tmp_path.iterdir())
    with pytest.raises(ValueError):
        gate_run.make_plan(tmp_path, "other", data)
    with pytest.raises(ValueError):
        gate_run.make_plan(tmp_path, "diagnostic", {**data, "reviewer": " A "})
    nodes.pop("deployment.engine")
    with pytest.raises(ValueError):
        gate_run.make_plan(tmp_path, "diagnostic", data)


def test_ledger_events(tmp_path: Path) -> None:
    suite = tmp_path / "tests"
    suite.mkdir()
    ledger = tmp_path / "nodes"
    env = {k: v for k, v in os.environ.items() if not k.startswith(("WIND_GATE_", "PYTEST_"))}
    env.update(
        WIND_GATE_NODES=str(ledger),
        WIND_GATE_SOURCE="diagnostic",
        PYTHONPATH=str(ci_gate.REPO_ROOT),
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
    )
    (suite / "test_probe.py").write_text(
        "def test_only(request):\n"
        "    request.node.user_properties.append(('control_qualification','MEASURED'))\n"
        "def test_other():\n    assert True\n"
    )
    cmd = [sys.executable, "-m", "pytest", "-p", "scripts.gate_nodes", "tests"]
    for args in (["--collect-only", "-q"], ["-k", "only", "--junitxml", "probe.xml"]):
        subprocess.run(cmd + args, cwd=tmp_path, env=env, check=True, timeout=30)
    assert ci_gate.verdict_from_junit(tmp_path / "probe.xml")[0] == "BLOCKED"
    assert not gate_run.finish(tmp_path, "diagnostic", {})
    assert json.loads((tmp_path / "technical.json").read_bytes())["counts"] == {
        "BLOCKED": 1,
        "NOT_RUN": 1,
    }


def test_vendor_projects(tmp_path: Path) -> None:
    variables = prep.prepare_vendor(tmp_path)
    subnets = set()
    ports = set()
    for (suite, profile), size in zip(prep.PROFILES, [3, 3, 11, 1], strict=True):
        scope, subnet = project_scope(suite, profile)
        project = variables[f"WIND_HUB_{suite.upper()}_{scope}VENDOR_PROJECT"]
        root = tmp_path / project
        assert len(json.loads((root / "data.json").read_bytes())["devices"]) == size
        spec = json.loads((root / "compose.json").read_bytes())
        assert spec["name"] == project and spec["networks"]["plant_control"]["internal"]
        assert spec["networks"]["plant_control"]["ipam"]["config"] == [{"subnet": subnet + ".0/24"}]
        subnets.add(subnet)
        port = spec["services"]["dc-ems-server"]["ports"][0]
        assert port.startswith("127.0.0.1:")
        ports.add(port)
    assert len(ports) == len(subnets) == 4


def test_limit_checks(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    key = "WIND_HUB_D12_FLEET_LIMITS"
    file = tmp_path / "test.json"
    monkeypatch.setenv(key, str(file))
    assert _dynamic_issues("WIND_HUB_D12", "capacity")
    values: dict[str, float] = {"max_cpu_percent": 1, "max_rss_mib": 1}
    resources = dict.fromkeys(prep.FLEET, values)
    data = {
        "capacity": {"30": resources, "100": resources},
        "soak": {"30": dict.fromkeys(prep.SOAK, values)},
        "min_persisted_fraction": 1,
        "max_partition_lag": 0,
    }
    file.write_text(json.dumps(data))
    assert not _dynamic_issues("WIND_HUB_D12", "soak")
    values["max_rss_mib"] = float("inf")
    file.write_text(json.dumps(data))
    assert _dynamic_issues("WIND_HUB_D12", "capacity")


def test_bound_cases(tmp_path: Path) -> None:
    from tests.contracts.test_standard_cases import _binding
    from tests.e2e.test_control_matrix import REQUIRED_PHASE_KINDS

    controls = {key: _binding(key) for key in REQUIRED_PHASE_KINDS if key != "CTRL-01"}
    controls["CTRL-01"] = {
        "id": "CTRL-01",
        "phases": [
            {"phase_kind": kind, "control_point": "ctrlActPow"}
            for kind in REQUIRED_PHASE_KINDS["CTRL-01"]
        ],
    }
    assert len(prep.expand("control_cases", controls)) == 6
    controls["CTRL-06"]["qualification_mode"] = "MEASURED"
    with pytest.raises(ValueError):
        prep.expand("control_cases", controls)
    source = {"device_id": "sim", "point_id": "output"}
    cases = {
        f"E2E-{i:02}": {
            "source": source,
            "scenario_id": "test",
            "endpoints": {"storage": source},
            "input_updates": [{**source, "value": 1}],
        }
        for i in range(1, 7)
    }
    for key, kind, points in (
        ("E2E-02", "pv", ["irradiance_input", "ambient_temperature_input"]),
        ("E2E-03", "bess", ["soc_target", "active_power_setpoint", "reactive_power_setpoint"]),
    ):
        cases[key]["standard"] = {
            "kind": kind,
            "points": {p: p for p in points},
            "limits": {p: [-2000, 2000] for p in points},
            "control_strategy": "power_demand",
            "pcs_rated_active_power_w": 4000,
            "pcs_rated_apparent_power_va": 5000,
            "soc_low_pct": 10,
            "soc_high_pct": 90,
        }
    csv = tmp_path / "source.csv"
    csv.write_text(
        "device_id,point_id,source_timestamp,value,quality,record_id\n"
        "sim,output,2026-12-01T00:00:00Z,1,GOOD,1\n"
    )
    cases["E2E-05"]["standard"] = {
        "csv_scenario_id": "replay",
        "csv_path": str(csv),
        "seed": 0,
        "csv_sha256": ci_gate._digest(csv),
    }
    preview = prep.expand("scenarios", cases)
    assert len(preview) == 6 and len(preview["E2E-05"]) == 2
    assert len(preview["E2E-02"][0]["steps"]) == 3
    assert len(preview["E2E-03"][0]["steps"]) == 2
    from tests.e2e.test_deployment_modes import BUSINESS_SERVICES

    controls["CTRL-06"].pop("qualification_mode")
    run = "d12-abcdefghijkl"
    modes = {
        mode: {
            "business_project": f"windhub-{run}-{mode}",
            "configuration_project": "windhub-d12-config",
            "endpoints": {"dcems": {"compose_project": "windhub-d12-test"}},
            "containers": {k: mode + k for k in BUSINESS_SERVICES},
        }
        for mode in ("manual", "cli", "web")
    }
    bounds = {"max_cpu_percent": 1, "max_rss_mib": 1}
    point = {"point": "ctrlActPow", "value": 2}
    safety = {
        "CTRL-07": {
            "commands": [point, {**point, "value": 3}],
            "feedback": {"dcems_point_id": "emsPowAct"},
            "expected_lower": 1,
            "expected_upper": 3,
            "feedback_timeout_s": 2,
        },
        "CTRL-08": {
            **point,
            "vendor_register": 1,
            "outage_hold_seconds": 1,
            "stale_expiration_seconds": 1,
        },
        "CTRL-09": point,
    }
    limits = {
        "capacity": {n: dict.fromkeys(prep.FLEET, bounds) for n in ("30", "100")},
        "soak": {"30": dict.fromkeys(prep.SOAK, bounds)},
        "min_persisted_fraction": 1,
        "max_partition_lag": 0,
    }
    variables = prep.prepare_inputs(
        tmp_path,
        {
            "deployment_modes": {"isolated": True, "run_id": run, "deployment_modes": modes},
            "fleet_limits": limits,
            "scenarios": cases,
            "control_cases": controls,
            "control_safety": safety,
        },
    )
    with patch.dict(os.environ, variables):
        for profile in (
            "capacity",
            "soak",
            "scenario_matrix",
            "control_matrix",
            "control_safety",
            "deployment_modes",
        ):
            assert not _dynamic_issues("WIND_HUB_D12", profile)
        csv.write_text("changed")
        assert _dynamic_issues("WIND_HUB_D12", "scenario_matrix")
