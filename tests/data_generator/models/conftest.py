"""物理模型单元测试夹具：固定历史物理参数与天气场景的独立数据副本。

所需 YAML 位于 tests/fixtures/physical_models；只用于复现原有测试输入，
不参与生产 Configuration 加载与发行配置。测试不得依赖已退役的
configs/ 或 deploy/config_roots/sim-a 配置树。
"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import pytest
import yaml

from data_generator.application.model.weather import Weather

CONFIG_ROOT = Path(__file__).resolve().parents[2] / "fixtures" / "physical_models"
SCENARIO_PATH = CONFIG_ROOT / "instances" / "scenarios_sim_v1.0.4.yaml"
DEVICE_MODEL_DIR = CONFIG_ROOT / "templates" / "device_models"
POINT_TABLE_DIR = CONFIG_ROOT / "templates" / "point_tables"
UNITS_PATH = CONFIG_ROOT / "templates" / "units_standard_v1.2.0.yaml"

# 测试历史引用名 → 权威物理仿真设备型号模板（固定物理参数的唯一归属）。
PHYSICAL_MODEL_FILES = {
    "battery": "device_model_bess_sim_physical_v1.2.0.yaml",
    "solar": "device_model_pv_sim_physical_v1.2.0.yaml",
    "turbine": "device_model_wtg_sim_physical_v1.2.0.yaml",
    "grid": "device_model_grid_sim_physical_v1.2.0.yaml",
    "plant": "device_model_plant_controller_sim_physical_v1.2.0.yaml",
}

# 出厂场景五台设备 → 共享 Modbus 点表文件（ppc 点表模板名为 plant_controller）。
DEVICE_TABLES = {
    "WTG_SIM01": "point_table_modbus_wtg_sim_v1.2.0.yaml",
    "PV_SIM01": "point_table_modbus_pv_sim_v1.2.0.yaml",
    "BESS_SIM01": "point_table_modbus_bess_sim_v1.2.0.yaml",
    "GRID_SIM01": "point_table_modbus_grid_sim_v1.2.0.yaml",
    "PPC_SIM01": "point_table_modbus_plant_controller_sim_v1.2.0.yaml",
}


@pytest.fixture(scope="session")
def scenario_document() -> dict[str, Any]:
    with SCENARIO_PATH.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


@pytest.fixture(scope="session")
def scenario(scenario_document: dict[str, Any]) -> dict[str, Any]:
    return scenario_document["scenarios"][0]


@pytest.fixture(scope="session")
def model_defs() -> dict[str, dict[str, Any]]:
    definitions: dict[str, dict[str, Any]] = {}
    for ref, filename in PHYSICAL_MODEL_FILES.items():
        with (DEVICE_MODEL_DIR / filename).open(encoding="utf-8") as handle:
            document = yaml.safe_load(handle)
        definitions[ref] = document["simulation"]
    return definitions


@pytest.fixture
def make_params(model_defs: dict[str, dict[str, Any]]):
    def _factory(model_ref: str) -> dict[str, Any]:
        """返回深拷贝，允许测试变异参数而不污染其他用例。"""
        return copy.deepcopy(model_defs[model_ref]["parameters"])

    return _factory


@pytest.fixture
def make_weather_config(scenario: dict[str, Any]):
    def _factory(ref: str = "site-a") -> dict[str, Any]:
        return copy.deepcopy(scenario["weather"][ref])

    return _factory


@pytest.fixture
def make_weather():
    def _factory(
        *,
        wind_speed: float = 10.0,
        wind_direction: float = 0.0,
        air_density: float = 1.225,
        irradiance: float = 800.0,
        ambient_temperature: float = 20.0,
    ) -> Weather:
        return Weather(
            wind_speed=wind_speed,
            wind_direction=wind_direction,
            air_density=air_density,
            irradiance=irradiance,
            ambient_temperature=ambient_temperature,
        )

    return _factory


@pytest.fixture(scope="session")
def device_tables() -> dict[str, str]:
    return dict(DEVICE_TABLES)


@pytest.fixture(scope="session")
def load_point_table():
    def _factory(filename: str) -> dict[str, dict[str, Any]]:
        with (POINT_TABLE_DIR / filename).open(encoding="utf-8") as handle:
            return yaml.safe_load(handle)["points"]

    return _factory


@pytest.fixture(scope="session")
def units_document():
    with UNITS_PATH.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)
