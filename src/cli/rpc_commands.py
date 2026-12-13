"""按已登记目标、实际服务身份与匹配版本的本地 Descriptor 执行 RPC。"""

from __future__ import annotations

import json
import math
import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import grpc
import typer
from google.protobuf.descriptor import Descriptor, MethodDescriptor
from google.protobuf.descriptor_pb2 import FieldDescriptorProto
from google.protobuf.json_format import Error, MessageToDict, Parse
from google.protobuf.message import Message
from google.protobuf.message_factory import GetMessageClass

from contracts import (
    collector_pb2,
    commander_pb2,
    common_pb2,
    common_pb2_grpc,
    configuration_pb2,
    data_generator_pb2,
    energy_manager_pb2,
    industrial_gateway_pb2,
    sink_service_pb2,
    storage_service_pb2,
)
from core.infrastructure.service_endpoint import validate_service_endpoint

rpc = typer.Typer()
_SERVICES = {
    "configuration": configuration_pb2.DESCRIPTOR,
    "commander": commander_pb2.DESCRIPTOR,
    "collector": collector_pb2.DESCRIPTOR,
    "gateway": industrial_gateway_pb2.DESCRIPTOR,
    "storage": storage_service_pb2.DESCRIPTOR,
    "sink": sink_service_pb2.DESCRIPTOR,
    "data_generator": data_generator_pb2.DESCRIPTOR,
    "energy_manager": energy_manager_pb2.DESCRIPTOR,
}


def _name(method: MethodDescriptor) -> str:
    return f"{method.containing_service.full_name}/{method.name}"


def _select(methods: list[MethodDescriptor], name: str) -> MethodDescriptor:
    matches = [item for item in methods if name in (item.name, _name(item))]
    if not matches:
        raise ValueError("METHOD_NOT_FOUND")
    if len(matches) != 1:
        raise ValueError("AMBIGUOUS_METHOD: " + ", ".join(map(_name, matches)))
    return matches[0]


def _describe(message: Descriptor) -> dict[str, Any]:
    return {
        "type": message.full_name,
        "fields": [
            {
                "name": field.json_name,
                "type": field.message_type.full_name
                if field.message_type
                else field.enum_type.full_name
                if field.enum_type
                else FieldDescriptorProto.Type.Name(FieldDescriptorProto.Type.ValueType(field.type))
                .removeprefix("TYPE_")
                .lower(),
                "repeated": field.is_repeated,
                "presence": field.has_presence,
                "oneof": field.containing_oneof.name if field.containing_oneof else None,
                "constraints": "NOT_DOCUMENTED",
            }
            for field in message.fields
        ],
    }


@contextmanager
def _session(
    service_id: str,
) -> Iterator[tuple[grpc.Channel, list[MethodDescriptor], dict[str, Any]]]:
    """显式环境覆盖只存目标和令牌引用。身份、角色或版本不匹配时不发业务请求。"""
    try:
        targets = json.loads(os.environ.get("WIND_HUB_CLI_SERVICE_TARGETS", "{}"))
        target = targets.get(service_id) if isinstance(targets, dict) else None
        if not isinstance(target, dict) or set(target) != {
            "endpoint",
            "auth_token_ref",
            "rpc_timeout",
        }:
            raise ValueError("unregistered CLI target")
        endpoint, ref, timeout = target["endpoint"], target["auth_token_ref"], target["rpc_timeout"]
        if not isinstance(endpoint, str) or not isinstance(ref, str) or not ref.isidentifier():
            raise ValueError("invalid CLI target")
        validate_service_endpoint(endpoint)
        token = os.environ.get(ref, "")
        if len(token) < 32 or not token.isascii() or not token.isprintable() or " " in token:
            raise ValueError("missing or invalid token reference")
        if type(timeout) not in (int, float) or not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("invalid rpc_timeout")
        options: dict[str, Any] = {
            "timeout": timeout,
            "metadata": (("authorization", f"Bearer {token}"),),
        }
        with grpc.insecure_channel(endpoint, options=(("grpc.enable_retries", 0),)) as channel:
            common = common_pb2_grpc.CommonServiceStub(channel)
            info = common.GetServiceInfo(common_pb2.Empty(), **options)
            version = "windhub.storage.v2" if info.process_role == "storage" else "1"
            if (
                info.service_id != service_id
                or info.process_role not in _SERVICES
                or info.contract_version != version
            ):
                raise ValueError("SERVICE_ID_OR_CONTRACT_MISMATCH")
            methods = [
                method
                for descriptor in (common_pb2.DESCRIPTOR, _SERVICES[info.process_role])
                for service in descriptor.services_by_name.values()
                for method in service.methods
            ]
            yield channel, methods, options
    except grpc.RpcError as exc:
        code = exc.code()
        typer.echo(code.name, err=True)
        raise typer.Exit(
            2
            if code
            in (
                grpc.StatusCode.UNAUTHENTICATED,
                grpc.StatusCode.PERMISSION_DENIED,
                grpc.StatusCode.INVALID_ARGUMENT,
            )
            else 3
        ) from None
    except KeyboardInterrupt:
        raise typer.Exit(130) from None
    except (OSError, Error, ValueError, OverflowError, TypeError) as exc:
        # Protobuf 和文件解析异常可能包含敏感请求原文。
        detail = str(exc)
        typer.echo(
            detail
            if detail.startswith(
                ("AMBIGUOUS_METHOD:", "METHOD_NOT_FOUND", "SERVICE_ID_OR_CONTRACT_MISMATCH")
            )
            else "INVALID_RPC_INPUT_OR_TARGET",
            err=True,
        )
        raise typer.Exit(2) from None


