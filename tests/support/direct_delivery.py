"""真实 Collector 直写测试共用的分发定义。"""

from contracts import configuration_pb2 as pb
from contracts.redis_frame import install
from core.configuration.redis_layout import definition


def direct_config(
    original: pb.ServiceRuntimeConfigResponse, prefix: str, level: str
) -> pb.ServiceRuntimeConfigResponse:
    source = original.sink
    response = pb.ServiceRuntimeConfigResponse(service_id="collector-rt", config_hash="a" * 64)
    dto = response.collector
    dto.service.service_id = "collector-rt"
    dto.farm.farm_id = "farm-a"
    target = dto.redis_targets.add()
    target.CopyFrom(source.targets[0])
    for f in target.target_parameters:
        if f.column == "key_prefix":
            f.value.string_value = prefix
    d = dto.redis_sources.add(
        collector_id="collector-rt",
        task_id="task-1",
        sink_id=target.id,
        farm_id="farm-a",
        source_point_group="acquisition",
        data_level=level,
        interval_ms=100,
    )
    d.devices.extend(source.devices)
    d.point_table.CopyFrom(source.point_tables[0])
    install(
        tuple(
            definition(
                d.task_id,
                d.farm_id,
                d.collector_id,
                d.task_id,
                v.device_id,
                d.point_table,
                d.source_point_group,
                "all",
                d.data_level,
            )
            for v in d.devices
        )
    )
    return response
