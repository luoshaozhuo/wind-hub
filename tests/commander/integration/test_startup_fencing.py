"""D6-R3 §4 Commander 启动边界与运行期外部 Fencing 独立验证。

真实 gRPC 启动边界 = ``start_grpc``：服务监听端口绑定前必须先为每个原生控制
设备取得外部 Authority 签发的 fencing 证明；仅仿真设备不需要现场物理 fencing。
模拟 Authority 运行在独立 OS 进程并具备明确隔离语义（HTTPS/mTLS、owner 转移、
old_fenced 标记）；成功只证明 Commander 集成行为，不代表任何真实 PLC 或跨主机
物理隔离已发生（真实外部 Authority 生产部署 → NOT_RUN）。
"""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import grpc
import pytest
import yaml

from commander.application.service_lifecycle import CommanderService
from commander.infrastructure.adapters.inbound.grpc_transport import start_grpc
from commander.infrastructure.adapters.outbound.recovery_authority import (
    IsolationAuthorityClient,
)
from contracts import commander_pb2 as pb
from contracts import commander_pb2_grpc, common_pb2
from core.application.protocol_contract import (
    ProtocolCapability,
    ProtocolWrite,
    ProtocolWriteResult,
    WriteOutcome,
)
from tests.commander.grpc_harness import (
    GrpcStack,
    Pki,
    _BearerInterceptor,
    _device_block,
    build_stack,
)
from tests.support.fencing_authority import FencingAuthorityProcess
from tests.support.process import free_port

pytestmark = [pytest.mark.integration, pytest.mark.security, pytest.mark.real_service]

_INSTANCE = "commander-under-test"
_ATTESTATION = b"wind-hub-startup-control-fence-v1"


@pytest.fixture
def authority_factory(tmp_path: Path, pki: Pki) -> Iterator[Callable[..., FencingAuthorityProcess]]:
    processes: list[FencingAuthorityProcess] = []

    def start(scenario: dict[str, Any] | None = None) -> FencingAuthorityProcess:
        process = FencingAuthorityProcess(
            tmp_path / "authority-processes",
            ca_cert=pki.tmp / "ca.crt",
            server_cert=pki.tmp / "authority.crt",
            server_key=pki.tmp / "authority.key",
            scenario=scenario,
        )
        processes.append(process)
        return process

    try:
        yield start
    finally:
        for process in processes:
            process.close()


def _recovery(
    pki: Pki, authority: FencingAuthorityProcess, *, instance_id: str = _INSTANCE
) -> dict[str, object]:
    return {
        "url": authority.url,
        "instance_id": instance_id,
        "ca_cert": str(pki.tmp / "ca.crt"),
        "client_cert": str(pki.tmp / "ops.crt"),
        "client_key": str(pki.tmp / "ops.key"),
        "timeout_seconds": 1.0,
    }


def _client(
    pki: Pki, authority: FencingAuthorityProcess, *, instance_id: str = _INSTANCE
) -> IsolationAuthorityClient:
    return IsolationAuthorityClient(
        url=authority.url,
        ca_cert=pki.tmp / "ca.crt",
        client_cert=pki.tmp / "ops.crt",
        client_key=pki.tmp / "ops.key",
        instance_id=instance_id,
        timeout=2.0,
    )


def _prepare(
    grpc_port: int,
    keep_devices: tuple[str, ...],
    extra: Callable[[dict[str, Any]], None] | None = None,
) -> Callable[[Path], None]:
    """在 build_commander 之前把 yaml 绑定到真实可监听端口并收敛设备面。

    共享配置树携带 GW/TZ 基础设备；本文件只验证 fencing 边界，因此设备清单
    收敛到用例显式指定的 WT* 集合，令 ``startup_native_devices`` 可预测。
    """

    def prepare(service_dir: Path) -> None:
        path = service_dir / "configs" / "services" / "service_commander_v1.0.0.yaml"
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
        document["grpc"]["listen_port"] = grpc_port
        document["timeouts"]["queue_default_ms"] = 30_000
        document["timeouts"]["write_default_ms"] = 30_000
        if extra is not None:
            extra(document)
        path.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")
        devices = service_dir / "configs" / "instances" / "device_farm-a_v1.6.0.yaml"
        tree = yaml.safe_load(devices.read_text(encoding="utf-8"))
        assert isinstance(tree, dict)
        tree["devices"] = {
            key: value for key, value in tree["devices"].items() if key in keep_devices
        }
        devices.write_text(yaml.safe_dump(tree, sort_keys=False), encoding="utf-8")

    return prepare


