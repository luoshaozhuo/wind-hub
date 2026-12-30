"""通过真实 G2 回环 RPC 验证提交并发、取消及配置切换边界。"""

import asyncio
from collections import Counter
from contextlib import asynccontextmanager
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from industrial_gateway.application.ports.simulation import SimulationInputReceipt
from industrial_gateway.application.runtime import GatewayApplicationRuntime
from industrial_gateway.application.simulation import SimulationController
from industrial_gateway.infrastructure.observability import GatewayObservability
from tests.industrial_gateway.lifecycle.test_reload_diagnostics import _listener, _view

pytestmark = [pytest.mark.module, pytest.mark.reliability, pytest.mark.real_service]


class HeldInput:
    """只替代 DG 端口，逐条记录真实进入提交的位置。"""

    def __init__(self):
        self.release = asyncio.Event()
        self.arrivals: asyncio.Queue[str] = asyncio.Queue()
        self.queued: asyncio.Queue[str] = asyncio.Queue()
        self.cancelled = asyncio.Event()
        self.calls = []
        self.active: Counter[str] = Counter()
        self.peak: Counter[str] = Counter()

    def start(self):
        pass

    async def get_execution(self, *, generation_id: str, request_id: str, timeout: float) -> str:
        raise AssertionError("unexpected execution lookup")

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
    service = SimpleNamespace(security=SimpleNamespace(callers=[]), grpc=None, metrics=None)
    views = {}
    for i in range(11):
        view = _view(0)
        view.settings.device_id = f"d{i % 10}"
        view.settings.control = SimpleNamespace(
            enabled=True,
            simulation=True,
            target=SimpleNamespace(request_timeout_ms=10000),
            mappings=tuple(SimpleNamespace(target_point_id=p, variable_id=p) for p in ("P", "Q")),
        )
        view.protocol = "modbus"
        view.variables = {
            p: SimpleNamespace(data_type="uint16", scale=1, offset=0) for p in ("P", "Q", "power")
        }
        views[f"g{i}"] = view
    config = SimpleNamespace(service=service, revision="a" * 64, servers=views)
    runtime = GatewayApplicationRuntime(
        config,
        build_listener=_listener,
        build_forwarder=lambda *args: AsyncMock(),
        observability=GatewayObservability(window_seconds=60, interval_ms=1000),
    )
    peer = HeldInput()
    original_slot = runtime.simulation_slot

    @asynccontextmanager
    async def observed_slot(instance):
        peer.queued.put_nowait(instance.config.settings.device_id)
        try:
            async with original_slot(instance) as accepting:
                yield accepting
        except asyncio.CancelledError:
            peer.cancelled.set()
            raise

    monkeypatch.setattr(runtime, "simulation_slot", observed_slot)
    runtime.protocol_input = SimulationController(lambda _: peer).execute
    try:
        for key in views:
            await runtime.start_server(key)

        def send(i, point="P", *, revision=config.revision, key=None, shield=False):
            instance = runtime.instances[f"g{i}"]

            async def write():
                operation = runtime._write_input(
                    f"g{i}", instance.store, point, 123, revision, key or uuid4().hex
                )
                if shield:
                    await asyncio.shield(operation)
                else:
                    await operation
                return True

            return asyncio.create_task(write())

        yield runtime, peer, send
    finally:
        peer.release.set()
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
    assert all(x for x in answers)
    assert len(set(peer.calls)) == len(peer.calls) == 20
    assert max(peer.peak.values()) == 1


async def test_same_device_alias_and_expiry_do_not_block_other_devices(station):
    runtime, peer, send = station
    first = send(0)
    assert await asyncio.wait_for(peer.arrivals.get(), 2) == "d0"
    runtime.instances["g0"].config.settings.control.target.request_timeout_ms = 80
    queued = send(0, "Q")
    alias = send(10)
    other = send(1)
    assert await asyncio.wait_for(peer.arrivals.get(), 2) == "d1"
    await asyncio.sleep(0.12)
    peer.release.set()
    with pytest.raises(TimeoutError):
        await queued
    assert all(reply for reply in await asyncio.gather(first, alias, other))
    assert peer.peak["d0"] == 1 and len(peer.calls) == 3


