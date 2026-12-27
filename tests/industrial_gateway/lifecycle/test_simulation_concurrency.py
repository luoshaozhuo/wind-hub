"""通过真实 G2 回环 RPC 验证提交并发、取消及配置切换边界。"""

import asyncio
from collections import Counter
from contextlib import asynccontextmanager
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import grpc
import pytest

from contracts import common_pb2 as common
from contracts import industrial_gateway_pb2 as pb
from contracts import industrial_gateway_pb2_grpc as rpc
from contracts.execution_identity import new_command_id
from industrial_gateway.application.ports.simulation import SimulationInputReceipt
from industrial_gateway.application.runtime import GatewayApplicationRuntime
from industrial_gateway.application.simulation import SimulationController
from industrial_gateway.infrastructure.adapters.inbound.grpc.data_server import GatewayGrpcService
from industrial_gateway.infrastructure.execution_journal import SQLiteExecutionJournal
from industrial_gateway.infrastructure.observability import GatewayObservability
from tests.industrial_gateway.lifecycle.test_reload_diagnostics import _listener, _view

pytestmark = [pytest.mark.module, pytest.mark.reliability, pytest.mark.real_service]


class HeldInput:
    """只替代 DG 端口，逐条记录真实进入提交的位置。"""

    def __init__(self):
        self.release = asyncio.Event()
        self.arrivals = asyncio.Queue()
        self.calls = []
        self.active = Counter()
        self.peak = Counter()

    def start(self):
        pass

    async def close(self):
        pass

    async def submit(self, *, device_id, request_id, **kwargs):
        self.calls.append(request_id)
        self.active[device_id] += 1
        self.peak[device_id] = max(self.active[device_id], self.peak[device_id])
        self.arrivals.put_nowait(device_id)
        try:
            await self.release.wait()
            return SimulationInputReceipt(True, 1, "generation", "", "")
        finally:
            self.active[device_id] -= 1


@pytest.fixture
async def station(monkeypatch, tmp_path):
    token = "test-" + "c" * 40
    caller = SimpleNamespace(
        caller_id="commander", token_env="TEST_G2", permissions=("prepare_write",)
    )
    monkeypatch.setenv(caller.token_env, token)
    service = SimpleNamespace(security=SimpleNamespace(callers=[caller]), grpc=None, metrics=None)
    views = {}
    for i in range(11):
        view = _view(0)
        view.settings.device_id = f"d{i % 10}"
        view.settings.control = SimpleNamespace(
            enabled=True,
            simulation=True,
            mappings=tuple(SimpleNamespace(target_point_id=p, variable_id=p) for p in ("P", "Q")),
        )
        view.variables = {p: SimpleNamespace(data_type="uint16") for p in ("P", "Q", "power")}
        views[f"g{i}"] = view
    config = SimpleNamespace(service=service, revision="a" * 64, servers=views)
    runtime = GatewayApplicationRuntime(
        config,
        build_listener=_listener,
        build_forwarder=lambda *args: AsyncMock(),
        observability=GatewayObservability(window_seconds=60, interval_ms=1000),
    )
    peer = HeldInput()
    peer.queued = asyncio.Queue()
    peer.cancelled = asyncio.Event()
    original_slot = runtime.simulation_slot

    @asynccontextmanager
    async def observed_slot(instance):
        if not instance.permits:
            peer.queued.put_nowait(instance.config.settings.device_id)
        try:
            async with original_slot(instance) as accepting:
                yield accepting
        except asyncio.CancelledError:
            peer.cancelled.set()
            raise

    monkeypatch.setattr(runtime, "simulation_slot", observed_slot)
    handler = GatewayGrpcService(runtime)
    handler._simulation = SimulationController(
        lambda _: peer, journal=SQLiteExecutionJournal(tmp_path)
    )
    runtime.protocol_input = handler._simulation.execute
    server = grpc.aio.server()
    rpc.add_IndustrialGatewayServiceServicer_to_server(handler, server)
    address = f"127.0.0.1:{server.add_insecure_port('127.0.0.1:0')}"
    await server.start()
    try:
        for key in views:
            await runtime.start_server(key)
        async with grpc.aio.insecure_channel(address) as channel:
            client = rpc.IndustrialGatewayServiceStub(channel)

            def send(i, point="P", *, key=None, ttl=10, revision=config.revision, expiry=None):
                request = pb.ProtocolWritePermit(
                    gateway_id=f"g{i}",
                    device_id=f"d{i%10}",
                    point_id=point,
                    value=common.ScalarValue(double_value=123.0),
                    request_id=key or new_command_id(),
                    expected_revision=revision,
                )
                request.expires_at.FromDatetime(
                    expiry or datetime.now(UTC) + timedelta(seconds=ttl)
                )
                request.wire_value.CopyFrom(request.value)

                async def write():
                    result = await client.PrepareProtocolWrite(
                        request, timeout=6, metadata=(("authorization", f"Bearer {token}"),)
                    )
                    if result.accepted:
                        instance = runtime.instances[request.gateway_id]
                        await asyncio.shield(
                            runtime._write_input(
                                request.gateway_id, instance.store, point, 123, revision
                            )
                        )
                    return result

                return asyncio.create_task(write())

            yield runtime, peer, send
    finally:
        peer.release.set()
        await server.stop(0)
        if not runtime._closing:
            await runtime.stop()


