"""Proto3 无法在 wire 层强制的约束：确认“可表达性”，并钉死 Server 校验责任。

设计要求必需参数必须校验、备份分块完整性必须核验、冲突使用 ABORTED 等。
Proto 本身不承担这些业务校验，本测试只验证契约具备表达所需输入/输出的能力，
并固化「以下条件必须由各 Server 实现运行时校验」的清单，防止后续阶段把
wire 可构造误判为校验已实现。
"""

from __future__ import annotations

import pytest

from contracts import collector_pb2, common_pb2, configuration_pb2

pytestmark = pytest.mark.module

# （输入消息类型，字段）——wire 层允许空值/非法值，Server 必须拒绝：
# 1. ReadPoints.point_ids 非空（Collector 查询语义）；
# 2. UpdateResources 每个 mutation 独立校验并逐对象返回结果（Contracts v1_53）；
# 3. RestoreDatabase 头部声明的 size_bytes/sha256 必须与实际分块一致；
# 4. page_size 服务端上限（分页约定）；
# 5. 版本冲突以 gRPC ABORTED 返回（传输层状态码，非消息字段）；
# 6. Configuration 写接口要求管理员 Bearer 令牌，未授权 UNAUTHENTICATED。
SERVER_VALIDATED_REQUIREMENTS = (
    "ReadPointsRequest.point_ids 非空",
    "UpdateResources 每个 mutation 服务端独立校验（MutationResult 逐对象表达）",
    "RestoreDatabase 头部 size_bytes/sha256 与实际分块一致性校验",
    "分页 page_size 服务端上限",
    "版本冲突以 gRPC ABORTED 返回（传输层状态码，非消息字段）",
    "Configuration 写接口管理员 Bearer 校验（UNAUTHENTICATED）",
)


def test_wire_accepts_empty_point_ids_server_must_reject() -> None:
    request = collector_pb2.ReadPointsRequest(device_id="d1", point_ids=[], timeout_ms=100)
    decoded = collector_pb2.ReadPointsRequest()
    decoded.ParseFromString(request.SerializeToString())
    assert decoded.point_ids == []  # 非空校验只能由 Server 返回 INVALID_ARGUMENT。


def test_mutation_failure_is_wire_expressible_per_object() -> None:
    def key_of(name: str) -> configuration_pb2.ResourceKey:
        return configuration_pb2.ResourceKey(
            type=configuration_pb2.RESOURCE_INST_DEVICE,
            key_fields=[
                configuration_pb2.ScalarField(
                    column="id", value=common_pb2.ScalarValue(string_value=name)
                )
            ],
        )

    request = configuration_pb2.UpdateResourcesRequest(
        request_id="req-1",
        mutations=[
            configuration_pb2.ResourceMutation(
                action=configuration_pb2.MUTATION_CREATE, key=key_of("d1")
            ),
            configuration_pb2.ResourceMutation(
                action=configuration_pb2.MUTATION_DELETE, key=key_of("d2")
            ),
        ],
    )
    assert len(request.mutations) == 2  # Server 必须对每个 mutation 独立校验，任一失败整笔回滚。
    # 旧 expected_revision CAS 与 revision 字段已退役：并发控制不再走配置修订号。
    assert (
        "expected_revision"
        not in configuration_pb2.UpdateResourcesRequest.DESCRIPTOR.fields_by_name
    )
    response = configuration_pb2.UpdateResourcesResponse(
        config_hash="a" * 64,
        results=[
            configuration_pb2.MutationResult(key=key_of("d1"), result="CREATED"),
            configuration_pb2.MutationResult(key=key_of("d2"), result="FAILED"),
        ],
    )
    assert response.results[1].result == "FAILED"  # 失败逐对象表达，不得部分成功伪装全成功。


def test_restore_header_mismatch_is_wire_expressible_server_must_reject() -> None:
    header = configuration_pb2.DatabaseFileHeader(
        total_size_bytes=999, sha256_hex="0" * 64, schema_version="1.3"
    )
    chunk = configuration_pb2.DatabaseChunk(header=header)
    decoded = configuration_pb2.DatabaseChunk()
    decoded.ParseFromString(chunk.SerializeToString())
    # 声明值与实际分块不可能在 wire 层互相约束；一致性由 Server 校验。
    assert decoded.header.total_size_bytes == 999


def test_operation_result_can_carry_business_status_and_error() -> None:
    # gRPC 传输错误与业务执行状态分离：失败仍以正常响应返回逐对象状态。
    result = common_pb2.OperationResult(
        operation_id="op-1",
        accepted=False,
        desired_state="RUNNING",
        actual_state="STOPPED",
        revision="r2",
        error_code="FAILED_PRECONDITION",
        message="watchdog fence active",
    )
    decoded = common_pb2.OperationResult()
    decoded.ParseFromString(result.SerializeToString())
    assert decoded.accepted is False
    assert decoded.error_code == "FAILED_PRECONDITION"


def test_documented_requirement_list_is_explicit() -> None:
    # 钉死清单：契约冻结时这些语义已确认归属 Server，Proto 层不提供 enforcement。
    assert len(SERVER_VALIDATED_REQUIREMENTS) == 6
