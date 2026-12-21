"""受管路由选择和按方法隔离的 gRPC 调用。"""

import base64
import hmac
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from importlib import import_module
from pathlib import Path
from typing import Any

from fastapi import Request
from google.protobuf.message import Message

from web_server.domain.exceptions import Reason, RejectedError, require
from web_server.infrastructure.persistence.store import digest, encode


def binding(r: Request, farm: str, service: str, instance: str = "") -> dict[str, Any]:
    options = r.app.state.config["bindings"].get(farm, [])
    rows = [b for b in options if b["service"] == service and (not instance or b["id"] == instance)]
    require(len(rows) == 1, Reason.PRECONDITION, "未绑定唯一服务实例")
    return dict(rows[0])


def message(value: Message) -> dict[str, Any]:
    from google.protobuf.json_format import MessageToDict

    return MessageToDict(
        value, preserving_proto_field_name=True, always_print_fields_with_no_presence=True
    )


@contextmanager
def connection(
    target: dict[str, Any], method: str, *, common: bool = False
) -> Iterator[tuple[Callable[..., Any], Callable[..., Any], tuple[tuple[str, str], ...]]]:
    import grpc

    name = "common" if common else target["service"]
    module = import_module(f"contracts.{name}_pb2")
    services = list(module.DESCRIPTOR.services_by_name.values())
    require(len(services) == 1, Reason.UNAVAILABLE)
    descriptor = services[0]
    request_type = descriptor.methods_by_name[method].input_type
    from google.protobuf.message_factory import GetMessageClass

    factory = GetMessageClass(request_type)
    secret = target["credentials"].get(method)
    require(secret, Reason.PRECONDITION, "缺少下游方法授权")
    token = Path(secret).read_text(encoding="utf8").strip()
    require(token, Reason.PRECONDITION, "下游凭据为空")
    options = [("grpc.enable_retries", 0)]
    if target.get("ca_file"):
        channel = grpc.secure_channel(
            target["endpoint"],
            grpc.ssl_channel_credentials(Path(target["ca_file"]).read_bytes()),
            options=options,
        )
    else:
        require(target.get("private_network") is True, Reason.PRECONDITION, "需要配置服务证书")
        channel = grpc.insecure_channel(target["endpoint"], options=options)
    try:
        stub = getattr(import_module(f"contracts.{name}_pb2_grpc"), descriptor.name + "Stub")(
            channel
        )
        yield getattr(stub, method), factory, (("authorization", "Bearer " + token),)
    except grpc.RpcError as exc:
        status = {
            "INVALID_ARGUMENT": Reason.INVALID,
            "FAILED_PRECONDITION": Reason.PRECONDITION,
            "ABORTED": Reason.CONFLICT,
            "NOT_FOUND": Reason.MISSING,
            "PERMISSION_DENIED": Reason.FORBIDDEN,
            "ALREADY_EXISTS": Reason.CONFLICT,
            "RESOURCE_EXHAUSTED": Reason.BUSY,
            "DEADLINE_EXCEEDED": Reason.TIMEOUT,
        }.get(exc.code().name, Reason.UNAVAILABLE)
        raise RejectedError(status, f"{method} 调用失败，{exc.code().name}") from exc
    finally:
        channel.close()


def call(
    target: dict[str, Any],
    method: str,
    fields: dict[str, Any] | None = None,
    *,
    common: bool = False,
) -> Any:
    from google.protobuf.json_format import ParseDict, ParseError

    with connection(target, method, common=common) as (rpc, factory, metadata):
        try:
            request = factory()
            require(
                not fields or set(fields).issubset(request.DESCRIPTOR.fields_by_name),
                Reason.INVALID,
                "请求字段须使用契约原名",
            )
            ParseDict(fields or {}, request)
        except ParseError as exc:
            raise RejectedError(Reason.INVALID, "请求与服务契约不一致") from exc
        return rpc(request, timeout=6, metadata=metadata)


def instance_info(target: dict[str, Any]) -> Any:
    info = call(target, "GetServiceInfo", common=True)
    require(
        info.service_id == target["id"] and info.runtime_instance_id,
        Reason.PRECONDITION,
        "服务身份不一致",
    )
    return info


def cursor(r: Request, snapshot: str, value: str | None = None) -> str:
    query = sorted((k, v) for k, v in r.query_params.multi_items() if k != "cursor")
    scope = [r.state.actor, r.url.path, query, snapshot]

    def sign(data: bytes) -> str:
        return hmac.digest(r.app.state.secret, encode(scope) + data, "sha256").hex()

    if value is not None:
        if not value:
            return ""
        data = base64.urlsafe_b64encode(value.encode())
        return data.decode() + "." + sign(data)
    raw = r.query_params.get("cursor")
    if not raw:
        return ""
    body, _, mac = raw.partition(".")
    require(hmac.compare_digest(mac, sign(body.encode())), Reason.CONFLICT, "分页范围或快照已变化")
    return base64.urlsafe_b64decode(body).decode()


def revision(r: Request, target: dict[str, Any]) -> str:
    return digest(
        encode(
            [
                target["id"],
                instance_info(target).runtime_instance_id,
                call(target, "GetConfig", common=True).config_hash,
            ]
        )
    )


def ns(value: str) -> int:
    from google.protobuf.timestamp_pb2 import Timestamp

    timestamp = Timestamp()
    timestamp.FromJsonString(value)
    return timestamp.ToNanoseconds()


def call_data(target: dict[str, Any], method: str, fields: dict[str, Any]) -> dict[str, Any]:
    return message(call(target, method, fields))


def fetch_command_result(target: dict[str, Any], key: str) -> dict[str, Any]:
    """在同一配置绑定上校验服务身份并读取指令结果。"""
    instance_info(target)
    return message(call(target, "GetCommandResult", {"command_id": key}))


def command_version(target: dict[str, Any]) -> tuple[str, str]:
    """仅返回实例与生效配置标识，不向用例传递协议对象。"""
    instance = instance_info(target).runtime_instance_id
    return instance, call(target, "GetConfig", common=True).config_hash
