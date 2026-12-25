"""Durable Reliable outbox data-integrity contract (D6-R3 section 7).

Only a broker PubAck may retire a source batch. Every accepted acquisition
event is persisted to SQLite before queue admission, survives crashes and
replays with its original identity, and is never silently dropped.
"""

from __future__ import annotations

import asyncio
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import nats
import pytest

from collector.infrastructure.adapters.outbound.publisher import CollectorPublisher
from collector.infrastructure.adapters.outbound.reliable_outbox import ReliableOutbox
from contracts.sample_batch import SampleBatch, SampleItem

pytestmark = [pytest.mark.module, pytest.mark.mock_service]


_NOW = datetime.now(UTC)

# 合成语义身份：线协议只接受内容哈希 ID，不使用已退役的版本字符串。
_POINT_TABLE_ID = "pt_" + "a" * 64
_DEVICE_CONFIG_ID = "dev_" + "b" * 64


def _item(
    point_id: str = "power", *, sample_id: str = "sample-1", value: object = 1200
) -> SampleItem:
    return SampleItem(
        point_id=point_id,
        sample_id=sample_id,
        value=value,  # type: ignore[arg-type]
        quality="good",
        sample_time=_NOW,
    )


def _batch(
    batch_id: str = "batch-0001",
    *,
    points: tuple[str, ...] = ("power",),
    device_id: str = "wtg-01",
) -> SampleBatch:
    return SampleBatch(
        batch_id=batch_id,
        mode="reliable",
        wind_farm_id="farm-a",
        collector_id="collector-1",
        task_id="task-1",
        device_type="wind_turbine",
        device_id=device_id,
        point_table_id=_POINT_TABLE_ID,
        device_config_id=_DEVICE_CONFIG_ID,
        sample_time=_NOW,
        publish_time=_NOW,
        samples=tuple(_item(point, sample_id=f"{batch_id}-{point}") for point in points),
    )


# --- 7.1 normal path -------------------------------------------------------


def test_append_persists_before_acceptance_and_recover_round_trips(tmp_path: Path) -> None:
    outbox = ReliableOutbox(tmp_path / "outbox.sqlite3", capacity=8)
    batches = (_batch("batch-a"), _batch("batch-b", points=("power", "rpm")))
    outbox.append(batches)

    # The durable row exists before any delivery attempt.
    with sqlite3.connect(tmp_path / "outbox.sqlite3") as connection:
        rows = connection.execute("SELECT batch_id FROM pending ORDER BY seq").fetchall()
    assert rows == [("batch-a",), ("batch-b",)]

    recovered = outbox.recover()
    assert len(recovered) == 2
    assert recovered[0].batch_id == "batch-a"
    # Original sample identity and content survive the SQLite round trip.
    assert recovered[1].samples[1].sample_id == "batch-b-rpm"
    assert recovered[1].samples[0].value == 1200
    assert recovered[1].device_id == "wtg-01"
    assert recovered[1].collector_id == "collector-1"
    assert recovered[1].mode == "reliable"
    outbox.close()


def test_whole_acquisition_event_is_atomic(tmp_path: Path) -> None:
    outbox = ReliableOutbox(tmp_path / "outbox.sqlite3", capacity=4)
    event = (_batch("event-1"), _batch("event-2"), _batch("event-3"))
    outbox.append(event)
    assert len(outbox.recover()) == 3

    # An event that would exceed capacity is refused whole, not partially.
    with pytest.raises(RuntimeError, match="capacity exhausted"):
        outbox.append((_batch("event-4"), _batch("event-5")))
    recovered = outbox.recover()
    assert [batch.batch_id for batch in recovered] == ["event-1", "event-2", "event-3"]
    outbox.close()


def test_acknowledge_retires_only_the_confirmed_batch(tmp_path: Path) -> None:
    outbox = ReliableOutbox(tmp_path / "outbox.sqlite3", capacity=8)
    outbox.append((_batch("keep"), _batch("retire")))
    outbox.acknowledge("retire")
    assert [batch.batch_id for batch in outbox.recover()] == ["keep"]
    outbox.close()


