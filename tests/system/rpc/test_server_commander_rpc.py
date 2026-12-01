"""Web Commander RPC system test against current loopback Bearer transport."""

from __future__ import annotations

import struct
from pathlib import Path
from typing import Any
from uuid import uuid4

import grpc
import pytest

from core.application.protocol_contract import WriteOutcome
from tests.commander.grpc_harness import GrpcStack, Pki, build_pki, build_stack
from tests.fixtures.servers.modbus_server import ModbusMockServer
from web_server.adapter.outbound.grpc.commander import CommanderGrpcClient
from web_server.application.device.command_model import Command

pytestmark = [pytest.mark.modbus, pytest.mark.real_service]

_DEVICE_ID = "WT01"
_SETPOINT_ADDRESS = 200
_TOKEN_ENV = "WIND_HUB_COMMANDER_TOKEN"

# ---------------------------------------------------------------------------
# 真实 mTLS 栈 fixture（与 tests/commander/integration 同一 harness）
# ---------------------------------------------------------------------------


@pytest.fixture
def pki(tmp_path: Path) -> Pki:
    # build_pki 直接在给定目录落证书文件，不自行建目录。
    return build_pki(tmp_path)


@pytest.fixture
async def grpc_stack(tmp_path: Path, pki: Pki, modbus_server: ModbusMockServer) -> GrpcStack:
    stack, server, service = await build_stack(
        tmp_path,
        pki,
        modbus_port=modbus_server.port,
        label="system-rpc",
        stream_prefix="CMD_SYS",
    )
    try:
        yield stack
    finally:
        await server.stop(grace=5)
        await service.stop()


def _client(
    monkeypatch: pytest.MonkeyPatch,
    pki: Pki,
    stack: GrpcStack,
    *,
    identity: str,
    ca: str | None = None,
) -> CommanderGrpcClient:
    """Bind the real outbound adapter to the selected actor's bearer identity."""
    del pki, ca
    monkeypatch.setenv(_TOKEN_ENV, stack.tokens.get(identity, "unknown-" + "a" * 40))
    return CommanderGrpcClient(stack.target)


def _decode_float32(words: list[int]) -> float:
    return struct.unpack(">f", struct.pack(">HH", words[0], words[1]))[0]


def _devices_snapshot_name(files: dict[str, Any]) -> str:
    """快照键为版本化文件名（instances/device_<id>_v<version>.yaml）。

    历史扁平名 instances/devices.yaml 已退役；按前缀唯一解析，避免把
    期望钉在具体版本号上。
    """
    matches = [name for name in files if name.startswith("instances/device_")]
    assert len(matches) == 1, matches
    return matches[0]


# ---------------------------------------------------------------------------
# mTLS 安全边界（适配器真实接线，不允许明文回退）
# ---------------------------------------------------------------------------


class TestBearerClientBoundary:
    async def test_missing_token_refuses_construction(
        self, monkeypatch: pytest.MonkeyPatch, pki: Pki, grpc_stack: GrpcStack
    ) -> None:
        del pki
        monkeypatch.delenv(_TOKEN_ENV, raising=False)
        with pytest.raises(RuntimeError, match="Bearer"):
            CommanderGrpcClient(grpc_stack.target)

    async def test_stranger_identity_is_unauthenticated(
        self, monkeypatch: pytest.MonkeyPatch, pki: Pki, grpc_stack: GrpcStack
    ) -> None:
        client = _client(monkeypatch, pki, grpc_stack, identity="stranger")
        try:
            with pytest.raises(grpc.aio.AioRpcError) as exc_info:
                await client.status()
            assert exc_info.value.code() is grpc.StatusCode.UNAUTHENTICATED
        finally:
            await client.close()

    async def test_invalid_bearer_is_unauthenticated(
        self, monkeypatch: pytest.MonkeyPatch, pki: Pki, grpc_stack: GrpcStack
    ) -> None:
        client = _client(monkeypatch, pki, grpc_stack, identity="invalid")
        try:
            with pytest.raises(grpc.aio.AioRpcError) as exc_info:
                await client.status()
            assert exc_info.value.code() is grpc.StatusCode.UNAUTHENTICATED
        finally:
            await client.close()


# ---------------------------------------------------------------------------
# 查询与诊断 round trip（ops：control + query）
# ---------------------------------------------------------------------------


class TestQueryRoundTrip:
    async def test_status_aggregates_health_devices_and_revision(
        self, monkeypatch: pytest.MonkeyPatch, pki: Pki, grpc_stack: GrpcStack
    ) -> None:
        client = _client(monkeypatch, pki, grpc_stack, identity="ops")
        try:
            status = await client.status()
        finally:
            await client.close()

        assert status.running is True
        # 共享配置树自带基线实例，WT01 由 harness 追加，至少一台可见。
        assert status.device_count >= 1
        assert status.active_revision

    async def test_verify_device_diagnoses_real_modbus_link(
        self,
        monkeypatch: pytest.MonkeyPatch,
        pki: Pki,
        grpc_stack: GrpcStack,
        modbus_server: ModbusMockServer,
    ) -> None:
        client = _client(monkeypatch, pki, grpc_stack, identity="ops")
        try:
            # Diagnose 不主动发起控制连接，只检查已建立的协议会话；
            # 先做一次真实写入让 Modbus 驱动完成连接与 T1/T2/T3 落地。
            write = await client.write(
                Command(
                    command_id=uuid4().hex,
                    device_id=_DEVICE_ID,
                    point_id="setpoint_power",
                    value=42.5,
                    timeout=10.0,
                )
            )
            assert write.outcome is WriteOutcome.CONFIRMED_SUCCESS, write.error
            assert modbus_server.write_count >= 1

            result = await client.verify_device(_DEVICE_ID, timeout=3.0)
        finally:
            await client.close()

        assert result.device_id == _DEVICE_ID
        assert result.protocol == "modbus"
        assert result.ok is True
        assert result.stages, "diagnostic stages must not be empty"
        assert all(stage.ok for stage in result.stages)


