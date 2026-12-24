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

    monkeypatch.setenv("WIND_HUB_TRACE_ENDPOINT", "localhost:51110")
    monkeypatch.setenv("WIND_HUB_STORAGE_SINK_TOKEN", "a" * 32)
    monkeypatch.setenv("WIND_HUB_TRACE_MODE", "full")
    call = AsyncMock(return_value=pb.ArchiveAck(item_status=["stored"] * 3))
    monkeypatch.setattr(rpc, "StorageServiceStub", lambda _: Mock(AppendControl=call))
    sink = archive.ControlArchive("SINK", "farm")
    sink._queue = asyncio.Queue(4)
    sink.start()
    assert archive.timing_sink("SINK") is sink
    for n in range(3):
        sink.timing(
            device="d",
            signal="receive",
            at=100 + n,
            cycle="batch",
            revision="v",
            detail={"T06": str(100 + n)},
            verbose=True,
        )
    assert sink.dropped == 1 and sink._queue.qsize() == 2
    sink.offer(
        device="d",
        stage="sink_timing",
        signal="other",
        source_ns=999,
        unit="s",
        value=1,
        revision="v",
    )
    await sink.close()
    assert archive.timing_sink("SINK") is None
    assert call.await_args is not None
    records = call.await_args.args[0].records
    assert json.loads(records[0].value.value_text) == {"T06": "100"}
    assert records[0].cycle_id == "batch" and records[-1].signal_id == "other"
