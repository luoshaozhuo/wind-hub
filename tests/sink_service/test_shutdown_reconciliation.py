"""真实双向管道，控制取消与迟到回执顺序。"""

import asyncio
import json
import multiprocessing
from unittest.mock import Mock

import pytest

from sink_service.infrastructure.runtime import SinkRuntime, _Child

pytestmark = [pytest.mark.module, pytest.mark.reliability]


@pytest.mark.asyncio
@pytest.mark.parametrize("mismatch", [False, True])
async def test_shutdown_adopts_cancelled_reader(mismatch: bool) -> None:
    runtime = object.__new__(SinkRuntime)
    runtime.plan = Mock(config_hash="old")
    parent, peer = multiprocessing.Pipe()
    child = _Child("reliable", multiprocessing.current_process(), parent, "old")
    with parent, peer:
        first = asyncio.create_task(runtime._call(child, "REPIN", new_hash="new"))
        async with asyncio.timeout(3):
            while child.reader is None:
                await asyncio.sleep(0.001)
            request = json.loads(await asyncio.to_thread(peer.recv_bytes))
            first.cancel()
            with pytest.raises(asyncio.CancelledError):
                await first
            shutdown = asyncio.create_task(runtime._call(child, "SHUTDOWN", timeout=2))
            await asyncio.sleep(0.01)
            assert not peer.poll()
            reply = {"request_id": "foreign" if mismatch else request["request_id"], "ok": True}
            peer.send_bytes(json.dumps(reply).encode())
            if mismatch:
                with pytest.raises(RuntimeError, match="association mismatch"):
                    await shutdown
                assert child.uncertain_request_id == request["request_id"]
                assert child.generation == "old"
                assert not peer.poll()
                return
            assert await asyncio.to_thread(peer.poll, 1)
            stop = json.loads(peer.recv_bytes())
            assert stop["command"] == "SHUTDOWN"
            assert stop["generation"] == "new"
            assert stop["request_id"] != request["request_id"]
            peer.send_bytes(json.dumps({"request_id": stop["request_id"], "ok": True}).encode())
            await shutdown
            assert not child.uncertain_request_id
            assert child.reader is None


@pytest.mark.asyncio
async def test_shutdown_never_reissues_unknown_operation() -> None:
    runtime = object.__new__(SinkRuntime)
    parent, peer = multiprocessing.Pipe()
    child = _Child("reliable", multiprocessing.current_process(), parent, "old")
    child.uncertain_request_id = "unknown"
    with parent, peer:
        with pytest.raises((TimeoutError, RuntimeError)):
            await runtime._call(child, "SHUTDOWN", timeout=0.05)
        assert not peer.poll()
        assert child.uncertain_request_id == "unknown"
        if child.reader is not None:
            await asyncio.gather(child.reader, return_exceptions=True)


@pytest.mark.asyncio
async def test_blocked_reliable_does_not_withhold_realtime_shutdown(monkeypatch):
    runtime = object.__new__(SinkRuntime)
    runtime._closed = False
    runtime._resuming = runtime._monitor = None
    runtime._operations = asyncio.Lock()
    runtime._staging = {}
    runtime.journal = Mock(unsafe_roles=set())
    monkeypatch.setattr(runtime, "_mark_unsafe", runtime.journal.unsafe_roles.add)
    released = asyncio.Event()
    runtime.journal.release_fence.side_effect = lambda role: (
        released.set() if role == "realtime" else None
    )
    runtime._children = {}
    for role in ("realtime", "reliable"):
        process = Mock(exitcode=0)
        process.is_alive.return_value = True
        runtime._children[role] = _Child(role, process, Mock(), "v")

    async def shutdown(child, command, *, timeout, normal_stop):
        assert normal_stop
        assert command == "SHUTDOWN" and 0 < timeout < 30
        if child.role == "reliable":
            await asyncio.wait_for(released.wait(), 1)
            child.process.is_alive.return_value = False
            raise RuntimeError("unknown native outcome")
        child.process.is_alive.return_value = False

    monkeypatch.setattr(runtime, "_call", shutdown)
    with pytest.raises(ExceptionGroup) as caught:
        await runtime.stop()
    assert str(caught.value.exceptions[0]) == "unknown native outcome"
    assert runtime.journal.unsafe_roles == {"reliable"}
    runtime.journal.release_fence.assert_called_once_with("realtime")


