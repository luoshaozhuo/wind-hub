"""按已登记目标、实际服务身份与核验后的 Descriptor 执行 RPC。"""

from __future__ import annotations

import json
import math
import os
import signal
import threading
from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from pathlib import Path
from types import FrameType
from typing import Any

import grpc
import typer
from google.protobuf.descriptor import Descriptor, MethodDescriptor
from google.protobuf.descriptor_pb2 import FieldDescriptorProto
from google.protobuf.json_format import Error, MessageToDict, Parse
from google.protobuf.message import Message
from google.protobuf.message_factory import GetMessageClass

from cli.rpc_reflection import registered_methods
from contracts import (
    collector_pb2,
    commander_pb2,
    common_pb2,
    common_pb2_grpc,
    configuration_pb2,
    data_generator_pb2,
    energy_evaluator_pb2,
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
    "energy_evaluator": energy_evaluator_pb2.DESCRIPTOR,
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


def _token(ref: object) -> str:
    if not isinstance(ref, str) or not ref.isidentifier():
        raise ValueError("invalid token reference")
    token = os.environ.get(ref, "")
    if len(token) < 32 or not token.isascii() or not token.isprintable() or " " in token:
        raise ValueError("missing or invalid token reference")
    return token


@contextmanager
def _session(
    service_id: str, *, discovery_only: bool = False, method_name: str = "", adopt: bool = False
) -> Iterator[tuple[grpc.Channel, list[MethodDescriptor], dict[str, Any], str, tuple[str, ...]]]:
    """显式环境覆盖只存目标和令牌引用。身份、角色或版本不匹配时不发业务请求。"""
    try:
        targets = json.loads(os.environ.get("WIND_HUB_CLI_SERVICE_TARGETS") or "{}")
        target = targets.get(service_id) if isinstance(targets, dict) else None
        required = {"endpoint", "auth_token_ref", "rpc_timeout"}
        optional = {
            f"{role}_token_ref"
            for role in ("query", "task", "trial", "replay", "review", "adopt", "config", "control")
        }
        if not isinstance(target, dict) or not required <= target.keys() <= required | optional:
            raise ValueError("unregistered CLI target")
        endpoint, ref, timeout = target["endpoint"], target["auth_token_ref"], target["rpc_timeout"]
        if not isinstance(endpoint, str):
            raise ValueError("invalid CLI target")
        validate_service_endpoint(endpoint)
        # Collector / Sink 的查询与配置凭据互斥。发现阶段只使用显式查询凭据，
        # 业务调用只使用目标凭据，鉴权失败时禁止切换凭据重试。
        token = _token(ref)
        query_token = _token(target.get("query_token_ref", ref))
        if type(timeout) not in (int, float) or not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("invalid rpc_timeout")
        options: dict[str, Any] = {
            "timeout": timeout,
            "metadata": (("authorization", f"Bearer {query_token}"),),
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
            source, methods = registered_methods(
                channel, (common_pb2.DESCRIPTOR, _SERVICES[info.process_role]), options
            )
            if not discovery_only:
                name = _select(methods, method_name).name
                role = {
                    "SetTaskState": "task",
                    "StartTrial": "trial",
                    "AbortTrial": "trial",
                    "GetTrial": "query",
                    "ListTrialRounds": "query",
                    "SetControlEnabled": "control",
                    "SetControlTarget": "control",
                    "GetTaskState": "query",
                    "GetEvent": "query",
                    "ListEvents": "query",
                    "GetStatistics": "query",
                    "GetReplay": "replay",
                    "StartReplay": "replay",
                    "QueryCoverage": "query",
                    "QueryControl": "query",
                    "ReloadConfig": "config",
                }.get(name)
                if name == "GetConfig" and info.process_role == "energy_evaluator":
                    role = "config"
                if name == "ReviewEvent":
                    role = "adopt" if adopt else "review"
                if role and f"{role}_token_ref" in target:
                    token = _token(target[f"{role}_token_ref"])
                options["metadata"] = (("authorization", f"Bearer {token}"),)
            yield channel, methods, options, source, (query_token, token)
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
            if detail in {"REFLECTION_REJECTED", "INVALID_REFLECTION_RESPONSE"}
            or detail.startswith(
                ("AMBIGUOUS_METHOD:", "METHOD_NOT_FOUND", "SERVICE_ID_OR_CONTRACT_MISMATCH")
            )
            else "INVALID_RPC_INPUT_OR_TARGET",
            err=True,
        )
        raise typer.Exit(2) from None


@rpc.command()
def interfaces(service_id: str, method: str | None = typer.Argument(None)) -> None:
    """核对远端声明的能力；本地 Descriptor 不作为远端注册证明。"""
    with _session(service_id, discovery_only=True) as (channel, methods, options, source, _):
        supported = common_pb2_grpc.CommonServiceStub(channel).GetCapabilities(
            common_pb2.Empty(), **options
        )
        selected = [_select(methods, method)] if method is not None else methods
        typer.echo(
            json.dumps(
                {
                    "source": source,
                    "reflection": (
                        "AVAILABLE" if source == "REMOTE_REFLECTION" else "DISCOVERY_UNAVAILABLE"
                    ),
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


def _output(message: Message, tokens: tuple[str, ...]) -> None:
    """保留 false、零值与显式 presence，防止回显调用凭据。"""
    data = MessageToDict(
        message, preserving_proto_field_name=True, always_print_fields_with_no_presence=True
    )
    payload = json.dumps(data, ensure_ascii=False)
    for token in sorted(set(tokens), key=len, reverse=True):
        payload = payload.replace(json.dumps(token)[1:-1], "[REDACTED]")
    typer.echo(payload)


@contextmanager
def _watch_interrupt() -> Iterator[None]:
    """Watch 主线程显式接收 SIGINT，退出后恢复调用方的信号策略。"""
    if threading.current_thread() is not threading.main_thread():
        yield
        return
    interrupted = False

    def interrupt(_signum: int, _frame: FrameType | None) -> None:
        nonlocal interrupted
        interrupted = True
        raise KeyboardInterrupt

    previous = signal.signal(signal.SIGINT, interrupt)
    try:
        yield
    finally:
        signal.signal(signal.SIGINT, previous)
        # 即使底层流在中断时正常结束，也不能将已收到的取消报告为成功。
        if interrupted:
            raise typer.Exit(130)


@rpc.command()
def call(
    service_id: str,
    method: str,
    request: str | None = typer.Option(None, "--request"),
    request_file: Path | None = typer.Option(None, "--request-file"),
) -> None:
    """使用已核验的方法发送一次业务请求，流式响应按行输出。"""
    if request is not None and request_file is not None:
        raise typer.BadParameter("choose one request source")
    if request_file is not None:
        try:
            if request_file.is_symlink() or not request_file.is_file():
                raise ValueError("invalid request file")
            request = request_file.read_text(encoding="utf-8")
        except (OSError, ValueError):
            typer.echo("INVALID_RPC_INPUT_OR_TARGET", err=True)
            raise typer.Exit(2) from None
    adopt = False
    if method.rsplit("/", 1)[-1] == "ReviewEvent":
        decision = energy_evaluator_pb2.ReviewRequest()
        try:
            Parse(request or "{}", decision)
        except Error as exc:
            raise typer.BadParameter("invalid review request") from exc
        adopt = decision.HasField("expected_selected_result_id")
    with _session(service_id, method_name=method, adopt=adopt) as session:
        channel, methods, options, source, tokens = session
        selected = _select(methods, method)
        if selected.client_streaming or selected.name == "ExportDatabase":
            raise typer.BadParameter("use the dedicated config database transfer commands")
        message = GetMessageClass(selected.input_type)()
        Parse(request if request is not None else "{}", message)
        path = "/" + _name(selected)
        decode = GetMessageClass(selected.output_type).FromString
        typer.echo(source + " " + path, err=True)
        if selected.server_streaming:
            with _watch_interrupt() if selected.name == "Watch" else nullcontext():
                replies = channel.unary_stream(
                    path, request_serializer=_serialize, response_deserializer=decode
                )(
                    message,
                    metadata=options["metadata"],
                    timeout=None if selected.name == "Watch" else options["timeout"],
                )
                try:
                    for reply in replies:
                        _output(reply, tokens)
                finally:
                    replies.cancel()
        else:
            reply = channel.unary_unary(
                path, request_serializer=_serialize, response_deserializer=decode
            )(message, **options)
            _output(reply, tokens)
