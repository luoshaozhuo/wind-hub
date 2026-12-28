"""按 Configuration 与 Collector 同一版本核验 Storage 业务列绑定。"""

from dataclasses import dataclass

from contracts import configuration_pb2 as pb
from contracts import energy_evaluator_config_pb2 as ee
from core.configuration.iec104_history import historical_point_readable
from core.configuration.semantic_identity import (
    delivery_table,
    device_config_identity,
    point_table_identity,
)
from core.infrastructure.runtime_config import (
    CurrentRuntimeConfig,
    RuntimeBootstrap,
    get_runtime_config,
)


@dataclass(frozen=True, slots=True)
class DeviceSource:
    """设备的实际采集任务、配置摘要和完整可读点表。"""

    collector: str
    tasks: frozenset[str]
    device_config_id: str
    table_id: str
    device_type: str
    points: dict[str, tuple[str, str]]
    delivery_id: str = ""


def bind_source(
    farm: str,
    source: ee.DeliverySource,
    collector: pb.CollectorRuntimeConfig,
    group: str,
    point_group: str = "all",
) -> dict[str, DeviceSource]:
    """在配置时拒绝同名但语义不同的设备、点表和跨场分发。"""
    if (
        not farm
        or collector.farm.farm_id != farm
        or source.data_level != "business"
        or not source.device_ids
    ):
        raise ValueError("分发等级或风场错误")
    tables = {table.table_name: table for table in collector.point_tables}
    result = {}
    for device in collector.devices:
        if device.group != group or (
            device.device_id not in source.device_ids and any(t.model_id for t in collector.tasks)
        ):
            continue
        if device.farm_id != farm or device.device_id in result:
            raise ValueError("设备身份冲突")
        table = delivery_table(tables[device.point_table_name], point_group)
        tasks = frozenset(
            t.id
            for t in collector.tasks
            if t.device_group == group
            and (not t.model_id or t.model_id == device.model_id)
            and t.collector_id == collector.service.service_id
            and t.effective_enabled
        )
        points = {
            p.point_name: (p.business_point_name, p.business_unit)
            for p in table.points
            if historical_point_readable(table.protocol, p)
        }
        if not tasks or not points:
            raise ValueError("无有效的采集任务或测点")
        result[device.device_id] = DeviceSource(
            collector.service.service_id,
            tasks,
            device_config_identity(device, table),
            point_table_identity(table),
            device.device_type,
            points,
            source.delivery_id,
        )
    if sorted(result) != sorted(source.device_ids) or {d.table_id for d in result.values()} != set(
        source.point_table_ids
    ):
        raise ValueError("采集与分发的设备或点表不一致")
    return result


async def resolve_sources(
    bootstrap: RuntimeBootstrap, current: CurrentRuntimeConfig, sink_ids: tuple[str, ...]
) -> dict[str, dict[str, DeviceSource]]:
    """从部署关联的 Sink 实例查找分发任务，避免给 EE 授予配置管理权限。"""
    cfg = current.config.energy_evaluator
    active = {task.kafka_delivery_id for task in cfg.tasks if task.enabled}
    descriptor = {src.delivery_id: src for src in cfg.sources}
    sources: dict[str, dict[str, DeviceSource]] = {}
    collectors: dict[str, pb.CollectorRuntimeConfig] = {}
    for sink_id in sink_ids:
        sink = await get_runtime_config(
            RuntimeBootstrap(sink_id, bootstrap.configuration_endpoint), pb.SERVICE_SINK
        )
        if sink.config_hash != current.config_hash or sink.config.sink.farm.farm_id != cfg.farm_id:
            raise ValueError("分发风场或摘要不一致")
        for delivery in sink.config.sink.deliveries:
            if delivery.id not in active:
                continue
            if (
                delivery.id in sources
                or not delivery.effective_enabled
                or delivery.sink_service_id != sink_id
                or delivery.delivery_mode != "reliable"
                or delivery.data_level != "business"
            ):
                raise ValueError("分发任务不可用或不唯一")
            cid = delivery.collector_id
            if cid not in collectors:
                actual = await get_runtime_config(
                    RuntimeBootstrap(cid, bootstrap.configuration_endpoint), pb.SERVICE_COLLECTOR
                )
                if actual.config_hash != current.config_hash:
                    raise ValueError("采集配置已改变")
                collectors[cid] = actual.config.collector
            sources[delivery.id] = bind_source(
                cfg.farm_id,
                descriptor[delivery.id],
                collectors[cid],
                delivery.device_group,
                delivery.point_group or "all",
            )
            if delivery.collector_task_id and any(
                binding.tasks != frozenset({delivery.collector_task_id})
                for binding in sources[delivery.id].values()
            ):
                raise ValueError("评价设备未绑定指定采集任务")
    if active != sources.keys():
        raise ValueError("任务缺少分发源")
    return sources
