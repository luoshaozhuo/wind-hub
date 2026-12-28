"""按 Storage 业务历史分发标识装配设备点表和评价计划。"""

from dataclasses import dataclass

from contracts import energy_evaluator_config_pb2 as cfg
from contracts.evaluation_policy import evaluation_fields
from energy_evaluator.domain.services.continuous import Continuous
from energy_evaluator.domain.services.tracking import Tracking
from energy_evaluator.infrastructure.adapters.inbound.business import DeviceSource
from energy_evaluator.infrastructure.adapters.inbound.plans import (
    prepare_continuous,
    prepare_tracking,
    source_device,
)
from energy_evaluator.infrastructure.adapters.outbound.ledger import (
    Snapshot,
)
from evaluation_rules import check_evaluation, register_interval


@dataclass(frozen=True)
class Binding:
    snapshot: Snapshot
    plan: Tracking | Continuous


@dataclass(frozen=True)
class Feed:
    devices: dict[str, DeviceSource]
    plans: dict[tuple[str, str], Binding]


def prepare(
    config: cfg.EnergyEvaluatorServiceConfig,
    sources: dict[str, dict[str, DeviceSource]],
    domain: str,
) -> dict[tuple[str, str], Feed]:
    """按风场与业务分发标识分组，核对物理设备身份。"""
    if not domain.strip() or not config.options.queue_limit:
        raise ValueError("缺少部署域或队列上限")
    rules = {r.id: r for r in config.rules}
    bases = {b.id: b for b in config.bases}
    descriptors = {s.delivery_id: s for s in config.sources}
    if (
        len(rules) != len(config.rules)
        or len(bases) != len(config.bases)
        or len(descriptors) != len(config.sources)
        or len({t.id for t in config.tasks}) != len(config.tasks)
    ):
        raise ValueError("评价配置标识重复")
    intervals: dict[tuple[str, str, str, str, str], list[tuple[int, int]]] = {}
    feeds: dict[tuple[str, str], Feed] = {}
    for task in config.tasks:
        if not task.enabled:
            continue
        delivery = descriptors[task.kafka_delivery_id]
        devices = sources[delivery.delivery_id]
        key = (config.farm_id, delivery.delivery_id)
        feed = feeds.setdefault(key, Feed({}, {}))
        rule = rules[task.rule_id]
        snapshot = Snapshot(bases[rule.basis_id], rule, task, rule.algorithm_id)
        fields = evaluation_fields(snapshot.basis, rule, task)
        check_evaluation(fields)
        if snapshot.basis.farm_id != config.farm_id or task.service_id != config.service_id:
            raise ValueError("评价任务或依据归属不一致")
        for name, device in devices.items():
            if feed.devices.setdefault(name, device) != device:
                raise ValueError("同一分发存在冲突设备身份")
        for target in task.options.target_ids:
            scope = (
                snapshot.basis.document_key,
                rule.clause_id,
                rule.algorithm_id,
                task.options.target_scope,
                target,
            )
            register_interval(intervals.setdefault(scope, []), fields.start, fields.end)
            source = source_device(snapshot, target)
            if source not in devices:
                raise ValueError("目标未绑定分发")
            plan = (
                prepare_continuous(snapshot, target, source)
                if rule.algorithm_id == "continuous"
                else prepare_tracking(snapshot, target)
            )
            actual = set(devices[source].points.values())
            if any(
                (b.business_point_id, b.unit) not in actual
                for b in task.options.signal_bindings
                if b.device_id == source
            ):
                raise ValueError("信号不属于可读点表")
            feed.plans[(task.id, target)] = Binding(snapshot, plan)
    return feeds
