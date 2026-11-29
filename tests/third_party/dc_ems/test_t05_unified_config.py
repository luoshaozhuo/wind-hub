"""T05-B isolated configuration and seed contracts, without starting any service."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from tests.third_party.dc_ems.prepare_seed import load_mapping
from tests.third_party.dc_ems.prepare_t04_dcems_seed import MAPPING, SOURCE
from tests.third_party.dc_ems.prepare_t05_dcems_seed import audit_mode, build_t05_seed
from tests.third_party.dc_ems.prepare_t05_unified import _read, prepare

pytestmark = pytest.mark.unit


@pytest.fixture(scope="module")
def isolated_root(tmp_path_factory: pytest.TempPathFactory) -> Path:
    directory = tmp_path_factory.mktemp("t05-config") / "dcems-t05"
    prepare(directory)
    return directory


def test_ten_physical_models_and_full_gateway_mapping(isolated_root: Path) -> None:
    config = isolated_root / "configs"
    instance = _read(config / "instances" / "device_dcems-source_v1.0.0.yaml")
    expected = {f"WTG{index:02d}" for index in range(1, 11)}
    assert set(instance["devices"]) == expected
    assert all(
        item["model"] == {"id": "wtg_sim_physical", "version": "1.2.0"}
        for item in instance["devices"].values()
    )
    scenario = _read(config / "instances" / "scenarios_dcems-smoke_v1.0.0.yaml")["scenarios"][0]
    assert scenario["scenario_id"] == "t05-unified-ten"
    assert {d["device_id"] for d in scenario["devices"]} == expected
    assert all(d["controller_mode"] == "local" for d in scenario["devices"])
    assert len({d["weather_ref"] for d in scenario["devices"]}) == 10
    assert len(scenario["gateways"]) == 10
    assert len({g["device_id"] for g in scenario["gateways"]}) == 10
    mappings = [g["variable_mapping"] for g in scenario["gateways"]]
    assert all(mapping == mappings[0] for mapping in mappings)


def test_ten_gateways_and_commander_targets(isolated_root: Path) -> None:
    root = isolated_root / "configs"
    expected = {f"WTG{index:02d}" for index in range(1, 11)}
    source = _read(root / "services" / "service_gateway-dcems-source_v1.0.0.yaml")
    target = _read(root / "services" / "service_gateway-dcems-target_v1.0.0.yaml")
    assert {server["device_id"] for server in source["servers"]} == expected
    assert {server["device_id"] for server in target["servers"]} == expected
    assert all(server["control"]["enabled"] for server in source["servers"])
    assert all(server["control"]["enabled"] for server in target["servers"])
    assert all(
        server["control"]["simulation"]["scenario_id"] == "t05-unified-ten"
        for server in source["servers"]
    )
    assert all(
        {mapping["target_point_id"] for mapping in server["control"]["mappings"]}
        == {"active_power_setpoint", "reactive_power_setpoint"}
        for server in target["servers"]
    )
    commander = _read(root / "services" / "service_commander-dcems-t05_v1.0.0.yaml")
    assert set(commander["simulation_targets"]) == expected
    assert all(
        target["gateway_id"] == f"dcems-source-{index:02d}"
        for index, target in enumerate(commander["simulation_targets"].values(), start=1)
    )
    assert (
        _read(root / "deployments" / "deployment_dcems-t05_v1.0.0.yaml")["deployment_id"]
        == "dcems-t05"
    )


def test_ten_deliveries_are_physical_and_typed(isolated_root: Path) -> None:
    path = isolated_root / "configs" / "instances" / "deliveries_dcems-measurement_v1.0.0.yaml"
    deliveries = _read(path)["deliveries"]
    assert len(deliveries) == 10
    for index in range(1, 11):
        item = deliveries[f"dcems_wtg{index:02d}"]
        assert item["source"]["devices"] == [f"WTG{index:02d}"]
        mappings = item["target_mappings"]
        assert len(mappings) == 9
        assert set(item["source"]["points"]) == {mapping["source_point_id"] for mapping in mappings}
        faults = [m for m in mappings if m["source_point_id"] == "fault_status"]
        assert len(faults) == 1
        assert faults[0]["conversion"] == "int01_to_bool"


@pytest.mark.parametrize("mode", ["agc", "avc", "pfr"])
def test_t05_seed_isolated_single_mode(mode: str) -> None:
    original: dict[str, Any] = json.loads(SOURCE.read_text(encoding="utf-8"))
    seed = build_t05_seed(original, load_mapping(MAPPING), "host.docker.internal", 15321, mode=mode)
    record = audit_mode(seed, mode)
    assert record["status"] == "PREREQUISITES_PRESENT", record["issues"]
    assert record["execution_verified"] is False
    assert len(seed["devices"]) == 12
    values = {row["varPath"]: row["val"] for row in seed["emsConfig"]}
    assert values["dispatchTypeAct"] == "0"
    assert values["dispatchTypeReAct"] == "0"
    assert values["fCtrlActPower"] == "900"
    assert values["fCtrlReaPower"] == "200"
    assert values["bFreCtrlEnableFlag"] == ("true" if mode == "pfr" else "false")
    # Thin deadband must admit a 900 kW FACTORY target (vendor default 1000 kW).
    assert values["iCtrlPowerRangePoint"] == "1"
    assert values["fCtrlPowerRange"] == "1.02"
    # Physical 0/1 running_status → OEM emsWorkMode 32 via DCEMS edgeaddrset coe.
    work_mode = [row for row in seed["edgeaddrset"] if row.get("varPath") == "emsWorkMode"]
    assert len(work_mode) == 1
    assert work_mode[0]["coe"] == 32
    # Sample machine would pin emsRun=4 → capacity and break plant total 900 kW.
    turbines = [d for d in seed["devices"] if str(d.get("deviceType")) == "0"]
    assert len(turbines) == 10
    assert all(d.get("isSample") is False for d in turbines)
    # Thin-up needs blade1 - minBlade > 0.01; delivery maps both from pitch_angle_1.
    min_blade = [row for row in seed["edgeaddrset"] if row.get("varPath") == "emsMinBladeAngle"]
    assert len(min_blade) == 1
    assert min_blade[0]["plus"] == -0.5
    # Reactive thin deadband + slope allocator (actual Q is ~0 on a cold plant).
    assert values["iCtrlReaPowerRangePoint"] == "1"
    assert values["fCtrlReaPowerRange"] == "1.02"
    assert values["iCtrlReaLogicPoint"] == "1"
    assert audit_mode(seed, "avc" if mode == "agc" else "agc")["status"] == "BLOCKED"


def test_invalid_mode_never_enables_controller() -> None:
    original: dict[str, Any] = json.loads(SOURCE.read_text(encoding="utf-8"))
    with pytest.raises(ValueError, match="agc, avc or pfr"):
        build_t05_seed(original, load_mapping(MAPPING), "127.0.0.1", 15321, mode="invalid")
