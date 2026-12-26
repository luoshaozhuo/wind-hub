"""十个服务的 90 项 RPC，固定方法路径、消息类型和流式方向。"""

from __future__ import annotations

from types import ModuleType

import pytest
from google.protobuf.descriptor import FieldDescriptor, MethodDescriptor

from contracts import (
    collector_pb2,
    commander_pb2,
    common_pb2,
    configuration_pb2,
    data_generator_pb2,
    energy_evaluator_pb2,
    energy_manager_pb2,
    industrial_gateway_pb2,
    sink_service_pb2,
    storage_service_pb2,
)

pytestmark = pytest.mark.module

C = "windhub.common."

# package, service, [(rpc, 输入全名, 输出全名)]
EXPECTED: dict[ModuleType, tuple[str, str, list[tuple[str, str, str]]]] = {
    configuration_pb2: (
        "windhub.configuration",
        "ConfigurationService",
        [
            (
                "GetViewSchema",
                "windhub.configuration.GetViewSchemaRequest",
                "windhub.configuration.GetViewSchemaResponse",
            ),
            (
                "GetServiceRuntimeConfig",
                "windhub.configuration.GetServiceRuntimeConfigRequest",
                "windhub.configuration.ServiceRuntimeConfigResponse",
            ),
            (
                "GetResource",
                "windhub.configuration.GetResourceRequest",
                "windhub.configuration.ResourceResponse",
            ),
            (
                "ListResources",
                "windhub.configuration.ListResourcesRequest",
                "windhub.configuration.ListResourcesResponse",
            ),
            (
                "GetSourceResource",
                "windhub.configuration.GetSourceResourceRequest",
                "windhub.configuration.SourceResourceResponse",
            ),
            (
                "ListSourceResources",
                "windhub.configuration.ListSourceResourcesRequest",
                "windhub.configuration.ListSourceResourcesResponse",
            ),
            (
                "UpdateResources",
                "windhub.configuration.UpdateResourcesRequest",
                "windhub.configuration.UpdateResourcesResponse",
            ),
            ("GetDatabaseInfo", "windhub.common.Empty", "windhub.configuration.DatabaseInfo"),
            (
                "CheckDatabase",
                "windhub.common.Empty",
                "windhub.configuration.DatabaseCheckResult",
            ),
            ("ExportDatabase", "windhub.common.Empty", "windhub.configuration.DatabaseChunk"),
            (
                "RestoreDatabase",
                "windhub.configuration.DatabaseChunk",
                "windhub.configuration.DatabaseRestoreResult",
            ),
        ],
    ),
    energy_evaluator_pb2: (
        "windhub.energy_evaluator",
        "EnergyEvaluatorService",
        [
            (
                "ListEvents",
                "windhub.energy_evaluator.EventQuery",
                "windhub.energy_evaluator.EventPage",
            ),
            (
                "GetEvent",
                "windhub.energy_evaluator.EventKey",
                "windhub.energy_evaluator.EventDetail",
            ),
            (
                "GetStatistics",
                "windhub.energy_evaluator.StatisticsQuery",
                "windhub.energy_evaluator.Statistics",
            ),
            (
                "StartReplay",
                "windhub.energy_evaluator.RangeRequest",
                "windhub.energy_evaluator.Operation",
            ),
            (
                "DeleteResults",
                "windhub.energy_evaluator.RangeRequest",
                "windhub.energy_evaluator.Operation",
            ),
            (
                "GetOperation",
                "windhub.energy_evaluator.OperationKey",
                "windhub.energy_evaluator.Operation",
            ),
            (
                "ListOperations",
                "windhub.energy_evaluator.OperationQuery",
                "windhub.energy_evaluator.OperationPage",
            ),
            (
                "CancelOperation",
                "windhub.energy_evaluator.OperationKey",
                "windhub.energy_evaluator.Operation",
            ),
            (
                "SetTaskState",
                "windhub.energy_evaluator.TaskAction",
                "windhub.energy_evaluator.TaskState",
            ),
            (
                "GetTaskState",
                "windhub.energy_evaluator.TaskKey",
                "windhub.energy_evaluator.TaskState",
            ),
        ],
    ),
    energy_manager_pb2: (
        "windhub.energy_manager",
        "EnergyManagerService",
        [
            (
                "ListTrialRounds",
                "windhub.energy_manager.TrialPageRequest",
                "windhub.energy_manager.TrialPage",
            ),
            (
                "StartTrial",
                "windhub.energy_manager.TrialStart",
                "windhub.energy_manager.TrialStatus",
            ),
            (
                "AbortTrial",
                "windhub.energy_manager.TrialAbort",
                "windhub.energy_manager.TrialStatus",
            ),
            (
                "GetTrial",
                "windhub.energy_manager.TrialLookup",
                "windhub.energy_manager.TrialStatus",
            ),
            (
                "SetControlEnabled",
                "windhub.energy_manager.SetControlEnabledRequest",
                "windhub.energy_manager.SetControlEnabledResponse",
            ),
            (
                "SetControlTarget",
                "windhub.energy_manager.SetControlTargetRequest",
                "windhub.energy_manager.SetControlTargetResponse",
            ),
        ],
    ),
    storage_service_pb2: (
        "windhub.storage",
        "StorageService",
        [
            (
                "ReadExport",
                "windhub.storage.ExportReadRequest",
                "windhub.storage.ExportBlock",
            ),
            ("AppendControl", "windhub.storage.ControlBatch", "windhub.storage.ArchiveAck"),
            ("QueryControl", "windhub.storage.TraceQuery", "windhub.storage.TracePage"),
            ("QueryCoverage", "windhub.storage.TraceQuery", "windhub.storage.CoveragePage"),
            (
                "QuerySamples",
                "windhub.storage.QuerySamplesRequest",
                "windhub.storage.QuerySamplesResponse",
            ),
            (
                "QueryAggregates",
                "windhub.storage.QueryAggregatesRequest",
                "windhub.storage.QueryAggregatesResponse",
            ),
            (
                "CreateExport",
                "windhub.storage.CreateExportRequest",
                "windhub.storage.StorageTask",
            ),
            (
                "GetExportTask",
                "windhub.storage.GetStorageTaskRequest",
                "windhub.storage.StorageTask",
            ),
            (
                "CreateBackup",
                "windhub.storage.CreateBackupRequest",
                "windhub.storage.StorageTask",
            ),
            (
                "GetBackupTask",
                "windhub.storage.GetStorageTaskRequest",
                "windhub.storage.StorageTask",
            ),
            (
                "GetStorageStats",
                "windhub.storage.GetStorageStatsRequest",
                "windhub.storage.GetStorageStatsResponse",
            ),
            (
                "ListBlockedPartitions",
                "windhub.storage.ListBlockedPartitionsRequest",
                "windhub.storage.ListBlockedPartitionsResponse",
            ),
            (
                "RetryBlockedPartition",
                "windhub.storage.RetryBlockedPartitionRequest",
                "windhub.storage.RetryBlockedPartitionResponse",
            ),
        ],
    ),
    common_pb2: (
        "windhub.common",
        "CommonService",
        [
            ("GetServiceInfo", f"{C}Empty", f"{C}GetServiceInfoResponse"),
            ("GetServiceStatus", f"{C}Empty", f"{C}GetServiceStatusResponse"),
            ("GetCapabilities", f"{C}Empty", f"{C}GetCapabilitiesResponse"),
            ("GetMetrics", f"{C}GetMetricsRequest", f"{C}GetMetricsResponse"),
            ("GetEvents", f"{C}GetEventsRequest", f"{C}GetEventsResponse"),
            ("Diagnose", f"{C}DiagnoseRequest", f"{C}DiagnoseResponse"),
            ("GetConfig", f"{C}Empty", f"{C}GetConfigResponse"),
            ("ReloadConfig", f"{C}ReloadConfigRequest", f"{C}ReloadConfigResponse"),
            ("Watch", f"{C}WatchRequest", f"{C}WatchFrame"),
        ],
    ),
    collector_pb2: (
        "windhub.collector",
        "CollectorService",
        [
            (
                "ListDevices",
                "windhub.collector.ListDevicesRequest",
                "windhub.collector.ListDevicesResponse",
            ),
            (
                "GetDevice",
                "windhub.collector.DeviceQuery",
                "windhub.collector.GetDeviceResponse",
            ),
            (
                "ListPoints",
                "windhub.collector.ListPointsRequest",
                "windhub.collector.ListPointsResponse",
            ),
            (
                "GetPoint",
                "windhub.collector.PointQuery",
                "windhub.collector.GetPointResponse",
            ),
            (
                "ReadPoints",
                "windhub.collector.ReadPointsRequest",
                "windhub.collector.ReadPointsResponse",
            ),
            (
                "ListTasks",
                "windhub.collector.ListTasksRequest",
                "windhub.collector.ListTasksResponse",
            ),
            ("GetTask", f"{C}ObjectId", "windhub.collector.GetTaskResponse"),
            ("StartTask", f"{C}OperationRequest", f"{C}OperationResult"),
            ("StopTask", f"{C}OperationRequest", f"{C}OperationResult"),
            (
                "GetPublishingStatus",
                "windhub.collector.GetPublishingStatusRequest",
                "windhub.collector.GetPublishingStatusResponse",
            ),
            (
                "InterrogateDevice",
                "windhub.collector.InterrogateDeviceRequest",
                "windhub.collector.InterrogateDeviceResponse",
            ),
        ],
    ),
    commander_pb2: (
        "windhub.commander",
        "CommanderService",
        [
            (
                "SetTaskState",
                "windhub.commander.CommandTaskAction",
                "windhub.commander.CommandTaskState",
            ),
            (
                "GetTaskState",
                "windhub.commander.CommandTaskKey",
                "windhub.commander.CommandTaskState",
            ),
            (
                "ListDevices",
                "windhub.commander.ListDevicesRequest",
                "windhub.commander.ListDevicesResponse",
            ),
            ("GetDevice", f"{C}ObjectId", "windhub.commander.GetDeviceResponse"),
            (
                "ListPoints",
                "windhub.commander.ListPointsRequest",
                "windhub.commander.ListPointsResponse",
            ),
            (
                "SubmitCommand",
                "windhub.commander.SubmitCommandRequest",
                "windhub.commander.SubmitCommandResponse",
            ),
            (
                "SubmitCommands",
                "windhub.commander.SubmitCommandsRequest",
                "windhub.commander.SubmitCommandsResponse",
            ),
            (
                "GetCommandResult",
                "windhub.commander.GetCommandResultRequest",
                "windhub.commander.GetCommandResultResponse",
            ),
            (
                "GetRequestResult",
                "windhub.commander.GetRequestResultRequest",
                "windhub.commander.GetRequestResultResponse",
            ),
        ],
    ),
    sink_service_pb2: (
        "windhub.sink",
        "SinkService",
        [
            (
                "ListDeliveries",
                "windhub.sink.ListDeliveriesRequest",
                "windhub.sink.ListDeliveriesResponse",
            ),
            ("GetDelivery", f"{C}ObjectId", "windhub.sink.GetDeliveryResponse"),
            ("StartDelivery", f"{C}OperationRequest", f"{C}OperationResult"),
            ("StopDelivery", f"{C}OperationRequest", f"{C}OperationResult"),
        ],
    ),
    industrial_gateway_pb2: (
        "windhub.gateway",
        "IndustrialGatewayService",
        [
            (
                "ListGateways",
                "windhub.gateway.ListGatewaysRequest",
                "windhub.gateway.ListGatewaysResponse",
            ),
            ("GetGateway", f"{C}ObjectId", "windhub.gateway.GetGatewayResponse"),
            ("StartGateway", f"{C}OperationRequest", f"{C}OperationResult"),
            ("StopGateway", f"{C}OperationRequest", f"{C}OperationResult"),
            (
                "ListVariables",
                "windhub.gateway.ListVariablesRequest",
                "windhub.gateway.ListVariablesResponse",
            ),
            (
                "ReadVariables",
                "windhub.gateway.ReadVariablesRequest",
                "windhub.gateway.ReadVariablesResponse",
            ),
            (
                "UpdateVariables",
                "windhub.gateway.UpdateVariablesRequest",
                "windhub.gateway.UpdateVariablesResponse",
            ),
            (
                "ClaimTargets",
                "windhub.gateway.ClaimTargetsRequest",
                "windhub.gateway.ClaimTargetsResponse",
            ),
            (
                "ExecuteSimulationCommand",
                "windhub.gateway.SimulationCommandRequest",
                "windhub.gateway.SimulationCommandResponse",
            ),
            (
                "GetSimulationExecutionResult",
                "windhub.gateway.SimulationExecutionQuery",
                "windhub.gateway.SimulationCommandResponse",
            ),
        ],
    ),
    data_generator_pb2: (
        "windhub.data_generator",
        "DataGeneratorService",
        [
            (
                "ListDevices",
                "windhub.data_generator.ListDevicesRequest",
                "windhub.data_generator.ListDevicesResponse",
            ),
            (
                "GetDevice",
                f"{C}ObjectId",
                "windhub.data_generator.GetDeviceResponse",
            ),
            (
                "ListScenarios",
                "windhub.data_generator.ListScenariosRequest",
                "windhub.data_generator.ListScenariosResponse",
            ),
            (
                "GetGeneration",
                f"{C}ObjectId",
                "windhub.data_generator.GetGenerationResponse",
            ),
            (
                "StartGeneration",
                "windhub.data_generator.StartGenerationRequest",
                "windhub.data_generator.StartGenerationResponse",
            ),
            (
                "StopGeneration",
                "windhub.data_generator.StopGenerationRequest",
                "windhub.data_generator.StopGenerationResponse",
            ),
            (
                "ListVariables",
                "windhub.data_generator.ListVariablesRequest",
                "windhub.data_generator.ListVariablesResponse",
            ),
            (
                "UpdateVariables",
                "windhub.data_generator.UpdateVariablesRequest",
                "windhub.data_generator.UpdateVariablesResponse",
            ),
            (
                "GetInputExecution",
                "windhub.data_generator.GetInputExecutionRequest",
                "windhub.data_generator.GetInputExecutionResponse",
            ),
        ],
    ),
}


