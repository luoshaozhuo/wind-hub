"""核对重试后的唯一确认分母与停机归档摘要。"""

from unittest.mock import AsyncMock, Mock

import pytest

from core.infrastructure import control_archive as archive

pytestmark = [pytest.mark.unit, pytest.mark.reliability]


@pytest.mark.asyncio
async def test_timing_preserves_business_capacity_and_origin(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import asyncio
    import json

    from core.infrastructure import timing_stream as ts

    monkeypatch.setenv("WIND_HUB_TRACE_NATS", "nats://localhost:4222")
    monkeypatch.setenv("WIND_HUB_TIMING_EM_KEY", "b" * 32)
    monkeypatch.setenv("WIND_HUB_TRACE_MODE", "full")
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
    pub.assert_not_called()
    async with asyncio.timeout(1):
        while diag.confirmed != 2:
            await asyncio.sleep(0.001)
    await sender.close()
    assert archive.timing_sink("EM") is None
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
