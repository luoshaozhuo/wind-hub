"""Real EnergyManager process startup against contract-conformant test doubles.

Drives the production ``energy_manager.main.serve()`` assembly end to end:
bootstrap retry, fail-closed typed config validation, real gRPC remote
control/adjust/Watch with role-scoped Bearer auth, dependency fault
handling and shutdown convergence. Configuration is the real production
reader/assembler over a native seed copy; Redis is a real
RESP-speaking stand-in; Commander is a real gRPC stand-in that records
outbound submissions. No EnergyManager production logic is mocked.
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import socket
import sqlite3
import subprocess
import sys
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import grpc
import pytest

from configuration_service.infrastructure.persistence.sqlite_repository import ConfigurationReader
from contracts import commander_pb2 as cmd
from contracts import commander_pb2_grpc as cmd_grpc
from contracts import common_pb2 as common
from contracts import common_pb2_grpc as common_rpc
from contracts import configuration_pb2 as config
from contracts import configuration_pb2_grpc as config_rpc
from contracts import energy_manager_config_pb2 as config_pb
from contracts import energy_manager_pb2 as energy_pb
from contracts import energy_manager_pb2_grpc as energy_rpc
from core.infrastructure.rpc_auth import inactive_rpc
from core.infrastructure.runtime_config import RuntimeBootstrap
from energy_manager.application.dto.commander import CommandBinding
from energy_manager.application.services.joint_candidate import JointCandidate, JointSetpoint
from energy_manager.infrastructure.adapters.outbound.commander_client import (
    CommanderAdapterError,
    CommanderClient,
)
from energy_manager.infrastructure.cycle_runner import _execution_frames
from tests.configuration_service.runtime_config.test_energy_manager_assembly import (
    DEVICE_ID,
    FARM_ID,
    MODEL_ID,
    SERVICE_ID,
    _install_valid_service,
)
from tests.support.energy_redis import bind_redis
from tests.support.rpc_peers import RuntimeConfigurationPeer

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


def _measurement_layout() -> config.FrozenDelivery:
    """为回环测量源冻结独立列，与真实风场的点表隔离。"""
    d = config.FrozenDelivery(
        delivery_id="ems_power_sim-wtg_sim_physical-acq",
        collector_task_id="em-fixture",
        farm_id=FARM_ID,
        collector_id="collector",
        sink_id="ems_redis",
        data_level="business",
        source_point_group="acquisition",
        point_group="all",
        interval_ms=100,
        sampling_multiplier=1,
    )
    t = d.point_table
    t.table_name = "observations"
    t.protocol = "ads"
    for owner in (DEVICE_ID, "GRID_SIM01"):
        d.devices.add(
            device_id=owner,
            farm_id=FARM_ID,
            group="test",
            device_type="turbine",
            model_id="fixture",
            ip="127.0.0.1",
            port=851,
            protocol=t.protocol,
            point_table_name=t.table_name,
            enabled=True,
        )
    for role, (value, unit) in _READINGS.items():
        kind = {bool: "bool", str: "str", float: "float64"}[type(value)]
        canonical = "watt" if unit == "kW" else unit
        t.points.add(
            point_name=role,
            protocol=t.protocol,
            business_point_name=role,
            dtype=kind,
            raw_dtype=kind,
            raw_unit=canonical,
            business_unit=canonical,
            raw_unit_symbol=canonical,
            business_unit_symbol=canonical,
            raw_quantity=canonical,
            business_quantity=canonical,
            scale=1,
            raw_scale_to_base=1,
            business_scale_to_base=1,
            point_groups=["acquisition"],
        )
    return d


class _RespDouble:
    """按绑定键提供当前时刻的 RESP 测量。"""

    def __init__(self) -> None:
        from core.configuration.redis_layout import ReadLayouts

        frozen = _measurement_layout()
        self.layouts = ReadLayouts.from_frozen((frozen,), "b" * 64).sources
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
        from time import time_ns

        from contracts.redis_frame import Block, Frame

        prefix, task, owner = key.rsplit(":", 2)
        assert prefix == "windhub" and task == "em-fixture"
        layout, _ = self.layouts["ems_power_sim-wtg_sim_physical-acq", owner]
        d = layout.d
        at = time_ns() // 1000
        values = tuple(
            value * 1000 if unit == "kW" else value
            for value, unit in (_READINGS[role] for role in d.fields.names)
        )
        return layout.encode(
            Frame(
                task,
                d.farm,
                d.collector,
                task,
                owner,
                d.table,
                d.level,
                (),
                Block(layout.schema, values, at, at, at // 1000 + 500, None),
            )
        )


class _CommanderDouble(cmd_grpc.CommanderServiceServicer):
    """Records outbound submissions; answers identity queries truthfully."""

    GetCommandResult = inactive_rpc
    SetTaskState = inactive_rpc
    GetTaskState = inactive_rpc
    SubmitCommand = inactive_rpc

    def __init__(self) -> None:
        self.deny_before_admission = False
        self.wrong_proof = False
        self.submissions: list[cmd.SubmitCommandsRequest] = []
        self.devices: dict[str, cmd.Device] = {}
        self.points: dict[str, list[common.PointMetadata]] = {}
        self.submitted = asyncio.Event()
        self.result: cmd.GetRequestResultResponse | None = None
        self.drop_receipt = False
        self.metadata_gate: asyncio.Event | None = None
        self.query_gate: asyncio.Event | None = None
        self.receipt_gate: asyncio.Event | None = None
        self.queries: asyncio.Queue[str] = asyncio.Queue()

    def install_device(self) -> None:
        """提供可核验的设备和有功指令点。"""
        self.devices[DEVICE_ID] = cmd.Device(
            device_id=DEVICE_ID, revision="revision-1", availability="CONFIGURED"
        )
        self.points[DEVICE_ID] = [
            common.PointMetadata(
                point_id="commander-point-p", writable=True, unit="watt", revision="revision-1"
            )
        ]

    async def ListDevices(  # noqa: N802
        self, request: cmd.ListDevicesRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> cmd.ListDevicesResponse:
        return cmd.ListDevicesResponse(devices=list(self.devices.values()))

    async def GetDevice(  # noqa: N802
        self, request: common.ObjectId, context: grpc.aio.ServicerContext[Any, Any]
    ) -> cmd.GetDeviceResponse:
        if self.metadata_gate is not None:
            await self.metadata_gate.wait()
        device = self.devices.get(request.id)
        if device is None:
            await context.abort(grpc.StatusCode.NOT_FOUND, "unknown device")
        return cmd.GetDeviceResponse(device=device)

    async def ListPoints(  # noqa: N802
        self, request: cmd.ListPointsRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> cmd.ListPointsResponse:
        return cmd.ListPointsResponse(points=self.points.get(request.device_id, []))

    async def SubmitCommands(  # noqa: N802
        self, request: cmd.SubmitCommandsRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> cmd.SubmitCommandsResponse:
        if self.deny_before_admission:
            digest = hashlib.sha256(request.SerializeToString(deterministic=True)).hexdigest()
            if self.wrong_proof:
                digest = "0" * 64
            context.set_trailing_metadata((("windhub-admission-denied", digest),))
            await context.abort(grpc.StatusCode.PERMISSION_DENIED, "inactive task")
        self.submissions.append(request)
        self.submitted.set()
        if self.receipt_gate is not None:
            await self.receipt_gate.wait()
        if self.drop_receipt:
            await context.abort(grpc.StatusCode.UNAVAILABLE, "receipt lost")
        return cmd.SubmitCommandsResponse(
            request_id=request.request_id,
            accepted=True,
            state="ACCEPTED",
            command_ids=[f"{request.request_id}-{i}" for i in range(len(request.commands))],
        )

    async def GetRequestResult(  # noqa: N802
        self, request: cmd.GetRequestResultRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> cmd.GetRequestResultResponse:
        if not any(item.request_id == request.request_id for item in self.submissions):
            await context.abort(grpc.StatusCode.NOT_FOUND, "unknown request")
        self.queries.put_nowait(request.request_id)
        if self.query_gate is not None:
            await self.query_gate.wait()
        if self.result is not None:
            return self.result
        batch = next(item for item in self.submissions if item.request_id == request.request_id)
        return cmd.GetRequestResultResponse(
            request_id=request.request_id,
            commands=[
                cmd.GetCommandResultResponse(
                    command_id=f"{request.request_id}-{i}",
                    device_id=item.device_id,
                    point_id=item.point_id,
                    state="EXECUTING",
                )
                for i, item in enumerate(batch.commands)
            ],
            state="EXECUTING",
            io_settled=False,
        )


class _ConfigurationDouble(RuntimeConfigurationPeer):
    """Serves the real production assembly over a native seed copy.

    The authoritative ``dev_model.device_type`` projection is passed through
    unchanged: the EnergyManager taxonomy accepts the authoritative values
    (turbine/photovoltaic/energy_storage) directly.
    """

    def __init__(self, database: Path) -> None:
        self._reader = ConfigurationReader(database)

    async def GetServiceRuntimeConfig(  # noqa: N802
        self,
        request: config.GetServiceRuntimeConfigRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> config.ServiceRuntimeConfigResponse:
        response = self._reader.get_runtime_config(request.service_type, request.service_id)
        if request.service_type == config.SERVICE_ENERGY_MANAGER:
            assert len(response.redis_layouts) == 2
            for active in response.redis_layouts:
                ident = active.delivery_id
                owners = {d.device_id for d in active.devices}
                fixture = _measurement_layout()
                allowed = [d for d in fixture.devices if d.device_id in owners]
                assert len(allowed) == 1
                del fixture.devices[:]
                fixture.devices.extend(allowed)
                fixture.delivery_id = ident
                active.CopyFrom(fixture)
        return response


class _BrokenConfigurationDouble(RuntimeConfigurationPeer):
    """Hands a wire-conformant DTO whose physical capability is missing."""

    async def GetServiceRuntimeConfig(  # noqa: N802
        self,
        request: config.GetServiceRuntimeConfigRequest,
        context: grpc.aio.ServicerContext[Any, Any],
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
        dto.service.control_period_s = 1
        dto.service.t_rpc_s = 1
        dto.service.query_period_s = 1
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
        db.execute("DELETE FROM inst_dependency WHERE sink_id='ems_redis'")
        db.execute(
            "UPDATE inst_infrastructure SET alias='127.0.0.1', port=? WHERE id='redis'",
            (redis_port,),
        )
        db.execute(
            "INSERT INTO inst_dependency(infrastructure_id,sink_id) VALUES('redis','ems_redis')"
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
                    redis_key=f"windhub:{FARM_ID}:collector:{device or 'GRID_SIM01'}:{role}",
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
        bind_redis(db, SERVICE_ID, FARM_ID)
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

    def bind_commander(self) -> None:
        self.commander_server = grpc.aio.server()
        cmd_grpc.add_CommanderServiceServicer_to_server(self.commander, self.commander_server)
        self._commander_port = self.commander_server.add_insecure_port("127.0.0.1:0")
        assert self._commander_port > 0

    async def start_commander(self) -> None:
        if self.commander_server is None:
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
    stack.bind_commander()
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
    stack.bind_commander()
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
    stack.bind_commander()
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

    metrics = await common_stub.GetMetrics(
        common.GetMetricsRequest(), metadata=_meta(QUERY_TOKEN), timeout=5
    )
    assert any(item.name == "pending_commander_requests" for item in metrics.metrics)
    assert len({item.sampled_at.ToNanoseconds() for item in metrics.metrics}) == 1
    # Common query surface with typed GetConfig and Watch first frame.
    applied = await common_stub.GetConfig(common.Empty(), metadata=_meta(QUERY_TOKEN), timeout=5)
    payload = config_pb.EnergyManagerRuntimeConfig()
    assert applied.applied_config.Unpack(payload)
    assert payload.service_id == SERVICE_ID
    stream = common_stub.Watch(
        common.WatchRequest(topic="service.status"), metadata=_meta(QUERY_TOKEN)
    )
    first = await stream.read()
    assert isinstance(first, common.WatchFrame)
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
    stack.bind_commander()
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
            common_stub = common_rpc.CommonServiceStub(channel)
            selected = common.WatchRequest(topic="energy_manager.device_control")
            selected.filter.Pack(
                energy_pb.DeviceControlWatchFilter(
                    scope=energy_pb.SUBSCRIPTION_SCOPE_FARM,
                    include_inputs=True,
                    include_output=True,
                    include_intermediate=True,
                )
            )
            results = common.WatchRequest(topic="energy_manager.control_execution")
            results.filter.Pack(
                energy_pb.ControlExecutionWatchFilter(farm_id=FARM_ID, device_ids=[DEVICE_ID])
            )
            observations = common_stub.Watch(selected, metadata=_meta(QUERY_TOKEN))
            executions = common_stub.Watch(results, metadata=_meta(QUERY_TOKEN))
            headers = await asyncio.wait_for(
                asyncio.gather(observations.initial_metadata(), executions.initial_metadata()),
                timeout=5,
            )
            for metadata in headers:
                assert metadata["watch-ready"] == "1"
            assert not commander.submissions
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
            for scoped, expected in (
                (
                    energy_pb.SetControlTargetRequest(device_id=DEVICE_ID),
                    grpc.StatusCode.PERMISSION_DENIED,
                ),
                (energy_pb.SetControlTargetRequest(release=True), grpc.StatusCode.INVALID_ARGUMENT),
                (
                    energy_pb.SetControlTargetRequest(device_id="", release=False),
                    grpc.StatusCode.INVALID_ARGUMENT,
                ),
                (
                    energy_pb.SetControlTargetRequest(device_id=DEVICE_ID, release=True),
                    grpc.StatusCode.INVALID_ARGUMENT,
                ),
            ):
                scoped.MergeFrom(target)
                with pytest.raises(grpc.RpcError) as unsupported:
                    await stub.SetControlTarget(scoped, metadata=_meta(CONTROL_TOKEN), timeout=3)
                assert unsupported.value.code() == expected
                assert not commander.submissions
            ack = await stub.SetControlTarget(target, metadata=_meta(CONTROL_TOKEN), timeout=3)
            assert ack.request_id == target.request_id and ack.HasField("processed_at")
            replay = await stub.SetControlTarget(target, metadata=_meta(CONTROL_TOKEN), timeout=3)
            assert replay == ack
            conflict = energy_pb.SetControlTargetRequest()
            conflict.CopyFrom(target)
            conflict.target.p_agc_kw = 900.0
            with pytest.raises(grpc.RpcError) as reused:
                await stub.SetControlTarget(conflict, metadata=_meta(CONTROL_TOKEN), timeout=3)
            assert reused.value.code() == grpc.StatusCode.ALREADY_EXISTS
            assert ack.accepted and ack.target_valid and ack.accepted_target == target.target
            await asyncio.wait_for(commander.submitted.wait(), timeout=8)
            batch = commander.submissions[0]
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
            assert abs(command.value.double_value / 1000 - target.target.p_agc_kw) <= 0.5
            # 用实际运行时帧关联原分配、下发和查询，不能用当前周期代替。
            async with asyncio.timeout(6):
                receipt = energy_pb.CommandExecutionUpdate()
                first = await executions.read()
                assert isinstance(first, common.WatchFrame)
                assert first.data.Unpack(receipt)
                assert receipt.progress == energy_pb.COMMAND_PROGRESS_ACCEPTED
                assert receipt.request_id == batch.request_id and receipt.cycle_id
                assert receipt.dispatch_config_hash == first.config_hash and first.config_hash
                (accepted_item,) = receipt.items
                assert accepted_item.command_id == f"{batch.request_id}-0"
                assert accepted_item.channel == energy_pb.CONTROL_CHANNEL_P
                assert accepted_item.device_id == DEVICE_ID
                observed_input = None
                while True:
                    frame = await observations.read()
                    assert isinstance(frame, common.WatchFrame)
                    record = energy_pb.EnergyControlObservation()
                    assert frame.data.Unpack(record)
                    if record.HasField("calculation"):
                        calc = record.calculation
                        assert calc.cycle_id and calc.config_hash == receipt.dispatch_config_hash
                        inputs = {v.name: v.sample for v in calc.inputs}
                        if inputs["selected_target"].value.double_value == 800.0:
                            assert calc.valid and calc.channel == energy_pb.CONTROL_CHANNEL_P
                            assert inputs["p_meas"].value.double_value == 500.0
                            intermediate = {v.name: v.sample for v in calc.intermediate_values}
                            for name in ("reference", "deadband_target"):
                                sample = intermediate[name]
                                assert sample.valid and sample.unit == "kW"
                                assert sample.value.double_value == 800.0
                            assert calc.HasField("p_ctrl_kw") and not calc.HasField("q_ctrl_kvar")
                            observed_input = calc
                        continue
                    allocation = record.allocation
                    if allocation.cycle_id == receipt.cycle_id:
                        assert observed_input is not None
                        assert allocation.channel == observed_input.channel
                        # 重复源样本不重复积分，分配必须取本槽设备状态。
                        assert allocation.state_revision >= observed_input.state_revision
                        assert allocation.requested_total == observed_input.p_ctrl_kw
                        assert allocation.config_hash == receipt.dispatch_config_hash
                        (setting,) = allocation.allocations
                        assert setting.device_id == DEVICE_ID
                        assert setting.p_set_kw == command.value.double_value / 1000
                        break
                follow_up = energy_pb.CommandExecutionUpdate()
                while True:
                    follow_frame = await executions.read()
                    assert isinstance(follow_frame, common.WatchFrame)
                    assert follow_frame.data.Unpack(follow_up)
                    if follow_up.request_id == batch.request_id:
                        break
                    assert follow_up.request_id in {b.request_id for b in commander.submissions}
                assert follow_up.cycle_id == receipt.cycle_id
                assert follow_up.dispatch_config_hash == receipt.dispatch_config_hash
                (pending_item,) = follow_up.items
                assert pending_item.command_id == accepted_item.command_id
                assert pending_item.progress == energy_pb.COMMAND_PROGRESS_PENDING
                assert not pending_item.io_settled
            observations.cancel()
            executions.cancel()
            # 执行中允许下一控制槽独立下发，旧目标到期后不再发送。
            async with asyncio.timeout(7):
                while datetime.now(UTC) < target.expires_at.ToDatetime(tzinfo=UTC):
                    await asyncio.sleep(0.05)
            prior = tuple(commander.submissions)
            assert len(prior) >= 2
            assert len({b.request_id for b in prior}) == len(prior)
            assert all(len(b.commands) == 1 and b.commands[0].value == command.value for b in prior)
            queried = {commander.queries.get_nowait() for _ in range(commander.queries.qsize())}
            assert batch.request_id in queried
            assert queried <= {b.request_id for b in prior}
            commander.submitted.clear()
            fresh = energy_pb.SetControlTargetRequest()
            fresh.CopyFrom(target)
            fresh.request_id = "fresh-target"
            fresh.target.p_agc_kw = 900.0
            now = datetime.now(UTC)
            fresh.target_timestamp.FromDatetime(now)
            fresh.expires_at.FromDatetime(now + timedelta(seconds=5))
            updated = await stub.SetControlTarget(fresh, metadata=_meta(CONTROL_TOKEN), timeout=3)
            assert updated.accepted
            await asyncio.wait_for(commander.submitted.wait(), 6)
            replacement = commander.submissions[len(prior)]
            assert replacement.request_id not in {b.request_id for b in prior}
            assert len(replacement.commands) == 1
            assert abs(replacement.commands[0].value.double_value / 1000 - 900.0) <= 0.5
    finally:
        await _stop_serve(stack)
        await stack.stop_config()
        await stack.stop_commander()
        await stack.redis.stop()

    # 服务关闭必须排空普通周期记录，未决结果不能伪造成成功。
    with contextlib.closing(sqlite3.connect(env_tokens / "data" / "trials.sqlite3")) as history:
        rows = history.execute(
            """SELECT request_id,device_id,decision,feedback FROM em_cycle
               WHERE trial_id IS NULL AND request_id IS NOT NULL"""
        ).fetchall()
        archived = {key for key, device, _, _ in rows if device == DEVICE_ID}
        assert {batch.request_id, replacement.request_id} <= archived
        assert all(json.loads(decision)["axis"] == "p" for _, _, decision, _ in rows)
        assert all(not feedback or json.loads(feedback)["pending"] for *_, feedback in rows)


@pytest.mark.asyncio
async def test_dependency_outage_is_visible_and_shutdown_converges(
    env_tokens: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """依赖故障可见、恢复重核验，退出时任务与连接正确收敛。"""
    stack = _Stack()
    stack.bind_commander()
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


def test_published_optimizer_and_pfr_match_runtime(tmp_path: Path) -> None:
    """从真实配置快照派生边界输入，同时核对发布拒绝和运行时解析结果。"""
    from configuration_service.infrastructure.persistence.energy_runtime import (
        _allocation_options,
        _pfr_options,
    )
    from core.application.runtime_config_model import ConfigSource
    from energy_manager.domain.services.optimization import Objective
    from energy_manager.domain.services.pfr_target_constraints import PfrRateLimits
    from energy_manager.domain.services.power_allocation import WeightBasis
    from energy_manager.infrastructure.config.runtime_config import prepare_runtime

    database = _seeded_database(tmp_path, bind_port=1, redis_port=1, cmd_port=1)
    response = ConfigurationReader(database).get_runtime_config(
        config.SERVICE_ENERGY_MANAGER, SERVICE_ID
    )
    dto = response.energy_manager
    source = ConfigSource(config_hash="a" * 64, config=response)
    policy = next(
        p for p in dto.allocation_policies if p.direction == config_pb.ENERGY_DIRECTION_UP
    )
    policy.strategy = config_pb.ENERGY_ALLOCATION_OPTIMIZATION
    policy.ClearField("equal_mode")
    policy.weight_mode = "mixed"
    policy.weight_components.add(basis=config_pb.ENERGY_WEIGHT_RATED, coefficient=0.6)
    policy.weight_components.add(basis=config_pb.ENERGY_WEIGHT_HEADROOM, coefficient=0.4)
    opt = policy.optimization
    opt.time_budget_s = 0.1
    opt.iteration_limit = 100
    lp, qp = config_pb.ENERGY_OPT_SOLVER_LP, config_pb.ENERGY_OPT_SOLVER_QP

    def reject_policy() -> None:
        with pytest.raises(ValueError):
            _allocation_options(policy)
        with pytest.raises(ValueError):
            prepare_runtime(source)

    for objective, solver, expected in (
        (config_pb.ENERGY_OPT_MIN_ABSOLUTE_ADJUSTMENT, lp, Objective.MIN_ABSOLUTE_ADJUSTMENT),
        (config_pb.ENERGY_OPT_MIN_SQUARED_ADJUSTMENT, qp, Objective.MIN_SQUARED_ADJUSTMENT),
        (config_pb.ENERGY_OPT_BALANCED_LOADING, qp, Objective.BALANCED_LOADING),
    ):
        opt.objective, opt.solver = objective, solver
        if expected is Objective.BALANCED_LOADING:
            opt.target_loading_ratio = 0.75
        _allocation_options(policy)
        runtime = prepare_runtime(source)
        settings = runtime.allocation[(runtime.control_options[0].mode, "p", "up")]
        assert settings.strategy is expected
        assert settings.mixed_weights == {WeightBasis.RATED: 0.6, WeightBasis.HEADROOM: 0.4}
        assert settings.iteration_limit == 100 and settings.time_budget_s == 0.1
        assert settings.eta == (0.75 if expected is Objective.BALANCED_LOADING else None)
        opt.solver = lp if solver == qp else qp
        reject_policy()
        opt.solver = solver
        opt.objective_weights.append(1)
        reject_policy()
        opt.ClearField("objective_weights")
    policy.weight_components[1].coefficient = 0.3
    reject_policy()
    policy.weight_components[1].coefficient = 0.4

    mode = dto.control_modes[0]
    mode.mode = energy_pb.CONTROL_MODE_PFR
    for direction in dto.allocation_policies:
        direction.control_mode = mode.mode
    mode.pfr_target_bias.kind = config_pb.ENERGY_PFR_BIAS_ADD
    mode.pfr_target_bias.value = -2
    limits = mode.pfr_target_rate_limit
    limits.min_sample_interval_s = 1
    limits.up_1m_kw, limits.down_1m_kw = 100, 90
    limits.up_10m_kw, limits.down_10m_kw = 300, 280
    _pfr_options(mode)
    controller = prepare_runtime(source).control_options[0]
    assert controller.pfr_bias is not None and controller.pfr_bias.apply(100) == 98
    assert controller.pfr_rate_limits == PfrRateLimits(100, 90, 300, 280, 1)

    def reject_mode() -> None:
        with pytest.raises(ValueError):
            _pfr_options(mode)
        with pytest.raises(ValueError):
            prepare_runtime(source)

    limits.down_10m_kw = -1
    reject_mode()
    limits.down_10m_kw = 280
    limits.min_sample_interval_s = 0
    reject_mode()
    limits.min_sample_interval_s = 1
    mode.pfr_target_bias.kind = config_pb.ENERGY_PFR_BIAS_NONE
    reject_mode()


@pytest.mark.asyncio
@pytest.mark.parametrize("lost_receipt", [False, True])
async def test_unknown_batch_survives_restart_until_complete_settlement(
    tmp_path: Path, lost_receipt: bool
) -> None:
    """双通道共用一台设备，重启后只查询原批次，缺项或结果矛盾不得解锁。"""
    stack = _Stack()
    stack.bind_commander()
    server = stack.commander
    server.install_device()
    server.points[DEVICE_ID].append(
        common.PointMetadata(point_id="q", writable=True, unit="kvar", revision="revision-1")
    )
    server.drop_receipt = lost_receipt
    bindings = (
        CommandBinding(DEVICE_ID, "p", "commander-point-p", "revision-1", "kW"),
        CommandBinding(DEVICE_ID, "q", "q", "revision-1", "kvar"),
    )
    now = datetime.now(UTC).timestamp()
    joint = JointCandidate(
        config_hash="a" * 64,
        state_revision=1,
        p_cycle_id="p1",
        q_cycle_id="q1",
        expires_at=now + 60,
        setpoints=(JointSetpoint(DEVICE_ID, 800.0, 0.0, 800.0, 0.0),),
    )

    def new_client() -> CommanderClient:
        return CommanderClient(
            f"127.0.0.1:{stack._commander_port}",
            token=COMMANDER_TOKEN,
            timeout_s=3,
            journal_path=tmp_path / "pending.sqlite3",
        )

    client = new_client()
    await stack.start_commander()
    try:
        await client.open()
        server.devices[DEVICE_ID].availability = "BLOCKED"
        await client.verify(bindings)
        for status in ("DISABLED", ""):
            server.devices[DEVICE_ID].availability = status
            with pytest.raises(CommanderAdapterError, match="availability"):
                await client.verify(bindings)
            assert not client.unresolved and not server.submissions
        server.devices[DEVICE_ID].availability = "CONFIGURED"
        if lost_receipt:
            with pytest.raises(grpc.RpcError) as dropped:
                await client.submit(joint, bindings, now_utc=now, request_id="original")
            assert dropped.value.code() == grpc.StatusCode.UNAVAILABLE
        else:
            receipt = await client.submit(joint, bindings, now_utc=now, request_id="original")
            assert receipt.accepted and not receipt.io_settled
        (batch,) = server.submissions
        assert batch.request_id == "original" and len(batch.commands) == 2
        result = cmd.GetRequestResultResponse(
            request_id="original", state="UNKNOWN", io_settled=False
        )
        server.result = result
        for i, item in enumerate(batch.commands):
            result.commands.add(
                command_id=f"original-{i}",
                device_id=item.device_id,
                point_id=item.point_id,
                state="UNKNOWN",
                outcome="UNKNOWN",
                io_settled=True,
            )

        async def check_pending() -> None:
            ((tracked, _),) = await client.poll_unresolved()
            assert await asyncio.wait_for(server.queries.get(), timeout=3) == "original"
            assert tracked.request_id == "original" and tracked.cycle_ids == ("p1", "q1")
            assert tracked.dispatch_config_hash == joint.config_hash
            assert tracked.cycle_for("p") == "p1" and tracked.cycle_for("q") == "q1"
            packet = energy_pb.CommandExecutionUpdate(
                request_id=tracked.request_id, dispatch_config_hash=tracked.dispatch_config_hash
            )
            for channel, command_id in zip(
                (energy_pb.CONTROL_CHANNEL_P, energy_pb.CONTROL_CHANNEL_Q),
                tracked.command_ids,
                strict=True,
            ):
                packet.items.add(command_id=command_id, channel=channel, device_id=DEVICE_ID)
            active, reactive = _execution_frames(tracked, packet)
            assert active.cycle_id == "p1" and reactive.cycle_id == "q1"
            assert list(active.items) == [packet.items[0]]
            assert list(reactive.items) == [packet.items[1]]
            assert active.request_id == reactive.request_id == "original"
            assert active.dispatch_config_hash == reactive.dispatch_config_hash == joint.config_hash
            packet.ClearField("items")
            packet.progress = energy_pb.COMMAND_PROGRESS_FAILED
            rejected = _execution_frames(tracked, packet)
            assert [frame.cycle_id for frame in rejected] == ["p1", "q1"]
            assert all(not frame.items for frame in rejected)
            assert tracked.progress == result.state and not tracked.io_settled
            assert client.unresolved == {"original"}
            assert client.unresolved_count == 1
            with pytest.raises(CommanderAdapterError, match="unresolved"):
                await client.submit(
                    joint, bindings, now_utc=datetime.now(UTC).timestamp(), request_id="other"
                )
            assert len(server.submissions) == 1

        async def reject_incomplete() -> None:
            with pytest.raises(CommanderAdapterError, match="batch identity mismatch"):
                await client.poll_unresolved()
            assert server.queries.get_nowait() == "original"
            assert client.unresolved == {"original"} and len(server.submissions) == 1

        if not lost_receipt:
            result.commands[1].command_id = "unexpected"
            await reject_incomplete()
            result.commands[1].command_id = "original-1"
        await check_pending()
        await client.close()
        client = new_client()
        await client.open()
        result.commands[0].io_settled = False
        await check_pending()
        assert client.isolated_devices is None
        result.commands[0].io_settled = True
        await check_pending()
        result.io_settled = True
        for completed in result.commands:
            completed.state = "SUCCEEDED"
            completed.outcome = "CONFIRMED_SUCCESS"
        result.state = "SUCCEEDED"
        second = result.commands.pop()
        await reject_incomplete()
        result.commands.append(second)
        second = result.commands[1]
        second.io_settled = False
        await check_pending()
        second.io_settled = True
        result.io_settled = False
        await check_pending()
        result.io_settled = True
        result.state = "UNKNOWN"
        await check_pending()
        result.state = "SUCCEEDED"
        second.point_id = result.commands[0].point_id
        await reject_incomplete()
        second.point_id = "q"
        second.command_id = "original-0"
        await reject_incomplete()
        second.command_id = "foreign"
        await reject_incomplete()
        second.command_id = "original-1"
        second.state = "FAILED"
        second.outcome = "CONFIRMED_FAILURE"
        await check_pending()
        if lost_receipt:
            second.state = "SUCCEEDED"
            second.outcome = "CONFIRMED_SUCCESS"
        else:
            result.state = "PARTIAL"
        ((tracked, _),) = await client.poll_unresolved()
        assert tracked.io_settled and tracked.progress == result.state
        assert not client.unresolved and len(server.submissions) == 1
        await client.close()
        client = new_client()
        await client.open()
        assert not client.unresolved and await client.poll_unresolved() == ()
    finally:
        await client.close()
        await stack.stop_commander()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("state", "outcome", "aggregate"),
    [
        ("FAILED", "CONFIRMED_FAILURE", "FAILED"),
        ("EXPIRED", "NOT_SENT", "NOT_SENT"),
    ],
)
async def test_unconfirmed_pending_request_keeps_fence_until_verified(
    tmp_path: Path, state: str, outcome: str, aggregate: str
) -> None:
    """丢失回执时保留请求，核验后恢复。"""
    path = tmp_path / "pending.sqlite3"
    init = CommanderClient("127.0.0.1:1", token=COMMANDER_TOKEN, timeout_s=1, journal_path=path)
    await init.open()
    await init.close()
    with contextlib.closing(sqlite3.connect(path)) as db, db:
        db.execute(
            "INSERT INTO pending(request_id,cycle_ids,command_devices,"
            "accepted,progress,point_ids,command_ids) VALUES(?,?,?,?,?,?,?)",
            ("unconfirmed", '["cycle"]', json.dumps([DEVICE_ID]), 1, "UNKNOWN", '["p"]', '["old"]'),
        )
    stack = _Stack()
    stack.bind_commander()
    server = stack.commander
    server.submissions.append(cmd.SubmitCommandsRequest(request_id="unconfirmed"))
    result = cmd.GetRequestResultResponse(request_id="unconfirmed", state="UNKNOWN")
    item = result.commands.add(
        command_id="old", device_id=DEVICE_ID, point_id="p", state="UNKNOWN", outcome="UNKNOWN"
    )
    server.result = result
    await stack.start_commander()
    try:
        for restart in (False, True):
            client = CommanderClient(
                f"127.0.0.1:{stack._commander_port}",
                token=COMMANDER_TOKEN,
                timeout_s=3,
                journal_path=path,
            )
            try:
                await client.open()
                assert client.unresolved == {"unconfirmed"}
                if not restart:
                    ((tracked, _),) = await client.poll_unresolved()
                    assert tracked.accepted and not tracked.io_settled
                    assert tracked.dispatch_config_hash == ""
                    continue
                result.state = aggregate
                result.io_settled = True
                item.state, item.outcome, item.io_settled = state, outcome, True
                item.point_id = "q"
                with pytest.raises(CommanderAdapterError, match="batch identity mismatch"):
                    await client.poll_unresolved()
                assert client.unresolved == {"unconfirmed"}
                item.point_id = "p"
                ((tracked, _),) = await client.poll_unresolved()
                assert tracked.io_settled and tracked.progress == aggregate
                assert not client.unresolved and len(server.submissions) == 1
            finally:
                await client.close()
    finally:
        await stack.stop_commander()


async def _submit_in_child(port: int, path: Path) -> None:
    """在独立进程中提交，父进程在服务端已收到请求、客户端尚未收到回执时终止它。"""
    client = CommanderClient(
        f"127.0.0.1:{port}", token=COMMANDER_TOKEN, timeout_s=30, journal_path=path
    )
    await client.open()
    now = datetime.now(UTC).timestamp()
    joint = JointCandidate(
        "a" * 64, 1, "cycle", None, now + 60, (JointSetpoint(DEVICE_ID, 800, None, 800, 0),)
    )
    binding = CommandBinding(DEVICE_ID, "p", "commander-point-p", "revision-1", "kW")
    await client.submit(joint, (binding,), now_utc=now, request_id="crash")


@pytest.mark.asyncio
async def test_process_death_before_receipt(tmp_path: Path) -> None:
    stack = _Stack()
    stack.bind_commander()
    server = stack.commander
    server.install_device()
    server.receipt_gate = asyncio.Event()
    path = tmp_path / "request.sqlite3"
    client = CommanderClient(
        f"127.0.0.1:{stack._commander_port}", token=COMMANDER_TOKEN, timeout_s=3, journal_path=path
    )
    await stack.start_commander()
    try:
        child = await asyncio.create_subprocess_exec(
            sys.executable,
            "-c",
            "import sys,asyncio,pathlib; sys.path.insert(0,'src'); "
            "from tests.energy_manager.test_runtime_service import _submit_in_child; "
            "asyncio.run(_submit_in_child(int(sys.argv[1]),pathlib.Path(sys.argv[2])))",
            str(stack._commander_port),
            str(path),
            cwd=ROOT,
        )
        try:
            await asyncio.wait_for(server.submitted.wait(), timeout=15)
            assert child.returncode is None
        finally:
            if child.returncode is None:
                child.kill()
            await asyncio.wait_for(child.wait(), timeout=5)
        assert child.returncode != 0
        server.receipt_gate.set()
        await client.open()
        assert client.unresolved == {"crash"}
        result = cmd.GetRequestResultResponse(
            request_id="crash", state="SUCCEEDED", io_settled=True
        )
        command = result.commands.add(
            command_id="crash-0",
            device_id=DEVICE_ID,
            point_id="other",
            state="SUCCEEDED",
            outcome="CONFIRMED_SUCCESS",
            io_settled=True,
        )
        server.result = result
        with pytest.raises(CommanderAdapterError, match="batch identity"):
            await client.poll_unresolved()
        assert client.unresolved == {"crash"}
        command.point_id = "commander-point-p"
        result.state = command.state = command.outcome = "UNKNOWN"
        command.io_settled = False
        ((pending, _),) = await client.poll_unresolved()
        assert not pending.io_settled and pending.cycle_ids == ("cycle",)
        await client.close()
        await client.open()
        command.io_settled = True
        command.command_id = "foreign"
        with pytest.raises(CommanderAdapterError, match="batch identity"):
            await client.poll_unresolved()
        command.command_id = "crash-0"
        ((settled, _),) = await client.poll_unresolved()
        assert settled.io_settled and settled.progress == "UNKNOWN" and not client.unresolved
        assert len(server.submissions) == 1
        await client.close()
        await client.open()
        assert not client.unresolved
    finally:
        server.receipt_gate.set()
        await client.close()
        await stack.stop_commander()


@pytest.mark.asyncio
async def test_corrupt_journal_restore_is_atomic(tmp_path: Path) -> None:
    path = tmp_path / "pending.sqlite3"
    client = CommanderClient("127.0.0.1:1", token=COMMANDER_TOKEN, timeout_s=1, journal_path=path)
    await client.open()
    await client.close()
    with contextlib.closing(sqlite3.connect(path)) as db, db:
        for ident, devices in (("good", '["d"]'), ("bad", '"d"')):
            db.execute(
                "INSERT INTO pending(request_id,cycle_ids,command_devices,"
                "accepted,progress,"
                "point_ids,command_ids) VALUES(?,?,?,?,?,?,?)",
                (ident, '["cycle"]', devices, 0, "UNKNOWN", '["p"]', "[]"),
            )
    with pytest.raises(CommanderAdapterError, match="failed to restore"):
        await client.open()
    assert not client.unresolved
    with contextlib.closing(sqlite3.connect(path)) as db, db:
        assert db.execute("SELECT COUNT(*) FROM pending").fetchone()[0] == 2
        db.execute("UPDATE pending SET command_devices=? WHERE request_id='bad'", ('["d"]',))
    await client.open()
    try:
        assert client.unresolved == {"good", "bad"}
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_query_cannot_overtake_command_receipt(tmp_path: Path) -> None:
    stack = _Stack()
    stack.bind_commander()
    server = stack.commander
    server.install_device()
    server.receipt_gate = asyncio.Event()
    client = CommanderClient(
        f"127.0.0.1:{stack._commander_port}",
        token=COMMANDER_TOKEN,
        timeout_s=5,
        journal_path=tmp_path / "requests.sqlite3",
    )
    await stack.start_commander()
    try:
        await client.open()
        now = datetime.now(UTC).timestamp()
        joint = JointCandidate(
            "a" * 64, 1, "cycle", None, now + 60, (JointSetpoint(DEVICE_ID, 800, None, 800, 0),)
        )
        binding = CommandBinding(DEVICE_ID, "p", "commander-point-p", "revision-1", "kW")
        with pytest.raises(CommanderAdapterError, match="duplicate Commander command target"):
            await client.submit(
                replace(joint, setpoints=joint.setpoints * 2), (binding,), now_utc=now
            )
        assert not server.submissions
        from energy_manager.application.dto.commander import SubmissionTrace, submission_trace
        from energy_manager.application.services.control_engine import CandidateSupersededError

        def reject_stale(candidate: JointCandidate, checked_at: float) -> None:
            assert candidate == joint and checked_at >= now
            raise CandidateSupersededError("renewed")

        trace = SubmissionTrace()
        token = submission_trace.set(trace)
        client.validate_submission = reject_stale
        try:
            with pytest.raises(CandidateSupersededError):
                await client.submit(joint, (binding,), now_utc=now, request_id="stale")
            assert trace.stage == "REVALIDATE" and not trace.rpc_started
            assert not client.unresolved and not server.submissions
        finally:
            submission_trace.reset(token)
            client.validate_submission = None

        server.metadata_gate = asyncio.Event()
        with pytest.raises(TimeoutError):
            await asyncio.wait_for(client.verify((binding,)), timeout=0.05)
        trace = SubmissionTrace(deadline=asyncio.get_running_loop().time() - 0.01)
        token = submission_trace.set(trace)
        try:
            with pytest.raises(CommanderAdapterError, match="expired"):
                await client.submit(joint, (binding,), now_utc=now, request_id="expired")
            assert not trace.rpc_started and not client.unresolved and not server.submissions
        finally:
            server.metadata_gate.set()
            submission_trace.reset(token)
        server.deny_before_admission = True
        denied = await client.submit(joint, (binding,), now_utc=now, request_id="denied")
        assert not denied.accepted and not client.unresolved
        server.deny_before_admission = False
        async with asyncio.TaskGroup() as jobs:
            sent = jobs.create_task(
                client.submit(joint, (binding,), now_utc=now, request_id="race")
            )
            await asyncio.wait_for(server.submitted.wait(), timeout=3)
            server.result = cmd.GetRequestResultResponse(
                request_id="race", state="SUCCEEDED", io_settled=True
            )
            server.result.commands.add(
                command_id="race-0",
                device_id=DEVICE_ID,
                point_id="commander-point-p",
                state="SUCCEEDED",
                outcome="CONFIRMED_SUCCESS",
                io_settled=True,
            )
            query = jobs.create_task(client.poll_unresolved())
            with pytest.raises(TimeoutError):
                await asyncio.wait_for(server.queries.get(), timeout=0.15)
            server.receipt_gate.set()
        assert sent.result().accepted
        ((result, _),) = query.result()
        assert result.io_settled and result.accepted and not client.unresolved
        assert len(server.submissions) == 1
    finally:
        server.receipt_gate.set()
        await client.close()
        await stack.stop_commander()


@pytest.mark.asyncio
async def test_reload_preserves_active_generation_across_rejected_candidates(
    env_tokens: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    stack = _Stack()
    stack.bind_commander()
    database = _seeded_database(
        env_tokens,
        bind_port=stack.em_port,
        redis_port=stack.redis.port,
        cmd_port=stack._commander_port,
    )
    async with contextlib.AsyncExitStack() as cleanup:
        await stack.redis.start()
        cleanup.push_async_callback(stack.redis.stop)
        await stack.start_commander()
        cleanup.push_async_callback(stack.stop_commander)
        await stack.start_config(database)
        cleanup.push_async_callback(stack.stop_config)
        await _run_serve(monkeypatch, stack)
        cleanup.push_async_callback(_stop_serve, stack)
        assert await _wait_serving(stack)
        channel = await cleanup.enter_async_context(stack.channel())
        stub = common_rpc.CommonServiceStub(channel)

        async def active() -> common.GetConfigResponse:
            return await stub.GetConfig(common.Empty(), metadata=_meta(QUERY_TOKEN), timeout=5)

        async def reload_and_check(label: str, expected: int, digest: str) -> None:
            reply = await stub.ReloadConfig(
                common.ReloadConfigRequest(request_id=label),
                metadata=_meta(CONFIG_TOKEN),
                timeout=15,
            )
            assert reply.result == expected, reply
            status = await stub.GetServiceStatus(
                common.Empty(), metadata=_meta(QUERY_TOKEN), timeout=5
            )
            assert reply.config_hash == digest == status.config_hash == (await active()).config_hash

        old = await active()
        await reload_and_check("same", common.RELOAD_UNCHANGED, old.config_hash)
        with contextlib.closing(sqlite3.connect(database)) as db:
            with db:
                db.execute(
                    "UPDATE inst_sink SET description='unrelated-change' WHERE id='ems_redis'"
                )
            observed = ConfigurationReader(database).get_runtime_config(
                config.SERVICE_ENERGY_MANAGER, SERVICE_ID
            )
            assert observed.config_hash != old.config_hash
            await reload_and_check("global", common.RELOAD_APPLIED, observed.config_hash)
            assert (await active()).applied_config == old.applied_config
            with db:
                db.execute(
                    "UPDATE serv_energy_manager SET port=? WHERE id=?", (_free_port(), SERVICE_ID)
                )
            await reload_and_check("port", common.RELOAD_RESTART_REQUIRED, observed.config_hash)
            with db:
                db.execute(
                    "UPDATE serv_energy_manager_mode SET options=X'FF' WHERE service_id=?",
                    (SERVICE_ID,),
                )
            await reload_and_check("invalid", common.RELOAD_FAILED, observed.config_hash)
        assert (await active()).applied_config == old.applied_config
        assert not stack.commander.submissions


@pytest.mark.asyncio
async def test_declared_watch_farm_snapshot_is_filtered_and_scoped(env_tokens, monkeypatch) -> None:
    """核实扩展 Topic 清单、真实场站快照、跨场站拒绝与零控制提交。"""
    stack = _Stack()
    stack.bind_commander()
    database = _seeded_database(
        env_tokens,
        bind_port=stack.em_port,
        redis_port=stack.redis.port,
        cmd_port=stack._commander_port,
    )
    stack.commander.install_device()
    try:
        await stack.redis.start()
        await stack.start_commander()
        await stack.start_config(database)
        await _run_serve(monkeypatch, stack)
        assert await _wait_serving(stack)
        assert await _wait_health(stack, "READY", timeout=6) == "READY"
        async with stack.channel() as channel:
            stub = common_rpc.CommonServiceStub(channel)
            options: dict[str, Any] = {"metadata": _meta(QUERY_TOKEN), "timeout": 8}
            caps = await stub.GetCapabilities(common.Empty(), **options)
            assert {"GetTrial", "ListTrialRounds"} <= set(caps.rpc_names)
            assert {"StartTrial", "AbortTrial"}.isdisjoint(caps.rpc_names)
            history = energy_rpc.EnergyManagerServiceStub(channel)
            page = energy_pb.TrialPageRequest(farm_id=FARM_ID, page_size=10)
            empty = await history.ListTrialRounds(page, **options)
            assert not empty.trials and not empty.rounds
            with pytest.raises(grpc.aio.AioRpcError) as unknown:
                await history.GetTrial(
                    energy_pb.TrialLookup(farm_id=FARM_ID, trial_id="missing"), **options
                )
            assert unknown.value.code() == grpc.StatusCode.NOT_FOUND
            page.farm_id = "other-farm"
            with pytest.raises(grpc.aio.AioRpcError) as forbidden:
                await history.ListTrialRounds(page, **options)
            assert forbidden.value.code() == grpc.StatusCode.PERMISSION_DENIED
            assert {f for f in caps.features if f.startswith("watch:")} == {
                "watch:service.status",
                "watch:energy_manager.farm_statistics",
                "watch:energy_manager.device_control",
                "watch:energy_manager.control_execution",
            }
            active = await stub.GetConfig(common.Empty(), **options)
            request = common.WatchRequest(topic="energy_manager.farm_statistics")
            request.filter.Pack(energy_pb.FarmStatisticsWatchFilter(farm_id="other-farm"))
            with pytest.raises(grpc.aio.AioRpcError) as denied:
                await stub.Watch(request, **options).read()
            assert denied.value.code() == grpc.StatusCode.PERMISSION_DENIED
            request.filter.Pack(
                energy_pb.FarmStatisticsWatchFilter(farm_id=FARM_ID, fields=["p_meas"])
            )
            stream = stub.Watch(request, **options)
            try:
                async with asyncio.timeout(7):
                    while True:
                        frame = await stream.read()
                        assert isinstance(frame, common.WatchFrame)
                        snapshot = energy_pb.FarmStatistics()
                        assert frame.data.Unpack(snapshot)
                        assert snapshot.config_hash == frame.config_hash == active.config_hash
                        assert snapshot.farm_id == FARM_ID and snapshot.HasField("sampled_at")
                        if snapshot.statistics:
                            break
                (entry,) = snapshot.statistics
                assert entry.name == "p_meas" and entry.sample.unit == "kW"
                assert entry.sample.valid and entry.sample.quality == energy_pb.DATA_QUALITY_GOOD
                assert entry.sample.value.double_value == 500.0
                assert entry.sample.HasField("source_timestamp")
                assert not stack.commander.submissions
            finally:
                stream.cancel()
    finally:
        await _stop_serve(stack)
        await stack.stop_config()
        await stack.stop_commander()
        await stack.redis.stop()


@pytest.mark.asyncio
@pytest.mark.parametrize("confirmed", [True, False])
async def test_device_override_and_release_wait_for_feedback_across_restart(
    tmp_path: Path, confirmed: bool
) -> None:
    from energy_manager.infrastructure.adapters.outbound.manual import ManualRequest

    stack = _Stack()
    stack.bind_commander()
    server = stack.commander
    server.install_device()
    binding = CommandBinding(DEVICE_ID, "p", "commander-point-p", "revision-1", "kW")

    def connect() -> CommanderClient:
        return CommanderClient(
            f"127.0.0.1:{stack._commander_port}",
            token=COMMANDER_TOKEN,
            timeout_s=3,
            journal_path=tmp_path / "manual.db",
        )

    client = connect()
    await stack.start_commander()
    try:
        await client.open()
        for release in (False, True):
            key = "release" if release else "limit"
            value = 0.0 if release else 800.0
            now = datetime.now(UTC).timestamp()
            joint = JointCandidate(
                "revision-1",
                1,
                key,
                None,
                now + 30,
                (JointSetpoint(DEVICE_ID, value, None, 800.0, 0.0),),
            )
            item = ManualRequest(
                DEVICE_ID,
                "p",
                key,
                release,
                value,
                now,
                now + 30,
                key,
                1.0,
                energy_pb.SetControlTargetResponse(
                    request_id=key, accepted=True
                ).SerializeToString(),
            )
            receipt = await client.submit(
                joint, (binding,), now_utc=now, request_id=key, manual=item, recheck=lambda: None
            )
            assert receipt.accepted
            (command,) = server.submissions[-1].commands
            assert command.operation_id == key and command.value.double_value == value * 1000
            result = cmd.GetRequestResultResponse(
                request_id=key, state="SUCCEEDED", io_settled=True
            )
            child = result.commands.add(
                command_id=key + "-0",
                device_id=DEVICE_ID,
                point_id=binding.point_id,
                state="SUCCEEDED",
                outcome="CONFIRMED_SUCCESS",
                io_settled=True,
            )
            child.dispatched_at.FromDatetime(datetime.now(UTC))
            child.updated_at.CopyFrom(child.dispatched_at)
            server.result = result
            await client.poll_unresolved()
            assert client.unresolved == {key}
            if release:
                await client.close()
                client = connect()
                await client.open()
                assert client.unresolved == {key}
            assert client.manual.holds(now, "revision-1") == {
                (DEVICE_ID, "p"): None,
                (DEVICE_ID, "q"): None,
            }
            client.manual.observe = lambda operation, device, revision, pair=(now, value * 1000): (
                pair
            )
            await client.poll_unresolved()
            assert client.unresolved == {key}
            sample_value = value * 1000 + (50 if release and not confirmed else 0)
            observed_at = datetime.now(UTC).timestamp()
            client.manual.observe = lambda operation, device, revision, pair=(
                observed_at,
                sample_value,
            ): pair
            await client.poll_unresolved()
            if release and not confirmed:
                assert client.unresolved == {key}
                from unittest.mock import patch

                with patch(
                    "energy_manager.infrastructure.adapters.outbound.manual.time.time",
                    return_value=now + 31,
                ):
                    await client.poll_unresolved()
            assert not client.unresolved
            holds = client.manual.holds(now, "revision-1")
            if not release:
                assert holds == {(DEVICE_ID, "p"): 800.0}
                assert client.manual.holds(now + 31, "revision-1") == {(DEVICE_ID, "p"): None}
                assert client.manual.blocks_automatic("p")
                assert not client.manual.blocks_automatic("q")
                assert client.manual.replay(key, key) == item.receipt
                with pytest.raises(FileExistsError):
                    client.manual.replay(key, "other")
                await client.close()
                client = connect()
                await client.open()
                assert client.manual.holds(now, "revision-1") == {
                    (DEVICE_ID, "p"): None,
                    (DEVICE_ID, "q"): None,
                }
            elif confirmed:
                assert holds == {}
                assert not client.manual.blocks_automatic("p")
            else:
                assert holds == {(DEVICE_ID, "p"): None, (DEVICE_ID, "q"): None}
        assert len(server.submissions) == 2
    finally:
        await client.close()
        await stack.stop_commander()


@pytest.mark.asyncio
async def test_scoped_device_rpc_never_becomes_farm_target(
    env_tokens: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """真实 EM 进程路径，配置投影、Redis 与 Commander 使用受控替身。"""
    stack = _Stack()
    stack.bind_commander()
    stack.commander.install_device()
    db = _seeded_database(
        env_tokens,
        bind_port=stack.em_port,
        redis_port=stack.redis.port,
        cmd_port=stack._commander_port,
    )
    original = _ConfigurationDouble.GetServiceRuntimeConfig

    async def operation_config(self, request, context):
        snapshot = await original(self, request, context)
        dto = snapshot.energy_manager
        (output,) = [b for b in dto.point_bindings if b.commander_point_id]
        output.business_point_id = "manual-output"
        device = dto.device_bindings[0]
        device.command_p.command_lower = 0
        device.command_p.command_upper = 2000
        device.command_p.release_setpoint = 0

        def add(kind, ident):
            return snapshot.policies.add(
                kind=kind, id=ident, enabled=True, farm_id=FARM_ID, object_id=DEVICE_ID
            )

        signal = add("signal", "output").signal_spec
        signal.device_id = DEVICE_ID
        signal.point = output.business_point_id
        signal.unit = "watt"
        state = add("signal", "state").signal_spec
        state.device_id = DEVICE_ID
        state.point = "p_meas"
        state.unit = "watt"
        state.approved_digest = "a" * 64
        state.reviewer_id = "test"
        state.reviewed_ms = 1
        state.max_skew_ms = 30000
        for b in dto.point_bindings:
            if b.device_id == DEVICE_ID and b.point_role == "p_meas":
                b.business_point_id = "p_meas"
        for action in ("limit", "release"):
            op = add("operation", action).operation_spec
            op.action = action
            op.output_role = "output"
            op.feedback_role = "state"
            op.timeout_ms = 10000
            if action == "release":
                op.value = 0
            else:
                op.minimum = 0
                op.maximum = 2000000
        return snapshot

    monkeypatch.setattr(_ConfigurationDouble, "GetServiceRuntimeConfig", operation_config)
    try:
        await stack.redis.start()
        await stack.start_commander()
        await stack.start_config(db)
        await _run_serve(monkeypatch, stack)
        assert await _wait_serving(stack)
        assert await _wait_health(stack, "READY", timeout=6) == "READY"
        async with stack.channel() as channel:
            stub = energy_rpc.EnergyManagerServiceStub(channel)
            for scope in ("SERVICE", "MODE", "DEVICE"):
                change = energy_pb.SetControlEnabledRequest(
                    request_id=scope,
                    enabled=True,
                    scope=getattr(energy_pb, "CONTROL_SCOPE_" + scope),
                )
                if scope == "MODE":
                    change.control_mode = energy_pb.CONTROL_MODE_AGC
                if scope == "DEVICE":
                    change.device_id = DEVICE_ID
                    change.channel = energy_pb.CONTROL_CHANNEL_P
                await stub.SetControlEnabled(change, metadata=_meta(CONTROL_TOKEN), timeout=3)
            for release in (False, True):
                key = "release" if release else "limit"
                request = energy_pb.SetControlTargetRequest(
                    request_id=key,
                    control_mode=energy_pb.CONTROL_MODE_AGC,
                    device_id=DEVICE_ID,
                    release=release,
                )
                if not release:
                    request.target.p_agc_kw = 800
                    initial = datetime.now(UTC)
                    request.target_timestamp.FromDatetime(initial)
                    request.expires_at.FromDatetime(initial + timedelta(seconds=4))
                    with pytest.raises(grpc.aio.AioRpcError) as denied:
                        await stub.SetControlTarget(
                            request, metadata=_meta(CONTROL_TOKEN), timeout=3
                        )
                    assert denied.value.code() == grpc.StatusCode.PERMISSION_DENIED
                    assert not stack.commander.submissions
                    toggle = energy_pb.SetControlEnabledRequest(
                        request_id="exit-auto",
                        enabled=False,
                        scope=energy_pb.CONTROL_SCOPE_MODE,
                        control_mode=energy_pb.CONTROL_MODE_AGC,
                    )
                    await stub.SetControlEnabled(toggle, metadata=_meta(CONTROL_TOKEN), timeout=3)
                async with asyncio.timeout(10):
                    while True:
                        now = datetime.now(UTC)
                        request.target_timestamp.FromDatetime(now)
                        request.expires_at.FromDatetime(now + timedelta(seconds=4))
                        try:
                            ack = await stub.SetControlTarget(
                                request, metadata=_meta(CONTROL_TOKEN), timeout=3
                            )
                            break
                        except grpc.aio.AioRpcError as exc:
                            if exc.details() not in {
                                "device is outside current control set",
                                "unavailable or unresolved command channel",
                            }:
                                raise
                            await asyncio.sleep(0.1)
                assert ack.accepted and ack.target_valid is not release
                assert ack.HasField("accepted_target") is not release
                assert (
                    await stub.SetControlTarget(request, metadata=_meta(CONTROL_TOKEN), timeout=3)
                    == ack
                )
                batch = stack.commander.submissions[-1]
                (item,) = batch.commands
                assert item.device_id == DEVICE_ID and item.operation_id == key
                assert item.value.double_value == (0 if release else 800000)
                result = cmd.GetRequestResultResponse(
                    request_id=batch.request_id, state="SUCCEEDED", io_settled=True
                )
                child = result.commands.add(
                    command_id=batch.request_id + "-0",
                    device_id=DEVICE_ID,
                    point_id=item.point_id,
                    state="SUCCEEDED",
                    outcome="CONFIRMED_SUCCESS",
                    io_settled=True,
                )
                child.dispatched_at.FromDatetime(now + timedelta(microseconds=1))
                child.updated_at.FromDatetime(datetime.now(UTC))
                monkeypatch.setitem(
                    _READINGS, "p_meas", (float(item.value.double_value) / 1000, "kW")
                )
                if not release:
                    toggle.enabled = True
                    toggle.request_id = "premature-resume"
                    with pytest.raises(grpc.aio.AioRpcError) as held:
                        await stub.SetControlEnabled(
                            toggle, metadata=_meta(CONTROL_TOKEN), timeout=3
                        )
                    assert held.value.code() == grpc.StatusCode.FAILED_PRECONDITION
                stack.commander.result = result
            assert len(stack.commander.submissions) == 2
    finally:
        await _stop_serve(stack)
        await stack.stop_config()
        await stack.stop_commander()
        await stack.redis.stop()


@pytest.mark.asyncio
async def test_mismatched_denial_survives_restart_and_not_found(tmp_path: Path) -> None:
    stack = _Stack()
    stack.bind_commander()
    server = stack.commander
    server.install_device()
    server.deny_before_admission = True
    server.wrong_proof = True
    client = CommanderClient(
        f"127.0.0.1:{stack._commander_port}",
        token=COMMANDER_TOKEN,
        timeout_s=5,
        journal_path=tmp_path / "requests.sqlite3",
    )
    await stack.start_commander()
    try:
        await client.open()
        now = datetime.now(UTC).timestamp()
        joint = JointCandidate(
            "a" * 64, 1, "cycle", None, now + 60, (JointSetpoint(DEVICE_ID, 800, None, 800, 0),)
        )
        binding = CommandBinding(DEVICE_ID, "p", "commander-point-p", "revision-1", "kW")
        with pytest.raises(grpc.RpcError) as denied:
            await client.submit(joint, (binding,), now_utc=now, request_id="uncertain")
        assert denied.value.code() == grpc.StatusCode.PERMISSION_DENIED
        await client.close()
        await client.open()
        assert client.unresolved == {"uncertain"}
        with pytest.raises(grpc.RpcError) as missing:
            await client.query("uncertain")
        assert missing.value.code() == grpc.StatusCode.NOT_FOUND
        assert client.unresolved == {"uncertain"}
        assert not server.submissions
    finally:
        await client.close()
        await stack.stop_commander()


@pytest.mark.asyncio
async def test_only_proven_unsettled_devices_are_isolated(tmp_path: Path) -> None:
    from dataclasses import replace

    stack = _Stack()
    stack.bind_commander()
    server = stack.commander
    server.install_device()
    server.devices["peer"] = cmd.Device(
        device_id="peer", revision="revision-1", availability="CONFIGURED"
    )
    server.points["peer"] = server.points[DEVICE_ID]
    bindings = tuple(
        CommandBinding(device, "p", "commander-point-p", "revision-1", "kW")
        for device in (DEVICE_ID, "peer")
    )
    now = datetime.now(UTC).timestamp()
    joint = JointCandidate(
        config_hash="a" * 64,
        state_revision=1,
        p_cycle_id="p1",
        q_cycle_id=None,
        expires_at=now + 60,
        setpoints=tuple(JointSetpoint(b.device_id, 800.0, None, 800.0, 0.0) for b in bindings),
    )
    peer = replace(joint, p_cycle_id="p2", setpoints=joint.setpoints[1:])
    client = CommanderClient(
        f"127.0.0.1:{stack._commander_port}",
        token=COMMANDER_TOKEN,
        timeout_s=3,
        journal_path=tmp_path / "pending.sqlite3",
    )
    await stack.start_commander()
    try:
        await client.open()
        await client.submit(joint, bindings, now_utc=now, request_id="first")
        assert client.isolated_devices == frozenset()
        result = cmd.GetRequestResultResponse(request_id="first", state="UNKNOWN", io_settled=False)
        server.result = result
        for i, item in enumerate(server.submissions[0].commands):
            result.commands.add(
                command_id=f"first-{i}",
                device_id=item.device_id,
                point_id=item.point_id,
                state="SUCCEEDED" if i else "UNKNOWN",
                outcome="CONFIRMED_SUCCESS" if i else "UNKNOWN",
                io_settled=bool(i),
            )
        await client.poll_unresolved()
        assert client.isolated_devices == {DEVICE_ID}
        result.commands[1].command_id = "foreign"
        with pytest.raises(CommanderAdapterError, match="identity mismatch"):
            await client.poll_unresolved()
        assert client.isolated_devices is None
        result.commands[1].command_id = "first-1"
        result.commands[1].outcome = "UNKNOWN"
        await client.poll_unresolved()
        assert client.isolated_devices is None
        result.commands[1].outcome = "CONFIRMED_SUCCESS"
        await client.poll_unresolved()
        server.devices[DEVICE_ID].availability = "BLOCKED"
        for invalid in (joint, replace(peer, config_hash="b" * 64)):
            with pytest.raises(CommanderAdapterError, match="unresolved"):
                await client.submit(invalid, bindings, now_utc=now)
        await client.submit(peer, bindings, now_utc=now, request_id="second")
        assert client.unresolved == {"first", "second"}
        assert [c.device_id for c in server.submissions[1].commands] == ["peer"]
        assert client.isolated_devices == {DEVICE_ID}
    finally:
        await client.close()
        await stack.stop_commander()


@pytest.mark.asyncio
async def test_slow_result_does_not_hold_next_automatic_write(tmp_path: Path) -> None:
    from dataclasses import replace

    stack = _Stack()
    stack.bind_commander()
    server = stack.commander
    server.install_device()
    server.query_gate = asyncio.Event()
    client = CommanderClient(
        f"127.0.0.1:{stack._commander_port}",
        token=COMMANDER_TOKEN,
        timeout_s=5,
        journal_path=tmp_path / "pending.sqlite3",
    )
    now = datetime.now(UTC).timestamp()
    joint = JointCandidate(
        "a" * 64, 1, "p1", None, now + 60, (JointSetpoint(DEVICE_ID, 800, None, 800, 0),)
    )
    bindings = (CommandBinding(DEVICE_ID, "p", "commander-point-p", "revision-1", "kW"),)
    await stack.start_commander()
    try:
        await client.open()
        await client.submit(joint, bindings, now_utc=now, request_id="first")
        async with asyncio.TaskGroup() as tasks:
            query = tasks.create_task(client.poll_unresolved())
            assert await asyncio.wait_for(server.queries.get(), 2) == "first"
            try:
                second = replace(
                    joint, p_cycle_id="p2", setpoints=(JointSetpoint(DEVICE_ID, 900, None, 900, 0),)
                )
                assert (
                    await asyncio.wait_for(
                        client.submit(second, bindings, now_utc=now, request_id="second"), 2
                    )
                ).accepted
                assert not query.done()
                assert client.unresolved == {"first", "second"}
            finally:
                server.query_gate.set()
        assert [r.request_id for r, _ in query.result()] == ["first"]
        assert client.pending_setpoints == (joint.setpoints, second.setpoints)
        server.result = cmd.GetRequestResultResponse(
            request_id="first", state="SUCCEEDED", io_settled=True
        )
        server.result.commands.add(
            command_id="first-0",
            device_id=DEVICE_ID,
            point_id="commander-point-p",
            state="SUCCEEDED",
            outcome="CONFIRMED_SUCCESS",
            io_settled=True,
        )
        # 第二笔收到错配结果仍须隔离，第一笔的正确终态不能丢失。
        ((complete, _),) = await client.poll_unresolved()
        assert complete.request_id == "first" and complete.io_settled
        assert client.isolated_devices is None
        assert client.pending_setpoints == (second.setpoints,) and client.unresolved == {"second"}
        assert [r.request_id for r in server.submissions] == ["first", "second"]
    finally:
        server.query_gate.set()
        await client.close()
        await stack.stop_commander()
