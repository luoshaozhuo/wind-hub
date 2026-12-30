"""Generator application consumes resolved plans, never transport protobuf DTOs."""

from __future__ import annotations

from pathlib import Path

import pytest

from data_generator.application.runtime_config import GeneratorPlan
from data_generator.application.settings import generator_settings

pytestmark = [pytest.mark.module, pytest.mark.functional]


def test_settings_derive_from_plan_without_configuration_transport() -> None:
    domain = object()
    plan = GeneratorPlan(
        service_id="data-generator",
        farm_id="simulation",
        bind_address="127.0.0.1:50100",
        config_hash="c" * 64,
        settings={
            "output_grpc_timeout_s": 5.0,
            "output_max_inflight": 4,
            "buffer_max_batches": 128,
            "max_points_per_batch": 500,
            "recording_enabled": False,
            "recording_directory": str(Path("/tmp") / "windhub-dg-test"),
        },
        scenarios=(),
        gateway_routes=(),
    )
    settings = generator_settings(plan, domain)
    assert settings.service["service_id"] == "data-generator"
    assert settings.service["output"]["max_inflight"] == 4
    assert settings.service["buffer"]["max_batches"] == 128
    assert settings.scenarios == {}
    assert settings.shared is domain
    assert settings.revision == plan.config_hash
