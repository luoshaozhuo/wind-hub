"""核对重试后的唯一确认分母与停机归档摘要。"""

import logging
from unittest.mock import AsyncMock, Mock

import pytest

from contracts import storage_service_pb2 as pb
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
    monkeypatch.setattr(archive.rpc, "StorageServiceStub", lambda _: Mock(AppendControl=call))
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
    assert [r.seq for r in call.await_args.args[0].records] == [2]
    assert "2:duplicate" in caplog.text and "produced=3 confirmed=2 dropped=1" in caplog.text
    assert "x" * 32 not in caplog.text
