"""CollectorPublisher（编码帧管线）组件测试。

Fake NATS 只隔离传输 I/O，批次封装、背压、过期、重投身份与计数语义均为
真实生产代码路径。真实 NATS/JetStream 链路见 integration 层测试。
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any

import pytest

from collector.infrastructure.adapters.outbound.publisher import CollectorPublisher
from core.application import ProtocolSample
from tests.support.frame import unpack
from tests.support.semantic_identity import synthetic_device_config_id

pytestmark = [pytest.mark.module, pytest.mark.mock_service, pytest.mark.overload]


class FakeJetStream:
    def __init__(self, client: FakeNatsClient) -> None:
        self._client = client

    async def publish(
        self, subject: str, payload: bytes, timeout: float, headers: dict[str, str]
    ) -> None:
        self._client.jetstream_calls.append(
            {"subject": subject, "payload": payload, "timeout": timeout, "headers": headers}
        )
        if self._client.fail_next:
            self._client.fail_next -= 1
            raise ConnectionError("simulated JetStream outage")


class FakeNatsClient:
    def __init__(self) -> None:
        self.is_connected = True
        self.published: list[dict[str, Any]] = []
        self.jetstream_calls: list[dict[str, Any]] = []
        self.fail_next = 0
        self.closed = False
        self.drained = False

    async def subscribe(self, subject: str, *, cb: Any, **kwargs: Any) -> None:
        self.cb = cb

    async def publish(
        self, subject: str, payload: bytes, reply: str = "", headers: dict[str, str] | None = None
    ) -> None:
        if reply:
            assert headers
            await self.jetstream().publish(subject, payload, 2.0, headers)
            await self.cb(SimpleNamespace(subject=reply, data=b'{"stream":"WH_HISTORY","seq":1}'))
            return
        self.published.append({"subject": subject, "payload": payload})

    def jetstream(self) -> FakeJetStream:
        return FakeJetStream(self)

    async def drain(self) -> None:
        self.drained = True

    async def close(self) -> None:
        self.closed = True


@pytest.fixture
def fake_nats(monkeypatch: pytest.MonkeyPatch) -> FakeNatsClient:
    client = FakeNatsClient()

    async def fake_connect(**kwargs: Any) -> FakeNatsClient:
        client.connect_kwargs = kwargs  # type: ignore[attr-defined]
        return client

    import nats

    monkeypatch.setattr(nats, "connect", fake_connect)
    return client


DEVICE_TYPE = "wind_turbine"
# 合成语义身份：线协议只接受内容哈希 ID，不使用已退役的版本字符串。
POINT_TABLE = "pt_" + "a" * 64


def _sample(point_id: str = "power", *, age_ms: int = 0, value: object = 1200) -> ProtocolSample:
    return ProtocolSample(
        point_id=point_id,
        value=value,  # type: ignore[arg-type]
        timestamp=datetime.now(UTC) - timedelta(milliseconds=age_ms),
    )


def _publisher(delivery: str = "realtime", **kwargs: Any) -> CollectorPublisher:
    options: dict[str, Any] = {
        "servers": ["nats://127.0.0.1:4222"],
        "site_id": "farm-a",
        "collector_id": "collector-1",
        "delivery": delivery,
        "capacity": 8,
    }
    options.update(kwargs)
    return CollectorPublisher(**options)


async def _publish(
    publisher: CollectorPublisher,
    device_id: str,
    samples: tuple[ProtocolSample, ...],
    *,
    device_type: str = DEVICE_TYPE,
    point_table_id: str = POINT_TABLE,
    task_id: str = "task-component",
    sample_time: datetime | None = None,
) -> None:
    """Drive the current acquisition entry with exact-version contract inputs."""
    await publisher.publish(
        device_id,
        samples,
        device_type=device_type,
        point_table_id=point_table_id,
        task_id=task_id,
        device_config_id=synthetic_device_config_id(f"device-{device_id}"),
        sample_time=sample_time or datetime.now(UTC),
        expected_point_ids=tuple(dict.fromkeys(sample.point_id for sample in samples))
        or ("empty",),
    )


def test_constructor_validates_delivery_servers_limits_and_staleness() -> None:
    with pytest.raises(ValueError, match="delivery"):
        _publisher("kafka")
    with pytest.raises(ValueError, match="servers"):
        CollectorPublisher(servers=[], site_id="f", collector_id="c", delivery="realtime")
    with pytest.raises(ValueError, match="batch limits"):
        _publisher(max_samples_per_batch=0)
    with pytest.raises(ValueError, match="staleness"):
        _publisher("realtime", max_staleness_ms=0)
    with pytest.raises(ValueError, match="subject token"):
        _publisher(site_id="bad site")


@pytest.mark.asyncio
async def test_realtime_source_batch_becomes_one_nats_publish(fake_nats: FakeNatsClient) -> None:
    publisher = _publisher()
    await publisher.start()
    await _publish(
        publisher,
        "wtg-01",
        (_sample("p1"), _sample("p2")),
        device_type=DEVICE_TYPE,
        point_table_id=POINT_TABLE,
        task_id="task-component",
    )
    await publisher.stop()
    assert len(fake_nats.published) == 1
    record = fake_nats.published[0]
    assert record["subject"] == "wh.live.batch.task-component.wtg-01"
    assert publisher.published == 1
    assert publisher.published_samples == 2
    assert publisher.client_submitted == 1
    assert fake_nats.jetstream_calls == []


@pytest.mark.asyncio
async def test_reliable_uses_jetstream_with_stable_nats_msg_id(
    fake_nats: FakeNatsClient,
) -> None:
    publisher = _publisher("reliable")
    await publisher.start()
    await _publish(
        publisher,
        "wtg-01",
        (_sample("p1"),),
        device_type=DEVICE_TYPE,
        point_table_id=POINT_TABLE,
        task_id="task-component",
    )
    await publisher.stop()
    assert len(fake_nats.jetstream_calls) == 1
    call = fake_nats.jetstream_calls[0]
    assert call["subject"] == "wh.hist.batch.task-component.wtg-01"
    assert call["headers"]["Nats-Msg-Id"]
    assert publisher.pubacked == 1
    assert publisher.pubacked_samples == 1


@pytest.mark.asyncio
async def test_reliable_retry_keeps_original_batch_identity(fake_nats: FakeNatsClient) -> None:
    publisher = _publisher("reliable")
    fake_nats.fail_next = 2  # 前两次 PubAck 失败，第三次成功
    await publisher.start()
    await _publish(
        publisher,
        "wtg-01",
        (_sample("p1"),),
        device_type=DEVICE_TYPE,
        point_table_id=POINT_TABLE,
        task_id="task-component",
    )
    deadline = asyncio.get_event_loop().time() + 10
    while not fake_nats.jetstream_calls and asyncio.get_event_loop().time() < deadline:
        await asyncio.sleep(0.02)
    await publisher.stop()
    assert len(fake_nats.jetstream_calls) == 3
    msg_ids = {call["headers"]["Nats-Msg-Id"] for call in fake_nats.jetstream_calls}
    assert msg_ids == {fake_nats.jetstream_calls[0]["headers"]["Nats-Msg-Id"]}
    payloads = {call["payload"] for call in fake_nats.jetstream_calls}
    assert payloads == {fake_nats.jetstream_calls[0]["payload"]}
    assert publisher.pubacked == 1
    assert publisher.unconfirmed >= 1


@pytest.mark.asyncio
async def test_realtime_backpressure_drops_without_raising(fake_nats: FakeNatsClient) -> None:
    publisher = _publisher(capacity=1)
    # 不启动消费循环：队列只能容纳 1 批，第二批走背压丢弃路径。
    await _publish(
        publisher,
        "wtg-01",
        (_sample("p1"),),
        device_type=DEVICE_TYPE,
        point_table_id=POINT_TABLE,
        task_id="task-component",
    )
    await _publish(
        publisher,
        "wtg-01",
        (_sample("p2"),),
        device_type=DEVICE_TYPE,
        point_table_id=POINT_TABLE,
        task_id="task-component",
    )
    assert publisher.backpressure == 1
    assert publisher.dropped == 1
    assert publisher.not_attempted == 1
    await publisher.start()
    await publisher.stop()
    assert len(fake_nats.published) == 1


@pytest.mark.asyncio
async def test_overflow_preserves_oldest_reliable_frame(
    fake_nats: FakeNatsClient,
) -> None:
    publisher = _publisher("reliable", capacity=1, enqueue_timeout_s=0.05)
    await _publish(
        publisher,
        "wtg-01",
        (_sample("p1"),),
        device_type=DEVICE_TYPE,
        point_table_id=POINT_TABLE,
        task_id="task-component",
    )
    await _publish(
        publisher,
        "wtg-01",
        (_sample("p2"),),
        device_type=DEVICE_TYPE,
        point_table_id=POINT_TABLE,
        task_id="task-component",
    )
    assert publisher.dropped == 1
    assert unpack(publisher._queue.pending()[0]).samples[0].point_id == "p1"
    assert publisher.not_attempted >= 1
    assert publisher.backpressure == 1


@pytest.mark.asyncio
async def test_reliable_split_rejection_never_publishes_accepted_prefix(
    fake_nats: FakeNatsClient,
) -> None:
    """A rejected acquisition event must not leave a publishable queued prefix.

    v4 reliable batches are complete device cycles without splitting, so an
    event that would need a split is rejected whole before queue admission.
    """
    publisher = _publisher("reliable", capacity=2, max_samples_per_batch=1, enqueue_timeout_s=0.01)
    with pytest.raises(ValueError, match="acquisition batch rejected"):
        await _publish(
            publisher,
            "wtg-01",
            (_sample("p0"), _sample("p1")),
        )

    await publisher.start()
    await publisher.stop()
    assert fake_nats.jetstream_calls == [], "rejected source event published its queued prefix"


@pytest.mark.asyncio
async def test_reliable_oversized_rejection_preserves_other_queued_events(
    fake_nats: FakeNatsClient,
) -> None:
    publisher = _publisher("reliable", capacity=2, max_samples_per_batch=1)
    await _publish(
        publisher,
        "wtg-existing",
        (_sample("existing"),),
    )
    with pytest.raises(ValueError, match="acquisition batch rejected"):
        await _publish(
            publisher,
            "wtg-rejected",
            tuple(_sample(f"p{i}") for i in range(3)),
        )

    await publisher.start()
    await publisher.stop()
    assert len(fake_nats.jetstream_calls) == 1
    assert fake_nats.jetstream_calls[0]["subject"].endswith(".wtg-existing")
    assert publisher.not_attempted == 1
    assert publisher.failed == 1


@pytest.mark.asyncio
async def test_overflow_rejects_new_event_without_waiting(
    fake_nats: FakeNatsClient,
) -> None:
    publisher = _publisher("reliable", capacity=1, max_samples_per_batch=2, enqueue_timeout_s=1.0)
    await _publish(
        publisher,
        "wtg-existing",
        (_sample("e0"), _sample("e1")),
    )
    accepted = asyncio.create_task(
        _publish(
            publisher,
            "wtg-split",
            (_sample("p0"), _sample("p1")),
        )
    )
    await asyncio.sleep(0)
    assert accepted.done() and publisher.dropped == 1

    await publisher.start()
    await asyncio.wait_for(accepted, timeout=1)
    await publisher.stop()
    assert len(fake_nats.jetstream_calls) == 1
    assert fake_nats.jetstream_calls[0]["subject"].endswith(".wtg-existing")
    assert publisher.pubacked_samples == 2


@pytest.mark.asyncio
async def test_reliable_concurrent_publishers_and_stop_drain_complete_events(
    fake_nats: FakeNatsClient,
) -> None:
    publisher = _publisher("reliable", capacity=4, max_samples_per_batch=2, enqueue_timeout_s=1.0)
    publications = [
        asyncio.create_task(
            _publish(
                publisher,
                f"wtg-{index}",
                (_sample(f"p{index}-0"), _sample(f"p{index}-1")),
            )
        )
        for index in range(4)
    ]
    await asyncio.sleep(0)
    await publisher.start()
    await asyncio.wait_for(asyncio.gather(*publications), timeout=1)
    await publisher.stop()

    assert len(fake_nats.jetstream_calls) == 4
    assert publisher.pubacked_samples == 8
    assert publisher._queue.empty()
    await asyncio.wait_for(publisher._queue.join(), 1)


@pytest.mark.asyncio
async def test_realtime_expired_batch_is_dropped_and_counted(
    fake_nats: FakeNatsClient,
) -> None:
    publisher = _publisher(max_staleness_ms=100)
    await publisher.start()
    await _publish(
        publisher,
        "wtg-01",
        (_sample("p1"),),
        sample_time=datetime.now(UTC) - timedelta(milliseconds=1000),
    )
    await publisher.stop()
    assert publisher.expired == 1
    assert publisher.dropped == 1
    assert fake_nats.published == []


@pytest.mark.asyncio
async def test_duplicate_point_id_rejected_before_queueing(
    fake_nats: FakeNatsClient,
) -> None:
    publisher = _publisher()
    with pytest.raises(ValueError, match="rejected"):
        await _publish(
            publisher,
            "wtg-01",
            (_sample("p1"), _sample("p1")),
            device_type=DEVICE_TYPE,
            point_table_id=POINT_TABLE,
            task_id="task-component",
        )
    assert publisher.failed == 1
    assert publisher.not_attempted == 1
    await publisher.start()
    await publisher.stop()
    assert fake_nats.published == []


@pytest.mark.asyncio
async def test_oversized_source_event_is_rejected_intact(
    fake_nats: FakeNatsClient,
) -> None:
    publisher = _publisher(max_samples_per_batch=2)
    await publisher.start()
    with pytest.raises(ValueError, match="max_samples"):
        await _publish(
            publisher,
            "wtg-01",
            tuple(_sample(f"p{i}") for i in range(5)),
            device_type=DEVICE_TYPE,
            point_table_id=POINT_TABLE,
            task_id="task-component",
        )
    await publisher.stop()
    assert not fake_nats.published
    assert publisher.published_samples == 0


@pytest.mark.asyncio
async def test_stop_releases_connection(fake_nats: FakeNatsClient) -> None:
    publisher = _publisher()
    await publisher.start()
    await _publish(
        publisher,
        "wtg-01",
        (_sample("p1"),),
        device_type=DEVICE_TYPE,
        point_table_id=POINT_TABLE,
        task_id="task-component",
    )
    await publisher.stop()
    assert fake_nats.drained and fake_nats.closed


@pytest.mark.asyncio
async def test_unified_puback_without_audit(fake_nats: FakeNatsClient) -> None:
    publisher = _publisher("reliable", confirmed_tasks=frozenset({"task-component"}))
    await publisher.start()
    await _publish(publisher, "wtg-01", (_sample("p1"),))
    await publisher.stop()
    assert publisher.pubacked == 1 and len(fake_nats.jetstream_calls) == 1
    assert fake_nats.jetstream_calls[0]["headers"]["Nats-Msg-Id"]
    assert fake_nats.drained and fake_nats.closed


@pytest.mark.asyncio
async def test_mixed_publish_during_reliable_wait(
    fake_nats: FakeNatsClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """可靠确认悬而未决时，实时帧独立发出，重试仍使用原身份。"""
    waiting, release, live = asyncio.Event(), asyncio.Event(), asyncio.Event()
    send = FakeJetStream.publish
    publish = fake_nats.publish

    async def delayed(self: FakeJetStream, *args: Any, **kwargs: Any) -> None:
        waiting.set()
        await release.wait()
        await send(self, *args, **kwargs)

    async def observed(subject: str, payload: bytes, **kwargs: Any) -> None:
        await publish(subject, payload, **kwargs)
        if not kwargs:
            live.set()

    monkeypatch.setattr(FakeJetStream, "publish", delayed)
    monkeypatch.setattr(fake_nats, "publish", observed)
    fake_nats.fail_next = 2
    publisher = _publisher("reliable", confirmed_tasks=frozenset({"history"}))
    await publisher.start()
    try:
        await _publish(publisher, "d1", (_sample(),), task_id="history")
        await asyncio.wait_for(waiting.wait(), 2)
        await _publish(publisher, "d2", (_sample(),), task_id="live")
        await asyncio.wait_for(live.wait(), 1)
        assert not fake_nats.jetstream_calls
        assert publisher.client_submitted == 1
    finally:
        release.set()
        await publisher.stop()
    assert publisher.pubacked == 1 and publisher.unconfirmed == 2
    assert len(fake_nats.jetstream_calls) == 3
    assert len({c["headers"]["Nats-Msg-Id"] for c in fake_nats.jetstream_calls}) == 1


@pytest.mark.asyncio
async def test_mixed_capacity_and_source_expiry(fake_nats: FakeNatsClient) -> None:
    publisher = _publisher("reliable", confirmed_tasks=frozenset({"history"}), capacity=2)
    await _publish(publisher, "d1", (_sample(),), task_id="history")
    await _publish(
        publisher,
        "d2",
        (_sample(),),
        task_id="live",
        sample_time=datetime.now(UTC) - timedelta(seconds=1),
    )
    await _publish(publisher, "d3", (_sample(),), task_id="history")
    assert [b.device_id for b in publisher._queue.pending()] == ["d1", "d2", "d3"]
    await publisher.start()
    await publisher.stop()
    assert publisher.backpressure == 0 and publisher.expired == 1 and publisher.pubacked == 2
    assert not fake_nats.published


@pytest.mark.asyncio
async def test_mixed_expiry_after_connect(
    fake_nats: FakeNatsClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """建连占用剩余有效期后，实时帧不能继续发送。"""
    from unittest.mock import Mock

    from collector.infrastructure.adapters.outbound import publisher as adapter

    clock = Mock()
    start = datetime.now(UTC)
    clock.now.side_effect = [start, start + timedelta(milliseconds=500)]
    monkeypatch.setattr(adapter, "datetime", clock)
    publisher = _publisher("reliable", confirmed_tasks=frozenset({"history"}))
    await _publish(publisher, "d2", (_sample(),), task_id="live", sample_time=start)
    await publisher.start()
    await publisher.stop()
    assert publisher.expired == 1 and not fake_nats.published


@pytest.mark.asyncio
async def test_ack_order_invalid_reply_and_stop_ownership(
    fake_nats: FakeNatsClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """在途耗尽、停止超时、错误流、未知回复和重复回复均不能误释放。"""
    from collector.infrastructure.adapters.outbound.dispatch import Limits

    replies: list[str] = []

    async def hold(subject: str, payload: bytes, reply: str, headers: dict[str, str]) -> None:
        replies.append(reply)

    monkeypatch.setattr(fake_nats, "publish", hold)
    pub = _publisher("reliable", limits=Limits(max_inflight_messages=2), shutdown_timeout_s=0.1)
    await pub.start()
    for n in range(3):
        await _publish(pub, f"d{n}", (_sample(),))
    stopping = asyncio.create_task(pub.stop())
    async with asyncio.timeout(2):
        while pub.last_error != "ReliableDrainTimeout":
            await asyncio.sleep(0.01)
    assert not stopping.done()
    assert len(replies) == 2 and pub.transport_status()["reliable_queued"] == 1

    async def ack(subject: str, data: bytes = b'{"stream":"WH_HISTORY","seq":3}') -> None:
        await fake_nats.cb(SimpleNamespace(subject=subject, data=data))

    await ack("unknown")
    await ack(replies[0], b'{"stream":"wrong","seq":1}')
    await ack(replies[0], b'{"stream":"WH_HISTORY","seq":false}')
    assert pub.pubacked == 0 and pub.transport_status()["reliable_inflight"] == 2
    await ack(replies[1])
    await ack(replies[1])
    async with asyncio.timeout(1):
        while len(replies) < 3:
            await asyncio.sleep(0)
    assert pub.pubacked == 1 and pub.transport_status()["invalid_ack"] == 4
    await ack(replies[2])
    await ack(replies[0])
    await asyncio.wait_for(stopping, 2)
    assert pub.pubacked == 3 and pub.transport_status()["reliable_inflight_bytes"] == 0


@pytest.mark.asyncio
async def test_dropped_ack_reuses_identity_and_ignores_late_reply(
    fake_nats: FakeNatsClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from collector.infrastructure.adapters.outbound.dispatch import Limits

    sent: list[tuple[str, bytes, str, str]] = []

    async def hold(subject: str, payload: bytes, reply: str, headers: dict[str, str]) -> None:
        sent.append((subject, payload, headers["Nats-Msg-Id"], reply))

    monkeypatch.setattr(fake_nats, "publish", hold)
    pub = _publisher("reliable", limits=Limits(puback_timeout_s=1))
    await pub.start()
    await _publish(pub, "d", (_sample(),))
    await _publish(pub, "d", (_sample(value=2000),))
    async with asyncio.timeout(4):
        while len(sent) < 2:
            await asyncio.sleep(0.01)
    assert sent[0][:3] == sent[1][:3] and sent[0][3] != sent[1][3]
    for index in (0, 1):
        await fake_nats.cb(
            SimpleNamespace(
                subject=sent[index][3], data=b'{"stream":"WH_HISTORY","seq":1,"duplicate":true}'
            )
        )
        assert pub.pubacked == index
    # 旧应答不能释放设备。只有首帧有效确认后才可发送同设备下一帧。
    async with asyncio.timeout(2):
        while len(sent) < 3:
            await asyncio.sleep(0.005)
    assert sent[2][0] == sent[0][0] and sent[2][2] != sent[0][2]
    await fake_nats.cb(SimpleNamespace(subject=sent[2][3], data=b'{"stream":"WH_HISTORY","seq":2}'))
    await pub.stop()
    assert pub.pubacked == 2
    assert pub.transport_status()["retries"] == 1
