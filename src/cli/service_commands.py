"""服务状态、身份、受管操作及重新加载。"""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
from typing import Any

import grpc
import typer
from google.protobuf.json_format import MessageToDict

from cli.deployment_commands import deployment_call
from cli.deployment_config import _deployment_settings
from contracts import common_pb2 as common_pb
from contracts import common_pb2_grpc as common_rpc
from core.infrastructure.service_endpoint import validate_service_endpoint
from deployment import service as deployment_service

services = typer.Typer(help="Inspect and manage business OCI services.")


@services.command("status")
def status(
    endpoint: str = typer.Option(..., "--endpoint", help="business host:port"),
    token_env: str | None = typer.Option(None, "--token-env"),
) -> None:
    """Read actual current Common service health."""
    validate_service_endpoint(endpoint)
    token = os.environ.get(token_env, "") if token_env else ""
    if token_env and len(token) < 32:
        raise typer.BadParameter("service caller Bearer token is missing")
    metadata = (("authorization", f"Bearer {token}"),) if token else None

    async def invoke() -> dict[str, Any]:
        async with grpc.aio.insecure_channel(endpoint) as channel:
            stub = common_rpc.CommonServiceStub(channel)
            info, health = await asyncio.gather(
                stub.GetServiceInfo(
                    common_pb.Empty(),
                    timeout=10,
                    metadata=metadata,
                ),
                stub.GetServiceStatus(
                    common_pb.Empty(),
                    timeout=10,
                    metadata=metadata,
                ),
            )
            return {
                "service": MessageToDict(info, preserving_proto_field_name=True),
                "status": MessageToDict(health, preserving_proto_field_name=True),
            }

    try:
        print(json.dumps(asyncio.run(invoke()), indent=2, ensure_ascii=False))
    except (grpc.RpcError, ValueError, OSError) as exc:
        raise typer.BadParameter(str(exc)) from exc


@services.command("publishing")
def publishing(
    endpoint: str = typer.Option(..., "--endpoint"),
    token_env: str | None = typer.Option(None, "--token-env"),
) -> None:
    """查询 Collector 两路待发、在途、确认、重发和撤权状态。"""
    from contracts import collector_pb2 as pb
    from contracts import collector_pb2_grpc as rpc

    validate_service_endpoint(endpoint)
    token = os.environ.get(token_env, "") if token_env else ""
    if token_env and len(token) < 32:
        raise typer.BadParameter("service caller Bearer token is missing")
    metadata = (("authorization", f"Bearer {token}"),) if token else None
    try:
        with grpc.insecure_channel(endpoint) as channel:
            result = rpc.CollectorServiceStub(channel).GetPublishingStatus(
                pb.GetPublishingStatusRequest(), timeout=10, metadata=metadata
            )
        print(
            json.dumps(
                MessageToDict(
                    result,
                    preserving_proto_field_name=True,
                    always_print_fields_with_no_presence=True,
                ),
                indent=2,
            )
        )
    except grpc.RpcError as exc:
        raise typer.BadParameter(str(exc)) from exc


@services.command("compose")
def compose(
    action: str = typer.Argument(..., help="up, stop, start, ps, logs"),
    service: str = typer.Argument(..., help="explicit business service name"),
    config: Path | None = typer.Option(None, "--config"),
) -> None:
    """Operate one authorized service through the Deployment application."""

    def execute() -> None:
        deployment_service.validate_service_selection(action, service)
        deployment_service.operate_service(action, service, _deployment_settings(config))

    deployment_call(execute)


@services.command("info")
def service_info(
    endpoint: str = typer.Option(..., "--endpoint"),
    token_env: str | None = typer.Option(None, "--token-env"),
) -> None:
    """Read stable Common service identity without inferring Docker health."""
    validate_service_endpoint(endpoint)
    token = os.environ.get(token_env, "") if token_env else ""
    if token_env and len(token) < 32:
        raise typer.BadParameter("service caller Bearer token is missing")
    metadata = (("authorization", f"Bearer {token}"),) if token else None
    try:
        with grpc.insecure_channel(endpoint) as channel:
            reply = common_rpc.CommonServiceStub(channel).GetServiceInfo(
                common_pb.Empty(),
                timeout=10,
                metadata=metadata,
            )
        print(
            json.dumps(MessageToDict(reply, preserving_proto_field_name=True), ensure_ascii=False)
        )
    except (grpc.RpcError, ValueError, OSError) as exc:
        raise typer.BadParameter(str(exc)) from exc


@services.command("reload")
def reload_service(
    service_id: str = typer.Argument(...),
    endpoint: str = typer.Option(..., "--endpoint"),
    token_env: str = typer.Option(..., "--token-env"),
) -> None:
    """Use the same explicitly authorized RPC as config reload."""
    from cli.configuration_commands import service_reload

    service_reload(service_id, endpoint=endpoint, token_env=token_env)