def test_duplicate_batch_id_is_rejected_by_unique_constraint(tmp_path: Path) -> None:
    outbox = ReliableOutbox(tmp_path / "outbox.sqlite3", capacity=8)
    outbox.append((_batch("dup"),))
    with pytest.raises(sqlite3.IntegrityError):
        outbox.append((_batch("dup"),))
    # The rejected event leaves no partial rows behind.
    assert [batch.batch_id for batch in outbox.recover()] == ["dup"]
    outbox.close()


def test_acknowledge_of_unknown_batch_is_not_silent(tmp_path: Path) -> None:
    outbox = ReliableOutbox(tmp_path / "outbox.sqlite3", capacity=8)
    outbox.append((_batch("known"),))
    with pytest.raises(RuntimeError, match="confirmation identity missing"):
        outbox.acknowledge("never-existed")
    # The failed confirmation must not retire anything.
    assert [batch.batch_id for batch in outbox.recover()] == ["known"]
    outbox.close()


def test_capacity_must_be_positive(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="capacity must be positive"):
        ReliableOutbox(tmp_path / "outbox.sqlite3", capacity=0)


def test_symlinked_outbox_path_is_refused(tmp_path: Path) -> None:
    target = tmp_path / "real.sqlite3"
    target.touch()
    link = tmp_path / "link.sqlite3"
    link.symlink_to(target)
    with pytest.raises(ValueError, match="symlink"):
        ReliableOutbox(link, capacity=8)


def test_close_releases_the_database_handle(tmp_path: Path) -> None:
    path = tmp_path / "outbox.sqlite3"
    outbox = ReliableOutbox(path, capacity=8)
    outbox.append((_batch("closed"),))
    outbox.close()
    # After close the file is still a well-formed journal a new owner can read.
    reopened = ReliableOutbox(path, capacity=8)
    assert [batch.batch_id for batch in reopened.recover()] == ["closed"]
    reopened.close()


# --- 7.2 fault windows -----------------------------------------------------


def test_restart_replays_every_unacknowledged_batch(tmp_path: Path) -> None:
    path = tmp_path / "outbox.sqlite3"
    first = ReliableOutbox(path, capacity=8)
    first.append((_batch("crash-1"), _batch("crash-2")))
    first.acknowledge("crash-1")
    # Simulated process death: no close(), the WAL still holds the truth.
    del first

    restarted = ReliableOutbox(path, capacity=8)
    replay = restarted.recover()
    assert [batch.batch_id for batch in replay] == ["crash-2"]
    restarted.close()


def test_recover_fails_closed_on_identity_mismatch(tmp_path: Path) -> None:
    path = tmp_path / "outbox.sqlite3"
    outbox = ReliableOutbox(path, capacity=8)
    outbox.append((_batch("mismatch"),))
    # Corrupt the batch identity while keeping the row decodable.
    forged = _batch("forged-identity")
    with sqlite3.connect(path) as connection:
        connection.execute(
            "UPDATE pending SET body = ? WHERE batch_id = 'mismatch'",
            (forged.model_dump_json().encode("utf-8"),),
        )
        connection.commit()
    with pytest.raises(RuntimeError, match="identity mismatch"):
        outbox.recover()
    outbox.close()


def test_recover_fails_closed_on_corrupt_body(tmp_path: Path) -> None:
    path = tmp_path / "outbox.sqlite3"
    outbox = ReliableOutbox(path, capacity=8)
    outbox.append((_batch("corrupt"),))
    with sqlite3.connect(path) as connection:
        connection.execute("UPDATE pending SET body = X'7b7d' WHERE batch_id = 'corrupt'")
        connection.commit()
    with pytest.raises(Exception):  # noqa: B017 - pydantic ValidationError or RuntimeError
        outbox.recover()
    outbox.close()