@pytest.mark.parametrize("reload_config", [True, False])
async def test_cancelled_rpc_retains_fence_until_submission_finishes(station, reload_config):
    runtime, peer, send = station
    first = send(0, shield=True)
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
            guard = runtime._configuration_lock if reload_config else runtime._management_lock
            while not guard.locked() and not change.done():
                await asyncio.sleep(0)
        assert not change.done() and runtime.config is config
        queued = send(0, "Q")
        for _ in range(2):
            assert await asyncio.wait_for(peer.queued.get(), 2) == "d0"
        peer.release.set()
        await asyncio.wait_for(asyncio.shield(change), 2)
        with pytest.raises(RuntimeError, match="inactive"):
            await queued
        assert len(peer.calls) == 1
        if reload_config:
            assert await send(0, revision=changed.revision)
    finally:
        peer.release.set()
        await change


async def test_waiting_cancel_and_duplicate_preserve_fifo(station):
    _, peer, send = station
    keys = [uuid4().hex for _ in range(4)]
    first = send(0, key=keys[0])
    await asyncio.wait_for(peer.arrivals.get(), 2)
    duplicate = send(0, key=keys[0])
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
    assert await first
    with pytest.raises(RuntimeError, match="acceptance"):
        await duplicate
    assert (await waiting[0]) and (await waiting[2])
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
        changed.service.security.callers = []
    change = asyncio.create_task(runtime.reconfigure(changed))
    try:
        async with asyncio.timeout(2):
            while not runtime._configuration_lock.locked() and not change.done():
                await asyncio.sleep(0)
        assert not change.done()
        peer.release.set()
        assert await first
        await change
        assert runtime.config is changed
        assert (runtime.instances["g0"] is not old) == replace_instance
        with pytest.raises(RuntimeError, match="inactive"):
            await queued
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
        assert await first
        with pytest.raises(RuntimeError, match="inactive"):
            await queued
        assert len(peer.calls) == 1
    finally:
        peer.release.set()
        await stopping


async def test_busy_listener_does_not_hold_global_configuration_lock(station):
    runtime, peer, send = station
    peer.release.set()
    async with runtime.instances["g0"].lock:
        waiting = send(0)
        assert await asyncio.wait_for(peer.queued.get(), 2) == "d0"
        others = [send(i) for i in range(1, 10)]
        done, _ = await asyncio.wait(others, timeout=0.5)
        assert not waiting.done()
        isolated = len(done)
    assert all(await asyncio.gather(waiting, *others))
    assert isolated == 9
    assert len(set(peer.calls)) == len(peer.calls) == 10


async def test_listener_stop_wait_is_local_and_old_input_is_fenced(station):
    runtime, peer, send = station
    peer.release.set()
    async with runtime.instances["g0"].lock:
        stopping = asyncio.create_task(runtime.stop_requested("g0", runtime.config.revision))
        await asyncio.sleep(0)
        assert not stopping.done()
        stale = send(0)
        others = [send(i) for i in range(1, 10)]
        done, _ = await asyncio.wait(others, timeout=0.5)
        assert not stale.done()
        isolated = len(done)
    await stopping
    with pytest.raises(RuntimeError, match="inactive"):
        await stale
    assert all(await asyncio.gather(*others))
    assert isolated == 9
    assert len(set(peer.calls)) == len(peer.calls) == 9


async def test_recovery_of_other_listener_while_first_is_busy(station):
    runtime, _, _ = station
    healthy = runtime.instances["g1"]
    await healthy.protocol_server.stop()
    assert not healthy.protocol_server.is_serving
    async with runtime.instances["g0"].lock:
        runtime._watchdog = asyncio.create_task(runtime._reconcile())
        async with asyncio.timeout(3.5):
            while not healthy.protocol_server.is_serving:
                await asyncio.sleep(0.02)
        assert healthy.lifecycle.status.restart_count == 1
