"""在配置代内编译设备帧，维护授权范围内的不可变读取布局。"""

from collections.abc import Iterable
from typing import Any, cast

from contracts import configuration_pb2 as pb
from contracts.redis_frame import Columns, Definition, Layout, Selection, device_key, plan
from core.configuration.iec104_history import historical_point_readable
from core.configuration.projection import bind_projection
from core.configuration.semantic_identity import point_table_identity
from core.domain.business_projection import HistoricalPointTable


def column_type(name: str) -> str:
    if name in ("float32", "float64"):
        return "d"
    if name in ("uint8", "uint16", "uint32", "uint64"):
        return "Q"
    if name in ("int8", "int16", "int32", "int64"):
        return "q"
    if name == "bool":
        return "?"
    if name in ("str", "string"):
        return "s"
    raise ValueError("不支持的分发类型")


def definition(
    delivery: str,
    farm: str,
    collector: str,
    task: str,
    device: str,
    table: pb.RuntimePointTable,
    source: str,
    group: str,
    level: str,
) -> Definition:
    if level not in ("business", "protocol", "raw"):
        raise ValueError("非法数据等级")
    cols = sorted(
        (
            p
            for p in table.points
            if source in p.point_groups and historical_point_readable(table.protocol, p)
        ),
        key=lambda p: p.point_name.encode(),
    )
    indices = tuple(i for i, p in enumerate(cols) if group == "all" or group in p.point_groups)
    selected = [cols[i] for i in indices]
    biz = level == "business"
    if not selected or (
        biz and any(not p.business_point_name or not p.business_unit for p in selected)
    ):
        raise ValueError("缺少分发列")
    fields = Columns(
        tuple(p.point_name for p in selected),
        indices,
        tuple(p.business_point_name if biz else None for p in selected),
        tuple(p.business_unit if biz else None for p in selected),
    )
    types = "".join(
        "s" if level == "raw" else column_type(p.dtype if biz else p.raw_dtype) for p in selected
    )
    return Definition(
        delivery,
        farm,
        collector,
        task,
        device,
        point_table_identity(table),
        cast(Any, level),
        fields,
        types,
    )


def definitions(items: Iterable[pb.FrozenDelivery]) -> tuple[Definition, ...]:
    return tuple(
        definition(
            d.delivery_id,
            d.farm_id,
            d.collector_id,
            d.collector_task_id,
            v.device_id,
            d.point_table,
            d.source_point_group,
            d.point_group,
            d.data_level,
        )
        for d in items
        for v in d.devices
    )


type ReadPlan = tuple[tuple[str, ...], tuple[Selection, ...]]


class ReadLayouts:
    """同一读取实例可跨任务选点，配置替换后旧读者仍持有原计划。"""

    def __init__(self, items: tuple[Definition, ...]):
        self.sources: dict[tuple[str, str], tuple[Layout, HistoricalPointTable | None]] = {}
        self.by_delivery: dict[str, dict[str, Layout]] = {}
        self.requests: dict[tuple[str, ...], ReadPlan] = {}
        for d in items:
            group = self.by_delivery.setdefault(d.delivery, {})
            ident = device_key("_", d.farm, d.collector, d.device, d.delivery)[1:]
            if ident in group:
                raise ValueError("重复设备授权")
            group[ident] = Layout(d)

    @classmethod
    def from_frozen(cls, items: Iterable[pb.FrozenDelivery], revision: str) -> "ReadLayouts":
        """仅准入授权列，解码位置与物理键均从采集源编译。"""
        frozen = tuple(items)
        result = cls(definitions(frozen))
        sources: dict[tuple[str, str], Layout] = {}
        for d in frozen:
            if d.data_level == "raw":
                raise ValueError("协议值不能重建原始字节")
            for v in d.devices:
                ident = (d.collector_task_id, v.device_id)
                source = definition(
                    d.collector_task_id,
                    d.farm_id,
                    d.collector_id,
                    d.collector_task_id,
                    v.device_id,
                    d.point_table,
                    d.source_point_group,
                    "all",
                    "protocol",
                )
                if ident not in sources:
                    sources[ident] = Layout(source)
                elif sources[ident].d != source:
                    raise ValueError("同一采集源的布局冲突")
                table = (
                    bind_projection(v, d.point_table, revision, source.table)
                    if d.data_level == "business"
                    else None
                )
                result.sources[d.delivery_id, v.device_id] = (sources[ident], table)
        return result

    def bind(self, refs: tuple[str, ...]) -> ReadPlan:
        from urllib.parse import unquote

        if refs in self.requests:
            return self.requests[refs]
        keys, groups = plan(refs)
        selections = []
        physical: dict[str, int] = {}
        try:
            for key, (dest, wanted) in zip(keys, groups, strict=True):
                prefix, ident, device = key.rsplit(":", 2)
                sep, suffix = ":", ident + ":" + device
                if not prefix:
                    raise ValueError("缺少命名空间")
                layout = self.by_delivery[unquote(suffix.split(":", 1)[0])][sep + suffix]
                view = Selection(layout, dest, wanted)
                if self.sources:
                    d = layout.d
                    source, table = self.sources[d.delivery, d.device]
                    selected = Selection(source, dest, wanted)
                    by_point = {m["point_id"]: m for m in view.meta}
                    selected.meta = tuple(by_point[m["point_id"]] for m in selected.meta)
                    selected.convert = table.project_value if table else None
                    key = device_key(prefix, d.farm, d.collector, d.device, d.task)
                    view = selected
                view.source_index = physical.setdefault(key, len(physical))
                selections.append(view)
        except KeyError as exc:
            raise ValueError("未授权的设备或列") from exc
        result = tuple(physical), tuple(selections)
        self.requests[refs] = result
        return result
