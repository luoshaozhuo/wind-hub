"""Common runtime configuration responses shared by business gRPC adapters.

The hosting service must authenticate and authorize every request before
calling these helpers. Core does not register or own a gRPC server.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

import grpc
from google.protobuf.any_pb2 import Any as ProtobufAny
from google.protobuf.timestamp_pb2 import Timestamp

from contracts import common_pb2 as common
from core.application.runtime_reload import RuntimeReloadManager

_RELOAD_RESULTS = {
    "APPLIED": common.RELOAD_APPLIED,
    "UNCHANGED": common.RELOAD_UNCHANGED,
    "FAILED": common.RELOAD_FAILED,
    "RESTART_REQUIRED": common.RELOAD_RESTART_REQUIRED,
}


def _timestamp(value: datetime) -> Timestamp:
    stamp = Timestamp()
    stamp.FromDatetime(value)
    return stamp


def active_config(manager: RuntimeReloadManager[Any]) -> common.GetConfigResponse:
    """Return only the last applied typed DTO; never fetch candidate data."""
    applied = manager.current
    envelope = applied.source.config
    choice = envelope.WhichOneof("config")
    if not choice:
        raise ValueError("effective Configuration has no typed business payload")
    payload = getattr(envelope, choice)
    if not payload.IsInitialized():
        raise ValueError("effective Configuration payload is not initialized")
    value = ProtobufAny()
    value.Pack(payload)
    return common.GetConfigResponse(
        applied_config=value,
        config_hash=applied.source.config_hash,
        config_loaded_at=_timestamp(applied.loaded_at),
    )


async def reload_config(
    manager: RuntimeReloadManager[Any],
    request: common.ReloadConfigRequest,
    context: grpc.aio.ServicerContext[Any, Any],
) -> common.ReloadConfigResponse:
    """Invoke an authorized caller's atomic manager and report applied Hash."""
    if not request.request_id or len(request.request_id.encode("utf-8")) > 256:
        await context.abort(
            grpc.StatusCode.INVALID_ARGUMENT,
            "ReloadConfig requires request_id of 1..256 UTF-8 bytes",
        )
    outcome = await manager.reload()
    return common.ReloadConfigResponse(
        result=_RELOAD_RESULTS[outcome.result],
        config_hash=outcome.config_hash,
        message=outcome.message,
    )


def status_frame(
    status: common.GetServiceStatusResponse,
    runtime_instance_id: str,
    sequence: int,
) -> common.WatchFrame:
    """Wrap a real status observation in the shared strongly typed Watch wire."""
    if sequence < 1 or not runtime_instance_id:
        raise ValueError("invalid Watch sequence or runtime instance identity")
    payload = ProtobufAny()
    payload.Pack(status)
    return common.WatchFrame(
        topic="service.status",
        runtime_instance_id=runtime_instance_id,
        sequence=sequence,
        emitted_at=_timestamp(datetime.now().astimezone()),
        config_hash=status.config_hash,
        data=payload,
    )