@pytest.mark.parametrize("blocked", [True, False])
async def test_drain_preserves_owner_until_native_settlement(tmp_path, blocked, monkeypatch):
    import time
    from unittest.mock import AsyncMock
    from uuid import uuid4

    from sink_service.infrastructure.worker_process import SinkDataWorker

    marker = tmp_path / "reliable.owner"
    token = uuid4().hex
    marker.write_text(
        json.dumps(
            {
                "role": "reliable",
                "phase": "active",
                "token": token,
                "service_id": "s",
                "config_hash": "a" * 64,
            }
        )
    )
    pending = tmp_path / f"{token}.pending.json"
    worker = object.__new__(SinkDataWorker)
    worker._reliable_quota = None
    worker._producers = {}
    gate = asyncio.Event()
    task = asyncio.create_task(gate.wait())
    worker._reliable = {"x": Mock(_task=task, save_remaining=AsyncMock())}
    worker._reliable["x"].buffer.budget.drain_ms = 5000
    worker._reliable["x"].buffer.flight = {}
    worker._reliable["x"].buffer.history = {}
    worker._reliable["x"].buffer.current = {}
    stop = AsyncMock()
    monkeypatch.setattr(worker, "stop", stop)
    try:
        if blocked:
            with pytest.raises(RuntimeError, match="UNSETTLED"):
                await worker.drain_reliable(marker, time.monotonic())
            stop.assert_not_awaited()
            assert worker._shutdown_failed and not task.done()
            worker._reliable["x"].save_remaining.assert_not_awaited()
            assert json.loads(marker.read_bytes())["phase"] == "active"
        else:
            gate.set()
            await worker.drain_reliable(marker, time.monotonic() + 2)
            stop.assert_awaited_once()
            worker._reliable["x"].save_remaining.assert_awaited_once()
            assert not pending.exists()
    finally:
        gate.set()
        await task


@pytest.mark.asyncio
async def test_cancel_queued_status_does_not_wait_for_unsent_request(monkeypatch) -> None:
    import threading
    from concurrent.futures import ThreadPoolExecutor

    runtime = object.__new__(SinkRuntime)
    runtime.plan = Mock(config_hash="old")
    parent, peer = multiprocessing.Pipe()
    child = _Child("reliable", multiprocessing.current_process(), parent, "old")
    loop = asyncio.get_running_loop()
    run = loop.run_in_executor
    occupied = threading.Event()
    queued = asyncio.Event()
    with parent, peer, ThreadPoolExecutor(max_workers=1) as pool:
        blocker = pool.submit(occupied.wait, 5)

        def queue(executor, func, *args):
            queued.set()
            return run(pool, func, *args)

        with monkeypatch.context() as patch:
            patch.setattr(loop, "run_in_executor", queue)
            first = asyncio.create_task(runtime._call(child, "STATUS"))
            try:
                await asyncio.wait_for(queued.wait(), 1)
                first.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await first
            finally:
                occupied.set()
        blocker.result(timeout=1)
        await run(pool, lambda: None)
        assert not peer.poll()
        assert not child.uncertain_request_id
        stop = asyncio.create_task(runtime._call(child, "SHUTDOWN", timeout=2))
        assert await asyncio.to_thread(peer.poll, 1)
        message = json.loads(peer.recv_bytes())
        assert message["command"] == "SHUTDOWN"
        peer.send_bytes(json.dumps({"request_id": message["request_id"], "ok": True}).encode())
        await stop


@pytest.mark.asyncio
async def test_cancel_after_sender_starts_keeps_uncertain_request() -> None:
    import threading

    runtime = object.__new__(SinkRuntime)
    runtime.plan = Mock(config_hash="old")
    parent, peer = multiprocessing.Pipe()
    started = asyncio.Event()
    release = threading.Event()
    loop = asyncio.get_running_loop()

    def send(frame):
        loop.call_soon_threadsafe(started.set)
        if release.wait(2):
            parent.send_bytes(frame)

    connection = Mock(wraps=parent)
    connection.send_bytes.side_effect = send
    child = _Child("reliable", multiprocessing.current_process(), connection, "old")
    with parent, peer:
        first = asyncio.create_task(runtime._call(child, "STATUS"))
        try:
            await asyncio.wait_for(started.wait(), 1)
            first.cancel()
            with pytest.raises(asyncio.CancelledError):
                await first
            assert child.uncertain_request_id
        finally:
            release.set()
        assert await asyncio.to_thread(peer.poll, 1)
        message = json.loads(peer.recv_bytes())
        assert child.uncertain_request_id == message["request_id"]
        peer.send_bytes(json.dumps({"request_id": message["request_id"], "ok": True}).encode())
        await runtime._reap_uncertain(child, loop.time() + 1)
        assert not child.uncertain_request_id
