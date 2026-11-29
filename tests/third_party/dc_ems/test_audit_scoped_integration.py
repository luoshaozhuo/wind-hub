"""Scoped integration never silently admits Sink, Storage or vendor changes."""

from __future__ import annotations

import pytest

from tests.third_party.dc_ems.audit_scoped_integration import evaluate_paths

pytestmark = pytest.mark.unit


def test_scoped_candidate_can_contain_exact_shared_runtime_files() -> None:
    result = evaluate_paths(
        [
            "tests/third_party/dc_ems/test_t05_pfr_e2e_live.py",
            "docs/audit/dcems_final_regression_20261129.md",
            "src/core/infrastructure/protocol/modbus/driver.py",
            "src/industrial_gateway/application/runtime.py",
            "tests/core/protocol/modbus/test_strict_server_fallback.py",
            "src/sink_service/application/config.py",
            "src/sink_service/application/output_pool.py",
            "src/sink_service/application/realtime_delivery.py",
            "src/sink_service/infrastructure/realtime_runtime.py",
            "src/sink_service/infrastructure/adapters/outbound/gateway.py",
            "tests/sink_service/unit/test_gateway_value_conversion.py",
            "tests/sink_service/unit/test_output_pool_cancel_races.py",
            "tests/sink_service/unit/test_realtime_delivery_stop_start.py",
        ]
    )
    assert result["status"] == "SCOPE_INTACT"
    assert result["scoped_count"] == 2
    assert len(result["shared_files"]) == 7
    assert result["related_test_files"] == [
        "tests/core/protocol/modbus/test_strict_server_fallback.py",
        "tests/sink_service/unit/test_gateway_value_conversion.py",
        "tests/sink_service/unit/test_output_pool_cancel_races.py",
        "tests/sink_service/unit/test_realtime_delivery_stop_start.py",
    ]
    assert result["runtime_validated"] is False


@pytest.mark.parametrize(
    "out_of_scope",
    [
        "src/sink_service/infrastructure/reliable_runtime.py",
        "src/sink_service/infrastructure/config_io.py",
        "src/storage_service/infrastructure/adapters/outbound/kafka_consumer.py",
        "configs/templates/sinks/sink_kafka_history_v1.1.0.yaml",
        "src/configuration_service/application/schema_catalog.py",
        "third_party/dc-ems/gen-license.sh",
        "src/cli/unknown_new_production_module.py",
        "src/cli/native_process.py",
    ],
)
def test_mixed_scope_always_fails(out_of_scope: str) -> None:
    result = evaluate_paths(["tests/third_party/dc_ems/test_t05_unified_config.py", out_of_scope])
    assert result["status"] == "FAIL"
    assert result["rejected_files"] == [out_of_scope]
    assert result["main_merge_executed"] is False
