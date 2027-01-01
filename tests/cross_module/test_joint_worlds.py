"""串行联验供给与十机物理扰动回归。"""

import json
import sqlite3
from pathlib import Path

import pytest

from configuration_service.infrastructure.persistence.sqlite_repository import ConfigurationReader
from contracts import configuration_pb2 as pb
from core.application.runtime_config_model import ConfigSource
from data_generator.application.physical_engine import PhysicalEngine
from data_generator.application.settings import generator_settings
from data_generator.infrastructure.runtime_config import generator_plan, generator_shared_domain
from industrial_gateway.infrastructure.runtime_config import build_gateway_runtime
from tests.support.prepare_joint_worlds import prepare

pytestmark = [pytest.mark.cross_module, pytest.mark.functional]


@pytest.mark.parametrize("unit", [None, "var", "kvar"])
def test_ten_unit_worlds(tmp_path: Path, unit: str | None) -> None:
    output = tmp_path / "joint"
    prepare(output, reactive_unit=unit)
    with pytest.raises(FileExistsError):
        prepare(output)
    assert (
        len(
            {
                (output / name / "configuration.sqlite3").read_bytes()
                for name in ("int", "d12", "em")
            }
        )
        == 3
    )
    assert len(json.loads((output / "d12/data.json").read_text())["devices"]) == 10
    vendor = json.loads((output / "int/data.json").read_text())
    assert [item["port1"] for item in vendor["edgeServers"]] == [15021, 15022, 15023]
    assert [item["deviceId"] for item in vendor["devices"]] == ["d10001", "d10002", "d10003"]
    with sqlite3.connect(output / "em/configuration.sqlite3") as db:
        (control,) = db.execute(
            "SELECT control FROM task_gateway WHERE id='gateway-sim:gw-wtg-sim01'"
        ).fetchone()
        assert (
            json.loads(control)["simulation"]["scenario_id"]
            == "data-generator-sim:wind-plant-physical"
        )
    reader = ConfigurationReader(output / "d12/configuration.sqlite3")

    def read(
        kind: pb.ServiceType.ValueType, service: str
    ) -> ConfigSource[pb.ServiceRuntimeConfigResponse]:
        response = reader.get_runtime_config(kind, service)
        return ConfigSource(response.config_hash, response)

    g1 = build_gateway_runtime(read(pb.SERVICE_GATEWAY, "gateway-g1"))
    g2 = build_gateway_runtime(read(pb.SERVICE_GATEWAY, "gateway-g2"))
    for index in range(1, 11):
        front = g1.servers[f"gateway:control-g1:{index:03d}"]
        back = g2.servers[f"gateway:control-g2:{index:03d}"]
        assert front.settings.device_id == f"DCEMS_G1_CTRL{index:03d}"
        assert back.settings.device_id == f"WTG_CTRL{index:03d}"
        assert all(
            m.target_device_id == back.settings.device_id for m in front.settings.control.mappings
        )
        assert (
            len(front.variables) == 57
            and "sim_active_power_setpoint__wtg_sim" not in front.variables
        )
        assert front.settings.listen_port == 15020 + index
        assert back.settings.listen_port == 15399 + index
        assert {"ctrlActPow", "emsPowAct"} <= front.variables.keys()
        mapping = {item.variable_id: item for item in front.settings.control.mappings}
        assert mapping["ctrlActPow"].value_scale == 1000
        if unit is None:
            assert "ctrlReActPow" not in mapping
        else:
            assert {"ctrlReActPow", "emsPowReact"} <= front.variables.keys()
            assert mapping["ctrlReActPow"].value_scale == (1000 if unit == "kvar" else 1)
            assert mapping["ctrlReActPow"].target_point_id in {
                item.variable_id for item in back.settings.control.mappings
            }
    sources = read(pb.SERVICE_GATEWAY, "gateway-g1").config.gateway.inputs
    assert {f"gateway:control-g1:{i:03d}" for i in range(1, 11)} <= {s.server_id for s in sources}
    dg = read(pb.SERVICE_DATA_GENERATOR, "data-generator")
    plan = generator_plan(dg)
    scenarios = generator_settings(plan, generator_shared_domain(dg, plan)).scenarios
    turbines = {f"WTG_CTRL{i:03d}" for i in range(1, 11)}
    for name in ("control-10", "plant-10"):
        scenario = scenarios["data-generator:" + name]
        plant = name == "plant-10"
        assert set(scenario.devices) == turbines | {"GRID_SIM01"} | (
            {"PPC_SIM01"} if plant else set()
        )
        engine = PhysicalEngine(scenario)
        if plant:
            engine.set_inputs(
                "PPC_SIM01",
                {
                    "agc_enable": 1,
                    "agc_power_setpoint": 10000000,
                    "avc_enable": 1,
                    "avc_reactive_setpoint": 200000,
                    "ffr_enable": 1,
                },
            )
        previous = 50.0
        for index, hz in enumerate((50.0, 49.8, 50.2, 50.0)):
            engine.set_inputs("GRID_SIM01", {"grid_frequency_input": hz})
            data = engine.advance(0.1, index * 2 + 1)
            assert data["GRID_SIM01", "grid_frequency_2"] == hz
            assert data["GRID_SIM01", "frequency_rocof"] == pytest.approx((hz - previous) / 0.1)
            settled = engine.advance(0.1, index * 2 + 2)
            assert settled["GRID_SIM01", "frequency_rocof"] == 0
            if plant:
                response = settled["PPC_SIM01", "sim_ffr_power_command"]
                assert isinstance(response, float | int)
                if hz == 50:
                    assert response == 0
                else:
                    assert response * (50 - hz) > 0
            previous = hz
