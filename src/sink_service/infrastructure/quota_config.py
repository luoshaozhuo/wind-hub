"""Resolve bounded Sink quotas from one verified runtime configuration."""

from __future__ import annotations

import json
from typing import Any

from contracts.scalar_codec import decode_scalar
from sink_service.application.output_quota import OutputQuota
from sink_service.infrastructure.runtime_config import RuntimeSinkPlan


def worker_output_quota(
    plan: RuntimeSinkPlan, targets: Any, role: str
) -> OutputQuota:
    """One independent quota domain for each data-plane OS process.

    Missing explicit concurrency declarations are conservatively one.
    Equal physical endpoints share the smallest declared safe capacity.
    """
    active = {
        item.sink_id for item in plan.deliveries
        if item.enabled and item.mode == role
    }
    targets_by_id = {target.id: target for target in targets}
    if not active.issubset(targets_by_id):
        raise ValueError("missing Sink quota target")
    global_cap = plan.service_settings.get("max_inflight_global", 1)
    per_sink = plan.service_settings.get("max_inflight_per_sink", 1)
    if type(global_cap) is not int or type(per_sink) is not int:
        raise ValueError("invalid Sink global/per-target in-flight capacity")
    caps: dict[str, int] = {}
    endpoints: dict[str, str] = {}
    for sink_id in sorted(active):
        target = targets_by_id[sink_id]
        ext = {
            field.column: decode_scalar(field.value)
            for field in target.target_parameters
        }
        safe = ext.get("max_safe_inflight", 1)
        supports = ext.get("supports_concurrent_write", 0)
        if type(safe) is not int or not 1 <= safe <= 1024:
            raise ValueError("Sink target max_safe_inflight is invalid")
        if supports not in (0, 1, False, True):
            raise ValueError("invalid Sink concurrent-write capability")
        if not supports:
            safe = 1
        caps[sink_id] = min(per_sink, safe)
        if target.target_type == "kafka":
            try:
                brokers = json.loads(ext["bootstrap_servers"])
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError("Kafka quota requires configured brokers") from exc
            if not isinstance(brokers, list) or not brokers:
                raise ValueError("Kafka quota brokers must be nonempty")
            endpoint = "kafka:" + ",".join(sorted(str(host) for host in brokers))
        else:
            host = target.hostname or target.ip
            if not host:
                raise ValueError("Sink target quota requires a physical address")
            endpoint = f"{target.target_type}:{host}:{target.port}"
        endpoints[sink_id] = endpoint
    return OutputQuota(
        global_capacity=global_cap,
        sink_capacities=caps,
        endpoints=endpoints,
    )
