"""Current six-service runtime registration and SQLite/Reload contract alignment."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.module

SERVICE_MODULES = {
    "collector": ("collector", "CollectorService", "SERVICE_COLLECTOR"),
    "commander": ("commander", "CommanderService", "SERVICE_COMMANDER"),
    "sink_service": ("sink", "SinkService", "SERVICE_SINK"),
    "storage_service": ("storage", "StorageService", "SERVICE_STORAGE"),
    "industrial_gateway": ("gateway", "IndustrialGatewayService", "SERVICE_GATEWAY"),
    "data_generator": ("data-generator", "DataGeneratorService", "SERVICE_DATA_GENERATOR"),
}


@pytest.mark.parametrize(("module", "identity"), SERVICE_MODULES.items())
def test_business_uses_current_configuration_and_registers_all_services(
    module: str, identity: tuple[str, str, str]
) -> None:
    role, service_rpc, config_type = identity
    path = ROOT / "src" / module / "main.py"
    assert path.is_file()
    body = path.read_text(encoding="utf-8")
    ast.parse(body, filename=str(path))
    assert "RuntimeBootstrap.from_environment()" in body
    assert "get_runtime_config(" in body and config_type in body
    for registration in (
        f"add_{service_rpc}Servicer_to_server(",
        "add_CommonServiceServicer_to_server(",
    ):
        assert registration in body, (role, registration)
    # 退役契约禁止回归：业务入口不得再注册独立 ServiceConfigControl。
    assert "add_ServiceConfigControlServicer_to_server(" not in body, role


def test_configuration_is_independent_owner_without_business_reload() -> None:
    path = ROOT / "src" / "configuration_service" / "main.py"
    body = path.read_text(encoding="utf-8")
    ast.parse(body, filename=str(path))
    assert "_initialize_database(" in body
    assert "ConfigurationRpcService(" in body
    assert "ConfigurationCommonService(" in body
    assert "add_ConfigurationServiceServicer_to_server(" in body
    assert "add_CommonServiceServicer_to_server(" in body
    assert "add_ServiceConfigControlServicer_to_server(" not in body


def test_single_oci_entrypoint_matches_compose_business_roles() -> None:
    import yaml

    compose = yaml.safe_load((ROOT / "deploy" / "compose.yaml").read_text(encoding="utf-8"))
    assert {key for key in compose["services"] if key.startswith("collector")} == {
        "collector-reliable"
    }
    roles = {
        "collector-reliable": "collector",
        "sink": "sink",
        "storage": "storage",
        "commander": "commander",
        "gateway-g1": "gateway",
        "gateway-g2": "gateway",
        "data-generator": "data-generator",
    }
    for container, role in roles.items():
        assert compose["services"][container]["command"] == ["serve", role]
        assert compose["services"][container]["environment"]["CONFIGURATION_ENDPOINT"] == (
            "configuration:50051"
        )
    assert compose["services"]["configuration"]["command"] == [
        "serve",
        "configuration",
        "--config",
        "/opt/wind-hub/deploy/configuration.yaml",
    ]
    assert compose["services"]["cli"]["command"] == ["cli"]
