"""四个实时模块只交接追溯时标。"""

from __future__ import annotations

import asyncio
import secrets
import time
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import nats
import pytest

from core.infrastructure import timing_stream as ts
from core.infrastructure.control_archive import start_timing
from sink_service.infrastructure.timing_bridge import bind

pytestmark = [pytest.mark.asyncio, pytest.mark.cross_module, pytest.mark.reliability]


def configure(monkeypatch: pytest.MonkeyPatch, root: Path, role: str) -> bytes:
    secret = secrets.token_hex(32)
    monkeypatch.setenv(f"WIND_HUB_TIMING_{role}_KEY", secret)
    monkeypatch.setenv("WIND_HUB_TRACE_NATS", "nats://127.0.0.1:1")
    monkeypatch.setenv("WIND_HUB_TRACE_DIRECTORY", str(root))
    monkeypatch.setenv("WIND_HUB_TRACE_QUEUE_LIMIT", "3")
    monkeypatch.setenv("WIND_HUB_TRACE_MODE", "full")
    return secret.encode()


@pytest.mark.real_service
@pytest.mark.parametrize("role", ["COMMANDER", "COLLECTOR", "GENERATOR", "GATEWAY"])
async def test_shutdown_resume_only_latest_trace(
    nats_service: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, role: str
) -> None:
    key = configure(monkeypatch, tmp_path, role)
    farm = "farm_" + secrets.token_hex(10)
    sender = start_timing(role, farm)
    assert sender and sender.timing_enabled
    diag = sender.diagnostics
    assert diag._age_ns == 900 * 10**9
    for i in range(6):
        sender.timing(
            device="d",
            signal="mark",
            at=time.time_ns(),
            detail={"i": i},
            revision="r",
            request=str(i),
        )
    assert diag.loss["evicted"] == 3 and diag._queue.qsize() == 3
    assert not list(tmp_path.iterdir())
    await asyncio.wait_for(sender.close(), 3)
    assert diag.saved == 3
    (path,) = tmp_path.glob("*.pending")
    before = path.read_bytes()
    assert before and key not in before
    broker = await nats.connect(nats_service, allow_reconnect=False)
    js = broker.jetstream()
    try:
        sub = await bind(js, farm)
        monkeypatch.setenv("WIND_HUB_TRACE_NATS", nats_service)
        second = start_timing(role, farm)
        assert second is not None
        try:
            for idx in range(3, 6):
                (msg,) = await sub.fetch(1, timeout=5)
                row = ts.decode(msg.data, farm, {role: key})
                assert row.instance_id == diag.instance and row.request_id == str(idx)
                assert msg.data in before
                assert row.stage == role.lower() + "_timing"
                await msg.ack_sync()
        finally:
            await second.close()
        assert second.diagnostics.confirmed == second.diagnostics.restored == 3
        assert not path.exists()
        assert (await js.stream_info(ts.stream_name(farm))).state.messages == 0
    finally:
        await js.delete_stream(ts.stream_name(farm))
        await broker.close()


