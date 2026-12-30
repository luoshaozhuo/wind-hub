"""Typed Configuration CLI: source resources, Views, atomic updates and explicit Reload.

Management operations never access Configuration's SQLite file directly. The
Configuration server is independent and is never started or stopped by CLI.
"""

from __future__ import annotations

import asyncio
import json
import os
import uuid
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import grpc
import typer
from google.protobuf.json_format import MessageToDict, ParseDict

from contracts import common_pb2 as common_pb
from contracts import common_pb2_grpc as common_rpc
from contracts import configuration_pb2 as config_pb
from contracts import configuration_pb2_grpc as config_rpc
from core.infrastructure.service_endpoint import validate_service_endpoint

_ADMIN_METHODS = frozenset(
    {
        "RecordTasks",
        "GetSourceResource",
        "ListSourceResources",
        "GetResource",
        "ListResources",
        "UpdateResources",
        "ExportDatabase",
        "RestoreDatabase",
    }
)


def _admin_metadata() -> tuple[tuple[str, str], ...]:
    token = os.environ.get("WIND_HUB_CONFIGURATION_ADMIN_TOKEN", "")
    if len(token) < 32:
        raise ValueError("Configuration administrator Bearer token is missing")
    return (("authorization", f"Bearer {token}"),)


configuration = typer.Typer(help="Current SQLite Configuration resource and View operations.")


def _server(endpoint: str | None) -> str:
    target = endpoint or os.environ.get("CONFIGURATION_ENDPOINT", "")
    validate_service_endpoint(target)
    return target


def _read_json(value: Path) -> dict[str, Any]:
    if not value.is_file() or value.is_symlink():
        raise typer.BadParameter("input must be a regular JSON file")
    if value.stat().st_size > 1024 * 1024:
        raise typer.BadParameter("input JSON file exceeds 1 MiB")
    result = json.loads(value.read_text(encoding="utf-8"))
    if not isinstance(result, dict):
        raise typer.BadParameter("input JSON must be an object")
    return result


