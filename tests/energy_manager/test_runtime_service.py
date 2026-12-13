"""Real EnergyManager process startup against contract-conformant test doubles.

Drives the production ``energy_manager.main.serve()`` assembly end to end:
bootstrap retry, fail-closed typed config validation, real gRPC remote
control/adjust/Watch with role-scoped Bearer auth, dependency fault
handling and shutdown convergence. Configuration is the real production
reader/assembler over a migrated Schema 2.1.0 seed copy; Redis is a real
RESP-speaking stand-in; Commander is a real gRPC stand-in that records
outbound submissions. No EnergyManager production logic is mocked.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import socket
import sqlite3
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import grpc
import pytest

from configuration_service.sqlite_repository import ConfigurationReader
from contracts import commander_pb2 as cmd
from contracts import commander_pb2_grpc as cmd_grpc
from contracts import common_pb2 as common
from contracts import common_pb2_grpc as common_rpc
from contracts import configuration_pb2 as config
from contracts import configuration_pb2_grpc as config_rpc
from contracts import energy_manager_config_pb2 as config_pb
from contracts import energy_manager_pb2 as energy_pb
from contracts import energy_manager_pb2_grpc as energy_rpc
from core.infrastructure.runtime_config import RuntimeBootstrap
from tests.configuration_service.runtime_config.test_energy_manager_assembly import (
    DEVICE_ID,
    FARM_ID,
    MODEL_ID,
    SERVICE_ID,
    _install_valid_service,
)

pytestmark = [pytest.mark.module, pytest.mark.functional, pytest.mark.real_service]

ROOT = Path(__file__).resolve().parents[2]
SEED = ROOT / "deploy" / "windhub_configuration.sqlite3"
REHEARSE = ROOT / "scripts" / "rehearse_configuration_schema.py"

QUERY_TOKEN = "em-runtime-query-token-0123456789abcdef00"
CONTROL_TOKEN = "em-runtime-control-token-0123456789abcdef0"
CONFIG_TOKEN = "em-runtime-config-token-0123456789abcdef00"
COMMANDER_TOKEN = "em-runtime-commander-token-0123456789abcd"


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _meta(token: str) -> tuple[tuple[str, str], ...]:
    return (("authorization", f"Bearer {token}"),)


# 与 Redis 键绑定的电场反馈、设备实测、能力和控制权限。无现场设备。
_READINGS = {
    "p_meas": (500.0, "kW"),
    "q_meas": (0.0, "kvar"),
    "p_avail_rep": (1500.0, "kW"),
    "is_fault": (False, "1"),
    "is_maintenance": (False, "1"),
    "is_grid_connected": (True, "1"),
    "is_test": (False, "1"),
    "local_state_rep": ("REMOTE", "1"),
    "p_enabled": (True, "1"),
    "p_external": (False, "1"),
}


class _RespDouble:
    """按绑定键提供当前时刻的 RESP 测量。"""

    def __init__(self) -> None:
        self.serving = False
        self._server: asyncio.AbstractServer | None = None
        self.port = _free_port()

    async def start(self) -> None:
        self._server = await asyncio.start_server(self._handle, "127.0.0.1", self.port)
        self.serving = True

    async def stop(self) -> None:
        self.serving = False
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None

    async def _handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            while True:
                header = await reader.readline()
                if not header:
                    return
                if not header.startswith(b"*"):
                    return
                args: list[bytes] = []
                for _ in range(int(header[1:])):
                    size_line = await reader.readline()
                    if not size_line.startswith(b"$"):
                        return
                    payload = await reader.readexactly(int(size_line[1:]) + 2)
                    args.append(payload[:-2])
                command = args[0].upper() if args else b""
                if command == b"AUTH":
                    writer.write(b"+OK\r\n")
                elif command == b"PING":
                    writer.write(b"+PONG\r\n")
                elif command == b"MGET":
                    writer.write(f"*{len(args) - 1}\r\n".encode())
                    for key in args[1:]:
                        payload = self.sample(key.decode())
                        writer.write(
                            b"$" + str(len(payload)).encode() + b"\r\n" + payload + b"\r\n"
                        )
                else:
                    writer.write(b"-ERR unsupported\r\n")
                await writer.drain()
        except (ConnectionError, asyncio.IncompleteReadError):
            return
        finally:
            writer.close()
            with contextlib.suppress(ConnectionError):
                await writer.wait_closed()

    def sample(self, key: str) -> bytes:
        _, owner, role = key.split(":")
        device_id = "" if owner == FARM_ID else owner
        value, _ = _READINGS[role]
        return json.dumps(
            {
                "wind_farm_id": FARM_ID,
                "device_id": device_id,
                "point_id": role,
                "value": value,
                "quality": "GOOD",
                "sample_time": datetime.now(UTC).isoformat(),
            }
        ).encode()


class _CommanderDouble(cmd_grpc.CommanderServiceServicer):
    """Records outbound submissions; answers identity queries truthfully."""

    def __init__(self) -> None:
        self.submissions: list[cmd.SubmitCommandsRequest] = []
        self.devices: dict[str, cmd.Device] = {}
        self.points: dict[str, list[common.PointMetadata]] = {}
        self.submitted = asyncio.Event()
        self.queries: asyncio.Queue[str] = asyncio.Queue()

    def install_device(self) -> None:
        """提供可核验的设备和有功指令点。"""
        self.devices[DEVICE_ID] = cmd.Device(device_id=DEVICE_ID, revision="revision-1")
        self.points[DEVICE_ID] = [
            common.PointMetadata(
                point_id="commander-point-p", writable=True, unit="kW", revision="revision-1"
            )
        ]

    async def ListDevices(  # noqa: N802
        self, request: cmd.ListDevicesRequest, context: grpc.aio.ServicerContext
    ) -> cmd.ListDevicesResponse:
        return cmd.ListDevicesResponse(devices=list(self.devices.values()))

    async def GetDevice(  # noqa: N802
        self, request: common.ObjectId, context: grpc.aio.ServicerContext
    ) -> cmd.GetDeviceResponse:
        device = self.devices.get(request.id)
        if device is None:
            await context.abort(grpc.StatusCode.NOT_FOUND, "unknown device")
        return cmd.GetDeviceResponse(device=device)

    async def ListPoints(  # noqa: N802
        self, request: cmd.ListPointsRequest, context: grpc.aio.ServicerContext
    ) -> cmd.ListPointsResponse:
        return cmd.ListPointsResponse(points=self.points.get(request.device_id, []))

    async def SubmitCommands(  # noqa: N802
        self, request: cmd.SubmitCommandsRequest, context: grpc.aio.ServicerContext
    ) -> cmd.SubmitCommandsResponse:
        self.submissions.append(request)
        self.submitted.set()
        return cmd.SubmitCommandsResponse(request_id=request.request_id, accepted=True)

    async def GetRequestResult(  # noqa: N802
        self, request: cmd.GetRequestResultRequest, context: grpc.aio.ServicerContext
    ) -> cmd.GetRequestResultResponse:
        if not any(item.request_id == request.request_id for item in self.submissions):
            await context.abort(grpc.StatusCode.NOT_FOUND, "unknown request")
        self.queries.put_nowait(request.request_id)
        return cmd.GetRequestResultResponse(
            request_id=request.request_id,
            io_settled=False,
        )


class _ConfigurationDouble(config_rpc.ConfigurationServiceServicer):
    """Serves the real production assembly over a Schema 2.1.0 seed copy.

    The authoritative ``dev_model.device_type`` projection is passed through
    unchanged: the EnergyManager taxonomy accepts the authoritative values
    (turbine/photovoltaic/energy_storage) directly.
    """

    def __init__(self, database: Path) -> None:
        self._reader = ConfigurationReader(database)

    async def GetServiceRuntimeConfig(  # noqa: N802
        self,
        request: config.GetServiceRuntimeConfigRequest,
        context: grpc.aio.ServicerContext,
    ) -> config.ServiceRuntimeConfigResponse:
        return self._reader.get_runtime_config(request.service_type, request.service_id)


class _BrokenConfigurationDouble(config_rpc.ConfigurationServiceServicer):
    """Hands a wire-conformant DTO whose physical capability is missing."""

    async def GetServiceRuntimeConfig(  # noqa: N802
        self,
        request: config.GetServiceRuntimeConfigRequest,
        context: grpc.aio.ServicerContext,
    ) -> config.ServiceRuntimeConfigResponse:
        response = config.ServiceRuntimeConfigResponse(
            service_type=config.SERVICE_ENERGY_MANAGER,
            service_id=SERVICE_ID,
            config_hash="f" * 64,
        )
        dto = response.energy_manager
        dto.service_id = SERVICE_ID
        dto.farm_id = FARM_ID
        dto.enabled = True
        dto.service.bind_host = "127.0.0.1"
        dto.service.port = 1
        dto.service.redis_endpoint = "127.0.0.1:1"
        dto.service.commander_endpoint = "127.0.0.1:1"
        dto.service.t_config_rpc_s = 5
        dto.service.t_send_s = 1
        dto.service.t_rpc_s = 1
        dto.service.t_query_s = 1
        dto.service.t_state_s = 1
        dto.service.batch_size = 8
        dto.service.stream_buffer_size = 8
        dto.service.max_subscriptions = 4
        binding = dto.device_bindings.add()
        binding.device_id = "WTG_SIM01"
        binding.model_id = MODEL_ID
        binding.farm_id = FARM_ID
        binding.dispatch_policy_p = "participate"
        binding.dispatch_policy_q = "read_only"
        binding.command_p.semantic = config_pb.ENERGY_COMMAND_POWER_TRACKING
        binding.command_p.measurement_location = config_pb.ENERGY_MEASUREMENT_DEVICE_TERMINAL
        return response


def _seeded_database(tmp_path: Path, *, bind_port: int, redis_port: int, cmd_port: int) -> Path:
    seed = tmp_path / "em_runtime.sqlite3"
    result = subprocess.run(
        [sys.executable, str(REHEARSE), "--source", str(SEED), "--output", str(seed)],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    db = sqlite3.connect(seed)
    try:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE")
        _install_valid_service(db)
        db.execute(
            "UPDATE serv_energy_manager SET bind_host=?, port=?, redis_endpoint=?, "
            "commander_endpoint=? WHERE id=?",
            (
                "127.0.0.1",
                bind_port,
                f"127.0.0.1:{redis_port}",
                f"127.0.0.1:{cmd_port}",
                SERVICE_ID,
            ),
        )
        db.execute("DELETE FROM serv_energy_manager_point WHERE id='em-point-1'")
        mode = config_pb.EnergyControlModeOptions.FromString(
            db.execute(
                "SELECT options FROM serv_energy_manager_mode WHERE service_id=?", (SERVICE_ID,)
            ).fetchone()[0]
        )
        mode.target_kind = "absolute"
        mode.law_params.kp = 1.0
        db.execute(
            "UPDATE serv_energy_manager_mode SET options=? WHERE service_id=?",
            (mode.SerializeToString(), SERVICE_ID),
        )
        for owner, roles in ((FARM_ID, ("p_meas",)), (DEVICE_ID, tuple(_READINGS))):
            scope = "FARM" if owner == FARM_ID else "DEVICE"
            device = None if scope == "FARM" else owner
            for role in roles:
                channel = "Q" if role == "q_meas" else "P"
                point = config_pb.EnergyPointBinding(
                    device_id=device or "",
                    point_role=role,
                    scope=scope,
                    unit=_READINGS[role][1],
                    valid_for_s=30.0,
                    channel=energy_pb.CONTROL_CHANNEL_Q
                    if channel == "Q"
                    else energy_pb.CONTROL_CHANNEL_P,
                    redis_key=f"em:{owner}:{role}",
                )
                db.execute(
                    "INSERT INTO serv_energy_manager_point "
                    "(id,service_id,scope,device_id,point_role,channel,options) "
                    "VALUES (?,?,?,?,?,?,?)",
                    (
                        point.redis_key,
                        SERVICE_ID,
                        scope,
                        device,
                        role,
                        channel,
                        point.SerializeToString(),
                    ),
                )
        db.commit()
    finally:
        db.close()
    return seed


class _Stack:
    def __init__(self) -> None:
        self.config_port = _free_port()
        self.em_port = _free_port()
        self.commander = _CommanderDouble()
        self.redis = _RespDouble()
        self.serve_task: asyncio.Task[Any] | None = None
        self.commander_server: grpc.aio.Server | None = None
        self.config_server: grpc.aio.Server | None = None
        self.data_dir: Path | None = None

    async def start_commander(self) -> None:
        self.commander_server = grpc.aio.server()
        cmd_grpc.add_CommanderServiceServicer_to_server(self.commander, self.commander_server)
        assert self.commander_server.add_insecure_port(f"127.0.0.1:{self._commander_port}") > 0
        await self.commander_server.start()

    async def stop_commander(self) -> None:
        if self.commander_server is not None:
            await self.commander_server.stop(grace=0)
            self.commander_server = None

    async def start_config(self, database: Path, *, broken: bool = False) -> None:
        servicer = _BrokenConfigurationDouble() if broken else _ConfigurationDouble(database)
        self.config_server = grpc.aio.server()
        config_rpc.add_ConfigurationServiceServicer_to_server(servicer, self.config_server)
        assert self.config_server.add_insecure_port(f"127.0.0.1:{self.config_port}") > 0
        await self.config_server.start()

    async def stop_config(self) -> None:
        if self.config_server is not None:
            await self.config_server.stop(grace=0)
            self.config_server = None

    _commander_port = 0

    def channel(self) -> grpc.aio.Channel:
        return grpc.aio.insecure_channel(f"127.0.0.1:{self.em_port}")


@pytest.fixture
def env_tokens(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    monkeypatch.setenv("WIND_HUB_ENERGY_MANAGER_QUERY_TOKEN", QUERY_TOKEN)
    monkeypatch.setenv("WIND_HUB_ENERGY_MANAGER_CONTROL_TOKEN", CONTROL_TOKEN)
    monkeypatch.setenv("WIND_HUB_ENERGY_MANAGER_CONFIG_TOKEN", CONFIG_TOKEN)
    monkeypatch.setenv("WIND_HUB_COMMANDER_ENERGY_MANAGER_TOKEN", COMMANDER_TOKEN)
    monkeypatch.setenv("WIND_HUB_ENERGY_MANAGER_DATA_DIR", str(tmp_path / "data"))
    return tmp_path


async def _run_serve(monkeypatch: pytest.MonkeyPatch, stack: _Stack) -> asyncio.Task[Any]:
    from energy_manager import bootstrap as em_main

    def _bootstrap() -> RuntimeBootstrap:
        return RuntimeBootstrap(
            service_id=SERVICE_ID,
            configuration_endpoint=f"127.0.0.1:{stack.config_port}",
        )

    monkeypatch.setattr(RuntimeBootstrap, "from_environment", classmethod(lambda cls: _bootstrap()))
    monkeypatch.setattr(em_main, "RuntimeBootstrap", RuntimeBootstrap)
    task = asyncio.create_task(em_main.serve(), name="em-serve")
    stack.serve_task = task
    return task


async def _wait_serving(stack: _Stack, timeout: float = 15.0) -> bool:
    deadline = asyncio.get_event_loop().time() + timeout
    while asyncio.get_event_loop().time() < deadline:
        channel = stack.channel()
        try:
            grpc_channel_ready = asyncio.wait_for(channel.channel_ready(), timeout=1)
            await grpc_channel_ready
            stub = common_rpc.CommonServiceStub(channel)
            info = await stub.GetServiceInfo(common.Empty(), metadata=_meta(QUERY_TOKEN), timeout=2)
            await channel.close()
            return info.service_id == SERVICE_ID
        except (TimeoutError, grpc.RpcError, OSError):
            await channel.close()
            await asyncio.sleep(0.3)
    return False


async def _wait_health(stack: _Stack, expected: str, timeout: float = 12.0) -> str:
    """等待真实服务报告预期健康状态。"""
    channel = stack.channel()
    stub = common_rpc.CommonServiceStub(channel)
    deadline = asyncio.get_event_loop().time() + timeout
    health = "UNKNOWN"
    while asyncio.get_event_loop().time() < deadline:
        try:
            status = await stub.GetServiceStatus(
                common.Empty(), metadata=_meta(QUERY_TOKEN), timeout=2
            )
            health = status.health
            if health == expected:
                await channel.close()
                return health
        except (TimeoutError, grpc.RpcError, OSError):
            pass
        await asyncio.sleep(0.5)
    await channel.close()
    return health


async def _stop_serve(stack: _Stack) -> None:
    task = stack.serve_task
    if task is not None:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await task


@pytest.mark.asyncio
async def test_configuration_unavailable_then_recovery_assembles(
    env_tokens: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """配置服务不可用时进入等待重试，恢复后合法装配并对外服务。"""
    stack = _Stack()
    stack._commander_port = _free_port()
    database = _seeded_database(
        env_tokens,
        bind_port=stack.em_port,
        redis_port=stack.redis.port,
        cmd_port=stack._commander_port,
    )
    await stack.redis.start()
    await stack.start_commander()
    task = await _run_serve(monkeypatch, stack)
    await asyncio.sleep(2.5)  # 至少一轮失败重试
    assert not task.done(), "serve() must wait for authoritative Configuration"
    assert not await _wait_serving(stack, timeout=1.0)

    await stack.start_config(database)
    assert await _wait_serving(stack, timeout=15.0), "service must assemble after recovery"

    await _stop_serve(stack)
    await stack.stop_config()
    await stack.stop_commander()
    await stack.redis.stop()


@pytest.mark.asyncio
async def test_incomplete_physical_model_fails_closed(
    env_tokens: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """物理模型不完整时拒绝控制就绪：结构非法不得 READY。"""
    stack = _Stack()
    stack._commander_port = _free_port()
    await stack.redis.start()
    await stack.start_commander()
    await stack.start_config(env_tokens / "unused.sqlite3", broken=True)
    task = await _run_serve(monkeypatch, stack)
    done, pending = await asyncio.wait({task}, timeout=18)
    if not done:
        task.cancel()
        raise AssertionError(f"serve() must fail closed promptly, state={task}")
    with pytest.raises((ValueError, RuntimeError)):
        await task
    channel = stack.channel()
    with pytest.raises((grpc.RpcError, asyncio.TimeoutError, OSError)):
        await asyncio.wait_for(channel.channel_ready(), timeout=1)
    await channel.close()
    await stack.stop_config()
    await stack.stop_commander()
    await stack.redis.stop()


@pytest.mark.asyncio
async def test_real_grpc_control_watch_and_scope_separation(
    env_tokens: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """真实 gRPC 遥控/遥调/Watch 与角色鉴权、未就绪不下发。"""
    stack = _Stack()
    stack._commander_port = _free_port()
    database = _seeded_database(
        env_tokens,
        bind_port=stack.em_port,
        redis_port=stack.redis.port,
        cmd_port=stack._commander_port,
    )
    await stack.redis.start()
    await stack.start_commander()
    await stack.start_config(database)
    await _run_serve(monkeypatch, stack)
    assert await _wait_serving(stack)
    assert await _wait_health(stack, "DEGRADED", timeout=6) == "DEGRADED"

    channel = stack.channel()
    common_stub = common_rpc.CommonServiceStub(channel)
    control_stub = energy_rpc.EnergyManagerServiceStub(channel)

    # Common query surface with typed GetConfig and Watch first frame.
    applied = await common_stub.GetConfig(common.Empty(), metadata=_meta(QUERY_TOKEN), timeout=5)
    payload = config_pb.EnergyManagerRuntimeConfig()
    assert applied.applied_config.Unpack(payload)
    assert payload.service_id == SERVICE_ID
    stream = common_stub.Watch(
        common.WatchRequest(topic="service.status"), metadata=_meta(QUERY_TOKEN)
    )
    first = await stream.read()
    assert first.sequence == 1 and first.config_hash == applied.config_hash
    stream.cancel()

    # Anonymous and wrong-scope callers are rejected by the real interceptor.
    with pytest.raises(grpc.RpcError) as anonymous:
        await control_stub.SetControlEnabled(
            energy_pb.SetControlEnabledRequest(request_id="r0"), timeout=5
        )
    assert anonymous.value.code() == grpc.StatusCode.UNAUTHENTICATED
    with pytest.raises(grpc.RpcError) as wrong_scope:
        await control_stub.SetControlEnabled(
            energy_pb.SetControlEnabledRequest(request_id="r1"),
            metadata=_meta(QUERY_TOKEN),
            timeout=5,
        )
    assert wrong_scope.value.code() == grpc.StatusCode.PERMISSION_DENIED

    # Commander 缺少设备映射，必须拒绝使能且不得下发。
    with pytest.raises(grpc.RpcError) as not_ready:
        await control_stub.SetControlEnabled(
            energy_pb.SetControlEnabledRequest(
                request_id="r2",
                scope=energy_pb.CONTROL_SCOPE_SERVICE,
                enabled=True,
            ),
            metadata=_meta(CONTROL_TOKEN),
            timeout=5,
        )
    assert not_ready.value.code() == grpc.StatusCode.FAILED_PRECONDITION
    await asyncio.sleep(0.5)
    assert (
        stack.commander.submissions == []
    ), "control-refused state must never dispatch to Commander"

    await channel.close()
    await _stop_serve(stack)
    await stack.stop_config()
    await stack.stop_commander()
    await stack.redis.stop()


@pytest.mark.asyncio
async def test_remote_enable_and_target_with_valid_measurements(
    env_tokens: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """真实 gRPC 使能和 AGC 调度，Commander 替身受理但不提供现场结算。"""
    stack = _Stack()
    stack._commander_port = _free_port()
    database = _seeded_database(
        env_tokens,
        bind_port=stack.em_port,
        redis_port=stack.redis.port,
        cmd_port=stack._commander_port,
    )
    commander = stack.commander
    commander.install_device()
    try:
        await stack.redis.start()
        await stack.start_commander()
        await stack.start_config(database)
        await _run_serve(monkeypatch, stack)
        assert await _wait_serving(stack)
        assert await _wait_health(stack, "READY", timeout=6) == "READY"
        async with stack.channel() as channel:
            stub = energy_rpc.EnergyManagerServiceStub(channel)
            for request in (
                energy_pb.SetControlEnabledRequest(
                    request_id="service",
                    scope=energy_pb.CONTROL_SCOPE_SERVICE,
                    enabled=True,
                ),
                energy_pb.SetControlEnabledRequest(
                    request_id="mode",
                    scope=energy_pb.CONTROL_SCOPE_MODE,
                    enabled=True,
                    control_mode=energy_pb.CONTROL_MODE_AGC,
                ),
                energy_pb.SetControlEnabledRequest(
                    request_id="device",
                    scope=energy_pb.CONTROL_SCOPE_DEVICE,
                    enabled=True,
                    device_id=DEVICE_ID,
                    channel=energy_pb.CONTROL_CHANNEL_P,
                ),
            ):
                result = await stub.SetControlEnabled(
                    request, metadata=_meta(CONTROL_TOKEN), timeout=3
                )
                assert result.accepted and result.effective_enabled
                assert result.request_id == request.request_id
            assert not commander.submissions
            target = energy_pb.SetControlTargetRequest(
                request_id="target",
                control_mode=energy_pb.CONTROL_MODE_AGC,
                target=energy_pb.ControlTarget(p_agc_kw=800.0),
            )
            now = datetime.now(UTC)
            expired = energy_pb.SetControlTargetRequest(
                request_id="expired", control_mode=target.control_mode, target=target.target
            )
            expired.target_timestamp.FromDatetime(now - timedelta(seconds=2))
            expired.expires_at.FromDatetime(now - timedelta(seconds=1))
            with pytest.raises(grpc.RpcError) as rejected:
                await stub.SetControlTarget(expired, metadata=_meta(CONTROL_TOKEN), timeout=3)
            assert rejected.value.code() == grpc.StatusCode.INVALID_ARGUMENT
            assert not commander.submissions
            now = datetime.now(UTC)
            target.target_timestamp.FromDatetime(now)
            target.expires_at.FromDatetime(now + timedelta(seconds=5))
            ack = await stub.SetControlTarget(target, metadata=_meta(CONTROL_TOKEN), timeout=3)
            assert ack.accepted and ack.target_valid and ack.accepted_target == target.target
            await asyncio.wait_for(commander.submitted.wait(), timeout=8)
            (batch,) = commander.submissions
            (command,) = batch.commands
            assert batch.request_id
            assert command.device_id == DEVICE_ID
            assert command.point_id == "commander-point-p"
            assert command.expected_revision == "revision-1"
            runtime = (
                ConfigurationReader(database)
                .get_runtime_config(config.SERVICE_ENERGY_MANAGER, SERVICE_ID)
                .energy_manager
            )
            assert {policy.tolerance for policy in runtime.allocation_policies} == {0.5}
            assert abs(command.value.double_value - target.target.p_agc_kw) <= 0.5
            # 受理后 I/O 仍未结算，跨轮查询原请求，不能另发命令。
            for _ in range(2):
                assert (
                    await asyncio.wait_for(commander.queries.get(), timeout=4) == batch.request_id
                )
            assert len(commander.submissions) == 1
    finally:
        await _stop_serve(stack)
        await stack.stop_config()
        await stack.stop_commander()
        await stack.redis.stop()


@pytest.mark.asyncio
async def test_dependency_outage_is_visible_and_shutdown_converges(
    env_tokens: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """依赖故障可见、恢复重核验，退出时任务与连接正确收敛。"""
    stack = _Stack()
    stack._commander_port = _free_port()
    database = _seeded_database(
        env_tokens,
        bind_port=stack.em_port,
        redis_port=stack.redis.port,
        cmd_port=stack._commander_port,
    )
    stack.commander.install_device()
    await stack.redis.start()
    await stack.start_commander()
    await stack.start_config(database)
    await _run_serve(monkeypatch, stack)
    assert await _wait_serving(stack)

    channel = stack.channel()
    assert await _wait_health(stack, "READY", timeout=6) == "READY"
    await stack.stop_commander()
    assert await _wait_health(stack, "DEGRADED", timeout=8) == "DEGRADED"
    await stack.start_commander()
    assert await _wait_health(stack, "READY", timeout=8) == "READY"

    # 受控停机：取消 serve() 后 gRPC 端口关闭、后台巡检任务退出。
    await _stop_serve(stack)
    await asyncio.sleep(0.5)
    with pytest.raises((grpc.RpcError, asyncio.TimeoutError, OSError)):
        await asyncio.wait_for(channel.channel_ready(), timeout=1)
    await channel.close()
    lingering = [
        task
        for task in asyncio.all_tasks()
        if task.get_name() == "energy-dependency-poll" and not task.done()
    ]
    assert lingering == []
    await stack.stop_config()
    await stack.stop_commander()
    await stack.redis.stop()


def test_authoritative_projected_device_type_is_accepted_by_em(tmp_path: Path) -> None:
    """真实装配投影的权威 device_type 必须可被 EnergyManager 消费（词表修复回归守卫）。"""
    from core.application.runtime_config_model import ConfigSource
    from core.infrastructure.runtime_config import get_runtime_config as _unused  # noqa: F401
    from energy_manager.infrastructure.config.runtime_config import prepare_runtime

    database = _seeded_database(tmp_path, bind_port=1, redis_port=1, cmd_port=1)
    reader = ConfigurationReader(database)
    response = reader.get_runtime_config(config.SERVICE_ENERGY_MANAGER, SERVICE_ID)
    assert response.energy_manager.device_bindings[0].device_type == "turbine"
    prepare_runtime(ConfigSource(config_hash="a" * 64, config=response))
