"""冻结业务量投影，同时供采集和可靠分发使用。"""

from contracts import configuration_pb2 as pb
from core.configuration.typed_domain import build_runtime_domain
from core.domain import DeviceId
from core.domain.business_projection import HistoricalPointTable


def bind_projection(
    device: pb.RuntimeDevice, source: pb.RuntimePointTable, revision: str, table_id: str
) -> HistoricalPointTable:
    """实时与历史路径使用同一套 Core 点表和业务单位定义。"""
    shared = build_runtime_domain(
        farm_id=device.farm_id,
        revision=revision,
        devices_source=[device],
        point_tables_source=[source],
        enabled_ids=frozenset({device.device_id}),
    )
    model = shared.device_models[shared.site.devices[DeviceId(device.device_id)].device_model_id]
    return HistoricalPointTable(
        point_table_id=table_id,
        device_type=device.device_type,
        manifest_sha256=table_id[3:],
        table=shared.point_tables[model.point_table_id],
        business_points=dict(shared.business_points),
    )
