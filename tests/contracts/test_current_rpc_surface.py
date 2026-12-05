"""Current formal RPC surface; legacy repository and publish RPCs are forbidden."""

from __future__ import annotations

import pytest
from google.protobuf.descriptor import FileDescriptor

from configuration_service.server import (
    ConfigurationCommonService,
    ConfigurationRpcService,
)
from contracts import common_pb2, configuration_pb2, service_config_control_pb2, storage_service_pb2

pytestmark = pytest.mark.module

CONFIGURATION_METHODS = frozenset(
    {
        "GetServiceRuntimeConfig",
        "GetResource",
        "ListResources",
        "GetSourceResource",
        "ListSourceResources",
        "UpdateResources",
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
    }
)
STORAGE_METHODS = frozenset(
    {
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
        (configuration_pb2.DESCRIPTOR, CONFIGURATION_METHODS),
        (common_pb2.DESCRIPTOR, COMMON_METHODS),
        (storage_service_pb2.DESCRIPTOR, STORAGE_METHODS),
        (service_config_control_pb2.DESCRIPTOR, frozenset({"ReloadConfig"})),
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