def test_recover_rejects_non_reliable_mode_rows(tmp_path: Path) -> None:
    path = tmp_path / "outbox.sqlite3"
    outbox = ReliableOutbox(path, capacity=8)
    realtime_item = SampleItem(
        point_id="power",
        sample_id="wrong-mode-power",
        value=1200,
        quality="good",
        sample_time=_NOW,
        max_staleness_ms=500,
    )
    forged = SampleBatch(
        batch_id="wrong-mode",
        mode="realtime",
        wind_farm_id="farm-a",
        collector_id="collector-1",
        task_id="task-1",
        device_type="wind_turbine",
        device_id="wtg-01",
        point_table_id=_POINT_TABLE_ID,
        device_config_id=_DEVICE_CONFIG_ID,
        sample_time=_NOW,
        publish_time=_NOW,
        samples=(realtime_item,),
    )
    with sqlite3.connect(path) as connection:
        connection.execute(
            "INSERT INTO pending(batch_id, body) VALUES('wrong-mode', ?)",
            (forged.model_dump_json().encode("utf-8"),),
        )
        connection.commit()
    with pytest.raises(RuntimeError, match="identity mismatch"):
        outbox.recover()
    outbox.close()


def test_recover_rejects_over_capacity_journal(tmp_path: Path) -> None:
    path = tmp_path / "outbox.sqlite3"
    outbox = ReliableOutbox(path, capacity=2)
    outbox.append((_batch("c1"), _batch("c2")))
    outbox.close()
    # The operator lowered the capacity; recovery must not guess what to drop.
    shrunk = ReliableOutbox(path, capacity=1)
    with pytest.raises(RuntimeError, match="exceeds configured capacity"):
        shrunk.recover()
    shrunk.close()


class _FailingConnection:
    """Proxy that fails one executemany call, then delegates to the real DB."""

    def __init__(self, inner: sqlite3.Connection, *, message: str, fail_times: int = 1) -> None:
        self._inner = inner
        self._message = message
        self._fail_times = fail_times

    @property
    def in_transaction(self) -> bool:
        return self._inner.in_transaction

    def execute(self, *args: Any, **kwargs: Any) -> Any:
        return self._inner.execute(*args, **kwargs)

    def executemany(self, *args: Any, **kwargs: Any) -> Any:
        if self._fail_times > 0:
            self._fail_times -= 1
            raise sqlite3.OperationalError(self._message)
        return self._inner.executemany(*args, **kwargs)

    def close(self) -> None:
        self._inner.close()


def test_append_rolls_back_the_whole_event_on_mid_event_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    outbox = ReliableOutbox(tmp_path / "outbox.sqlite3", capacity=8)
    outbox.append((_batch("pre"),))
    real = outbox._db
    monkeypatch.setattr(
        outbox,
        "_db",
        _FailingConnection(real, message="simulated transaction failure"),
    )
    with pytest.raises(sqlite3.OperationalError):
        outbox.append((_batch("lost-a"), _batch("lost-b")))
    monkeypatch.undo()
    assert [batch.batch_id for batch in outbox.recover()] == ["pre"]
    outbox.close()


def test_disk_full_on_append_leaves_journal_consistent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    outbox = ReliableOutbox(tmp_path / "outbox.sqlite3", capacity=8)
    outbox.append((_batch("safe"),))
    real = outbox._db
    monkeypatch.setattr(
        outbox,
        "_db",
        _FailingConnection(real, message="disk is full", fail_times=10**6),
    )
    with pytest.raises(sqlite3.OperationalError, match="disk is full"):
        outbox.append((_batch("doomed"),))
    monkeypatch.undo()
    assert [batch.batch_id for batch in outbox.recover()] == ["safe"]
    outbox.close()


# --- publisher integration -------------------------------------------------


