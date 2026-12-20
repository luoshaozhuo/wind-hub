"""Commander authoritative typed configuration manager.

The command journal, execution queue and fencing remain owned by CommanderService.
This adapter replaces the YAML SharedDocuments source, not the command state
machine. Unknown point write permissions are denied explicitly.
"""

from __future__ import annotations

import json

from commander.application.config_manager import CommanderInput
from contracts.scalar_codec import decode_scalar
from core.configuration.shared_snapshot import SharedDomainSnapshot
from core.configuration.typed_domain import build_runtime_domain
from core.infrastructure.runtime_config import CurrentRuntimeConfig, runtime_kind


def build_commander_snapshot(source: CurrentRuntimeConfig) -> SharedDomainSnapshot:
    """Build one authorized Commander view of the current typed Domain."""
    response = source.config
    if runtime_kind(source) != "commander":
        raise ValueError("Commander runtime configuration expected")
    dto = response.commander
    return build_runtime_domain(
        farm_id=dto.farm.farm_id,
        revision=source.config_hash,
        devices_source=dto.devices,
        point_tables_source=dto.point_tables,
        enabled_ids=frozenset(task.device_id for task in dto.tasks if task.effective_enabled),
    )


def project_commander(source: CurrentRuntimeConfig) -> CommanderInput:
    """在装配时冻结路由和 ADS 授权，不把配置消息交给执行器。"""
    snapshot = build_commander_snapshot(source)
    routes = {
        route.device_id: route for route in source.config.commander.tasks if route.effective_enabled
    }
    # ADS 的冻结点表只有符号地址，无单点写权限标记。
    # 必须另外由当前 G2 控制映射限定可执行点，不能把测量点一并授权。
    gateways = {task.id: task for task in source.config.commander.gateway_tasks}
    devices = {device.device_id: device for device in source.config.commander.devices}
    points: dict[str, frozenset[str]] = {}
    for device_id, route in routes.items():
        device = devices.get(device_id)
        if device is None or device.protocol != "ads":
            continue
        gateway = gateways.get(route.gateway_task_id)
        if gateway is None:
            raise ValueError("ADS Commander route lacks a Gateway control Task")
        controls = [
            decode_scalar(field.value)
            for field in gateway.control_parameters
            if field.column == "control"
        ]
        if len(controls) != 1 or not isinstance(controls[0], str):
            raise ValueError("ADS Gateway control mapping is missing")
        try:
            config = json.loads(controls[0])
        except json.JSONDecodeError as exc:
            raise ValueError("ADS Gateway control mapping is malformed") from exc
        if not isinstance(config, dict) or config.get("enabled") is not True:
            raise ValueError("ADS Gateway control mapping is disabled")
        mappings = config.get("mappings")
        if (
            not isinstance(mappings, list)
            or not mappings
            or any(
                not isinstance(mapping, dict)
                or not isinstance(mapping.get("target_point_id"), str)
                or not mapping["target_point_id"].strip()
                for mapping in mappings
            )
        ):
            raise ValueError("ADS Gateway control targets are invalid")
        points[device_id] = frozenset(mapping["target_point_id"] for mapping in mappings)

    return CommanderInput(
        source.config_hash,
        snapshot,
        {
            task.id: (task.device_id, task.gateway_task_id, task.effective_enabled)
            for task in source.config.commander.tasks
        },
        points,
    )