@rpc.command()
def interfaces(service_id: str, method: str | None = typer.Argument(None)) -> None:
    """核对远端声明的能力；本地 Descriptor 不作为远端注册证明。"""
    with _session(service_id) as (channel, methods, options):
        supported = common_pb2_grpc.CommonServiceStub(channel).GetCapabilities(
            common_pb2.Empty(), **options
        )
        selected = [_select(methods, method)] if method is not None else methods
        typer.echo(
            json.dumps(
                {
                    "source": "LOCAL_CONTRACT",
                    "reflection": "DISCOVERY_UNAVAILABLE",
                    "advertised": [
                        name
                        for name in supported.rpc_names
                        if name in {m.name for m in methods} or name in {_name(m) for m in methods}
                    ],
                    "methods": [
                        {
                            "method": _name(item),
                            "function": "NOT_DOCUMENTED",
                            "advertised": item.name in supported.rpc_names
                            or _name(item) in supported.rpc_names,
                            "client_streaming": item.client_streaming,
                            "server_streaming": item.server_streaming,
                            "input": _describe(item.input_type),
                            "output": _describe(item.output_type),
                        }
                        for item in selected
                    ],
                }
            )
        )


def _serialize(message: Message) -> bytes:
    return message.SerializeToString()


def _output(message: Message, options: dict[str, Any]) -> None:
    """保留 false、零值与显式 presence，防止回显调用凭据。"""
    data = MessageToDict(
        message, preserving_proto_field_name=True, always_print_fields_with_no_presence=True
    )
    authorization = options["metadata"][0][1]
    token = authorization.removeprefix("Bearer ")
    payload = json.dumps(data, ensure_ascii=False)
    typer.echo(payload.replace(json.dumps(token)[1:-1], "[REDACTED]"))


@rpc.command()
def call(
    service_id: str,
    method: str,
    request: str | None = typer.Option(None, "--request"),
    request_file: Path | None = typer.Option(None, "--request-file"),
) -> None:
    """使用本地正式契约发送一次业务请求，流式响应按行输出。"""
    if request is not None and request_file is not None:
        raise typer.BadParameter("choose one request source")
    with _session(service_id) as (channel, methods, options):
        selected = _select(methods, method)
        if selected.client_streaming or selected.name == "ExportDatabase":
            raise typer.BadParameter("use the dedicated config database transfer commands")
        if request_file is not None:
            if request_file.is_symlink() or not request_file.is_file():
                raise ValueError("invalid request file")
            request = request_file.read_text(encoding="utf-8")
        message = GetMessageClass(selected.input_type)()
        Parse(request if request is not None else "{}", message)
        path = "/" + _name(selected)
        decode = GetMessageClass(selected.output_type).FromString
        typer.echo("LOCAL_CONTRACT " + path, err=True)
        if selected.server_streaming:
            replies = channel.unary_stream(
                path, request_serializer=_serialize, response_deserializer=decode
            )(message, metadata=options["metadata"])
            try:
                for reply in replies:
                    _output(reply, options)
            finally:
                replies.cancel()
        else:
            reply = channel.unary_unary(
                path, request_serializer=_serialize, response_deserializer=decode
            )(message, **options)
            _output(reply, options)
