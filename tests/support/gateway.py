"""真实 Commander gRPC 测试对端及共享 TCP 端口工具。"""

from __future__ import annotations

import asyncio
import socket
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

import grpc

from contracts import commander_pb2 as cpb
from contracts import commander_pb2_grpc as crpc
from contracts import common_pb2 as common

_RESERVED_PORTS: set[int] = set()


def reserve_port() -> int:
    """预留一个本进程内唯一的本机 TCP 端口（关闭套接字后交调用方绑定）。"""
    for _ in range(100):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            sock.bind(("127.0.0.1", 0))
            port = int(sock.getsockname()[1])
        finally:
            sock.close()
        if port not in _RESERVED_PORTS:
            _RESERVED_PORTS.add(port)
            return port
    raise RuntimeError("could not allocate a unique test port")


@dataclass(slots=True)
class CommanderCall:
    device_id: str
    point_id: str
    command_id: str
    value: bool | int | float | str | bytes
    revision: str


@dataclass(slots=True)
class _Gate:
    inflight: dict[str, int] = field(default_factory=dict)
    max_inflight: dict[str, int] = field(default_factory=dict)


class FakeCommanderService(crpc.CommanderServiceServicer):
    """真实 grpc.aio Commander：按 (device, point) 配置裁决、延迟与并发观测。"""

    def __init__(self) -> None:
        self.calls: list[CommanderCall] = []
        self.accepted: dict[tuple[str, str], bool] = {}
        self.messages: dict[tuple[str, str], str] = {}
        self.delays: dict[tuple[str, str], float] = {}
        self.revisions: dict[str, str] = {}
        self.results: dict[str, cpb.GetCommandResultResponse] = {}
        self.rpc_aborts: dict[tuple[str, str], grpc.StatusCode] = {}
        self.get_device_calls: list[str] = []
        self.get_device_hook: (
            Callable[[str, grpc.aio.ServicerContext[Any, Any]], Awaitable[cpb.GetDeviceResponse]]
            | None
        ) = None
        # 真实入站 SubmitCommand 次数（abort 在记录 calls 之前发生，
        # 该计数用于证明 abort 场景恰好送达一次且无重试）。
        self.submit_attempts: dict[tuple[str, str], int] = {}
        # Every inbound SubmitCommand request_id, even when the RPC aborts before
        # recording a command. Detect duplicate submissions even with identical request IDs.
        self.submit_request_ids: dict[tuple[str, str], list[str]] = {}
        # accepted=True 但故意不返回 command_id 的目标（权威空 ID → UNKNOWN）。
        self.accepted_without_id: set[tuple[str, str]] = set()
        self._gate = _Gate()

    def set_rejected(self, device: str, point: str, *, message: str = "rejected") -> None:
        self.accepted[(device, point)] = False
        self.messages[(device, point)] = message

    def set_delay(self, device: str, point: str, seconds: float) -> None:
        self.delays[(device, point)] = seconds

    def revision(self, device: str) -> str:
        return self.revisions.get(device, f"rev-{device}")

    def max_inflight(self, device: str, point: str) -> int:
        return self._gate.max_inflight.get(f"{device}.{point}", 0)

    async def get_device(
        self, request: common.ObjectId, context: grpc.aio.ServicerContext[Any, Any]
    ) -> cpb.GetDeviceResponse:
        self.get_device_calls.append(request.id)
        if self.get_device_hook is not None:
            return await self.get_device_hook(request.id, context)
        return cpb.GetDeviceResponse(
            device=cpb.Device(
                device_id=request.id,
                protocol="modbus",
                endpoint="127.0.0.1:0",
                revision=self.revision(request.id),
                availability="AVAILABLE",
            )
        )

    async def submit_command(
        self, request: cpb.SubmitCommandRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> cpb.SubmitCommandResponse:
        kind = request.value.WhichOneof("kind")
        assert kind is not None
        raw: bool | int | float | str | bytes = getattr(request.value, kind)
        key = (request.device_id, request.point_id)
        gate_key = f"{request.device_id}.{request.point_id}"
        self.submit_attempts[key] = self.submit_attempts.get(key, 0) + 1
        self.submit_request_ids.setdefault(key, []).append(request.request_id)
        current = self._gate.inflight.get(gate_key, 0) + 1
        self._gate.inflight[gate_key] = current
        self._gate.max_inflight[gate_key] = max(current, self._gate.max_inflight.get(gate_key, 0))
        abort = self.rpc_aborts.get(key)
        if abort is not None:
            if abort == grpc.StatusCode.FAILED_PRECONDITION:
                import hashlib

                proof = hashlib.sha256(request.SerializeToString(deterministic=True)).hexdigest()
                context.set_trailing_metadata((("windhub-admission-denied", proof),))
            await context.abort(abort, "injected commander failure")
        command_id = f"cmd-{len(self.calls) + 1:04d}-{request.device_id}-{request.point_id}"
        self.calls.append(
            CommanderCall(
                device_id=request.device_id,
                point_id=request.point_id,
                command_id=command_id,
                value=raw,
                revision=request.expected_revision,
            )
        )
        try:
            delay = self.delays.get(key, 0.0)
            if delay:
                await asyncio.sleep(delay)
            is_accepted = self.accepted.get(key, True)
            message = self.messages.get(key, "")
            state = "ACCEPTED" if is_accepted else "REJECTED"
            omit_id = is_accepted and key in self.accepted_without_id
            return cpb.SubmitCommandResponse(
                request_id=request.request_id,
                command_id="" if omit_id else (command_id if is_accepted else ""),
                accepted=is_accepted,
                state=state,
                outcome="",
                error_code="" if is_accepted else "REJECTED",
                message=message,
            )
        finally:
            self._gate.inflight[gate_key] -= 1

    async def get_command_result(
        self, request: cpb.GetCommandResultRequest, context: object
    ) -> cpb.GetCommandResultResponse:
        return self.results.get(
            request.command_id,
            cpb.GetCommandResultResponse(
                command_id=request.command_id,
                state="UNKNOWN",
                outcome="",
                message="no authoritative result",
            ),
        )

    # gRPC 处理器按 proto 大写名注册（snake_case 定义避免 N802 豁免）。
    async def unsupported(self, request: object, context: Any) -> Any:
        await context.abort(grpc.StatusCode.UNIMPLEMENTED, "unsupported test RPC")

    SetTaskState = unsupported
    GetTaskState = unsupported
    ListDevices = unsupported
    ListPoints = unsupported
    SubmitCommands = unsupported
    GetRequestResult = unsupported
    GetDevice = get_device
    SubmitCommand = submit_command
    GetCommandResult = get_command_result
