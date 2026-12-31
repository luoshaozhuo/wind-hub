"""诊断独立消息路径，覆盖 ACK 边界、签名、重复和原代次拒绝。"""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from contracts import storage_service_pb2 as pb
from core.infrastructure.timing_stream import Mark, TimingPublisher, decode
from sink_service.infrastructure.timing_bridge import forward
from storage_service.infrastructure.adapters.inbound.timing_consumer import consume_page
from tests.support.functional_archive import verify

pytestmark = [pytest.mark.cross_module, pytest.mark.reliability]


def encoded() -> tuple[str, bytes]:
    sender = TimingPublisher("EM", "simulation", "full")
    sender._key = b"k" * 32
    return sender._encode(
        Mark("WTG_SIM01", "target", 100, "r", "cycle", "", "", {"T15": "100"}, 101)
    )


@pytest.mark.asyncio
async def test_confirm_after_write_only() -> None:
    topic, data = encoded()
    msg = SimpleNamespace(subject=topic, data=data, ack=AsyncMock(), term=AsyncMock())
    producer = AsyncMock()
    producer.send_and_wait.side_effect = TimeoutError()
    with pytest.raises(TimeoutError):
        await forward([msg], producer, "simulation")
    msg.ack.assert_not_called()
    producer.send_and_wait.side_effect = None
    await forward([msg], producer, "simulation")
    msg.ack.assert_awaited_once()
    send = producer.send_and_wait.await_args
    assert send and send.args == ("control_trace", data)
    item = SimpleNamespace(key=send.kwargs["key"], value=data, offset=5)
    consumer = AsyncMock()
    consumer.getmany.return_value = {0: [item]}
    write = AsyncMock()
    keys = {"EM": b"k" * 32}
    for status in ([], ["conflict"], ["retryable"]):
        write.return_value = pb.ArchiveAck(item_status=status)
        with pytest.raises(RuntimeError):
            await consume_page(consumer, write, "simulation", keys)
        consumer.commit.assert_not_called()
    for success in ("stored", "duplicate"):
        write.return_value = pb.ArchiveAck(item_status=[success])
        consumer.highwater = lambda _: 12
        due: dict[int, float] = {}
        await consume_page(consumer, write, "simulation", keys, next_report=due)
        assert due[0] > 0
        consumer.commit.assert_awaited_with({0: 6})
    assert write.await_args is not None
    from storage_service.infrastructure.adapters.outbound.control_trace import ArchiveItem

    record = decode(data, "simulation", keys)
    assert write.await_args.args[0] == [ArchiveItem.prepare(record)]
    log = f"Timing final role=EM instance={record.instance_id} attempted=1 confirmed=1 dropped=0"
    assert verify([log], [record]) == {record.instance_id: 1}
    for invalid in [log.replace("dropped=0", "dropped=1"), log.replace("role=EM", "role=SINK")]:
        with pytest.raises(ValueError):
            verify([invalid], [record])
    with pytest.raises(ValueError):
        verify([log], [])
    write.reset_mock()
    await consume_page(consumer, write, "simulation", {"EM": b"x" * 32})
    await consume_page(consumer, write, "other", keys)
    item.value = bytes([data[0] ^ 1]) + data[1:]
    await consume_page(consumer, write, "simulation", keys)
    write.assert_not_called()
    msg.subject += ".wrong"
    await forward([msg], producer, "simulation")
    msg.term.assert_awaited_once()


