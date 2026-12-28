"""Commander authoritative typed configuration manager.

The command journal, execution queue and fencing remain owned by CommanderService.
This adapter replaces the YAML SharedDocuments source, not the command state
machine. Unknown point write permissions are denied explicitly.
"""

from __future__ import annotations

from commander.application.config_manager import CommanderInput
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
    if len(routes) != sum(1 for t in source.config.commander.tasks if t.effective_enabled):
        raise ValueError("duplicate active control owner")
    if any(
        kind not in {"continuous", "discrete"}
        for t in routes.values()
        for kind in t.control_points.values()
    ):
        raise ValueError("invalid point control type")
    points = {device: frozenset(task.control_points) for device, task in routes.items()}
    if any(not keys for keys in points.values()):
        raise ValueError("missing control point authorization")
    return CommanderInput(
        source.config_hash,
        snapshot,
        {
            task.id: (task.device_id, source.config_hash, task.effective_enabled)
            for task in source.config.commander.tasks
        },
        points,
    )
