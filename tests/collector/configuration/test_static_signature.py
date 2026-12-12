"""Static-vs-hot classification of Collector service parameters.

serv_collector_view exposes farm_enabled/effective_enabled as derived columns.
A Farm or Service enable toggle is a permission switch that switch_task_state
can apply safely, so it must not enter the restart-requiring static signature
(design table 4-2 "许可", table 9-3 "许可安全切换").
"""

from __future__ import annotations

from typing import Any

import pytest

from collector.main import _static_signature
from contracts import configuration_pb2 as configuration
from core.application.runtime_config_model import ConfigSource

pytestmark = [pytest.mark.unit, pytest.mark.functional]


def _config(parameters: dict[str, Any], *, farm_enabled: bool = True) -> Any:
    response = configuration.ServiceRuntimeConfigResponse(
        service_type=configuration.SERVICE_COLLECTOR,
        service_id="collector-svc",
        config_hash="a" * 64,
    )
    dto = response.collector
    dto.service.service_id = "collector-svc"
    dto.service.hostname = "collector"
    dto.service.bind_host = "0.0.0.0"
    dto.service.port = 50051
    dto.service.enabled = True
    dto.service.farm_id = "farm-a"
    dto.farm.farm_id = "farm-a"
    dto.farm.enabled = farm_enabled
    for column, value in parameters.items():
        entry = dto.service_parameters.fields.add()
        entry.column = column
        if isinstance(value, bool):
            entry.value.bool_value = value
        elif isinstance(value, int):
            entry.value.sint64_value = value
        elif isinstance(value, float):
            entry.value.double_value = value
        else:
            entry.value.string_value = str(value)
    return ConfigSource(config_hash="a" * 64, config=response)


_BASE = {
    "enabled": True,
    "effective_enabled": True,
    "farm_enabled": True,
    "farm_name": "Farm A",
    "delivery_mode": "realtime",
    "read_timeout_s": 5.0,
    "health_timeout_s": 1.0,
    "max_samples_per_batch": 500,
}


def test_permission_columns_are_not_restart_requiring() -> None:
    """Flipping a Farm/Service enable must not change the static signature."""
    granted = _static_signature(_config(dict(_BASE)))
    farm_disabled = _static_signature(
        _config({**_BASE, "farm_enabled": False, "effective_enabled": False}, farm_enabled=False)
    )
    service_disabled = _static_signature(
        _config({**_BASE, "enabled": False, "effective_enabled": False})
    )
    assert granted == farm_disabled == service_disabled


def test_publish_and_metrics_parameters_are_not_restart_requiring() -> None:
    """Capacity, TTL and metrics tuning must hot-apply (design table 9-3).

    These parameters used to land in the static signature and force a
    restart. Design table 9-3 classifies them as safe Reload, so each one
    must leave the signature unchanged and be applied by the runtime
    resource policy instead.
    """
    granted = _static_signature(_config(dict(_BASE)))
    for column, value in (
        ("max_staleness_ms", 250),
        ("max_samples_per_batch", 250),
        ("max_batch_bytes", 4096),
        ("queue_capacity", 128),
        ("enqueue_timeout_s", 1.5),
        ("metrics_enabled", False),
        ("metrics_windows_s", "60"),
        ("metrics_publish_interval_s", 120.0),
        ("metrics_max_staleness_s", 120.0),
        ("metrics_event_capacity", 500),
        ("metrics_pending_capacity", 60),
    ):
        changed = _static_signature(_config({**_BASE, column: value}))
        assert changed == granted, f"{column} must not force a restart"


def test_identity_change_is_restart_requiring() -> None:
    first = _config(dict(_BASE))
    second = _config(dict(_BASE))
    second.config.collector.service.port = 50052
    assert _static_signature(first) != _static_signature(second)


def test_transport_mode_change_is_restart_requiring() -> None:
    """delivery_mode may only switch when old outbound responsibility migrates."""
    realtime = _config({**_BASE, "delivery_mode": "realtime"})
    reliable = _config({**_BASE, "delivery_mode": "reliable"})
    assert _static_signature(realtime) != _static_signature(reliable)
