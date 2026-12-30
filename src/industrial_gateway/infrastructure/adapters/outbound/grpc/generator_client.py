"""Authenticated Data Generator input adapter for protocol-driven simulation.

The adapter does not retry ambiguous submissions. The application layer owns
request identity, ordering, and transport uncertainty.
"""

from __future__ import annotations

import asyncio
import os
from collections.abc import Awaitable, Callable

import grpc

from contracts import common_pb2 as common
from contracts import data_generator_pb2 as dg
from contracts import data_generator_pb2_grpc as dg_rpc
from contracts.scalar_codec import encode_scalar
from core.infrastructure.service_endpoint import validate_service_endpoint
from industrial_gateway.application.ports.simulation import (
    SimulationInputReceipt,
    SubmissionUnknownError,
)
from industrial_gateway.application.variable_store import Scalar

type _Metadata = tuple[tuple[str, str], ...]
type _ReadKey = tuple[str, str, _Metadata]


async def _shared_read[T](
    pending_reads: dict[_ReadKey, asyncio.Future[T]],
    key: _ReadKey,
    timeout: float,
    invoke: Callable[[float], Awaitable[T]],
) -> T:
    """同凭据只共享在途读。每个等待者保留独立截止时间，取消不传播。"""
    pending = pending_reads.get(key)
    joining = pending is not None and not pending.done()
    if not joining:
        pending = asyncio.ensure_future(invoke(timeout))
        pending_reads[key] = pending

        def retire(done: asyncio.Future[T]) -> None:
            if pending_reads.get(key) is done:
                del pending_reads[key]
            if not done.cancelled():
                done.exception()

        pending.add_done_callback(retire)
    assert pending is not None
    async with asyncio.timeout(timeout) as budget:
        try:
            return await asyncio.shield(pending)
        except grpc.aio.AioRpcError as exc:
            if not joining or exc.code() != grpc.StatusCode.DEADLINE_EXCEEDED:
                raise
            deadline = budget.when()
            assert deadline is not None
            remaining = deadline - asyncio.get_running_loop().time()
            if remaining <= 0:
                raise TimeoutError("Generator read deadline expired") from exc
            return await invoke(remaining)


class GeneratorChannels:
    """由网关服务持有每个配置端点的连接。凭据、代次和请求仍逐次校验。"""

    def __init__(self) -> None:
        self._connections: dict[
            str, tuple[grpc.aio.Channel, dg_rpc.DataGeneratorServiceAsyncStub]
        ] = {}
        self._closed = False
        self._reads: dict[_ReadKey, asyncio.Future[dg.GetGenerationResponse]] = {}
        self._devices: dict[_ReadKey, asyncio.Future[dg.ListDevicesResponse]] = {}

    def stub(self, endpoint: str) -> dg_rpc.DataGeneratorServiceAsyncStub:
        if self._closed:
            raise RuntimeError("Generator channels already closed")
        if endpoint not in self._connections:
            validate_service_endpoint(endpoint)
            channel = grpc.aio.insecure_channel(endpoint)
            self._connections[endpoint] = (channel, dg_rpc.DataGeneratorServiceStub(channel))
        return self._connections[endpoint][1]

    async def generation(
        self,
        endpoint: str,
        generation_id: str,
        metadata: tuple[tuple[str, str], ...],
        timeout: float,
    ) -> dg.GetGenerationResponse:
        """仅合并同端点、同凭据、同代次的在途只读查询。完成后立即失效。"""
        stub = self.stub(endpoint)
        return await _shared_read(
            self._reads,
            (endpoint, generation_id, metadata),
            timeout,
            lambda left: stub.GetGeneration(
                common.ObjectId(id=generation_id), timeout=left, metadata=metadata
            ),
        )

    async def device(
        self, endpoint: str, device_id: str, metadata: _Metadata, timeout: float
    ) -> dg.Device:
        """并发发现只读取第一页，未覆盖的设备仍按原身份单独查找。"""
        stub = self.stub(endpoint)
        deadline = asyncio.get_running_loop().time() + timeout
        page = await _shared_read(
            self._devices,
            (endpoint, "", metadata),
            timeout,
            lambda left: stub.ListDevices(
                dg.ListDevicesRequest(page_size=100), timeout=left, metadata=metadata
            ),
        )
        for device in page.devices:
            if device.device_id == device_id:
                return device
        if not page.next_page_token:
            raise ValueError("target device not found")
        remaining = deadline - asyncio.get_running_loop().time()
        if remaining <= 0:
            raise TimeoutError("Device read deadline expired")
        return (
            await stub.GetDevice(
                common.ObjectId(id=device_id), timeout=remaining, metadata=metadata
            )
        ).device

    async def close(self) -> None:
        self._closed = True
        await asyncio.gather(*(channel.close() for channel, _ in self._connections.values()))
        self._connections.clear()
        await asyncio.gather(*self._reads.values(), *self._devices.values(), return_exceptions=True)
        self._devices.clear()


