"""GeneratorRpcClient 组件测试：真实 Bearer 令牌 loopback 通道 + 脚本化 Data Generator Servicer。

覆盖 submit 的 Generation 绑定裁决链、get_execution 的证据白名单
（仅 PENDING/APPLIED/EXPIRED 直通，其余与 request_id 不匹配一律 UNKNOWN），
以及无令牌和非法远程目标拒绝。不使用任何 Mock 通道。
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import grpc
import pytest

from contracts import common_pb2 as common
from contracts import data_generator_pb2 as dg
from contracts import data_generator_pb2_grpc as dg_rpc
from industrial_gateway.infrastructure.adapters.outbound.grpc.generator_client import (
    GeneratorChannels,
    GeneratorRpcClient,
)
from tests.support.gateway import reserve_port

pytestmark = [pytest.mark.module, pytest.mark.real_service]

DEVICE_ID = "WTG_SIM01"
SCENARIO_ID = "wind-plant-physical"
GENERATION_ID = "gen-001"
POINT_ID = "power_limit_setpoint"

TOKEN_ENV = "WIND_HUB_TEST_GENERATOR_TOKEN"
TOKEN = "test-" + "g" * 40


@pytest.fixture(autouse=True)
def _gateway_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(TOKEN_ENV, TOKEN)


class ScriptedGeneratorService(dg_rpc.DataGeneratorServiceServicer):
    """按脚本应答的真实 grpc.aio 服务，记录调用与 request_id。"""

    def __init__(
        self,
        *,
        evidence_state: str = "APPLIED",
        evidence_request_id: str | None = None,
        update_accepted: bool = True,
    ) -> None:
        self.evidence_state = evidence_state
        self.expected_expires_ns = 4_000_000_000_000_000_000
        self.evidence_request_id = evidence_request_id
        self.update_accepted = update_accepted
        self.update_calls: list[dg.UpdateVariablesRequest] = []
        self.execution_calls: list[dg.GetInputExecutionRequest] = []

    async def unsupported(self, request: Any, context: grpc.aio.ServicerContext[Any, Any]) -> Any:
        await context.abort(grpc.StatusCode.UNIMPLEMENTED, "unexpected method")

    ListScenarios = StartGeneration = StopGeneration = unsupported

    @staticmethod
    async def _authorize(context: grpc.aio.ServicerContext[Any, Any]) -> None:
        tokens = [
            value
            for key, value in (context.invocation_metadata() or ())
            if key.lower() == "authorization"
        ]
        if tokens != [f"Bearer {TOKEN}"]:
            await context.abort(grpc.StatusCode.UNAUTHENTICATED, "Generator token required")

    async def ListDevices(  # noqa: N802
        self, request: dg.ListDevicesRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> dg.ListDevicesResponse:
        await self._authorize(context)
        return dg.ListDevicesResponse(
            devices=[
                dg.Device(device_id=DEVICE_ID, generation_id=GENERATION_ID, actual_state="RUNNING")
            ]
        )

    async def GetDevice(  # noqa: N802 - protobuf servicer 方法名由 .proto 强制
        self, request: common.ObjectId, context: grpc.aio.ServicerContext[Any, Any]
    ) -> dg.GetDeviceResponse:
        await self._authorize(context)
        return dg.GetDeviceResponse(
            device=dg.Device(
                device_id=request.id,
                generation_id=GENERATION_ID,
                actual_state="RUNNING",
            )
        )

    async def GetGeneration(  # noqa: N802 - protobuf servicer 方法名由 .proto 强制
        self, request: common.ObjectId, context: grpc.aio.ServicerContext[Any, Any]
    ) -> dg.GetGenerationResponse:
        await self._authorize(context)
        return dg.GetGenerationResponse(
            generation=dg.Generation(
                generation_id=GENERATION_ID,
                scenario_id=SCENARIO_ID,
                actual_state="RUNNING",
                desired_state="RUNNING",
            )
        )

    async def ListVariables(  # noqa: N802 - protobuf servicer 方法名由 .proto 强制
        self, request: dg.ListVariablesRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> dg.ListVariablesResponse:
        await self._authorize(context)
        return dg.ListVariablesResponse(
            generation_state="RUNNING",
            next_page_token="",
            variables=[
                dg.ModelVariable(
                    point_id=POINT_ID,
                    writable=True,
                    role="INPUT",
                )
            ],
        )

    async def UpdateVariables(  # noqa: N802 - protobuf servicer 方法名由 .proto 强制
        self, request: dg.UpdateVariablesRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> dg.UpdateVariablesResponse:
        await self._authorize(context)
        assert dict(context.invocation_metadata() or ())["x-windhub-expires-ns"] == str(
            self.expected_expires_ns
        )
        self.update_calls.append(request)
        if request.request_id == "lost-1":
            await context.abort(grpc.StatusCode.UNAVAILABLE, "lost receipt")
        return dg.UpdateVariablesResponse(
            request_id="other" if request.request_id == "wrong-id" else request.request_id,
            accepted=self.update_accepted,
            effective_step=12 if self.update_accepted else 0,
            error_code="" if self.update_accepted else "INPUT_REJECTED",
        )

    async def GetInputExecution(  # noqa: N802 - protobuf servicer 方法名由 .proto 强制
        self, request: dg.GetInputExecutionRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> dg.GetInputExecutionResponse:
        await self._authorize(context)
        self.execution_calls.append(request)
        return dg.GetInputExecutionResponse(
            request_id=self.evidence_request_id
            if self.evidence_request_id is not None
            else request.request_id,
            state=self.evidence_state,
            effective_step=12,
        )


async def _start_server(
    tmp_path: Path, service: ScriptedGeneratorService
) -> tuple[str, grpc.aio.Server]:
    del tmp_path
    server = grpc.aio.server()
    dg_rpc.add_DataGeneratorServiceServicer_to_server(service, server)
    port = reserve_port()
    server.add_insecure_port(f"127.0.0.1:{port}")
    await server.start()
    return f"127.0.0.1:{port}", server


def _client(endpoint: str) -> GeneratorRpcClient:
    return GeneratorRpcClient(
        endpoint=endpoint,
        token_env=TOKEN_ENV,
        scenario_id=SCENARIO_ID,
    )


async def test_submit_resolves_generation_and_preserves_request_identity(tmp_path: Path) -> None:
    service = ScriptedGeneratorService()
    endpoint, server = await _start_server(tmp_path, service)
    client = _client(endpoint)
    client.start()
    try:
        receipt = await client.submit(
            device_id=DEVICE_ID,
            point_id=POINT_ID,
            value=1500.0,
            request_id="req-submit-1",
            timeout=3.0,
            expires_ns=4_000_000_000_000_000_000,
        )
        assert receipt.accepted is True
        assert receipt.effective_step == 12
        assert receipt.generation_id == GENERATION_ID
        assert len(service.update_calls) == 1
        assert service.update_calls[0].request_id == "req-submit-1"
        assert service.update_calls[0].generation_id == GENERATION_ID
    finally:
        await client.close()
        await server.stop(1.0)


async def test_get_execution_whitelists_states_and_validates_echoed_request_id(
    tmp_path: Path,
) -> None:
    applied = ScriptedGeneratorService(evidence_state="APPLIED")
    endpoint, server = await _start_server(tmp_path, applied)
    client = _client(endpoint)
    client.start()
    try:
        assert (
            await client.get_execution(
                generation_id=GENERATION_ID, request_id="req-ev-1", timeout=3.0
            )
            == "APPLIED"
        )
        assert applied.execution_calls[0].generation_id == GENERATION_ID
    finally:
        await client.close()
        await server.stop(1.0)

    pending = ScriptedGeneratorService(evidence_state="PENDING")
    endpoint, server = await _start_server(tmp_path, pending)
    client = _client(endpoint)
    client.start()
    try:
        assert (
            await client.get_execution(
                generation_id=GENERATION_ID, request_id="req-ev-2", timeout=3.0
            )
            == "PENDING"
        )
    finally:
        await client.close()
        await server.stop(1.0)

    rejected = ScriptedGeneratorService(evidence_state="REJECTED")
    endpoint, server = await _start_server(tmp_path, rejected)
    client = _client(endpoint)
    client.start()
    try:
        assert (
            await client.get_execution(
                generation_id=GENERATION_ID, request_id="req-ev-3", timeout=3.0
            )
            == "UNKNOWN"
        )
    finally:
        await client.close()
        await server.stop(1.0)

    mismatched = ScriptedGeneratorService(evidence_state="APPLIED", evidence_request_id="req-other")
    endpoint, server = await _start_server(tmp_path, mismatched)
    client = _client(endpoint)
    client.start()
    try:
        # 服务端回显错误 request_id 时，即使状态为 APPLIED 也不得采信。
        assert (
            await client.get_execution(
                generation_id=GENERATION_ID, request_id="req-ev-4", timeout=3.0
            )
            == "UNKNOWN"
        )
    finally:
        await client.close()
        await server.stop(1.0)


async def test_missing_token_and_non_loopback_are_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(TOKEN_ENV)
    with pytest.raises(ValueError, match="token"):
        _client("127.0.0.1:53061").start()
    monkeypatch.setenv(TOKEN_ENV, TOKEN)
    with pytest.raises(ValueError, match="loopback"):
        _client("192.168.1.20:53061").start()


async def test_rejected_update_returns_not_accepted_receipt(tmp_path: Path) -> None:
    service = ScriptedGeneratorService(update_accepted=False)
    endpoint, server = await _start_server(tmp_path, service)
    client = _client(endpoint)
    client.start()
    try:
        receipt = await client.submit(
            device_id=DEVICE_ID,
            point_id=POINT_ID,
            value=1500.0,
            request_id="req-reject-1",
            timeout=3.0,
            expires_ns=4_000_000_000_000_000_000,
        )
        assert receipt.accepted is False
        assert receipt.error_code == "INPUT_REJECTED"
        from industrial_gateway.application.ports.simulation import SubmissionUnknownError

        with pytest.raises(SubmissionUnknownError):
            await client.submit(
                device_id=DEVICE_ID,
                point_id=POINT_ID,
                value=1500.0,
                request_id="wrong-id",
                timeout=3.0,
                expires_ns=service.expected_expires_ns,
            )
    finally:
        await client.close()
        await server.stop(1.0)


async def test_lost_rpc_receipt_keeps_original_generation(tmp_path: Path) -> None:
    from industrial_gateway.application.ports.simulation import SubmissionUnknownError

    service = ScriptedGeneratorService()
    endpoint, server = await _start_server(tmp_path, service)
    client = _client(endpoint)
    client.start()
    try:
        with pytest.raises(SubmissionUnknownError) as caught:
            await client.submit(
                device_id=DEVICE_ID,
                point_id=POINT_ID,
                value=1000.0,
                request_id="lost-1",
                timeout=3.0,
                expires_ns=4_000_000_000_000_000_000,
            )
        assert caught.value.generation_id == GENERATION_ID
        assert (
            await client.get_execution(
                generation_id=caught.value.generation_id, request_id="lost-1", timeout=3.0
            )
            == "APPLIED"
        )
        assert len(service.update_calls) == 1
    finally:
        await client.close()
        await server.stop(1)


async def test_shared_channel_keeps_credentials_and_generation_checks_per_request(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """复用连接仍逐笔核验凭据及场景，单笔关闭不影响其余调用。"""
    service = ScriptedGeneratorService()
    endpoint, server = await _start_server(tmp_path, service)
    channels = GeneratorChannels()

    def client(scenario: str) -> GeneratorRpcClient:
        return GeneratorRpcClient(
            endpoint=endpoint, token_env=TOKEN_ENV, scenario_id=scenario, channels=channels
        )

    first, second = client(SCENARIO_ID), client(SCENARIO_ID)
    other = client("different")
    try:
        first.start()
        second.start()
        other.start()
        assert first._ready() is second._ready() is other._ready()
        await first.close()
        with pytest.raises(ValueError, match="Generation binding"):
            await other.submit(
                device_id=DEVICE_ID,
                point_id=POINT_ID,
                value=1500.0,
                request_id="wrong-scenario",
                timeout=3.0,
                expires_ns=service.expected_expires_ns,
            )
        monkeypatch.delenv(TOKEN_ENV)
        with pytest.raises(ValueError, match="token"):
            first.start()
        assert (
            await second.get_execution(generation_id=GENERATION_ID, request_id="probe", timeout=3.0)
            == "APPLIED"
        )
        assert not service.update_calls
    finally:
        await first.close()
        await second.close()
        await other.close()
        await channels.close()
        await server.stop(1.0)
    with pytest.raises(RuntimeError, match="closed"):
        channels.stub(endpoint)


async def test_shared_generation_read_is_live_and_cancellation_is_local(tmp_path: Path) -> None:
    entered = asyncio.Event()
    release = asyncio.Event()

    class HeldService(ScriptedGeneratorService):
        calls = 0

        async def GetGeneration(  # noqa: N802
            self, request: common.ObjectId, context: grpc.aio.ServicerContext[Any, Any]
        ) -> dg.GetGenerationResponse:
            self.calls += 1
            result = await super().GetGeneration(request, context)
            entered.set()
            await release.wait()
            return result

    service = HeldService()
    endpoint, server = await _start_server(tmp_path, service)
    channels = GeneratorChannels()
    metadata = (("authorization", f"Bearer {TOKEN}"),)

    async def read() -> dg.GetGenerationResponse:
        return await channels.generation(endpoint, GENERATION_ID, metadata, 5.0)

    first = asyncio.create_task(read())
    try:
        await asyncio.wait_for(entered.wait(), 3.0)
        other = asyncio.create_task(read())
        await asyncio.sleep(0)
        first.cancel()
        with pytest.raises(asyncio.CancelledError):
            await first
        with pytest.raises(grpc.aio.AioRpcError) as denied:
            await channels.generation(endpoint, GENERATION_ID, (), 2.0)
        assert denied.value.code() == grpc.StatusCode.UNAUTHENTICATED
        release.set()
        assert (await other).generation.generation_id == GENERATION_ID
        assert service.calls == 2
        assert (await read()).generation.scenario_id == SCENARIO_ID
        assert service.calls == 3
    finally:
        release.set()
        await channels.close()
        await server.stop(1.0)


async def test_joined_generation_read_has_its_own_deadline(tmp_path: Path) -> None:
    entered = asyncio.Event()
    release = asyncio.Event()

    class ExpiringService(ScriptedGeneratorService):
        calls = 0

        async def GetGeneration(  # noqa: N802
            self, request: common.ObjectId, context: grpc.aio.ServicerContext[Any, Any]
        ) -> dg.GetGenerationResponse:
            self.calls += 1
            if self.calls == 1:
                entered.set()
                await release.wait()
                await context.abort(grpc.StatusCode.DEADLINE_EXCEEDED, "first read expired")
            return await super().GetGeneration(request, context)

    service = ExpiringService()
    endpoint, server = await _start_server(tmp_path, service)
    channels = GeneratorChannels()
    metadata = (("authorization", f"Bearer {TOKEN}"),)
    first = asyncio.create_task(channels.generation(endpoint, GENERATION_ID, metadata, 3.0))
    try:
        await asyncio.wait_for(entered.wait(), 2.0)
        second = asyncio.create_task(channels.generation(endpoint, GENERATION_ID, metadata, 5.0))
        await asyncio.sleep(0)
        release.set()
        with pytest.raises(grpc.aio.AioRpcError) as expired:
            await first
        assert expired.value.code() == grpc.StatusCode.DEADLINE_EXCEEDED
        assert (await second).generation.generation_id == GENERATION_ID
        assert service.calls == 2
        assert not service.update_calls
    finally:
        release.set()
        await channels.close()
        await server.stop(1.0)


async def test_shared_device_page_and_exact_lookup(tmp_path: Path) -> None:
    entered = asyncio.Event()
    release = asyncio.Event()

    class Paged(ScriptedGeneratorService):
        pages = 0

        async def ListDevices(  # noqa: N802
            self, request: dg.ListDevicesRequest, context: grpc.aio.ServicerContext[Any, Any]
        ) -> dg.ListDevicesResponse:
            self.pages += 1
            result = await super().ListDevices(request, context)
            result.next_page_token = "1"
            entered.set()
            await release.wait()
            return result

    service = Paged()
    endpoint, server = await _start_server(tmp_path, service)
    channels = GeneratorChannels()
    metadata = (("authorization", f"Bearer {TOKEN}"),)
    try:
        first = asyncio.create_task(channels.device(endpoint, DEVICE_ID, metadata, 3))
        await asyncio.wait_for(entered.wait(), 2)
        second = asyncio.create_task(channels.device(endpoint, "WTG_SIM02", metadata, 3))
        await asyncio.sleep(0)
        with pytest.raises(grpc.aio.AioRpcError) as denied:
            await channels.device(endpoint, DEVICE_ID, (), 2)
        assert denied.value.code() == grpc.StatusCode.UNAUTHENTICATED
        release.set()
        assert (await first).device_id == DEVICE_ID
        assert (await second).device_id == "WTG_SIM02"
        assert service.pages == 2
        assert (await channels.device(endpoint, DEVICE_ID, metadata, 3)).device_id == DEVICE_ID
        assert service.pages == 3
    finally:
        release.set()
        await channels.close()
        await server.stop(1)
