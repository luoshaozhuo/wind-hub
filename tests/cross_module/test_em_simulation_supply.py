"""隔离库中的风机状态经实际 Modbus 编解码、业务投影及 EM 许可计算。无容器或网络。"""

import json
from pathlib import Path

import pytest

from configuration_service.infrastructure.persistence.sqlite_repository import ConfigurationReader
from contracts import configuration_pb2 as pb
from core.application.runtime_config_model import ConfigSource
from core.configuration.projection import bind_projection
from core.configuration.semantic_identity import point_table_identity
from data_generator.application.physical_engine import PhysicalEngine
from data_generator.application.settings import generator_settings
from data_generator.domain.services.inputs import validate_input, writable_inputs
from data_generator.infrastructure.runtime_config import generator_plan, generator_shared_domain
from energy_manager.application.services.device_state_updater import DeviceStateUpdater
from energy_manager.domain.entities.device import DeviceState
from energy_manager.domain.value_objects.device import Sample
from energy_manager.infrastructure.adapters.outbound.redis_state import RedisPoint
from energy_manager.infrastructure.config.runtime_config import prepare_runtime
from industrial_gateway.infrastructure.adapters.inbound.modbus.codec import (
    decode_registers,
    encode_registers,
)
from industrial_gateway.infrastructure.runtime_config import build_gateway_runtime
from tests.e2e.provision_energy_manager import provision

pytestmark = [pytest.mark.cross_module, pytest.mark.functional]


def test_simulated_wtg_permissions_follow_measured_state(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[2]
    plan = json.loads((root / "tests/e2e/energy_manager_plan.example.json").read_text())
    device = plan["device_id"]
    output = tmp_path / "simulation.db"
    provision(root / "deploy/windhub_configuration.sqlite3", output, plan)
    reader = ConfigurationReader(output)

    def read(
        kind: pb.ServiceType.ValueType, service: str
    ) -> ConfigSource[pb.ServiceRuntimeConfigResponse]:
        response = reader.get_runtime_config(kind, service)
        return ConfigSource(response.config_hash, response)

    em = prepare_runtime(read(pb.SERVICE_ENERGY_MANAGER, "energy-manager-main"))
    (definition,) = em.device_config.definitions
    dg = read(pb.SERVICE_DATA_GENERATOR, "data-generator")
    generator = generator_plan(dg)
    settings = generator_settings(generator, generator_shared_domain(dg, generator))
    (scenario,) = settings.scenarios.values()
    assert set(scenario.devices) == {device, "GRID_SIM01"}
    engine = PhysicalEngine(scenario)
    gateway = build_gateway_runtime(read(pb.SERVICE_GATEWAY, "gateway-g2"))
    targets = {(m.device_id, m.point_id): m.target for m in scenario.mappings}
    layouts = em.source.config.redis_layouts
    for kind, service in (
        (pb.SERVICE_COMMANDER, "commander-main"),
        (pb.SERVICE_COLLECTOR, "collector"),
    ):
        assert read(kind, service).config_hash == dg.config_hash == em.source.config_hash
    updater = DeviceStateUpdater()

    def advance(step: int, **inputs: int) -> DeviceState:
        specs = writable_inputs("wtg")
        engine.set_inputs(device, {k: validate_input(v, specs[k]) for k, v in inputs.items()})
        data = engine.advance(0.1, step)
        for binding in em.dto.point_bindings:
            if not binding.redis_key:
                continue
            prefix, farm, collector, source, point = binding.redis_key.split(":")
            assert (prefix, farm, collector) == ("windhub", em.dto.farm_id, "collector")
            ((delivery, device_config),) = [
                (d, v)
                for d in layouts
                for v in d.devices
                if v.device_id == source
                and d.collector_id == collector
                and any(col.point_name == point for col in d.point_table.points)
            ]
            assert delivery.data_level == "business"
            target = targets[source, point]
            server = gateway.servers[target.gateway_id]
            (register,) = [r for r in server.registers if r.point_id == target.variable_id]
            protocol = decode_registers(register, encode_registers(register, data[source, point]))
            table = delivery.point_table
            business = bind_projection(
                device_config, table, em.source.config_hash, point_table_identity(table)
            ).project(point, protocol)
            redis = RedisPoint(
                farm,
                binding.device_id,
                binding.point_role,
                binding.redis_key,
                binding.valid_for_s,
                binding.unit,
                binding.business_point_id,
            )
            value = redis.business_value(
                {
                    "data_level": "business",
                    "unit": business.unit,
                    "business_point_id": business.business_point_id,
                    "value": business.value,
                }
            )
            if binding.device_id:
                assert updater.ingest(
                    device, binding.point_role, Sample(value, step, "GOOD", binding.valid_for_s)
                )
            else:
                assert value == pytest.approx(
                    data["GRID_SIM01", "sim_active_power__grid_sim"] / 1000
                )
        return updater.build(definition, now=step)

    assert not advance(1, control_mode=1).controllable("p", 1)
    state = advance(2, remote_control_enabled=1)
    assert state.controllable("p", 2)
    assert not state.controllable("p", 8)
    assert not advance(3, maintenance_mode=1).controllable("p", 3)
    assert not advance(4, maintenance_mode=0, test_mode=1).controllable("p", 4)
    assert advance(5, test_mode=0).controllable("p", 5)
    engine.set_inputs("GRID_SIM01", {"grid_connected": 0})
    assert not advance(6).controllable("p", 6)
    engine.set_inputs("GRID_SIM01", {"grid_connected": 1})
    assert not advance(7, remote_control_enabled=0).controllable("p", 7)

    assert advance(8, remote_control_enabled=1).controllable("p", 8)
    engine.set_weather_inputs(engine.weather_refs[device], {"wind_speed_mean": 40.0})
    tripped = advance(9)
    assert tripped.signals["is_fault"].value is True
    assert not tripped.controllable("p", 9)
