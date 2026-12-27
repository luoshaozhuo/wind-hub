"""核对重试后的唯一确认分母与停机归档摘要。"""

import logging
from unittest.mock import AsyncMock, Mock

import pytest

from contracts import storage_service_pb2 as pb
from contracts import storage_service_pb2_grpc as rpc
from core.infrastructure import control_archive as archive

pytestmark = [pytest.mark.unit, pytest.mark.reliability]


@pytest.mark.asyncio
async def test_partial_retry_preserves_ack_denominator(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("WIND_HUB_TRACE_ENDPOINT", "localhost:51110")
    monkeypatch.setenv("WIND_HUB_STORAGE_EM_TOKEN", "x" * 32)
    monkeypatch.setenv("WIND_HUB_TRACE_LOG_ACK", "1")
    call = AsyncMock(
        side_effect=[
            pb.ArchiveAck(item_status=["stored", "retryable", "conflict"]),
            pb.ArchiveAck(item_status=["duplicate"]),
        ]
    )
    monkeypatch.setattr(rpc, "StorageServiceStub", lambda _: Mock(AppendControl=call))
    caplog.set_level(logging.INFO, logger=archive.__name__)
    sender = archive.ControlArchive("EM", "farm")
    sender.start()
    for i in range(3):
        sender.offer(
            device="d",
            stage="output",
            signal="p",
            value=i,
            source_ns=100 + i,
            unit="W",
            revision="a" * 64,
        )
    await sender.close()
    assert (sender.sequence, sender.confirmed, sender.dropped) == (3, 2, 1)
    assert sender.failed and not sender.complete
    assert call.await_args is not None
    assert [r.seq for r in call.await_args.args[0].records] == [2]
    assert "2:duplicate" in caplog.text and "produced=3 confirmed=2 dropped=1" in caplog.text
    assert "x" * 32 not in caplog.text


@pytest.mark.asyncio
async def test_timing_preserves_business_capacity_and_origin(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import asyncio
    import json

    from core.infrastructure import timing_stream as ts

    monkeypatch.setenv("WIND_HUB_TRACE_ENDPOINT", "localhost:51110")
    monkeypatch.setenv("WIND_HUB_STORAGE_EM_TOKEN", "a" * 32)
    monkeypatch.setenv("WIND_HUB_TRACE_NATS", "nats://localhost:4222")
    monkeypatch.setenv("WIND_HUB_TIMING_EM_KEY", "b" * 32)
    monkeypatch.setenv("WIND_HUB_TRACE_MODE", "full")
    call = AsyncMock(return_value=pb.ArchiveAck(item_status=["stored"]))
    monkeypatch.setattr(rpc, "StorageServiceStub", lambda _: Mock(AppendControl=call))
    pub = AsyncMock(return_value=Mock(stream="CONTROL_TRACE_farm"))
    client = Mock(is_connected=True, connect=AsyncMock(), close=AsyncMock())
    client.jetstream.return_value.publish = pub
    monkeypatch.setattr(ts, "Client", lambda: client)
    sender = archive.ControlArchive("EM", "farm")
    diag = sender.diagnostics
    diag._queue = asyncio.Queue(2)
    sender.start()
    assert archive.timing_sink("EM") is sender
    await asyncio.sleep(0)
    for n in range(3):
        sender.timing(
            device="d",
            signal="inputs",
            at=100 + n,
            cycle="batch",
            revision="v",
            detail={"T10": str(100 + n)},
            verbose=True,
        )
    assert diag.loss["full"] == 1 and diag._queue.qsize() == 2
    assert sender._queue.empty() and sender.dropped == 0
    pub.assert_not_called()
    sender.offer(
        device="d", stage="output", signal="other", source_ns=999, unit="W", value=1, revision="v"
    )
    async with asyncio.timeout(1):
        while diag.confirmed != 2:
            await asyncio.sleep(0.001)
    await sender.close()
    assert archive.timing_sink("EM") is None
    assert call.await_args is not None
    records = call.await_args.args[0].records
    assert len(records) == 1 and records[0].signal_id == "other" and records[0].seq == 1
    assert diag.instance != sender.instance and diag.sequence == 2
    row = ts.decode(pub.await_args_list[0].args[1], "farm", {"EM": b"b" * 32})
    assert json.loads(row.value.value_text) == {"T10": "100"} and row.cycle_id == "batch"
    assert client.connect.await_args.kwargs["allow_reconnect"] is False


@pytest.mark.asyncio
async def test_timing_drops_queued_and_incident_window_on_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import asyncio

    from core.infrastructure import timing_stream as ts

    monkeypatch.setenv("WIND_HUB_TRACE_NATS", "nats://localhost:4222")
    monkeypatch.setenv("WIND_HUB_TIMING_SINK_KEY", "b" * 32)
    monkeypatch.setenv("WIND_HUB_TRACE_MODE", "incident")
    client = Mock(is_connected=True, connect=AsyncMock(), close=AsyncMock())
    pub = AsyncMock(side_effect=TimeoutError())
    client.jetstream.return_value.publish = pub
    monkeypatch.setattr(ts, "Client", lambda: client)
    sink = archive.start_timing("SINK", "farm")
    assert sink
    diag = sink.diagnostics

    def send(at: int, verbose: bool = False) -> None:
        assert sink
        sink.timing(
            device="d",
            signal="receive",
            at=at,
            revision="r",
            detail={"T06": str(at)},
            verbose=verbose,
        )

    send(1)
    await asyncio.sleep(0)
    send(2, True)
    send(3)
    send(4)
    async with asyncio.timeout(1):
        while not diag.loss["unconfirmed"]:
            await asyncio.sleep(0.001)
    send(5)
    assert diag.loss["offline"] == diag.loss["disconnected"] == 0
    assert diag._queue.qsize() == 3 and len(diag._recent) == 1
    pub.assert_awaited_once()
    await sink.close()
    assert sink._task is None


@pytest.mark.asyncio
async def test_stalled_publish_does_not_hold_shutdown(monkeypatch: pytest.MonkeyPatch) -> None:
    import asyncio

    from core.infrastructure import timing_stream as ts

    monkeypatch.setenv("WIND_HUB_TRACE_NATS", "nats://localhost:4222")
    monkeypatch.setenv("WIND_HUB_TIMING_SINK_KEY", "c" * 32)
    monkeypatch.setenv("WIND_HUB_TRACE_MODE", "full")
    entered = asyncio.Event()

    async def blocked(*args: object, **kwargs: object) -> None:
        entered.set()
        await asyncio.Event().wait()

    client = Mock(is_connected=True, connect=AsyncMock(), close=AsyncMock())
    client.jetstream.return_value.publish = AsyncMock(side_effect=blocked)
    monkeypatch.setattr(ts, "Client", lambda: client)
    sink = archive.start_timing("SINK", "farm")
    assert sink is not None
    await asyncio.sleep(0)
    for i in range(20):
        sink.timing(
            device="d", signal="receive", at=i + 1, revision="r", detail={"T06": str(i + 1)}
        )
    async with asyncio.timeout(1):
        await entered.wait()
        await sink.close()
    # 未发送记录只在停机排空超时后才计为丢失。
    assert sink.diagnostics.loss["disconnected"] == 0
    assert sink.diagnostics.loss["shutdown"] == 19
    assert sink.diagnostics.loss["connection_errors"] == 1
    assert sink.diagnostics.loss["unconfirmed"] == 1
    assert sink.diagnostics.confirmed == 0
    client.jetstream.return_value.publish.assert_awaited_once()


@pytest.mark.asyncio
async def test_control_burst_survives_diagnostics_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WIND_HUB_TRACE_ENDPOINT", "localhost:51110")
    monkeypatch.setenv("WIND_HUB_STORAGE_EM_TOKEN", "x" * 32)
    monkeypatch.setenv("WIND_HUB_TRACE_MODE", "off")
    ids: list[str] = []

    def append(batch: pb.ControlBatch, **kwargs: object) -> pb.ArchiveAck:
        assert 0 < len(batch.records) <= 512
        ids.extend(r.evidence_id for r in batch.records)
        return pb.ArchiveAck(item_status=["stored"] * len(batch.records))

    call = AsyncMock(side_effect=append)
    monkeypatch.setattr(rpc, "StorageServiceStub", lambda _: Mock(AppendControl=call))
    sender = archive.ControlArchive("EM", "farm")
    sender.start()
    for i in range(8193):
        sender.offer(
            device="d",
            stage="compute",
            signal="p",
            value=i,
            source_ns=i + 1,
            unit="W",
            revision="a" * 64,
        )
    assert not sender.complete
    await sender.close()
    assert sender.complete and len(set(ids)) == 8193 and call.await_count == 17