async def _stack(
    tmp_path: Path,
    pki: Pki,
    monkeypatch: pytest.MonkeyPatch,
    *,
    recovery: dict[str, object] | None = None,
    extra_yaml: Callable[[dict[str, Any]], None] | None = None,
    device_ids: tuple[str, ...] = ("WT01",),
    device_ports: dict[str, int] | None = None,
) -> tuple[GrpcStack, Any, CommanderService, int]:
    grpc_port = free_port()
    stack, server, service = await build_stack(
        tmp_path,
        pki,
        recovery=recovery,
        prepare=_prepare(grpc_port, device_ids, extra_yaml),
        device_ids=device_ids,
        device_ports=device_ports,
        label="startup-fencing",
    )
    for role, token in stack.tokens.items():
        monkeypatch.setenv(f"WIND_HUB_TEST_COMMANDER_{role.upper()}_TOKEN", token)
    return stack, server, service, grpc_port


def _boundary_stubs(
    port: int, token: str
) -> tuple[grpc.aio.Channel, commander_pb2_grpc.CommanderServiceStub]:
    channel = grpc.aio.insecure_channel(
        f"127.0.0.1:{port}", interceptors=[_BearerInterceptor(token)]
    )
    return channel, commander_pb2_grpc.CommanderServiceStub(channel)


async def _revision(stub: commander_pb2_grpc.CommanderServiceStub, device_id: str) -> str:
    listed = await stub.ListDevices(pb.ListDevicesRequest(), timeout=5)
    return next(d.revision for d in listed.devices if d.device_id == device_id)


async def _submit(
    stub: commander_pb2_grpc.CommanderServiceStub,
    device_id: str,
    revision: str,
    *,
    request_id: str | None = None,
) -> pb.SubmitCommandResponse:
    return await stub.SubmitCommand(
        pb.SubmitCommandRequest(
            device_id=device_id,
            point_id="setpoint_power",
            value=common_pb2.ScalarValue(double_value=10.0),
            expected_revision=revision,
            request_id=request_id or f"req-fence-{uuid4().hex}",
        ),
        timeout=5,
    )


async def _expect_permission_denied(
    stub: commander_pb2_grpc.CommanderServiceStub, device_id: str, revision: str
) -> None:
    with pytest.raises(grpc.aio.AioRpcError) as caught:
        await _submit(stub, device_id, revision)
    assert caught.value.code() is grpc.StatusCode.PERMISSION_DENIED


async def _wait_permission_denied(
    stub: commander_pb2_grpc.CommanderServiceStub,
    device_id: str,
    revision: str,
    *,
    timeout: float = 10.0,
) -> None:
    deadline = asyncio.get_running_loop().time() + timeout
    while True:
        try:
            await _submit(stub, device_id, revision)
        except grpc.aio.AioRpcError as exc:
            if exc.code() is grpc.StatusCode.PERMISSION_DENIED:
                return
        if asyncio.get_running_loop().time() >= deadline:
            raise AssertionError("control was not rejected within the deadline")
        await asyncio.sleep(0.2)


async def _result(
    stub: commander_pb2_grpc.CommanderServiceStub, command_id: str, *, timeout: float = 10.0
) -> pb.GetCommandResultResponse:
    deadline = asyncio.get_running_loop().time() + timeout
    while True:
        result = await stub.GetCommandResult(
            pb.GetCommandResultRequest(command_id=command_id), timeout=5
        )
        if result.state not in {"ACCEPTED", "QUEUED", "EXECUTING"}:
            return result
        if asyncio.get_running_loop().time() >= deadline:
            raise AssertionError(f"command {command_id} did not settle: {result.state}")
        await asyncio.sleep(0.05)