def _output(message: Any) -> None:
    print(
        json.dumps(
            MessageToDict(
                message,
                preserving_proto_field_name=True,
                always_print_fields_with_no_presence=True,
            ),
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
    )


def _typed(message: type[Any], source: dict[str, Any]) -> Any:
    return ParseDict(source, message(), ignore_unknown_fields=False)


async def _configuration_call(
    endpoint: str,
    method: str,
    request: Any,
) -> Any:
    async with grpc.aio.insecure_channel(
        endpoint,
        options=[
            ("grpc.max_receive_message_length", 64 * 1024 * 1024),
            ("grpc.max_send_message_length", 64 * 1024 * 1024),
        ],
    ) as channel:
        stub = config_rpc.ConfigurationServiceStub(channel)
        return await getattr(stub, method)(
            request,
            timeout=15,
            metadata=_admin_metadata() if method in _ADMIN_METHODS else None,
        )


def _execute(method: str, request: Any, endpoint: str | None) -> None:
    try:
        result = asyncio.run(_configuration_call(_server(endpoint), method, request))
        _output(result)
    except (OSError, ValueError, grpc.RpcError) as exc:
        raise typer.BadParameter(str(exc)) from exc


@configuration.command("records")
def record_tasks(farm: str, settings: Path | None = None, endpoint: str | None = None) -> None:
    """读取运行记录任务，或使用带 expected_revision 的 JSON 原子更新单个角色。"""
    fields = _read_json(settings) if settings else {}
    if fields.get("farm_id", farm) != farm:
        raise typer.BadParameter("风场不匹配")
    _execute(
        "RecordTasks", _typed(config_pb.RecordTaskRequest, {**fields, "farm_id": farm}), endpoint
    )


@configuration.command("db-info")
def database_info(
    endpoint: str | None = typer.Option(None, "--endpoint"),
) -> None:
    """Read schema version, global config hash and readiness."""
    _execute("GetDatabaseInfo", common_pb.Empty(), endpoint)


@configuration.command("check")
def database_check(
    endpoint: str | None = typer.Option(None, "--endpoint"),
) -> None:
    """Validate SQLite foreign keys, schema completeness and integrity."""
    _execute("CheckDatabase", common_pb.Empty(), endpoint)


@configuration.command("get")
def source_get(
    request: Path = typer.Option(..., "--request", help="JSON GetSourceResourceRequest"),
    endpoint: str | None = typer.Option(None, "--endpoint"),
) -> None:
    """Read one source table record by its exact composite primary key."""
    _execute(
        "GetSourceResource",
        _typed(config_pb.GetSourceResourceRequest, _read_json(request)),
        endpoint,
    )


@configuration.command("list")
def source_list(
    request: Path = typer.Option(..., "--request", help="JSON ListSourceResourcesRequest"),
    endpoint: str | None = typer.Option(None, "--endpoint"),
) -> None:
    """List source records with bounded signed pagination."""
    _execute(
        "ListSourceResources",
        _typed(config_pb.ListSourceResourcesRequest, _read_json(request)),
        endpoint,
    )


@configuration.command("view")
def view_get(
    request: Path = typer.Option(..., "--request", help="JSON GetResourceRequest"),
    endpoint: str | None = typer.Option(None, "--endpoint"),
) -> None:
    """Read one canonical joined View record."""
    _execute(
        "GetResource",
        _typed(config_pb.GetResourceRequest, _read_json(request)),
        endpoint,
    )


@configuration.command("views")
def view_list(
    request: Path = typer.Option(..., "--request", help="JSON ListResourcesRequest"),
    endpoint: str | None = typer.Option(None, "--endpoint"),
) -> None:
    """Page through a predefined Configuration read-only View."""
    _execute(
        "ListResources",
        _typed(config_pb.ListResourcesRequest, _read_json(request)),
        endpoint,
    )


@configuration.command("update")
def source_update(
    request: Path = typer.Option(..., "--request", help="JSON UpdateResourcesRequest"),
    endpoint: str | None = typer.Option(None, "--endpoint"),
) -> None:
    """Apply atomic source resource mutations and return the new global hash."""
    payload = _read_json(request)
    if not payload.get("request_id"):
        payload["request_id"] = str(uuid.uuid4())
    _execute(
        "UpdateResources",
        _typed(config_pb.UpdateResourcesRequest, payload),
        endpoint,
    )


@configuration.command("runtime")
def service_runtime(
    service_id: str,
    service_type: str,
    endpoint: str | None = typer.Option(None, "--endpoint"),
) -> None:
    """Inspect the single authoritative service runtime config."""
    enum_value = {
        "collector": config_pb.SERVICE_COLLECTOR,
        "sink": config_pb.SERVICE_SINK,
        "storage": config_pb.SERVICE_STORAGE,
        "commander": config_pb.SERVICE_COMMANDER,
        "gateway": config_pb.SERVICE_GATEWAY,
        "data-generator": config_pb.SERVICE_DATA_GENERATOR,
        "energy-manager": config_pb.SERVICE_ENERGY_MANAGER,
        "energy-evaluator": config_pb.SERVICE_ENERGY_EVALUATOR,
    }.get(service_type)
    if enum_value is None:
        raise typer.BadParameter("unknown business service type")
    _execute(
        "GetServiceRuntimeConfig",
        config_pb.GetServiceRuntimeConfigRequest(service_id=service_id, service_type=enum_value),
        endpoint,
    )


@configuration.command("reload")
def service_reload(
    service_id: str,
    endpoint: str = typer.Option(..., "--endpoint", help="business host:port"),
    token_env: str = typer.Option(..., "--token-env"),
) -> None:
    """Explicit service Reload; never restarts containers or Configuration."""
    validate_service_endpoint(endpoint)
    token = os.environ.get(token_env, "")
    if len(token) < 32:
        raise typer.BadParameter("business service CLI role token is missing")
    metadata = (("authorization", f"Bearer {token}"),)

    async def invoke() -> None:
        async with grpc.aio.insecure_channel(endpoint) as channel:
            common = common_rpc.CommonServiceStub(channel)
            identity = await common.GetServiceInfo(
                common_pb.Empty(),
                timeout=10,
                metadata=metadata,
            )
            if identity.service_id != service_id:
                raise ValueError("target gRPC listener has a different Service ID")
            reply = await common.ReloadConfig(
                common_pb.ReloadConfigRequest(request_id=str(uuid.uuid4())),
                timeout=30,
                metadata=metadata,
            )
            _output(reply)

    try:
        asyncio.run(invoke())
    except (grpc.RpcError, OSError, ValueError) as exc:
        raise typer.BadParameter(str(exc)) from exc


@configuration.command("export")
def database_export(
    output: Path = typer.Option(..., "--output"),
    endpoint: str | None = typer.Option(None, "--endpoint"),
) -> None:
    """Export a checksum-confirmed SQLite backup to a new local file."""
    import hashlib

    destination = output.absolute()
    if destination.exists() or destination.is_symlink():
        raise typer.BadParameter("refusing to overwrite existing database backup")

    async def invoke() -> None:
        async with grpc.aio.insecure_channel(
            _server(endpoint),
            options=[("grpc.max_receive_message_length", 64 * 1024 * 1024)],
        ) as channel:
            stub = config_rpc.ConfigurationServiceStub(channel)
            digest = hashlib.sha256()
            declared = None
            size = 0
            try:
                with destination.open("xb") as target:
                    async for chunk in stub.ExportDatabase(
                        common_pb.Empty(), timeout=120, metadata=_admin_metadata()
                    ):
                        part = chunk.WhichOneof("content")
                        if declared is None:
                            if part != "header":
                                raise ValueError("first export frame must be header")
                            declared = chunk.header
                            if declared.schema_version != "wind-hub":
                                raise ValueError("unexpected exported SQLite schema version")
                        elif part == "data":
                            size += len(chunk.data)
                            if size > declared.total_size_bytes:
                                raise ValueError("database transfer size exceeds header")
                            digest.update(chunk.data)
                            target.write(chunk.data)
                        else:
                            raise ValueError("invalid database export frame")
                if declared is None or size != declared.total_size_bytes:
                    raise ValueError("incomplete database export")
                if digest.hexdigest() != declared.sha256_hex:
                    raise ValueError("database checksum mismatch")
            except BaseException:
                destination.unlink(missing_ok=True)
                raise
            print(
                json.dumps(
                    {
                        "path": str(destination),
                        "bytes": size,
                        "sha256": digest.hexdigest(),
                    }
                )
            )

    try:
        asyncio.run(invoke())
    except (OSError, ValueError, grpc.RpcError) as exc:
        raise typer.BadParameter(str(exc)) from exc


@configuration.command("restore")
def database_restore(
    source: Path = typer.Option(..., "--source", help="existing SQLite backup"),
    yes: bool = typer.Option(False, "--yes", help="confirm destructive database replacement"),
    endpoint: str | None = typer.Option(None, "--endpoint"),
) -> None:
    """Restore a validated SQLite backup; business services still require Reload."""
    import hashlib

    if not yes:
        raise typer.BadParameter("RestoreDatabase requires explicit --yes")
    if source.is_symlink() or not source.is_file():
        raise typer.BadParameter("restore source must be an existing regular file")
    size = source.stat().st_size
    if not 0 < size <= 512 * 1024 * 1024:
        raise typer.BadParameter("restore source exceeds 512 MiB or is empty")
    with source.open("rb") as stream:
        if stream.read(16) != b"SQLite format 3\x00":
            raise typer.BadParameter("restore source is not a SQLite database")
        stream.seek(0)
        digest = hashlib.file_digest(stream, "sha256").hexdigest()

    import sqlite3
    from contextlib import closing

    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        version = db.execute("SELECT version FROM meta_db_version").fetchone()[0]
    if version != "wind-hub":
        raise ValueError("不支持的配置版本")

    async def chunks() -> AsyncIterator[config_pb.DatabaseChunk]:
        yield config_pb.DatabaseChunk(
            header=config_pb.DatabaseFileHeader(
                total_size_bytes=size,
                sha256_hex=digest,
                schema_version=version,
            )
        )
        with source.open("rb") as stream:
            while part := await asyncio.to_thread(stream.read, 1024 * 1024):
                yield config_pb.DatabaseChunk(data=part)

    async def invoke() -> None:
        async with grpc.aio.insecure_channel(
            _server(endpoint),
            options=[("grpc.max_send_message_length", 64 * 1024 * 1024)],
        ) as channel:
            stub = config_rpc.ConfigurationServiceStub(channel)
            result = await stub.RestoreDatabase(chunks(), timeout=180, metadata=_admin_metadata())
            if not result.restored or result.schema_version != version:
                raise ValueError("Configuration did not confirm successful restore")
            _output(result)

    try:
        asyncio.run(invoke())
    except (OSError, ValueError, grpc.RpcError) as exc:
        raise typer.BadParameter(str(exc)) from exc