@pytest.mark.real_service
@pytest.mark.asyncio
async def test_real_jetstream_connection_epoch(
    nats_service: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """首次连接及重连前尚未发送的时序应按序发出，已确认的记录不得重投。"""
    import asyncio
    import secrets

    import nats

    from core.infrastructure.control_archive import start_timing
    from core.infrastructure.timing_stream import decode, stream_name
    from sink_service.infrastructure.timing_bridge import bind

    farm = "timing_" + secrets.token_hex(12)
    secret = secrets.token_hex(32)
    monkeypatch.setenv("WIND_HUB_TRACE_NATS", nats_service)
    monkeypatch.setenv("WIND_HUB_TIMING_SINK_KEY", secret)
    monkeypatch.setenv("WIND_HUB_TRACE_MODE", "full")
    broker = await nats.connect(nats_service, allow_reconnect=False)
    js = broker.jetstream()
    try:
        sub = await bind(js, farm)
        try:
            sender = start_timing("SINK", farm)
            assert sender is not None
            diag = sender.diagnostics

            def offer(i: int) -> None:
                assert sender is not None
                sender.timing(
                    device="d",
                    signal="receive",
                    at=i,
                    cycle=str(i),
                    revision="r",
                    detail={"T06": str(i)},
                    verbose=True,
                )

            try:
                offer(1)
                for i in range(1, 5):
                    if i == 3:
                        assert diag._client is not None
                        await diag._client.close()
                    if i != 1:
                        offer(i)
                    (msg,) = await sub.fetch(1, timeout=3)
                    row = decode(msg.data, farm, {"SINK": secret.encode()})
                    assert row.cycle_id == str(i)
                    await msg.ack_sync()
                    async with asyncio.timeout(2):
                        while diag.confirmed != i:
                            await asyncio.sleep(0.01)
                assert diag.loss["offline"] == 0 and diag.confirmed == diag.sequence == 4
                assert (await js.stream_info(stream_name(farm))).state.messages == 0
            finally:
                await sender.close()
        finally:
            await js.delete_stream(stream_name(farm))
    finally:
        await broker.close()


@pytest.mark.parametrize(
    ("role", "prefix", "field"),
    [
        ("COLLECTOR", "dev_", "device_config_id"),
        ("SINK", "dev_", "device_config_id"),
        ("SINK", "pt_", "point_table_id"),
    ],
)
def test_timing_revision_fits_storage_without_losing_identity(
    role: str, prefix: str, field: str
) -> None:
    import json

    from core.infrastructure.timing_stream import decode
    from storage_service.infrastructure.adapters.outbound.control_trace import _fields

    sender = TimingPublisher(role, "simulation", "full")
    sender._key = b"k" * 32
    digest = "a" * 64
    mark = Mark("WTG_SIM01", "read", 100, prefix + digest, "batch", "", "", {"T02": "100"}, 101)
    _, data = sender._encode(mark)
    row = decode(data, "simulation", {role: sender._key})
    _fields(row)
    assert row.config_hash == digest
    assert json.loads(row.value.value_text) == {"T02": "100", field: prefix + digest}
    assert mark.detail == {"T02": "100"}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "role,first,last",
    [
        ("COLLECTOR", "event", "publish"),
        ("COLLECTOR", "read", "publish"),
        ("SINK", "receive", "redis_write"),
    ],
)
async def test_stage_pair_limited_to_batch_and_connection(role: str, first: str, last: str) -> None:
    import asyncio
    from unittest.mock import MagicMock

    publisher = TimingPublisher(role, "farm", "full")
    publisher._client = MagicMock(is_connected=True)

    def send(signal: str, batch: str) -> None:
        publisher.offer(
            Mark("d", signal, 100, "r", batch, "", "", {"mode": "realtime", signal: "1"}, 101),
            True,
            False,
        )

    send(first, "a")
    send(first, "b")
    send(last, "a")
    assert publisher._queue.qsize() == 1
    pair = publisher._queue.get_nowait()
    assert isinstance(pair, Mark)
    assert pair.cycle == "a" and pair.detail[first] == pair.detail[last] == "1"
    await asyncio.sleep(0.08)
    pending = publisher._queue.get_nowait()
    assert isinstance(pending, Mark) and pending.cycle == "b"
    send(first, "c")
    publisher._discard("disconnected")
    assert publisher.loss["disconnected"] == 1
    publisher._client = MagicMock(is_connected=True)
    send(last, "c")
    fresh = publisher._queue.get_nowait()
    assert isinstance(fresh, Mark) and first not in fresh.detail


@pytest.mark.asyncio
async def test_mixed_partition_page_never_commits_partial_ack() -> None:
    _, data = encoded()
    from core.infrastructure.timing_stream import decode

    keys = {"EM": b"k" * 32}
    row = decode(data, "simulation", keys)
    key = f"simulation/{row.instance_id}/{row.device_id}".encode()
    consumer = AsyncMock()
    consumer.getmany.return_value = {
        0: [SimpleNamespace(key=key, value=data, offset=10)],
        1: [SimpleNamespace(key=key, value=data, offset=2)],
    }
    write = AsyncMock(return_value=pb.ArchiveAck(item_status=["stored"]))
    with pytest.raises(RuntimeError):
        await consume_page(consumer, write, "simulation", keys)
    consumer.commit.assert_not_called()
    write.return_value = pb.ArchiveAck(item_status=["stored", "duplicate"])
    await consume_page(consumer, write, "simulation", keys)
    consumer.commit.assert_awaited_once_with({0: 11, 1: 3})