# ---------------------------------------------------------------------------
# §4.1 启动安全：真实 start_grpc 绑定前的 fencing 边界
# ---------------------------------------------------------------------------


async def test_simulation_only_devices_start_without_physical_fencing(
    tmp_path: Path,
    pki: Pki,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """仅含仿真设备：不需要现场物理 fencing，也不需要配置 Authority。"""

    def simulate(document: dict[str, Any]) -> None:
        document["simulation_targets"] = {
            "WT01": {
                "gateway_id": "sim-gateway",
                "endpoint": f"127.0.0.1:{free_port()}",
                "token_env": "WIND_HUB_TEST_SIM_GATEWAY_TOKEN",
            }
        }

    stack, server, service, port = await _stack(
        tmp_path, pki, monkeypatch, recovery=None, extra_yaml=simulate
    )
    boundary: grpc.aio.Server | None = None
    try:
        assert service.startup_native_devices() == ()
        boundary = await start_grpc(service, stack.yaml_path)
        channel, stub = _boundary_stubs(port, stack.tokens["ops"])
        try:
            revision = await _revision(stub, "WT01")
            accepted = await _submit(stub, "WT01", revision)
            assert accepted.accepted is True
        finally:
            await channel.close()
    finally:
        if boundary is not None:
            await boundary.stop(grace=1)
        await server.stop(grace=1)
        await service.stop()


async def test_native_control_without_authority_refuses_startup(
    tmp_path: Path,
    pki: Pki,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """原生控制设备但未配置 Authority：拒绝开放控制。"""
    stack, server, service, port = await _stack(tmp_path, pki, monkeypatch, recovery=None)
    try:
        assert service.startup_native_devices() != ()
        with pytest.raises(RuntimeError, match="external fencing authority"):
            await start_grpc(service, stack.yaml_path)
        # 监听端口未绑定：启动边界拒绝开放。
        with pytest.raises(OSError):
            reader, writer = await asyncio.open_connection("127.0.0.1", port)
            writer.close()
        # 失败的启动已启用 fencing：无证明即无控制（经同一服务对象的 RPC 观察）。
        _common, stub = stack.stubs(pki, client="ops")
        revision = await _revision(stub, "WT01")
        await _expect_permission_denied(stub, "WT01", revision)
    finally:
        await server.stop(grace=1)
        await service.stop()


@pytest.mark.parametrize(
    ("scenario", "message"),
    [
        ({"overrides": {"isolated": False}}, "physical isolation"),
        ({"overrides": {"fencing_enforced": False}}, "physical isolation"),
        ({"overrides": {"revoked": True}}, "physical isolation"),
        ({"status": 503}, "rejected the request"),
    ],
    ids=["not-isolated", "fencing-not-enforced", "revoked", "http-rejection"],
)
async def test_authority_rejecting_isolation_proof_fails_startup(
    tmp_path: Path,
    pki: Pki,
    monkeypatch: pytest.MonkeyPatch,
    authority_factory: Callable[..., FencingAuthorityProcess],
    scenario: dict[str, Any],
    message: str,
) -> None:
    """Authority 拒绝隔离证明：启动失败，监听不开放。"""
    authority = authority_factory(scenario)
    stack, server, service, port = await _stack(
        tmp_path, pki, monkeypatch, recovery=_recovery(pki, authority)
    )
    try:
        with pytest.raises((RuntimeError, ValueError), match=message):
            await start_grpc(service, stack.yaml_path)
        with pytest.raises(OSError):
            reader, writer = await asyncio.open_connection("127.0.0.1", port)
            writer.close()
    finally:
        await server.stop(grace=1)
        await service.stop()


@pytest.mark.parametrize(
    ("scenario", "message"),
    [
        ({"overrides": {"device_id": "OTHER"}}, "identity mismatch"),
        ({"overrides": {"config_revision": "bogus-revision"}}, "identity mismatch"),
        ({"overrides": {"caller_id": "other-caller"}}, "identity mismatch"),
        ({"overrides": {"request_id": "other-request"}}, "identity mismatch"),
        ({"overrides": {"new_instance": "other-instance"}}, "identity mismatch"),
        ({"overrides": {"fencing_epoch": 0}}, "invalid recovery fencing epoch"),
        ({"overrides": {"fencing_epoch": -1}}, "invalid recovery fencing epoch"),
        ({"overrides": {"fencing_epoch": "3"}}, "invalid recovery fencing epoch"),
        (
            {"overrides": {"expires_at": "2000-01-01T00:00:00+00:00"}},
            "attestation expired",
        ),
        ({"omit": ["expires_at"]}, "missing recovery deadline"),
        ({"omit": ["token_id"]}, "invalid recovery token"),
        ({"overrides": {"old_instance": _INSTANCE}}, "invalid recovery token"),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
async def test_invalid_authority_attestation_rejected_at_startup(
    tmp_path: Path,
    pki: Pki,
    monkeypatch: pytest.MonkeyPatch,
    authority_factory: Callable[..., FencingAuthorityProcess],
    scenario: dict[str, Any],
    message: str,
) -> None:
    """设备 ID/revision/身份不匹配、epoch 无效、证明过期等一律拒绝启动。"""
    authority = authority_factory(scenario)
    stack, server, service, port = await _stack(
        tmp_path, pki, monkeypatch, recovery=_recovery(pki, authority)
    )
    try:
        with pytest.raises(ValueError, match=message):
            await start_grpc(service, stack.yaml_path)
        with pytest.raises(OSError):
            reader, writer = await asyncio.open_connection("127.0.0.1", port)
            writer.close()
    finally:
        await server.stop(grace=1)
        await service.stop()


async def test_all_valid_proofs_allow_startup_and_control(
    tmp_path: Path,
    pki: Pki,
    monkeypatch: pytest.MonkeyPatch,
    authority_factory: Callable[..., FencingAuthorityProcess],
) -> None:
    """全部设备证明有效：允许启动并受理控制；证明链路含隔离语义证据。"""
    authority = authority_factory()
    ports = {"WT01": free_port(), "WT02": free_port()}
    stack, server, service, port = await _stack(
        tmp_path,
        pki,
        monkeypatch,
        recovery=_recovery(pki, authority),
        device_ids=("WT01", "WT02"),
        device_ports=ports,
    )
    boundary: grpc.aio.Server | None = None
    try:
        boundary = await start_grpc(service, stack.yaml_path)
        channel, stub = _boundary_stubs(port, stack.tokens["ops"])
        try:
            for device_id in ("WT01", "WT02"):
                revision = await _revision(stub, device_id)
                accepted = await _submit(stub, device_id, revision)
                assert accepted.accepted is True
        finally:
            await channel.close()
        state = authority.state()
        assert set(state["devices"]) == {"WT01", "WT02"}
        for device_id in ("WT01", "WT02"):
            fenced = state["devices"][device_id]
            assert fenced["owner"] == _INSTANCE
            assert fenced["old_fenced"] is True
            assert fenced["epoch"] >= 1
        for request in state["requests"]:
            assert request["caller_id"] == "commander-startup"
            assert request["request_id"].startswith("startup-")
            assert len(request["evidence_sha256"]) == 64
        # 原始 attestation 不写入权威状态。
        assert "attestation" not in json.dumps(state)
    finally:
        if boundary is not None:
            await boundary.stop(grace=1)
        await server.stop(grace=1)
        await service.stop()


async def test_partial_fencing_failure_refuses_startup(
    tmp_path: Path,
    pki: Pki,
    monkeypatch: pytest.MonkeyPatch,
    authority_factory: Callable[..., FencingAuthorityProcess],
) -> None:
    """任一原生设备证明失败即整体拒绝启动（绝不部分开放控制）。"""
    authority = authority_factory({"overrides": {"device_id": "WT01"}})
    ports = {"WT01": free_port(), "WT02": free_port()}
    stack, server, service, port = await _stack(
        tmp_path,
        pki,
        monkeypatch,
        recovery=_recovery(pki, authority),
        device_ids=("WT01", "WT02"),
        device_ports=ports,
    )
    try:
        # 覆盖使 WT02 的应答身份不匹配 → 第二个设备核验失败。
        with pytest.raises(ValueError, match="identity mismatch"):
            await start_grpc(service, stack.yaml_path)
    finally:
        await server.stop(grace=1)
        await service.stop()


# ---------------------------------------------------------------------------
# §4.2 运行期安全
# ---------------------------------------------------------------------------


async def test_control_accepted_while_proof_valid_and_renewal_reuses_identity(
    tmp_path: Path,
    pki: Pki,
    monkeypatch: pytest.MonkeyPatch,
    authority_factory: Callable[..., FencingAuthorityProcess],
) -> None:
    """证明有效期间正常受理命令；续期成功且 revision 未变时复用同一 request-id。"""
    authority = authority_factory()
    stack, server, service, port = await _stack(
        tmp_path, pki, monkeypatch, recovery=_recovery(pki, authority)
    )
    boundary: grpc.aio.Server | None = None
    try:
        boundary = await start_grpc(service, stack.yaml_path)
        channel, stub = _boundary_stubs(port, stack.tokens["ops"])
        try:
            revision = await _revision(stub, "WT01")
            accepted = await _submit(stub, "WT01", revision)
            assert accepted.accepted is True
            await asyncio.sleep(2.5)  # 续期周期 2s
            state = authority.state()
            assert len(state["requests"]) >= 2
            assert state["devices"]["WT01"]["epoch"] >= 2
            # revision 未变化：续期复用启动 request-id。
            assert state["requests"][-1]["request_id"] == state["requests"][0]["request_id"]
            still = await _submit(stub, "WT01", revision)
            assert still.accepted is True
        finally:
            await channel.close()
    finally:
        if boundary is not None:
            await boundary.stop(grace=1)
        await server.stop(grace=1)
        await service.stop()


async def test_renewal_network_break_revokes_control(
    tmp_path: Path,
    pki: Pki,
    monkeypatch: pytest.MonkeyPatch,
    authority_factory: Callable[..., FencingAuthorityProcess],
) -> None:
    """续期网络断开（Authority 进程消失）→ 撤销证明 → 拒绝新控制。"""
    authority = authority_factory()
    stack, server, service, port = await _stack(
        tmp_path, pki, monkeypatch, recovery=_recovery(pki, authority)
    )
    boundary: grpc.aio.Server | None = None
    try:
        boundary = await start_grpc(service, stack.yaml_path)
        channel, stub = _boundary_stubs(port, stack.tokens["ops"])
        try:
            revision = await _revision(stub, "WT01")
            assert (await _submit(stub, "WT01", revision)).accepted is True
            authority.close()  # 模拟网络断开/权威不可达
            await _wait_permission_denied(stub, "WT01", revision)
        finally:
            await channel.close()
    finally:
        if boundary is not None:
            await boundary.stop(grace=1)
        await server.stop(grace=1)
        await service.stop()


async def test_renewal_rejected_revokes_control(
    tmp_path: Path,
    pki: Pki,
    monkeypatch: pytest.MonkeyPatch,
    authority_factory: Callable[..., FencingAuthorityProcess],
) -> None:
    """续期被拒（隔离不再确认）→ 撤销证明 → 拒绝新控制。"""
    authority = authority_factory()
    stack, server, service, port = await _stack(
        tmp_path, pki, monkeypatch, recovery=_recovery(pki, authority)
    )
    boundary: grpc.aio.Server | None = None
    try:
        boundary = await start_grpc(service, stack.yaml_path)
        channel, stub = _boundary_stubs(port, stack.tokens["ops"])
        try:
            revision = await _revision(stub, "WT01")
            assert (await _submit(stub, "WT01", revision)).accepted is True
            authority.configure({"overrides": {"isolated": False}})
            await _wait_permission_denied(stub, "WT01", revision)
        finally:
            await channel.close()
    finally:
        if boundary is not None:
            await boundary.stop(grace=1)
        await server.stop(grace=1)
        await service.stop()


class _HangingSession:
    """可控写挂起的原生会话：用于制造确定性的排队窗口。"""

    def __init__(self) -> None:
        self.release = asyncio.Event()
        self.one_calls: list[str] = []
        self.open = False

    async def connect(self) -> None:
        self.open = True

    def is_open(self) -> bool:
        return self.open

    def capabilities(self) -> frozenset[ProtocolCapability]:
        return frozenset({ProtocolCapability.READ, ProtocolCapability.WRITE})

    async def write_one(self, write: ProtocolWrite) -> ProtocolWriteResult:
        self.one_calls.append(write.point)
        await self.release.wait()
        return ProtocolWriteResult(write.point, WriteOutcome.CONFIRMED_SUCCESS)

    async def write_many(
        self, writes: tuple[ProtocolWrite, ...]
    ) -> tuple[ProtocolWriteResult, ...]:
        results = []
        for write in writes:
            results.append(await self.write_one(write))
        return tuple(results)

    async def close(self) -> None:
        self.open = False


async def test_queued_command_rechecked_before_execution(
    tmp_path: Path,
    pki: Pki,
    monkeypatch: pytest.MonkeyPatch,
    authority_factory: Callable[..., FencingAuthorityProcess],
) -> None:
    """已排队命令在执行前再次检查证明：证明撤销后拒绝执行且不下发写。"""
    authority = authority_factory()
    stack, server, service, port = await _stack(
        tmp_path, pki, monkeypatch, recovery=_recovery(pki, authority)
    )
    boundary: grpc.aio.Server | None = None
    try:
        boundary = await start_grpc(service, stack.yaml_path)
        session = _HangingSession()
        monkeypatch.setattr(service, "_native_session_factory", lambda *_args, **_kwargs: session)
        channel, stub = _boundary_stubs(port, stack.tokens["ops"])
        try:
            revision = await _revision(stub, "WT01")
            first = await _submit(stub, "WT01", revision, request_id=f"req-a-{uuid4().hex}")
            # 等待首条命令进入写挂起窗口。
            deadline = asyncio.get_running_loop().time() + 5.0
            while not session.one_calls:
                assert asyncio.get_running_loop().time() < deadline
                await asyncio.sleep(0.01)
            second = await _submit(stub, "WT01", revision, request_id=f"req-b-{uuid4().hex}")
            # 撤销证明并阻断续期恢复，再释放挂起写。
            authority.configure({"overrides": {"isolated": False}})
            service.revoke_startup_fence("WT01")
            session.release.set()
            done_first = await _result(stub, first.command_id)
            assert done_first.state == "SUCCEEDED"
            done_second = await _result(stub, second.command_id)
            assert done_second.state == "FAILED"
            assert done_second.outcome == "CONFIRMED_FAILURE"
            assert done_second.error_code == "CONFIG_CHANGED_OR_REVOKED"
            # 第二条命令从未下发原生写。
            assert session.one_calls == ["setpoint_power"]
        finally:
            await channel.close()
    finally:
        if boundary is not None:
            await boundary.stop(grace=1)
        await server.stop(grace=1)
        await service.stop()


async def test_expired_proof_rejects_new_control(
    tmp_path: Path,
    pki: Pki,
    monkeypatch: pytest.MonkeyPatch,
    authority_factory: Callable[..., FencingAuthorityProcess],
) -> None:
    """证明过期后拒绝新控制；过期前受理的命令语义不受影响。"""
    authority = authority_factory()
    stack, server, service, port = await _stack(
        tmp_path, pki, monkeypatch, recovery=_recovery(pki, authority)
    )
    try:
        # 不走 start_grpc 的续期循环，直接以真实客户端取得短时证明。
        service.enable_startup_fencing()
        device_id, revision = service.startup_native_devices()[0]
        authority.configure(
            {"overrides": {"expires_at": (datetime.now(UTC) + timedelta(seconds=2)).isoformat()}}
        )
        proof = await _client(pki, authority).verify_and_fence(
            device_id=device_id,
            revision=revision,
            caller_id="commander-startup",
            request_id=f"startup-{uuid4().hex}",
            attestation=_ATTESTATION,
        )
        service.record_startup_fence(proof)
        _common, stub = stack.stubs(pki, client="ops")
        assert (await _submit(stub, device_id, revision)).accepted is True
        await asyncio.sleep(2.5)  # 证明过期
        await _expect_permission_denied(stub, device_id, revision)
    finally:
        await server.stop(grace=1)
        await service.stop()


async def test_config_revision_change_requires_new_proof(
    tmp_path: Path,
    pki: Pki,
    monkeypatch: pytest.MonkeyPatch,
    authority_factory: Callable[..., FencingAuthorityProcess],
) -> None:
    """配置 revision 变化后旧证明立即失效；取得新 revision 证明后恢复控制。"""
    authority = authority_factory()
    stack, server, service, port = await _stack(
        tmp_path, pki, monkeypatch, recovery=_recovery(pki, authority)
    )
    try:
        service.enable_startup_fencing()
        device_id, revision = service.startup_native_devices()[0]
        client = _client(pki, authority)
        proof = await client.verify_and_fence(
            device_id=device_id,
            revision=revision,
            caller_id="commander-startup",
            request_id=f"startup-{uuid4().hex}",
            attestation=_ATTESTATION,
        )
        service.record_startup_fence(proof)
        _common, stub = stack.stubs(pki, client="ops")
        assert (await _submit(stub, device_id, revision)).accepted is True
        # 改写设备 endpoint 端口 → 设备指纹变化 → 新 revision。
        devices = stack.root / "service" / "configs" / "instances" / "device_farm-a_v1.6.0.yaml"
        text = devices.read_text(encoding="utf-8")
        new_port = free_port()
        rewritten = re.sub(
            r"(WT01:.*?endpoint:\n\s+host: 127\.0\.0\.1\n\s+port: )\d+",
            rf"\g<1>{new_port}",
            text,
            count=1,
            flags=re.DOTALL,
        )
        assert rewritten != text, "device block was not rewritten"
        devices.write_text(rewritten, encoding="utf-8")
        await service.reload()
        new_revision = service.config_manager.device_revision(device_id)
        assert new_revision and new_revision != revision
        # 旧证明绑定旧 revision：即使请求使用新 revision 也被拒绝。
        await _expect_permission_denied(stub, device_id, new_revision)
        # 针对新 revision 重新取得证明后恢复控制。
        renewed = await client.verify_and_fence(
            device_id=device_id,
            revision=new_revision,
            caller_id="commander-startup",
            request_id=f"startup-{uuid4().hex}",
            attestation=_ATTESTATION,
        )
        service.record_startup_fence(renewed)
        assert (await _submit(stub, device_id, new_revision)).accepted is True
    finally:
        await server.stop(grace=1)
        await service.stop()


async def test_new_native_device_without_proof_is_rejected(
    tmp_path: Path,
    pki: Pki,
    monkeypatch: pytest.MonkeyPatch,
    authority_factory: Callable[..., FencingAuthorityProcess],
) -> None:
    """reload 新增原生设备但未取得证明：该设备拒绝控制，既有设备不受影响。"""
    authority = authority_factory()
    stack, server, service, port = await _stack(
        tmp_path, pki, monkeypatch, recovery=_recovery(pki, authority)
    )
    try:
        service.enable_startup_fencing()
        device_id, revision = service.startup_native_devices()[0]
        proof = await _client(pki, authority).verify_and_fence(
            device_id=device_id,
            revision=revision,
            caller_id="commander-startup",
            request_id=f"startup-{uuid4().hex}",
            attestation=_ATTESTATION,
        )
        service.record_startup_fence(proof)
        devices = stack.root / "service" / "configs" / "instances" / "device_farm-a_v1.6.0.yaml"
        devices.write_text(
            devices.read_text(encoding="utf-8")
            + _device_block("WT02", free_port(), "startup-fencing"),
            encoding="utf-8",
        )
        await service.reload()
        _common, stub = stack.stubs(pki, client="ops")
        new_revision = await _revision(stub, "WT02")
        await _expect_permission_denied(stub, "WT02", new_revision)
        # 原设备证明仍绑定原 revision，控制保持开放。
        assert (await _submit(stub, device_id, revision)).accepted is True
    finally:
        await server.stop(grace=1)
        await service.stop()


async def test_stop_cancels_fencing_renewal_task(
    tmp_path: Path,
    pki: Pki,
    monkeypatch: pytest.MonkeyPatch,
    authority_factory: Callable[..., FencingAuthorityProcess],
) -> None:
    """运行停止时取消续期任务并清空句柄。"""
    authority = authority_factory()
    stack, server, service, port = await _stack(
        tmp_path, pki, monkeypatch, recovery=_recovery(pki, authority)
    )
    boundary: grpc.aio.Server | None = None
    try:
        boundary = await start_grpc(service, stack.yaml_path)
        task = service._fence_renewal
        assert task is not None and not task.done()
        await service.stop()
        assert task.done()
        assert service._fence_renewal is None
    finally:
        if boundary is not None:
            await boundary.stop(grace=1)
        await server.stop(grace=1)
        await service.stop()


async def test_old_and_new_instance_cannot_both_hold_control(
    tmp_path: Path,
    pki: Pki,
    monkeypatch: pytest.MonkeyPatch,
    authority_factory: Callable[..., FencingAuthorityProcess],
) -> None:
    """旧/新实例互斥：接管发生时旧实例被权威标记隔离，epoch 单调前进。

    跨主机真实物理互斥由外部 Authority 保证（本仓库 → NOT_RUN）；这里验证
    Commander 侧集成语义：每次接管都以新身份显式声明旧实例已隔离，自证
    （old_instance == 自身）被客户端拒绝。
    """
    authority = authority_factory()
    stack, server, service, port = await _stack(
        tmp_path, pki, monkeypatch, recovery=_recovery(pki, authority)
    )
    try:
        service.enable_startup_fencing()
        device_id, revision = service.startup_native_devices()[0]
        first = await _client(pki, authority, instance_id="instance-a").verify_and_fence(
            device_id=device_id,
            revision=revision,
            caller_id="commander-startup",
            request_id=f"startup-{uuid4().hex}",
            attestation=_ATTESTATION,
        )
        state = authority.state()["devices"][device_id]
        assert state["owner"] == "instance-a"
        assert state["old_fenced"] is True
        assert first.fencing_epoch == 1
        second = await _client(pki, authority, instance_id="instance-b").verify_and_fence(
            device_id=device_id,
            revision=revision,
            caller_id="commander-startup",
            request_id=f"startup-{uuid4().hex}",
            attestation=_ATTESTATION,
        )
        state = authority.state()["devices"][device_id]
        assert state["owner"] == "instance-b"
        assert state["old_fenced"] is True
        assert second.fencing_epoch == 2
        # 自证隔离（old_instance 与自身相同）不可信。
        with pytest.raises(ValueError, match="invalid recovery token"):
            await _client(pki, authority, instance_id="old-instance").verify_and_fence(
                device_id=device_id,
                revision=revision,
                caller_id="commander-startup",
                request_id=f"startup-{uuid4().hex}",
                attestation=_ATTESTATION,
            )
    finally:
        await server.stop(grace=1)
        await service.stop()