# ---------------------------------------------------------------------------
# 控制 round trip：正式 SubmitCommand/GetCommandResult + 真实从站物理证据
# ---------------------------------------------------------------------------


class TestCommandRoundTrip:
    async def test_write_reaches_modbus_slave_and_confirms(
        self,
        monkeypatch: pytest.MonkeyPatch,
        pki: Pki,
        grpc_stack: GrpcStack,
        modbus_server: ModbusMockServer,
    ) -> None:
        client = _client(monkeypatch, pki, grpc_stack, identity="ops")
        before = modbus_server.write_count
        try:
            result = await client.write(
                Command(
                    command_id=uuid4().hex,
                    device_id=_DEVICE_ID,
                    point_id="setpoint_power",
                    value=1500.0,
                    timeout=10.0,
                )
            )
        finally:
            await client.close()

        assert result.outcome is WriteOutcome.CONFIRMED_SUCCESS, result.error
        assert modbus_server.write_count == before + 1
        # 物理证据：直接从真实 Modbus 从站回读保持寄存器 200（float32, 2 words）。
        words = await modbus_server.read_holding(1, _SETPOINT_ADDRESS, count=2)
        assert _decode_float32(words) == pytest.approx(1500.0, abs=0.1)

    async def test_unknown_device_write_is_confirmed_failure(
        self, monkeypatch: pytest.MonkeyPatch, pki: Pki, grpc_stack: GrpcStack
    ) -> None:
        """GetDevice 失败发生在 Submit 之前：可确定本次控制未执行。"""
        client = _client(monkeypatch, pki, grpc_stack, identity="ops")
        try:
            result = await client.write(
                Command(
                    command_id=uuid4().hex,
                    device_id="ghost-404",
                    point_id="setpoint_power",
                    value=1.0,
                    timeout=5.0,
                )
            )
        finally:
            await client.close()

        assert result.outcome is WriteOutcome.CONFIRMED_FAILURE
        assert result.error


# ---------------------------------------------------------------------------
# 配置快照事务 round trip（deployer：reload + query）
# ---------------------------------------------------------------------------


class TestConfigSnapshotRoundTrip:
    async def test_legacy_push_apply_are_rejected_by_repository_contract(
        self, monkeypatch: pytest.MonkeyPatch, pki: Pki, grpc_stack: GrpcStack
    ) -> None:
        client = _client(monkeypatch, pki, grpc_stack, identity="deployer")
        try:
            disk = await client.get_config_snapshot("disk")
            assert disk.revision
            name = next(iter(disk.files))
            with pytest.raises(grpc.aio.AioRpcError) as exc_info:
                await client.push_config({name: disk.files[name]}, disk.revision)
            assert exc_info.value.code() is grpc.StatusCode.FAILED_PRECONDITION
            with pytest.raises(grpc.aio.AioRpcError) as apply_error:
                await client.apply_config("obsolete-candidate", disk.revision)
            assert apply_error.value.code() is grpc.StatusCode.FAILED_PRECONDITION
        finally:
            await client.close()

    async def test_stale_expected_revision_is_aborted(
        self, monkeypatch: pytest.MonkeyPatch, pki: Pki, grpc_stack: GrpcStack
    ) -> None:
        client = _client(monkeypatch, pki, grpc_stack, identity="deployer")
        try:
            disk = await client.get_config_snapshot("disk")
            devices_name = _devices_snapshot_name(disk.files)
            with pytest.raises(grpc.aio.AioRpcError) as exc_info:
                await client.push_config(
                    {devices_name: disk.files[devices_name]},
                    "stale-revision-not-on-disk",
                )
            assert exc_info.value.code() is grpc.StatusCode.FAILED_PRECONDITION
        finally:
            await client.close()

    async def test_query_only_identity_cannot_push_snapshot(
        self, monkeypatch: pytest.MonkeyPatch, pki: Pki, grpc_stack: GrpcStack
    ) -> None:
        client = _client(monkeypatch, pki, grpc_stack, identity="viewer")
        try:
            disk = await client.get_config_snapshot("disk")
            devices_name = _devices_snapshot_name(disk.files)
            with pytest.raises(grpc.aio.AioRpcError) as exc_info:
                await client.push_config({devices_name: disk.files[devices_name]}, disk.revision)
            assert exc_info.value.code() is grpc.StatusCode.PERMISSION_DENIED
        finally:
            await client.close()
