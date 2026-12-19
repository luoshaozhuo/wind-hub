"""字段编号/枚举数值唯一性，以及禁止项：旧契约残留与故障注入接口。"""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from google.protobuf.descriptor import Descriptor, EnumDescriptor, FileDescriptor
from google.protobuf.descriptor_pb2 import FileDescriptorProto

from contracts import (
    collector_pb2,
    commander_pb2,
    common_pb2,
    configuration_pb2,
    data_generator_pb2,
    energy_evaluator_config_pb2,
    energy_evaluator_pb2,
    energy_manager_config_pb2,
    energy_manager_pb2,
    industrial_gateway_pb2,
    sink_service_pb2,
    storage_service_pb2,
)

pytestmark = pytest.mark.module

ALL_FILES: tuple[FileDescriptor, ...] = (
    common_pb2.DESCRIPTOR,
    collector_pb2.DESCRIPTOR,
    commander_pb2.DESCRIPTOR,
    configuration_pb2.DESCRIPTOR,
    energy_manager_pb2.DESCRIPTOR,
    energy_manager_config_pb2.DESCRIPTOR,
    energy_evaluator_pb2.DESCRIPTOR,
    energy_evaluator_config_pb2.DESCRIPTOR,
    storage_service_pb2.DESCRIPTOR,
    sink_service_pb2.DESCRIPTOR,
    industrial_gateway_pb2.DESCRIPTOR,
    data_generator_pb2.DESCRIPTOR,
)


def _all_messages(file_desc: FileDescriptor) -> Iterator[Descriptor]:
    stack = list(file_desc.message_types_by_name.values())
    while stack:
        message = stack.pop()
        yield message
        stack.extend(message.nested_types_by_name.values())


def test_field_numbers_and_names_unique_per_message() -> None:
    for file_desc in ALL_FILES:
        for message in _all_messages(file_desc):
            numbers = [field.number for field in message.fields]
            names = [field.name for field in message.fields]
            assert len(numbers) == len(set(numbers)), f"{message.full_name} 字段编号重复"
            assert len(names) == len(set(names)), f"{message.full_name} 字段名重复"
            # 冻结要求：字段号为正，保留号由 protoc 检查。
            assert all(number >= 1 for number in numbers)


def _all_enums(file_desc: FileDescriptor) -> Iterator[EnumDescriptor]:
    yield from file_desc.enum_types_by_name.values()
    for message in _all_messages(file_desc):
        yield from message.enum_types_by_name.values()


def test_enum_numbers_unique_and_unspecified_zero() -> None:
    for file_desc in ALL_FILES:
        for enum in _all_enums(file_desc):
            values = [value.number for value in enum.values]
            assert len(values) == len(set(values)), f"{enum.full_name} 枚举数值重复"
            if enum.values and enum.values[0].name.endswith("_UNSPECIFIED"):
                assert enum.values[0].number == 0


def test_common_status_enum_frozen_values() -> None:
    # 正式 Proto 冻结后枚举数值不得复用；显式钉死收敛后的 Common 状态枚举。
    runtime_state = common_pb2.DESCRIPTOR.enum_types_by_name["RuntimeState"]
    assert [(v.name, v.number) for v in runtime_state.values] == [
        ("RUNTIME_STATE_UNSPECIFIED", 0),
        ("RUNTIME_STARTING", 1),
        ("RUNTIME_READY", 2),
        ("RUNTIME_DEGRADED", 3),
        ("RUNTIME_DISABLED", 4),
        ("RUNTIME_FAILED", 5),
        ("RUNTIME_STOPPING", 6),
    ]
    reload_result = common_pb2.DESCRIPTOR.enum_types_by_name["ReloadResult"]
    assert [(v.name, v.number) for v in reload_result.values] == [
        ("RELOAD_RESULT_UNSPECIFIED", 0),
        ("RELOAD_APPLIED", 1),
        ("RELOAD_UNCHANGED", 2),
        ("RELOAD_FAILED", 3),
        ("RELOAD_RESTART_REQUIRED", 4),
    ]