class FakeJetStream:
    def __init__(self, client: FakeNatsClient) -> None:
        self._client = client

    async def publish(
        self, subject: str, payload: bytes, timeout: float, headers: dict[str, str]
    ) -> None:
        self._client.jetstream_calls.append({"subject": subject, "headers": headers})
        if self._client.fail_next > 0:
            self._client.fail_next -= 1
            raise ConnectionError("simulated JetStream outage")


class FakeNatsClient:
    def __init__(self) -> None:
        self.is_connected = True
        self.jetstream_calls: list[dict[str, Any]] = []
        self.fail_next = 0
        self.closed = False

    def jetstream(self) -> FakeJetStream:
        return FakeJetStream(self)

    async def drain(self) -> None:
        return None

    async def close(self) -> None:
        self.closed = True


@pytest.fixture
def fake_nats(monkeypatch: pytest.MonkeyPatch) -> FakeNatsClient:
    client = FakeNatsClient()

    async def fake_connect(**_kwargs: Any) -> FakeNatsClient:
        return client

    monkeypatch.setattr(nats, "connect", fake_connect)
    return client


def _publisher(spool: Path, **kwargs: Any) -> CollectorPublisher:
    options: dict[str, Any] = {
        "servers": ["nats://127.0.0.1:4222"],
        "site_id": "farm-a",
        "collector_id": "collector-1",
        "delivery": "reliable",
        "capacity": 8,
        "reliable_spool": spool,
        "enqueue_timeout_s": 1.0,
    }
    options.update(kwargs)
    return CollectorPublisher(**options)


def _protocol_sample(point_id: str = "power") -> Any:
    from core.application import ProtocolSample

    return ProtocolSample(point_id=point_id, value=1200, timestamp=datetime.now(UTC))


def _publish(publisher: CollectorPublisher, device_id: str = "wtg-01") -> Any:
    return publisher.publish(
        device_id,
        (_protocol_sample(),),
        device_type="wind_turbine",
        point_table_id=_POINT_TABLE_ID,
        task_id="task-1",
        device_config_id=_DEVICE_CONFIG_ID,
        sample_time=datetime.now(UTC),
        expected_point_ids=("power",),
    )


@pytest.mark.asyncio
async def test_accepted_event_is_durable_before_publication(
    fake_nats: FakeNatsClient, tmp_path: Path
) -> None:
    spool = tmp_path / "outbox.sqlite3"
    fake_nats.fail_next = 10**6  # PubAck never arrives; the batch must stay durable.
    publisher = _publisher(spool)
    await publisher.start()
    await _publish(publisher)
    # The source event is durable the moment it is accepted, before PubAck.
    outbox = ReliableOutbox(spool, capacity=8)
    assert len(outbox.recover()) == 1
    outbox.close()
    await publisher.stop()

    outbox = ReliableOutbox(spool, capacity=8)
    assert len(outbox.recover()) == 1
    outbox.close()