async def test_ten_devices_parallel_with_fifo_per_device(station):
    _, peer, send = station
    first = [send(i) for i in range(10)]
    async with asyncio.timeout(2):
        assert {await peer.arrivals.get() for _ in range(10)} == {f"d{i}" for i in range(10)}
    second = [send(i, "Q") for i in range(10)]
    async with asyncio.timeout(2):
        assert Counter([await peer.queued.get() for _ in range(20)]) == {
            f"d{i}": 2 for i in range(10)
        }
    assert len(peer.calls) == 10
    peer.release.set()
    answers = await asyncio.gather(*first, *second)
    assert all(x.accepted for x in answers)
    assert len(set(peer.calls)) == len(peer.calls) == 20
    assert max(peer.peak.values()) == 1


async def test_same_device_alias_and_expiry_do_not_block_other_devices(station):
    _, peer, send = station
    first = send(0)
    assert await asyncio.wait_for(peer.arrivals.get(), 2) == "d0"
    queued = send(0, "Q", ttl=0.08)
    alias = send(10)
    other = send(1)
    assert await asyncio.wait_for(peer.arrivals.get(), 2) == "d1"
    await asyncio.sleep(0.12)
    peer.release.set()
    assert not (await queued).accepted
    assert all(reply.accepted for reply in await asyncio.gather(first, alias, other))
    assert peer.peak["d0"] == 1 and len(peer.calls) == 3


@pytest.mark.parametrize("reload_config", [True, False])
async def test_cancelled_rpc_retains_fence_until_submission_finishes(station, reload_config):
    runtime, peer, send = station
    first = send(0)
    assert await asyncio.wait_for(peer.arrivals.get(), 2) == "d0"
    first.cancel()
    with pytest.raises(asyncio.CancelledError):
        await first
    config = runtime.config
    changed = SimpleNamespace(service=config.service, revision="b" * 64, servers=config.servers)
    change = asyncio.create_task(
        runtime.reconfigure(changed)
        if reload_config
        else runtime.stop_requested("g0", config.revision)
    )
    try:
        async with asyncio.timeout(2):
            while not runtime._configuration_lock.locked() and not change.done():
                await asyncio.sleep(0)
        assert not change.done() and runtime.config is config
        queued = send(0, "Q")
        for _ in range(2):
            assert await asyncio.wait_for(peer.queued.get(), 2) == "d0"
        peer.release.set()
        await asyncio.wait_for(asyncio.shield(change), 2)
        with pytest.raises(grpc.aio.AioRpcError) as rejected:
            await queued
        assert rejected.value.code() == (grpc.StatusCode.FAILED_PRECONDITION)
        assert len(peer.calls) == 1
        if reload_config:
            assert (await send(0, revision=changed.revision)).accepted
    finally:
        peer.release.set()
        await change


async def test_waiting_cancel_and_duplicate_preserve_fifo(station):
    _, peer, send = station
    keys = [new_command_id() for _ in range(4)]
    expiry = datetime.now(UTC) + timedelta(seconds=10)
    first = send(0, key=keys[0], expiry=expiry)
    await asyncio.wait_for(peer.arrivals.get(), 2)
    duplicate = send(0, key=keys[0], expiry=expiry)
    assert await asyncio.wait_for(peer.queued.get(), 2) == "d0"
    waiting = []
    for key in keys[1:]:
        waiting.append(send(0, "P" if key == keys[3] else "Q", key=key))
        assert await asyncio.wait_for(peer.queued.get(), 2) == "d0"
    waiting[1].cancel()
    with pytest.raises(asyncio.CancelledError):
        await waiting[1]
    await asyncio.wait_for(peer.cancelled.wait(), 2)
    peer.release.set()
    assert (await first).accepted and not (await duplicate).accepted
    assert (await waiting[0]).accepted and (await waiting[2]).accepted
    assert peer.calls == [keys[0], keys[1], keys[3]]


@pytest.mark.parametrize("replace_instance", [False, True])
async def test_queued_call_rechecks_access_and_instance(station, replace_instance):
    runtime, peer, send = station
    config = runtime.config
    old = runtime.instances["g0"]
    first = send(0)
    await asyncio.wait_for(peer.arrivals.get(), 2)
    queued = send(0, "Q")
    for _ in range(2):
        await asyncio.wait_for(peer.queued.get(), 2)
    changed = deepcopy(config)
    changed.revision = "b" * 64
    if replace_instance:
        changed.servers["g0"].settings.desired_state = "START"
    else:
        changed.service.security.callers[0].permissions = ()
    change = asyncio.create_task(runtime.reconfigure(changed))
    try:
        async with asyncio.timeout(2):
            while not runtime._configuration_lock.locked() and not change.done():
                await asyncio.sleep(0)
        assert not change.done()
        peer.release.set()
        assert (await first).accepted
        await change
        assert runtime.config is changed
        assert (runtime.instances["g0"] is not old) == replace_instance
        with pytest.raises(grpc.aio.AioRpcError) as error:
            await queued
        assert error.value.code() == (
            grpc.StatusCode.FAILED_PRECONDITION
            if replace_instance
            else grpc.StatusCode.PERMISSION_DENIED
        )
        assert len(peer.calls) == 1
    finally:
        peer.release.set()
        await change


async def test_runtime_shutdown_fences_queued_commands(station):
    runtime, peer, send = station
    first = send(0)
    await asyncio.wait_for(peer.arrivals.get(), 2)
    queued = send(0, "Q")
    for _ in range(2):
        await asyncio.wait_for(peer.queued.get(), 2)
    stopping = asyncio.create_task(runtime.stop())
    try:
        async with asyncio.timeout(2):
            while not runtime._closing:
                await asyncio.sleep(0)
        assert not stopping.done()
        peer.release.set()
        assert (await first).accepted
        with pytest.raises(grpc.aio.AioRpcError) as rejected:
            await queued
        assert rejected.value.code() == grpc.StatusCode.FAILED_PRECONDITION
        assert len(peer.calls) == 1
    finally:
        peer.release.set()
        await stopping