def test_snapshot_contract_retired_from_common() -> None:
    # D10 收敛（Contracts 设计 v1_53）：Common 不含配置修改/Snapshot 接口。
    # SnapshotScope 枚举与 GetServiceStatusResponse 4/5 字段（target/active_revision）
    # 均已退役，禁止复用其编号与名称。
    names = set(common_pb2.DESCRIPTOR.enum_types_by_name)
    assert "SnapshotScope" not in names
    messages = set(common_pb2.DESCRIPTOR.message_types_by_name)
    assert "SnapshotFile" not in messages
    assert "GetConfigSnapshotRequest" not in messages
    status = common_pb2.DESCRIPTOR.message_types_by_name["GetServiceStatusResponse"]
    assert not ({"target_revision", "active_revision"} & set(status.fields_by_name))
    file_proto = FileDescriptorProto()
    file_proto.ParseFromString(common_pb2.DESCRIPTOR.serialized_pb)
    status_proto = next(m for m in file_proto.message_type if m.name == "GetServiceStatusResponse")
    reserved_numbers = {
        number for r in status_proto.reserved_range for number in range(r.start, r.end)
    }
    assert {4, 5} <= reserved_numbers, "退役字段编号 4/5 必须保持 reserved"
    methods = set(common_pb2.DESCRIPTOR.services_by_name["CommonService"].methods_by_name)
    assert methods == {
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


def test_all_package_versions() -> None:
    assert {file_desc.package for file_desc in ALL_FILES} == {
        "windhub.common.v1",
        "windhub.configuration.v1",
        "windhub.energy_manager.v1",
        "windhub.energy_evaluator.v1",
        "windhub.storage.v2",
        "windhub.collector.v1",
        "windhub.commander.v1",
        "windhub.sink.v1",
        "windhub.gateway.v1",
        "windhub.data_generator.v1",
    }


def test_common_messages_defined_once_in_common_proto() -> None:
    shared = (
        "ScalarValue",
        "Sample",
        "PointMetadata",
        "OperationRequest",
        "OperationResult",
        "ObjectId",
        "Empty",
    )
    for file_desc in ALL_FILES[1:]:
        own = set(file_desc.message_types_by_name)
        assert own.isdisjoint(shared), f"{file_desc.name} 重复声明公共消息 {own & set(shared)}"
    for name in shared:
        assert name in common_pb2.DESCRIPTOR.message_types_by_name


def test_no_fault_injection_rpcs_or_messages() -> None:
    forbidden = ("fault", "inject", "chaos")
    for file_desc in ALL_FILES:
        for service in file_desc.services_by_name.values():
            for method in service.methods:
                lowered = method.name.lower()
                assert not any(token in lowered for token in forbidden), method.full_name
        for message in _all_messages(file_desc):
            lowered = message.name.lower()
            assert not any(token in lowered for token in forbidden), message.full_name


def test_no_retired_packages_or_services() -> None:
    retired_packages = ("windhub.collector.v2", "windhub.sink.v0", "windhub.gateway.v0")
    for file_desc in ALL_FILES:
        assert file_desc.package not in retired_packages
        service_names = set(file_desc.services_by_name)
        assert service_names.isdisjoint(
            {
                "CollectorTaskService",
                "CollectorConfigService",
                "CollectorMetricsService",
                "SinkDeliveryService",
            }
        )


def test_no_google_empty_substitute() -> None:
    # Empty 由 common.proto 自定义承载；GetServiceInfo 等无参 RPC 必须引用它。
    get_info = common_pb2.DESCRIPTOR.services_by_name["CommonService"].methods_by_name[
        "GetServiceInfo"
    ]
    assert get_info.input_type.full_name == "windhub.common.v1.Empty"