@pytest.mark.asyncio
async def test_puback_retires_the_durable_row(
    fake_nats: FakeNatsClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv("WIND_HUB_TRACE_LOG_ACK", "1")
    caplog.set_level("INFO")
    spool = tmp_path / "outbox.sqlite3"
    publisher = _publisher(spool)
    await publisher.start()
    await _publish(publisher)
    await publisher.stop()

    outbox = ReliableOutbox(spool, capacity=8)
    assert outbox.recover() == ()
    outbox.close()
    assert publisher.pubacked == 1
    assert (
        "Collector PubAck batch=" + fake_nats.jetstream_calls[0]["headers"]["Nats-Msg-Id"]
        in caplog.text
    )


@pytest.mark.asyncio
async def test_restart_replays_and_publishes_exactly_once(
    fake_nats: FakeNatsClient, tmp_path: Path
) -> None:
    spool = tmp_path / "outbox.sqlite3"
    fake_nats.fail_next = 10**6
    first = _publisher(spool)
    await first.start()
    await _publish(first)
    await first.stop()  # unresolved batch is retained in the durable outbox

    # A new process recovers the persisted batch and delivers it once.
    fake_nats.fail_next = 0
    second = _publisher(spool)
    await second.start()
    await second.stop()
    assert second.pubacked == 1
    outbox = ReliableOutbox(spool, capacity=8)
    assert outbox.recover() == ()
    outbox.close()


@pytest.mark.asyncio
async def test_replayed_batch_keeps_original_identity(
    fake_nats: FakeNatsClient, tmp_path: Path
) -> None:
    spool = tmp_path / "outbox.sqlite3"
    fake_nats.fail_next = 10**6
    first = _publisher(spool)
    await first.start()
    await _publish(first)
    await first.stop()
    original_id = fake_nats.jetstream_calls[0]["headers"]["Nats-Msg-Id"]

    fake_nats.fail_next = 0
    second = _publisher(spool)
    await second.start()
    await second.stop()
    # The replayed delivery reuses the original batch identity for broker dedup.
    assert fake_nats.jetstream_calls[-1]["headers"]["Nats-Msg-Id"] == original_id


@pytest.mark.asyncio
async def test_queue_capacity_matches_outbox_capacity(
    fake_nats: FakeNatsClient, tmp_path: Path
) -> None:
    spool = tmp_path / "outbox.sqlite3"
    publisher = _publisher(spool, capacity=4)
    assert publisher._queue.maxsize == 4
    outbox = ReliableOutbox(spool, capacity=4)
    assert outbox._capacity == 4
    outbox.close()


@pytest.mark.asyncio
async def test_closing_publisher_rejects_new_admission(
    fake_nats: FakeNatsClient, tmp_path: Path
) -> None:
    spool = tmp_path / "outbox.sqlite3"
    publisher = _publisher(spool)
    await publisher.start()
    publisher._closing = True
    with pytest.raises(RuntimeError, match="stopping"):
        await _publish(publisher)
    await publisher.stop()


@pytest.mark.asyncio
async def test_cancelled_publisher_task_leaves_outbox_intact(
    fake_nats: FakeNatsClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """在请求已发出但 PubAck 尚未返回时取消，重开后只能恢复同一批次。"""
    started = asyncio.Event()
    batch_ids: list[str] = []

    async def hold_ack(
        self: FakeJetStream, subject: str, payload: bytes, timeout: float, headers: dict[str, str]
    ) -> None:
        batch_ids.append(headers["Nats-Msg-Id"])
        started.set()
        await asyncio.Future[None]()

    monkeypatch.setattr(FakeJetStream, "publish", hold_ack)
    spool = tmp_path / "outbox.sqlite3"
    publisher = _publisher(spool)
    await publisher.start()
    await _publish(publisher)
    await asyncio.wait_for(started.wait(), timeout=1.0)
    assert publisher._task is not None
    publisher._task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await publisher._task
    publisher._task = None

    outbox = ReliableOutbox(spool, capacity=8)
    try:
        assert len(batch_ids) == 1
        assert [batch.batch_id for batch in outbox.recover()] == batch_ids
    finally:
        outbox.close()


@pytest.mark.asyncio
async def test_stop_timeout_keeps_batches_durable(
    fake_nats: FakeNatsClient, tmp_path: Path
) -> None:
    spool = tmp_path / "outbox.sqlite3"

    class HangingJetStream(FakeJetStream):
        async def publish(
            self, subject: str, payload: bytes, timeout: float, headers: dict[str, str]
        ) -> None:
            await asyncio.sleep(30)

    class HangingClient(FakeNatsClient):
        def jetstream(self) -> FakeJetStream:
            return HangingJetStream(self)

    client = HangingClient()

    async def fake_connect(**_kwargs: Any) -> FakeNatsClient:
        return client

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(nats, "connect", fake_connect)
    try:
        publisher = _publisher(spool)
        await publisher.start()
        await _publish(publisher)
        # stop() gives up waiting on the hanging PubAck and keeps the batch
        # durable instead of silently dropping it.
        await publisher.stop()
    finally:
        monkeypatch.undo()

    # The batch was never PubAcked, so it must remain replayable.
    outbox = ReliableOutbox(spool, capacity=8)
    assert len(outbox.recover()) == 1
    outbox.close()


@pytest.mark.asyncio
async def test_cancel_at_durable_admission_keeps_batch_owned(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from threading import Event

    publisher = _publisher(tmp_path / "cancel.db")
    outbox = publisher._outbox
    assert outbox is not None
    entered, release = Event(), Event()
    append = outbox.append

    def delayed(batches: tuple[SampleBatch, ...]) -> None:
        entered.set()
        assert release.wait(3)
        append(batches)

    monkeypatch.setattr(outbox, "append", delayed)
    task = asyncio.create_task(_publish(publisher))
    try:
        assert await asyncio.to_thread(entered.wait, 1)
        task.cancel()
        await asyncio.sleep(0)
        release.set()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert len(outbox.recover()) == 1
        assert publisher._queue.get_nowait() == outbox.recover()[0]
        publisher._queue.task_done()
    finally:
        release.set()
        await publisher.stop()


@pytest.mark.asyncio
@pytest.mark.parametrize("fail", [False, True])
async def test_concurrent_devices_share_one_full_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fail: bool
) -> None:
    publisher = _publisher(tmp_path / "wave.db")
    journal = publisher._outbox
    assert journal is not None
    commits = []
    original = journal.append

    def append(batches: tuple[SampleBatch, ...]) -> None:
        commits.append(tuple(batch.device_id for batch in batches))
        if fail:
            raise sqlite3.OperationalError("group rollback")
        original(batches)

    monkeypatch.setattr(journal, "append", append)
    try:
        devices = ("wtg-01", "wtg-02", "wtg-03")
        results = await asyncio.gather(
            *(_publish(publisher, d) for d in devices), return_exceptions=True
        )
        assert commits == [devices]
        if fail:
            assert all(isinstance(r, sqlite3.OperationalError) for r in results)
            assert not journal.recover() and publisher._queue.empty()
        else:
            assert results == [None] * 3
            durable = journal.recover()
            assert tuple(b.device_id for b in durable) == devices
            for batch in durable:
                assert publisher._queue.get_nowait() == batch
                publisher._queue.task_done()
    finally:
        await publisher.stop()


@pytest.mark.asyncio
async def test_retire_group_requires_every_confirmed_identity(tmp_path: Path) -> None:
    outbox = ReliableOutbox(tmp_path / "confirmed.db", capacity=4)
    try:
        await outbox.persist((_batch("a"), _batch("b"), _batch("c")))
        with pytest.raises(RuntimeError, match="identity missing"):
            await outbox.retire(("a", "missing"))
        assert [b.batch_id for b in outbox.recover()] == ["a", "b", "c"]
        await outbox.retire(("a", "c"))
        assert [b.batch_id for b in outbox.recover()] == ["b"]
    finally:
        outbox.close()


def test_sqlite_automatic_rollback_preserves_original_error(tmp_path: Path) -> None:
    path = tmp_path / "outbox.sqlite3"
    outbox = ReliableOutbox(path, capacity=8)
    try:
        with sqlite3.connect(path) as db:
            db.execute(
                "CREATE TRIGGER reject_second BEFORE INSERT ON pending "
                "WHEN NEW.batch_id='bad' BEGIN SELECT RAISE(ROLLBACK,'source rejected'); END"
            )
        with pytest.raises(sqlite3.IntegrityError, match="source rejected"):
            outbox.append((_batch("first"), _batch("bad")))
        assert not outbox.recover()
        outbox.append((_batch("next"),))
        assert [item.batch_id for item in outbox.recover()] == ["next"]
    finally:
        outbox.close()
