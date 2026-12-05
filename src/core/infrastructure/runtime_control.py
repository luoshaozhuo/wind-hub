"""Explicit ServiceConfigControl gRPC adapter for business services."""

from __future__ import annotations

from typing import Any

import grpc

from contracts import common_pb2
from contracts import service_config_control_pb2 as pb
from contracts import service_config_control_pb2_grpc as rpc
from core.application.runtime_reload import RuntimeReloadManager

_RESULTS = {
    "APPLIED": common_pb2.RELOAD_APPLIED,
    "UNCHANGED": common_pb2.RELOAD_UNCHANGED,
    "FAILED": common_pb2.RELOAD_FAILED,
    "RESTART_REQUIRED": common_pb2.RELOAD_RESTART_REQUIRED,
}


class ServiceRuntimeControl(rpc.ServiceConfigControlServicer):
    """A business service registers this adapter; Configuration never does."""

    def __init__(self, reload_manager: RuntimeReloadManager[Any]) -> None:
        self._manager = reload_manager

    async def ReloadConfig(  # noqa: N802
        self,
        request: pb.ReloadConfigRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> pb.ReloadConfigResponse:
        if not request.request_id or len(request.request_id.encode("utf-8")) > 256:
            await context.abort(
                grpc.StatusCode.INVALID_ARGUMENT,
                "ReloadConfig requires request_id of at most 256 bytes",
            )
        outcome = await self._manager.reload()
        return pb.ReloadConfigResponse(
            result=_RESULTS[outcome.result],
            config_revision=outcome.revision,
            config_hash=outcome.config_hash,
            message=outcome.message,
        )