async def test_ack_loss_preserves_identity(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    configure(monkeypatch, tmp_path, "COMMANDER")
    peer = Mock(is_connected=True, connect=AsyncMock(), close=AsyncMock())
    publish = AsyncMock(side_effect=TimeoutError)
    peer.jetstream.return_value.publish = publish
    monkeypatch.setattr(ts, "Client", lambda: peer)
    sender = start_timing("COMMANDER", "farm")
    assert sender
    sender.timing(device="d", signal="T24", at=time.time_ns(), detail={}, revision="r")
    await sender.close()
    assert sender.diagnostics.saved == 1 and not sender.diagnostics.confirmed
    first = publish.await_args_list[0]
    publish.side_effect = None
    publish.return_value = Mock(stream="CONTROL_TRACE_farm")
    other = start_timing("COMMANDER", "farm")
    assert other
    await other.close()
    assert other.diagnostics.confirmed == 1 and first == publish.await_args_list[-1]
    assert not list(tmp_path.iterdir())


async def test_corrupt_snapshot_is_not_replaced(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    configure(monkeypatch, tmp_path, "GATEWAY")
    diag = ts.TimingPublisher("GATEWAY", "farm", "basic")
    assert diag.start() and diag._path
    diag._path.write_bytes(b"truncated")
    await diag.close()
    assert diag._path.read_bytes() == b"truncated" and diag.loss["restore_errors"] == 1


async def test_full_queue_preserves_separate_unconfirmed_send(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    configure(monkeypatch, tmp_path, "COMMANDER")
    diag = ts.TimingPublisher("COMMANDER", "farm", "full")
    assert diag.start()
    now = time.time_ns()
    for i in range(5):
        diag._enqueue(ts.Mark("d", "T24", now, "r", "", str(i), "", {}, now))
        if i == 0:
            diag._held = ts._unpack(diag._queue.get_nowait())
    assert diag._held and diag._held.request == "0"
    assert diag.loss["evicted"] == 1
    await diag.close()
    assert diag.saved == 4 and diag._path
    assert [m.request for m in diag._restore(diag._path)] == ["2", "3", "4"]


async def test_expired_waiter_not_saved(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    configure(monkeypatch, tmp_path, "COLLECTOR")
    monkeypatch.setenv("WIND_HUB_TRACE_QUEUE_SECONDS", "1")
    diag = ts.TimingPublisher("COLLECTOR", "farm", "full")
    assert diag.start()
    now = time.time_ns()
    diag._enqueue(ts.Mark("d", "sample", now, "r", "", "", "", {}, now - 10**9))
    await diag.close()
    assert diag.loss["expired"] == 1 and diag.saved == 0
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("close_early", [False, True])
async def test_gateway_register_backlog_handoff(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, close_early: bool
) -> None:
    """网关离线积压时核对原始签名字节、共享容量和正在分片时的停机。"""
    key = configure(monkeypatch, tmp_path, "GATEWAY")
    monkeypatch.setenv("WIND_HUB_TRACE_QUEUE_LIMIT", "160")
    diag = ts.TimingPublisher("GATEWAY", "farm", "full")
    assert diag.start() and diag._path
    await asyncio.wait_for(diag._ready.wait(), 2)
    expected = ts.TimingPublisher("GATEWAY", "farm", "full")
    expected.instance = diag.instance
    expected._key = key
    now = time.time_ns()
    marks = []
    for i in range(180):
        data: dict[str, object] = {"address_version_updated_at": [(i, i + 1, "日期")]}
        if i % 7 == 0:
            data = {"status": "ACK"}
        mark = ts.Mark("dev", "modbus_input", now, "rev", "c", str(i), "id", data, now)
        marks.append(mark)
        diag.offer(mark, True, False)
    assert diag.loss["evicted"] == 20
    assert diag._queue.qsize() + len(diag._staged) == 160
    assert diag._staged and not diag.sequence
    if not close_early:
        async with asyncio.timeout(2):
            while diag._staged:
                await asyncio.sleep(0)
        assert diag._queue.qsize() == 160 and not diag.sequence
    await diag.close()
    assert not diag._staged and diag._packing is None
    assert diag.saved == 160
    restored = diag._restore(diag._path)
    assert [m.wire for m in restored] == [expected._encode(m)[1] for m in marks[20:]]


async def test_gateway_backlog_rejects_invalid_detail_without_blocking_next(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    configure(monkeypatch, tmp_path, "GATEWAY")
    monkeypatch.setenv("WIND_HUB_TRACE_QUEUE_LIMIT", "256")
    diag = ts.TimingPublisher("GATEWAY", "farm", "full")
    assert diag.start() and diag._path
    await asyncio.wait_for(diag._ready.wait(), 2)
    now = time.time_ns()
    for i in range(132):
        detail = {"address_version_updated_at": "x" * (5000 if i == 129 else 1)}
        diag._enqueue(ts.Mark("d", "modbus_publish", now, "r", "", str(i), "", detail, now))
    await asyncio.sleep(0)
    assert diag.loss["encoding"] == 1
    await diag.close()
    assert [r.request for r in diag._restore(diag._path)] == [
        str(i) for i in range(132) if i != 129
    ]


@pytest.mark.real_service
async def test_gateway_register_backlog_live_order(
    nats_service: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """真实 JetStream 核对混合快照与控制事件逐条有序发布。"""
    key = configure(monkeypatch, tmp_path, "GATEWAY")
    monkeypatch.setenv("WIND_HUB_TRACE_QUEUE_LIMIT", "512")
    monkeypatch.setenv("WIND_HUB_TRACE_NATS", nats_service)
    farm = "farm_" + secrets.token_hex(10)
    broker = await nats.connect(nats_service, allow_reconnect=False)
    js = broker.jetstream()
    try:
        sub = await bind(js, farm)
        sender = start_timing("GATEWAY", farm)
        assert sender
        diag = sender.diagnostics
        try:
            await asyncio.wait_for(diag._ready.wait(), 2)
            for i in range(300):
                sender.timing(
                    device="dev",
                    signal="modbus_input" if i % 2 == 0 else "simulation",
                    at=time.time_ns(),
                    revision="rev",
                    request=str(i),
                    detail={"address_version_updated_at": [(0, i, "t")]} if i % 2 == 0 else {},
                )
            async with asyncio.timeout(10):
                while diag.confirmed < 300:
                    await asyncio.sleep(0.01)
            assert not diag.loss and not diag._staged
            for i in range(300):
                (message,) = await sub.fetch(1, timeout=3)
                row = ts.decode(message.data, farm, {"GATEWAY": key})
                assert row.request_id == str(i) and row.seq == i + 1
                assert row.value.value_text == (
                    f'{{"address_version_updated_at":[[0,{i},"t"]]}}' if i % 2 == 0 else "{}"
                )
                await message.ack()
        finally:
            await sender.close()
    finally:
        await js.delete_stream(ts.stream_name(farm))
        await broker.close()


async def test_recovery_releases_old_objects_while_publishing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """恢复中到达的新帧不能插队，已排空帧不随发送协程常驻。"""
    import weakref
    from collections import deque

    class Detail(dict[str, int]):
        pass

    diag = ts.TimingPublisher("GATEWAY", "farm", "full")
    diag._path = tmp_path / "marks"
    diag._queue = asyncio.Queue(1024)
    ready = asyncio.Event()
    seen: list[str] = []
    refs: list[weakref.ReferenceType[Detail]] = []

    def restore(path: Path) -> deque[ts.Mark]:
        rows: deque[ts.Mark] = deque()
        for i in range(1024):
            detail = Detail(index=i)
            refs.append(weakref.ref(detail))
            rows.append(ts.Mark("d", "s", 1, "r", "", str(i), "", detail, 1))
        return rows

    async def drain(url: str) -> None:
        while not diag._queue.empty():
            seen.append(ts._unpack(diag._queue.get_nowait()).request)
            diag._queue.task_done()
        ready.set()
        await asyncio.Event().wait()

    monkeypatch.setattr(diag, "_restore", restore)
    monkeypatch.setattr(diag, "_publish_loop", drain)
    diag._enqueue(ts.Mark("d", "s", 1, "r", "", "1024", "", {}, 1))
    task = asyncio.create_task(diag._run("unused"))
    try:
        await asyncio.wait_for(ready.wait(), 2)
        assert seen == [str(i) for i in range(1, 1025)]
        assert diag.loss["evicted"] == 1
        assert refs and all(ref() is None for ref in refs)
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
