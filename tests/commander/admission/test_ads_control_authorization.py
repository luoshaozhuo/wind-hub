"""ADS 控制点必须同时具有有效符号和当前 G2 明确的写入目标。"""

from __future__ import annotations

import json
from typing import cast

import pytest

from commander.application.config_manager import CurrentCommanderConfigManager
from commander.application.settings import ServiceSettings
from commander.domain.command import CommandSpec
from contracts import configuration_pb2 as cfg
from core.application.runtime_config_model import ConfigSource
from tests.core.configuration.test_shared_domain_and_typed_domain import _device, _point, _table

pytestmark = [pytest.mark.module, pytest.mark.functional]


def _source(*, with_mapping: bool = True, has_symbol: bool = True) -> ConfigSource:
    response = cfg.ServiceRuntimeConfigResponse()
    response.service_id = "commander-main"
    response.commander.farm.farm_id = "farm-a"
    response.commander.service.service_id = "commander-main"
    control = _point("active_power_setpoint", business="ads-control", protocol="ads")
    measurement = _point("active_power", business="ads-measurement", protocol="ads")
    if has_symbol:
        address = control.protocol_address_fields.add()
        address.column = "symbol"
        address.value.string_value = control.point_name
    address = measurement.protocol_address_fields.add()
    address.column = "symbol"
    address.value.string_value = measurement.point_name
    table = _table("ads-table", (control, measurement))
    table.protocol = "ads"
    response.commander.point_tables.append(table)
    response.commander.devices.append(
        _device("WTG_ADS", table="ads-table", model="ads-model", protocol="ads")
    )
    route = response.commander.tasks.add()
    route.device_id = "WTG_ADS"
    route.gateway_task_id = "gateway-sim:ads"
    route.effective_enabled = True
    gateway = response.commander.gateway_tasks.add()
    gateway.id = "gateway-sim:ads"
    if with_mapping:
        param = gateway.control_parameters.add()
        param.column = "control"
        param.value.string_value = json.dumps(
            {
                "enabled": True,
                "mappings": [
                    {
                        "variable_id": "active_power_setpoint",
                        "target_point_id": "active_power_setpoint",
                    }
                ],
            }
        )
    return ConfigSource(config_hash="a" * 64, config=response)


def _manager(
    *, with_mapping: bool = True, has_symbol: bool = True
) -> CurrentCommanderConfigManager:
    manager = CurrentCommanderConfigManager(
        _source(with_mapping=with_mapping, has_symbol=has_symbol),
        cast(ServiceSettings, object()),
    )
    manager.start()
    return manager


def test_ads_symbol_target_is_authorized_but_measurement_symbol_is_not() -> None:
    manager = _manager()
    assert manager.point_writable("WTG_ADS", "active_power_setpoint")
    assert not manager.point_writable("WTG_ADS", "active_power")
    assert manager.authorized(CommandSpec("WTG_ADS", "active_power_setpoint", 450000.0, "a" * 64))
    assert not manager.authorized(CommandSpec("WTG_ADS", "active_power", 450000.0, "a" * 64))
    assert not manager.authorized(
        CommandSpec("WTG_ADS", "active_power_setpoint", 450000.0, "b" * 64)
    )


def test_ads_missing_gateway_allowlist_fails_before_admission() -> None:
    with pytest.raises(ValueError, match="mapping is missing"):
        _manager(with_mapping=False)


def test_ads_missing_symbol_is_not_control_writable() -> None:
    manager = _manager(has_symbol=False)
    assert not manager.authorized(
        CommandSpec("WTG_ADS", "active_power_setpoint", 450000.0, "a" * 64)
    )
