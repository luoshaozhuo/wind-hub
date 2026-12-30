"""回环对端只实现测试需要的方法，其余调用明确返回 UNIMPLEMENTED。"""

from collections.abc import AsyncIterator
from typing import Any, Never

import grpc

from contracts import common_pb2_grpc, configuration_pb2_grpc
from core.infrastructure.rpc_auth import inactive_rpc


async def inactive_stream(
    self: object, request: object, context: grpc.aio.ServicerContext[Any, Any]
) -> AsyncIterator[Never]:
    """使用异步生成器注册响应流，首帧之前即中止，不能把未启用的流误判为空文件。"""
    yield await inactive_rpc(self, request, context)


class RuntimeConfigurationPeer(configuration_pb2_grpc.ConfigurationServiceServicer):
    """仅允许测试对端提供运行配置，可按需提供数据库信息。"""

    GetDatabaseInfo = inactive_rpc
    RecordTasks = inactive_rpc
    GetViewSchema = inactive_rpc
    CheckDatabase = inactive_rpc
    ExportDatabase = inactive_stream
    GetResource = inactive_rpc
    ListResources = inactive_rpc
    GetSourceResource = inactive_rpc
    ListSourceResources = inactive_rpc
    UpdateResources = inactive_rpc

    async def RestoreDatabase(  # noqa: N802
        self, request_iterator: object, context: grpc.aio.ServicerContext[Any, Any]
    ) -> Never:
        await inactive_rpc(self, request_iterator, context)


class IdentityPeer(common_pb2_grpc.CommonServiceServicer):
    """用于校验身份和调用路由的公共接口。"""

    GetCapabilities = inactive_rpc
    GetServiceStatus = inactive_rpc
    GetMetrics = inactive_rpc
    GetEvents = inactive_rpc
    Diagnose = inactive_rpc
    GetConfig = inactive_rpc
    ReloadConfig = inactive_rpc
    Watch = inactive_stream
