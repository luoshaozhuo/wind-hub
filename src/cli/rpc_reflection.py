"""只核对已登记角色的正式服务，远端描述不能扩展 CLI 的调用范围。"""

from __future__ import annotations

from typing import Any

import grpc
from google.protobuf.descriptor import FileDescriptor, MethodDescriptor
from google.protobuf.descriptor_pb2 import FieldDescriptorProto, FileDescriptorProto
from google.protobuf.descriptor_pool import DescriptorPool
from google.protobuf.message import DecodeError, Message
from google.protobuf.message_factory import GetMessageClass


def _reflection_types() -> tuple[type[Message], type[Message]]:
    """v1 与 v1alpha 共用的只读线格式子集，隔离于业务 DescriptorPool。"""
    schema = FileDescriptorProto(name="cli_reflection.proto", syntax="proto3")
    field = FieldDescriptorProto
    request = schema.message_type.add(name="Request")
    request.field.add(name="file_containing_symbol", number=4, type=field.TYPE_STRING)
    # 空串在 proto3 中须通过 oneof 保留 presence。
    request.oneof_decl.add(name="message_request")
    request.field[0].oneof_index = 0
    request.field.add(name="list_services", number=7, type=field.TYPE_STRING, oneof_index=0)
    service = schema.message_type.add(name="Service")
    service.field.add(name="name", number=1, type=field.TYPE_STRING)
    services = schema.message_type.add(name="Services")
    services.field.add(
        name="service",
        number=1,
        type=field.TYPE_MESSAGE,
        type_name=".Service",
        label=field.LABEL_REPEATED,
    )
    files = schema.message_type.add(name="Files")
    files.field.add(name="file", number=1, type=field.TYPE_BYTES, label=field.LABEL_REPEATED)
    error = schema.message_type.add(name="Error")
    error.field.add(name="code", number=1, type=field.TYPE_INT32)
    response = schema.message_type.add(name="Response")
    response.field.add(name="files", number=4, type=field.TYPE_MESSAGE, type_name=".Files")
    response.field.add(name="services", number=6, type=field.TYPE_MESSAGE, type_name=".Services")
    response.field.add(name="error", number=7, type=field.TYPE_MESSAGE, type_name=".Error")
    pool = DescriptorPool()
    pool.Add(schema)
    types = pool.FindFileByName(schema.name).message_types_by_name
    return GetMessageClass(types["Request"]), GetMessageClass(types["Response"])


_REQUEST, _RESPONSE = _reflection_types()


def _query(channel: grpc.Channel, version: str, options: dict[str, Any], **fields: str) -> Any:
    """每次请求使用独立双向流，避免服务端省略同一流已发送的依赖文件。"""
    path = f"/grpc.reflection.{version}.ServerReflection/ServerReflectionInfo"
    rpc: grpc.StreamStreamMultiCallable[bytes, bytes] = channel.stream_stream(path)
    request: Any = _REQUEST
    replies = rpc(iter([request(**fields).SerializeToString()]), **options)
    try:
        reply: Any = _RESPONSE.FromString(next(replies))
        if reply.HasField("error"):
            if reply.error.code == grpc.StatusCode.UNIMPLEMENTED.value[0]:
                return None
            raise ValueError("REFLECTION_REJECTED")
        return reply
    except StopIteration:
        raise ValueError("INVALID_REFLECTION_RESPONSE") from None
    finally:
        replies.cancel()


def _check_file(reply: Any, expected: FileDescriptor) -> None:
    """仅接受与本地正式契约相同的服务和消息定义，不加载对端代码或动态类型。"""
    if reply is None or not reply.HasField("files"):
        raise ValueError("INVALID_REFLECTION_RESPONSE")
    local = FileDescriptorProto.FromString(expected.serialized_pb)
    matches = []
    for data in reply.files.file:
        remote = FileDescriptorProto.FromString(data)
        if remote.name == local.name:
            remote.ClearField("source_code_info")
            matches.append(remote)
    local.ClearField("source_code_info")
    if matches != [local]:
        raise ValueError("SERVICE_ID_OR_CONTRACT_MISMATCH")


def registered_methods(
    channel: grpc.Channel, files: tuple[FileDescriptor, ...], options: dict[str, Any]
) -> tuple[str, list[MethodDescriptor]]:
    """仅在两版发现接口均未实现时退回已核对版本的本地契约。"""
    services = [service for file in files for service in file.services_by_name.values()]
    for version in ("v1", "v1alpha"):
        listing = None
        try:
            listing = _query(channel, version, options, list_services="")
            if listing is None:
                continue
            if not listing.HasField("services"):
                raise ValueError("INVALID_REFLECTION_RESPONSE")
            names = {item.name for item in listing.services.service}
            active = [item for item in services if item.full_name in names]
            for service in active:
                reply = _query(channel, version, options, file_containing_symbol=service.full_name)
                _check_file(reply, service.file)
            return "REMOTE_REFLECTION", [method for item in active for method in item.methods]
        except grpc.RpcError as exc:
            if listing is not None or exc.code() != grpc.StatusCode.UNIMPLEMENTED:
                raise
        except DecodeError:
            raise ValueError("INVALID_REFLECTION_RESPONSE") from None
    return "LOCAL_CONTRACT", [method for item in services for method in item.methods]
