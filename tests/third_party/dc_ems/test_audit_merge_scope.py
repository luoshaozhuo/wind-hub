"""Scope audit is deterministic and rejects mixed-production merges."""

from __future__ import annotations

import pytest

from tests.third_party.dc_ems.audit_merge_scope import (
    MERGE_SCOPE_BLOCKED,
    classify_paths,
)

pytestmark = pytest.mark.unit


def test_dcems_only_files_are_allowed() -> None:
    result = classify_paths(
        [
            "tests/third_party/dc_ems/test_t05_pfr_e2e_live.py",
            "docs/audit/dcems_final_merge_readiness_20261129.md",
        ]
    )
    assert result["status"] == "DCEMS_ONLY"
    assert result["count_non_dcems"] == 0
    assert result["merge_executed"] is False


def test_storage_sink_and_kafka_paths_require_separate_approval() -> None:
    paths = [
        "tests/third_party/dc_ems/test_t05_pfr_e2e_live.py",
        "src/storage_service/infrastructure/adapters/outbound/kafka_consumer.py",
        "src/sink_service/application/output_pool.py",
        "configs/templates/sinks/sink_kafka_history_v1.1.0.yaml",
    ]
    result = classify_paths(paths)
    assert result["status"] == MERGE_SCOPE_BLOCKED
    assert result["count_non_dcems"] == 3
    assert len(result["high_risk_non_dcems"]) == 3
    assert result["merge_executed"] is False


def test_vendor_and_shared_core_changes_are_not_auto_approved() -> None:
    result = classify_paths(
        [
            "third_party/dc-ems/gen-license.sh",
            "src/core/infrastructure/protocol/modbus/driver.py",
        ]
    )
    assert result["status"] == MERGE_SCOPE_BLOCKED
    assert result["count_non_dcems"] == 2


def test_merge_scope_separates_shared_infrastructure_from_unrelated_gates() -> None:
    result = classify_paths(
        [
            "src/core/infrastructure/protocol/modbus/driver.py",
            "src/sink_service/application/realtime_delivery.py",
            "src/storage_service/infrastructure/adapters/outbound/tdengine_backend.py",
            "configs/templates/sinks/sink_kafka_history_v1.1.0.yaml",
            "docs/audit/sink_fu01_fu02_capacity_retest_20261128.md",
            "tests/storage_service/integration/test_tdengine_wide_probe.py",
            "third_party/dc-ems/gen-license.sh",
        ]
    )
    categories = result["review_categories"]
    assert len(categories["shared_production"]) == 1
    assert len(categories["unrelated_production"]) == 3
    assert len(categories["other_docs"]) == 1
    assert len(categories["other_tests"]) == 1
    assert len(categories["third_party"]) == 1
    assert result["independent_release_gates_required"] == [
        "kafka_config",
        "sink",
        "storage",
    ]
    assert result["status"] == MERGE_SCOPE_BLOCKED