class GeneratorRpcClient:
    """Bind an authorized simulation request to the active Generation."""

    def __init__(
        self,
        *,
        endpoint: str,
        token_env: str,
        scenario_id: str,
        channels: GeneratorChannels | None = None,
    ) -> None:
        if not endpoint.strip() or not scenario_id.strip():
            raise ValueError("Generator endpoint and scenario binding are required")
        self._endpoint = endpoint
        self._token_env = token_env
        self._scenario_id = scenario_id
        self._metadata: tuple[tuple[str, str], ...] = ()
        self._channels = channels
        self._owned: GeneratorChannels | None = None
        self._stub: dg_rpc.DataGeneratorServiceAsyncStub | None = None

    def start(self) -> None:
        """Create an authorized, Docker-DNS Generator channel."""
        if self._stub is not None:
            raise RuntimeError("Generator client already started")
        token = os.environ.get(self._token_env, "")
        if len(token) < 32 or not token.isascii() or any(not 33 <= ord(ch) <= 126 for ch in token):
            raise ValueError("Generator outbound token is missing or invalid")
        channels = self._channels
        if channels is None:
            channels = self._owned = GeneratorChannels()
        self._stub = channels.stub(self._endpoint)
        self._metadata = (("authorization", f"Bearer {token}"),)

    def _ready(self) -> dg_rpc.DataGeneratorServiceAsyncStub:
        if self._stub is None:
            raise RuntimeError("Generator client has not started")
        return self._stub

    async def submit(
        self,
        *,
        device_id: str,
        point_id: str,
        value: Scalar,
        request_id: str,
        timeout: float,
        expires_ns: int,
    ) -> SimulationInputReceipt:
        """Resolve and verify the Generation before each single outbound submit."""
        if not device_id.strip() or not point_id.strip() or not request_id.strip() or timeout <= 0:
            raise ValueError("invalid Generator submission identity or deadline")
        stub = self._ready()
        deadline = asyncio.get_running_loop().time() + timeout

        def remaining() -> float:
            left = deadline - asyncio.get_running_loop().time()
            if left <= 0:
                raise TimeoutError("Generator control deadline expired")
            return left

        try:
            if self._channels is not None:
                device = await self._channels.device(
                    self._endpoint, device_id, self._metadata, remaining()
                )
            else:
                device = (
                    await stub.GetDevice(
                        common.ObjectId(id=device_id), timeout=remaining(), metadata=self._metadata
                    )
                ).device
            generation_id = device.generation_id
            if (
                device.device_id != device_id
                or device.actual_state != "RUNNING"
                or not generation_id
            ):
                raise ValueError("target device has no running Generation")
            channels = self._channels or self._owned
            if channels is None:
                raise RuntimeError("Generator client not started")
            generation = await channels.generation(
                self._endpoint, generation_id, self._metadata, remaining()
            )
            bound = generation.generation
            if (
                bound.generation_id != generation_id
                or bound.scenario_id != self._scenario_id
                or bound.actual_state != "RUNNING"
                or bound.desired_state != "RUNNING"
            ):
                raise ValueError("Generation binding changed or does not match scenario")

            # UpdateVariables 原子校验输入权限与类型，避免每帧再遍历模型点表。
            write_timeout = remaining()
        except (grpc.aio.AioRpcError, TimeoutError) as exc:
            # 本次只执行了只读发现，尚未调用 UpdateVariables。
            raise ValueError("Generator preflight unavailable before submit") from exc

        # The model service performs authoritative atomic validation and fencing.
        # Transport failure after submission remains UNKNOWN to the caller.
        try:
            response = await stub.UpdateVariables(
                dg.UpdateVariablesRequest(
                    generation_id=generation_id,
                    device_id=device_id,
                    request_id=request_id,
                    values=[dg.VariableUpdate(point_id=point_id, value=encode_scalar(value))],
                ),
                timeout=write_timeout,
                metadata=(*self._metadata, ("x-windhub-expires-ns", str(expires_ns))),
            )
        except (grpc.aio.AioRpcError, TimeoutError) as exc:
            raise SubmissionUnknownError(generation_id) from exc
        if response.request_id != request_id or (
            not response.accepted and response.effective_step != 0
        ):
            raise SubmissionUnknownError(generation_id)
        return SimulationInputReceipt(
            accepted=response.accepted,
            effective_step=response.effective_step,
            generation_id=generation_id,
            message=response.message,
            error_code=response.error_code,
        )

    async def get_execution(self, *, generation_id: str, request_id: str, timeout: float) -> str:
        """Return only Generator-signed per-request completion evidence."""
        response = await self._ready().GetInputExecution(
            dg.GetInputExecutionRequest(
                generation_id=generation_id,
                request_id=request_id,
            ),
            timeout=timeout,
            metadata=self._metadata,
        )
        if response.request_id != request_id:
            return "UNKNOWN"
        return response.state if response.state in {"PENDING", "APPLIED", "EXPIRED"} else "UNKNOWN"

    async def close(self) -> None:
        if self._owned is not None:
            await self._owned.close()
            self._owned = None
        self._stub = None
        self._metadata = ()