def _all_methods() -> list[MethodDescriptor]:
    methods: list[MethodDescriptor] = []
    for module in EXPECTED:
        for service in module.DESCRIPTOR.services_by_name.values():
            methods.extend(service.methods)
    return methods


# 以 RPC 全名为键，允许 ListDevices/ListPoints 等同名 RPC 分属不同 Service。
EXPECTED_RPCS: dict[str, tuple[str, str]] = {
    f"{package}.{service_name}.{rpc_name}": (input_name, output_name)
    for package, service_name, rpcs in EXPECTED.values()
    for rpc_name, input_name, output_name in rpcs
}


def test_each_proto_declares_exactly_one_service_with_expected_package() -> None:
    for module, (package, service_name, _) in EXPECTED.items():
        descriptor = module.DESCRIPTOR
        assert descriptor.package == package
        assert set(descriptor.services_by_name) == {service_name}


def test_rpc_total_is_92() -> None:
    assert sum(len(rpcs) for _, _, rpcs in EXPECTED.values()) == 92
    assert len(_all_methods()) == 92


def test_data_generator_rpc_count_is_nine() -> None:
    _, _, rpcs = EXPECTED[data_generator_pb2]
    assert len(rpcs) == 9


def test_input_execution_message_field_numbers_frozen() -> None:
    # Contracts v1_27：请求级执行证据消息字段编号不可重排。
    messages = data_generator_pb2.DESCRIPTOR.message_types_by_name
    request = messages["GetInputExecutionRequest"]
    response = messages["GetInputExecutionResponse"]
    assert [field.number for field in request.fields] == [1, 2]
    assert [field.name for field in request.fields] == ["generation_id", "request_id"]
    assert [field.number for field in response.fields] == [1, 2, 3]
    assert [field.name for field in response.fields] == [
        "request_id",
        "state",
        "effective_step",
    ]
    assert response.fields_by_name["effective_step"].type == FieldDescriptor.TYPE_UINT64


