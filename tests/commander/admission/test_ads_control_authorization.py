"""ADS 控制点必须同时具有有效符号和当前 G2 明确的写入目标。"""

from __future__ import annotations

import json
from unittest.mock import Mock

import pytest

from commander.application.config_manager import CurrentCommanderConfigManager
from commander.application.settings import ServiceSettings
from commander.domain.command import CommandSpec
from commander.infrastructure.adapters.inbound.configuration import project_commander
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
        project_commander(_source(with_mapping=with_mapping, has_symbol=has_symbol)),
        Mock(spec=ServiceSettings, permitted_points={}),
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


@pytest.mark.asyncio
async def test_route_change_requires_restart_and_preserves_original_command(control) -> None:
    """重启前固定旧授权和点表，重启后旧 revision 与缺少符号的控制点同时拒绝。"""
    import asyncio

    from commander.application.queued_executor import QueuedExecutor
    from commander.domain.command import CommandState
    from tests.commander.component_helpers import FakeSession, wait_for_result

    old = _manager()
    spec = CommandSpec("WTG_ADS", "active_power_setpoint", 450000.0, "a" * 64)
    original = old.prepare_write(spec)
    report = await old.reload()
    assert report.restart_required and not report.changed
    assert report.revision == old.revision == "a" * 64
    assert old.prepare_write(spec) == original
    source = _source(has_symbol=False)
    source.config.config_hash = "b" * 64
    fresh = CurrentCommanderConfigManager(
        project_commander(ConfigSource(config_hash="b" * 64, config=source.config)),
        Mock(spec=ServiceSettings, permitted_points={}),
    )
    fresh.start()
    assert fresh.revision == "b" * 64
    assert not fresh.authorized(spec)
    for revision in ("a" * 64, "b" * 64):
        with pytest.raises(PermissionError):
            fresh.prepare_write(CommandSpec("WTG_ADS", "active_power_setpoint", 450000.0, revision))
    assert old.prepare_write(spec) == original

    entered = asyncio.Event()
    release = asyncio.Event()

    class Paused(FakeSession):
        async def write_one(self, write):
            entered.set()
            await release.wait()
            return await super().write_one(write)

    session = Paused()
    executor = QueuedExecutor(
        control,
        lambda _: session,
        old.authorized,
        old.prepare_write,
        write_timeout=5,
    )
    try:
        accepted = await executor.accept([spec], caller_id="operator", request_id="before")
        await asyncio.wait_for(entered.wait(), 3)
        draining = asyncio.create_task(executor.quiesce_devices(frozenset({spec.device_id})))
        try:
            await asyncio.sleep(0)
            assert not draining.done()
            with pytest.raises(RuntimeError, match="unavailable"):
                await executor.accept([spec], caller_id="operator", request_id="racing")
        finally:
            release.set()
            assert await asyncio.wait_for(draining, 5) == frozenset()
        result = await wait_for_result(executor, accepted[0])
        assert result.state is CommandState.SUCCEEDED and result.command.spec == spec
    finally:
        release.set()
        await executor.close()
    current = QueuedExecutor(control, lambda _: session, fresh.authorized, fresh.prepare_write)
    try:
        replay = await current.accept([spec], caller_id="operator", request_id="before")
        assert replay == accepted
        with pytest.raises(PermissionError):
            await current.accept([spec], caller_id="operator", request_id="after")
        assert session.one_calls == [spec.point_id]
    finally:
        await current.close()


def test_overlapping_ads_targets_rejected() -> None:
    source = _source()
    second = source.config.commander.devices.add()
    second.CopyFrom(source.config.commander.devices[0])
    second.device_id = "SECOND"
    route = source.config.commander.tasks.add()
    route.CopyFrom(source.config.commander.tasks[0])
    route.device_id = second.device_id
    route.id = "second"
    route.gateway_task_id = "second"
    gateway = source.config.commander.gateway_tasks.add()
    gateway.CopyFrom(source.config.commander.gateway_tasks[0])
    gateway.id = "second"
    manager = CurrentCommanderConfigManager(
        project_commander(source), Mock(spec=ServiceSettings, permitted_points={})
    )
    with pytest.raises(ValueError, match="overlapping"):
        manager.start()
