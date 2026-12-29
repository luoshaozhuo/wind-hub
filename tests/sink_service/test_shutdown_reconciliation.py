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

    async def shutdown(child, command, *, timeout, final):
        assert final == (child.role == "reliable")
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
async def test_drain_respects_deadline_without_cancelling_native_task(blocked, monkeypatch):
    import time
    from unittest.mock import AsyncMock

    from sink_service.infrastructure.worker_process import SinkDataWorker

    worker = object.__new__(SinkDataWorker)
    worker._reliable_quota = None
    worker._producers = {}
    gate = asyncio.Event()
    task = asyncio.create_task(gate.wait())
    worker._reliable = {"x": Mock(_task=task)}
    worker._reliable["x"].buffer.budget.drain_ms = 5000
    worker._reliable["x"].buffer.flight = {}
    worker._reliable["x"].buffer.history = {}
    worker._reliable["x"].buffer.current = {}
    stop = AsyncMock()
    monkeypatch.setattr(worker, "stop", stop)
    try:
        if blocked:
            with pytest.raises(RuntimeError, match="UNSETTLED"):
                await worker.drain_reliable(time.monotonic())
            stop.assert_not_awaited()
            assert worker._shutdown_failed and not task.done()
            worker._reliable["x"]._stop.set.assert_called_once()
        else:
            gate.set()
            await worker.drain_reliable(time.monotonic() + 2)
            stop.assert_awaited_once()
            worker._reliable["x"]._wake.set.assert_called_once()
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


async def test_history_owner_survives_ipc_loss_but_releases_on_kill(tmp_path):
    import sys
    from contextlib import ExitStack

    from sink_service.infrastructure.worker_process import hold_history_targets

    path = tmp_path / "target.owner"
    paths = (str(path),)
    child = await asyncio.create_subprocess_exec(
        sys.executable,
        "-c",
        """import sys,time
from contextlib import ExitStack
from sink_service.infrastructure.worker_process import hold_history_targets
with ExitStack() as stack:
    hold_history_targets(stack, (sys.argv[1],))
    print("READY",flush=True)
    time.sleep(20)
""",
        str(path),
        stdout=asyncio.subprocess.PIPE,
    )
    try:
        assert child.stdout is not None
        assert await asyncio.wait_for(child.stdout.readline(), 10) == b"READY\n"
        with ExitStack() as stack, pytest.raises(BlockingIOError):
            hold_history_targets(stack, paths)
    finally:
        if child.returncode is None:
            child.kill()
        await child.wait()
    with ExitStack() as stack:
        hold_history_targets(stack, paths)
    assert not path.exists()
    path.write_text("unresolved")
    with ExitStack() as stack, pytest.raises(RuntimeError, match="Legacy"):
        hold_history_targets(stack, paths)
    assert path.read_text() == "unresolved"


@pytest.mark.parametrize("case", ["offline", "reload", "admitting", "quarantine", "close_error"])
async def test_final_shutdown_only_defers_unconfirmed_kafka(case: str) -> None:
    import time
    from unittest.mock import AsyncMock

    from sink_service.infrastructure.worker_process import SinkDataWorker

    worker = object.__new__(SinkDataWorker)
    producer = Mock(pending_confirmation_groups=1, close_for_exit=AsyncMock())
    if case == "close_error":
        producer.close_for_exit.side_effect = OSError("close failed")
    worker._producers = {"k": producer}
    worker._reliable_quota = Mock(
        in_flight=1, quarantined_endpoints={"k"} if case == "quarantine" else set()
    )
    task = asyncio.create_task(asyncio.Event().wait())
    runtime = Mock(_task=task, _submitted=True, _admitting=case == "admitting")
    runtime._definition.sink_id = "k"
    runtime._client.close = AsyncMock()
    runtime.buffer.budget.drain_ms = 1
    runtime.buffer.flight = {1: Mock()}
    worker._reliable = {"history": runtime}
    try:
        deadline = time.monotonic() + 0.2
        if case == "offline":
            assert await worker.drain_reliable(deadline, final=True)
            producer.close_for_exit.assert_awaited_once()
            runtime._client.close.assert_awaited_once()
            assert not worker._started
        elif case == "close_error":
            with pytest.raises(OSError, match="close failed"):
                await worker.drain_reliable(deadline, final=True)
            assert worker._shutdown_failed
        else:
            with pytest.raises(RuntimeError, match="UNSETTLED"):
                await worker.drain_reliable(deadline, final=case != "reload")
            producer.close_for_exit.assert_not_awaited()
        assert not task.done()
        assert worker._reliable_quota.in_flight == 1
        runtime.buffer.flight[1].source.ack.assert_not_called()
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


@pytest.mark.parametrize("fault", ["none", "offline", "native_timeout", "client_error"])
async def test_exit_close_requires_frozen_admission_and_propagates_failures(fault: str) -> None:
    import time
    from unittest.mock import AsyncMock

    from sink_service.infrastructure.adapters.outbound.realtime_adapters import KafkaOutput

    adapter = KafkaOutput(servers=["localhost:9092"], topic="history", timeout_ms=500)
    client = Mock(close=AsyncMock())
    producer = Mock(stop=AsyncMock(), client=client)
    adapter._producer = producer
    with pytest.raises(RuntimeError, match="not frozen"):
        await adapter.close_for_exit()
    producer.stop.assert_not_awaited()
    adapter.freeze_submissions(time.monotonic())
    if fault == "native_timeout":
        producer.stop.side_effect = TimeoutError("producer failure")
        with pytest.raises(TimeoutError, match="producer failure"):
            await adapter.close_for_exit()
        client.close.assert_not_awaited()
    elif fault == "none":
        await adapter.close_for_exit()
        producer.stop.assert_awaited_once()
    else:
        producer.stop.side_effect = asyncio.Event().wait
        if fault == "client_error":
            client.close.side_effect = OSError("transport failure")
            with pytest.raises(OSError, match="transport failure"):
                await adapter.close_for_exit()
        else:
            await adapter.close_for_exit()
        client.close.assert_awaited_once()
