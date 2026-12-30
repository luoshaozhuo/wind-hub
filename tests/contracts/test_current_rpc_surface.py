"""Frozen target RPC surface after the Common/Configuration/EnergyManager rebuild.

The retired independent ServiceConfigControl reload shortcut is forbidden; the
only ReloadConfig lives on CommonService and the only configuration version
identifier is the global config_hash.
"""

from __future__ import annotations

import pytest
from google.protobuf.descriptor import FileDescriptor

from configuration_service.infrastructure.adapters.inbound.server import (
    ConfigurationCommonService,
    ConfigurationRpcService,
)
from contracts import (
    common_pb2,
    configuration_pb2,
    energy_evaluator_pb2,
    energy_manager_pb2,
    storage_service_pb2,
)

pytestmark = pytest.mark.module

CONFIGURATION_METHODS = frozenset(
    {
        "GetViewSchema",
        "GetServiceRuntimeConfig",
        "GetResource",
        "ListResources",
        "GetSourceResource",
        "ListSourceResources",
        "UpdateResources",
        "RecordTasks",
        "GetDatabaseInfo",
        "CheckDatabase",
        "ExportDatabase",
        "RestoreDatabase",
    }
)
COMMON_METHODS = frozenset(
    {
        "GetServiceInfo",
        "GetServiceStatus",
        "GetCapabilities",
        "GetMetrics",
        "GetEvents",
        "Diagnose",
        "GetConfig",
        "ReloadConfig",
        "Watch",
    }
)
ENERGY_MANAGER_METHODS = frozenset(
    {
        "SetControlEnabled",
        "SetControlTarget",
        "StartTrial",
        "GetTrial",
        "AbortTrial",
        "ListTrialRounds",
    }
)
ENERGY_EVALUATOR_METHODS = frozenset(
    {
        "ListEvents",
        "GetEvent",
        "GetStatistics",
        "StartReplay",
        "DeleteResults",
        "GetOperation",
        "ListOperations",
        "CancelOperation",
        "SetTaskState",
        "GetTaskState",
    }
)
STORAGE_METHODS = frozenset(
    {
        "ReadExport",
        "QueryRunRecords",
        "QueryControl",
        "QueryCoverage",
        "QuerySamples",
        "QueryAggregates",
        "CreateExport",
        "GetExportTask",
        "CreateBackup",
        "GetBackupTask",
        "GetStorageStats",
        "ListBlockedPartitions",
        "RetryBlockedPartition",
    }
)


def _method_names(descriptor: FileDescriptor) -> frozenset[str]:
    services = descriptor.services_by_name
    assert len(services) == 1
    return frozenset(method.name for service in services.values() for method in service.methods)


@pytest.mark.parametrize(
    ("module", "expected"),
    [
        (common_pb2.DESCRIPTOR, COMMON_METHODS),
        (configuration_pb2.DESCRIPTOR, CONFIGURATION_METHODS),
        (energy_evaluator_pb2.DESCRIPTOR, ENERGY_EVALUATOR_METHODS),
        (energy_manager_pb2.DESCRIPTOR, ENERGY_MANAGER_METHODS),
        (storage_service_pb2.DESCRIPTOR, STORAGE_METHODS),
    ],
)
def test_generated_rpc_contract_has_exact_current_surface(
    module: FileDescriptor, expected: frozenset[str]
) -> None:
    assert _method_names(module) == expected


def test_configuration_servicers_implement_every_declared_method() -> None:
    for name in CONFIGURATION_METHODS:
        assert name in vars(ConfigurationRpcService), name
    for name in COMMON_METHODS:
        assert name in vars(ConfigurationCommonService), name


def test_reload_config_lives_only_on_common_service() -> None:
    for descriptor in (
        common_pb2.DESCRIPTOR,
        configuration_pb2.DESCRIPTOR,
        energy_evaluator_pb2.DESCRIPTOR,
        energy_manager_pb2.DESCRIPTOR,
        storage_service_pb2.DESCRIPTOR,
    ):
        for service in descriptor.services_by_name.values():
            methods = {method.name for method in service.methods}
            if service.name == "CommonService":
                assert "ReloadConfig" in methods
            else:
                assert "ReloadConfig" not in methods, service.name


def test_get_config_returns_typed_any_and_global_hash() -> None:
    response = common_pb2.GetConfigResponse.DESCRIPTOR
    fields = {field.name: field.number for field in response.fields}
    assert fields == {
        "applied_config": 1,
        "config_hash": 3,
        "config_loaded_at": 4,
    }
    assert response.fields_by_name["applied_config"].message_type is not None
    assert response.fields_by_name["applied_config"].message_type.full_name == (
        "google.protobuf.Any"
    )


def test_reload_result_enums_match_frozen_semantics() -> None:
    enum = common_pb2.ReloadResult.DESCRIPTOR
    values = {value.name: value.number for value in enum.values}
    assert values == {
        "RELOAD_RESULT_UNSPECIFIED": 0,
        "RELOAD_APPLIED": 1,
        "RELOAD_UNCHANGED": 2,
        "RELOAD_FAILED": 3,
        "RELOAD_RESTART_REQUIRED": 4,
    }


def test_watch_frame_carries_sequence_hash_gap_and_any_payload() -> None:
    frame = common_pb2.WatchFrame.DESCRIPTOR
    fields = {field.name: field.number for field in frame.fields}
    assert fields == {
        "topic": 1,
        "runtime_instance_id": 2,
        "sequence": 3,
        "emitted_at": 4,
        "config_hash": 5,
        "data": 10,
        "gap": 11,
    }
    oneof = frame.oneofs_by_name["content"]
    assert {field.name for field in oneof.fields} == {"data", "gap"}
    gap = common_pb2.WatchGap.DESCRIPTOR
    assert {field.name: field.number for field in gap.fields} == {
        "lost_count": 1,
        "count_known": 2,
        "reason": 3,
    }
