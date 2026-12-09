"""Collector acquisition consumes the pure typed DTO, not infrastructure wrappers."""

from __future__ import annotations

import pytest

from collector.infrastructure.runtime_config import collector_plan
from contracts import configuration_pb2 as config_pb

pytestmark = [pytest.mark.unit, pytest.mark.functional]


def test_collector_plan_requires_complete_configuration_dto() -> None:
    response = config_pb.ServiceRuntimeConfigResponse(
        service_type=config_pb.SERVICE_COLLECTOR,
        service_id="collector-realtime",
    )
    response.collector.SetInParent()
    with pytest.raises(ValueError, match="Collector service or Farm is missing"):
        collector_plan(response)