def test_commander_rpc_count_is_nine() -> None:
    _, _, rpcs = EXPECTED[commander_pb2]
    assert len(rpcs) == 9


def test_commander_message_and_field_counts() -> None:
    # Commander v2_29 增加任务控制、操作标识和独立反馈。
    messages = commander_pb2.DESCRIPTOR.message_types_by_name
    assert len(messages) == 18
    assert sum(len(message.fields) for message in messages.values()) == 75


def test_commander_has_no_manual_release_contract() -> None:
    descriptor = commander_pb2.DESCRIPTOR
    methods = descriptor.services_by_name["CommanderService"].methods_by_name
    assert len(methods) == 9
    assert "RecoverDeviceControl" not in methods
    assert not any(
        name.startswith("RecoverDeviceControl") for name in descriptor.message_types_by_name
    )


def test_commander_request_id_field_numbers_frozen() -> None:
    # 旧五 RPC 标签不可重编号；request_id 固定为单点请求 6、响应 7。
    request = commander_pb2.DESCRIPTOR.message_types_by_name["SubmitCommandRequest"]
    response = commander_pb2.DESCRIPTOR.message_types_by_name["SubmitCommandResponse"]
    assert request.fields_by_name["request_id"].number == 6
    assert response.fields_by_name["request_id"].number == 7


@pytest.mark.parametrize(
    "method",
    _all_methods(),
    ids=lambda method: method.full_name,
)
def test_rpc_name_io_types_and_streaming(method: MethodDescriptor) -> None:
    input_name, output_name = EXPECTED_RPCS[method.full_name]
    assert method.input_type.full_name == input_name
    assert method.output_type.full_name == output_name
    assert method.client_streaming is (method.name == "RestoreDatabase")
    assert method.server_streaming is (method.name in {"Watch", "ExportDatabase", "ReadExport"})


def test_service_names_match_design() -> None:
    actual = {next(iter(module.DESCRIPTOR.services_by_name)) for module in EXPECTED}
    assert actual == {
        "ConfigurationService",
        "CommonService",
        "EnergyManagerService",
        "EnergyEvaluatorService",
        "StorageService",
        "CollectorService",
        "CommanderService",
        "SinkService",
        "IndustrialGatewayService",
        "DataGeneratorService",
    }
