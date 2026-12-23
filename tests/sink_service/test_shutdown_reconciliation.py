"""真实双向管道，控制取消与迟到回执顺序。"""

import asyncio
import json
import multiprocessing
from types import SimpleNamespace

import pytest

from sink_service.infrastructure.runtime import SinkRuntime, _Child

pytestmark = [pytest.mark.module, pytest.mark.reliability]


@pytest.mark.asyncio
@pytest.mark.parametrize("mismatch", [False, True])
async def test_shutdown_adopts_cancelled_reader(mismatch: bool) -> None:
    runtime = object.__new__(SinkRuntime)
    runtime.plan = SimpleNamespace(config_hash="old")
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
async def test_blocked_reliable_does_not_withhold_realtime_shutdown():
    from unittest.mock import Mock

    runtime = object.__new__(SinkRuntime)
    runtime._closed = False
    runtime._resuming = runtime._monitor = None
    runtime._operations = asyncio.Lock()
    runtime._staging = {}
    runtime.journal = Mock(unsafe_roles=set())
    runtime._mark_unsafe = runtime.journal.unsafe_roles.add
    released = asyncio.Event()
    runtime.journal.release_fence.side_effect = (
        lambda role: released.set() if role == "realtime" else None
    )
    runtime._children = {}
    for role in ("realtime", "reliable"):
        process = Mock(exitcode=0)
        process.is_alive.return_value = True
        runtime._children[role] = _Child(role, process, Mock(), "v")

    async def shutdown(child, command, *, timeout):
        assert command == "SHUTDOWN" and 0 < timeout < 30
        if child.role == "reliable":
            await asyncio.wait_for(released.wait(), 1)
            child.process.is_alive.return_value = False
            raise RuntimeError("unknown native outcome")
        child.process.is_alive.return_value = False

    runtime._call = shutdown
    with pytest.raises(ExceptionGroup) as caught:
        await runtime.stop()
    assert str(caught.value.exceptions[0]) == "unknown native outcome"
    assert runtime.journal.unsafe_roles == {"reliable"}
    runtime.journal.release_fence.assert_called_once_with("realtime")