async def test_stop_failure_cannot_restart_cancelled_timing(monkeypatch) -> None:
    """停机时即使 Kafka 关闭失败也不能重新订阅。"""
    import asyncio
    from unittest.mock import Mock

    from storage_service.infrastructure.adapters.inbound.timing_consumer import run_consumer

    monkeypatch.setenv("WIND_HUB_TRACE_KAFKA", "localhost:9092")
    monkeypatch.setenv("WIND_HUB_TRACE_FARM_ID", "farm")
    monkeypatch.setenv("WIND_HUB_TIMING_EM_KEY", "k" * 32)
    ready = asyncio.Event()

    async def start() -> None:
        ready.set()
        await asyncio.Event().wait()

    consumer = SimpleNamespace(
        subscribe=Mock(), start=start, stop=AsyncMock(side_effect=TimeoutError)
    )
    factory = Mock(return_value=consumer)
    monkeypatch.setattr("aiokafka.AIOKafkaConsumer", factory)
    task = asyncio.create_task(run_consumer(Mock(), Mock(), {"farm"}, "service"))
    await asyncio.wait_for(ready.wait(), 1)
    task.cancel()
    try:
        done, _ = await asyncio.wait({task}, timeout=1)
        assert task in done and task.cancelled()
        factory.assert_called_once()
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


async def test_shutdown_during_poll_with_suppressed_cancellation(monkeypatch) -> None:
    """客户端吞掉取消并正常返回空页时也不得继续轮询。"""
    import asyncio
    from unittest.mock import Mock

    from storage_service.infrastructure.adapters.inbound.timing_consumer import run_consumer

    monkeypatch.setenv("WIND_HUB_TRACE_KAFKA", "localhost:9092")
    monkeypatch.setenv("WIND_HUB_TRACE_FARM_ID", "farm")
    monkeypatch.setenv("WIND_HUB_TIMING_EM_KEY", "k" * 32)
    ready = asyncio.Event()

    async def poll(**kwargs):
        ready.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            return {}

    consumer = SimpleNamespace(
        subscribe=Mock(), start=AsyncMock(), stop=AsyncMock(), getmany=AsyncMock(side_effect=poll)
    )
    monkeypatch.setattr("aiokafka.AIOKafkaConsumer", Mock(return_value=consumer))
    task = asyncio.create_task(run_consumer(Mock(), Mock(), {"farm"}, "service"))
    try:
        await asyncio.wait_for(ready.wait(), 1)
        task.cancel()
        done, _ = await asyncio.wait({task}, timeout=0.5)
        assert task in done
        consumer.getmany.assert_awaited_once()
        consumer.stop.assert_awaited_once()
    finally:
        consumer.getmany.side_effect = asyncio.CancelledError
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


async def test_timing_commit_across_physical_pages() -> None:
    """尾页不明和写入中撤销均须保留整轮重放权。"""
    from core.infrastructure.timing_stream import decode

    _, data = encoded()
    keys = {"EM": b"k" * 32}
    row = decode(data, "simulation", keys)
    key = f"simulation/{row.instance_id}/{row.device_id}".encode()
    consumer = AsyncMock()
    consumer.getmany.return_value = {
        0: [SimpleNamespace(key=key, value=data, offset=n) for n in range(129)]
    }
    write = AsyncMock(return_value=pb.ArchiveAck(item_status=["stored"] * 128 + ["unknown"]))
    with pytest.raises(RuntimeError, match="unsettled"):
        await consume_page(consumer, write, "simulation", keys)
    consumer.getmany.assert_awaited_once_with(timeout_ms=500, max_records=2048)
    write.reset_mock()
    write.return_value = pb.ArchiveAck(item_status=["duplicate"] * 129)
    with pytest.raises(RuntimeError, match="revoked"):
        await consume_page(consumer, write, "simulation", keys, valid=lambda: not write.called)
    consumer.commit.assert_not_called()
    await consume_page(consumer, write, "simulation", keys)
    consumer.commit.assert_awaited_once_with({0: 129})
