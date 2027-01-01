"""按版本固定 EM 采样角色对应的 Collector 轮询周期。"""

from __future__ import annotations

from contracts import configuration_pb2 as cfg
from contracts.scalar_codec import decode_scalar
from core.infrastructure.runtime_config import (
    CurrentRuntimeConfig,
    RuntimeBootstrap,
    get_runtime_config,
)

type Periods = dict[tuple[str, str, str, str], int]


async def resolve_periods(
    origin: RuntimeBootstrap, storage: CurrentRuntimeConfig, manager_id: str, farm: str
) -> Periods:
    """变化上报及多源冲突不推断固定周期。"""
    if not manager_id:
        return {}
    if farm not in {f.farm_id for f in storage.config.storage.farms}:
        raise ValueError("trace farm not provisioned")
    manager = await get_runtime_config(
        RuntimeBootstrap(manager_id, origin.configuration_endpoint), cfg.SERVICE_ENERGY_MANAGER
    )
    dto = manager.config.energy_manager
    if manager.config_hash != storage.config_hash or dto.farm_id != farm:
        raise ValueError("trace manager generation mismatch")
    result: Periods = {}
    collectors: dict[str, cfg.CollectorRuntimeConfig] = {}
    for binding in dto.point_bindings:
        if not binding.redis_key:
            continue
        parts = binding.redis_key.rsplit(":", 4)
        if len(parts) != 5 or parts[1] != farm:
            raise ValueError("invalid EM source identity")
        _, _, cid, owner, point_id = parts
        if cid not in collectors:
            source = await get_runtime_config(
                RuntimeBootstrap(cid, origin.configuration_endpoint), cfg.SERVICE_COLLECTOR
            )
            if (
                source.config_hash != storage.config_hash
                or source.config.collector.farm.farm_id != farm
            ):
                raise ValueError("trace collector generation mismatch")
            collectors[cid] = source.config.collector
        collector = collectors[cid]
        devices = [d for d in collector.devices if d.device_id == owner and d.enabled]
        if len(devices) != 1:
            continue
        device = devices[0]
        options = {p.column: decode_scalar(p.value) for p in device.protocol_parameters}
        if device.protocol == "iec104" or (
            device.protocol == "ads"
            and options.get("notification_trigger") in {"on_change", "cyclic"}
        ):
            continue
        points = [
            p
            for table in collector.point_tables
            if table.table_name == device.point_table_name
            for p in table.points
            if p.point_name == point_id and p.business_point_name == binding.business_point_id
        ]
        if len(points) != 1:
            continue
        tasks = [
            t
            for t in collector.tasks
            if t.effective_enabled
            and t.device_group == device.group
            and t.model_id == device.model_id
            and (t.point_group in ("all", "") or t.point_group in points[0].point_groups)
        ]
        if len(tasks) == 1 and tasks[0].interval_ms:
            identity = (farm, binding.device_id or farm, binding.point_role, storage.config_hash)
            result[identity] = tasks[0].interval_ms * 1_000_000
    return result
