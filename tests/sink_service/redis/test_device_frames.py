"""设备帧独立真实 Redis，不改写正式点级回执判据。"""

import asyncio
import time
from dataclasses import replace
from typing import Literal
from uuid import uuid4

import msgspec
import pytest

from contracts.acquisition_frame import origin, subject
from contracts.ordered_values import instant
from contracts.redis_frame import (
    Block,
    Cell,
    Columns,
    Definition,
    Frame,
    decode,
    device_key,
    install,
    pack,
    prepare,
    project,
    reference,
)
from core.infrastructure.redis_reader import RedisReader
from sink_service.application.delivery_point import DeliveryPoint
from sink_service.infrastructure.adapters.outbound.device_output import DeviceOutput, merge
from sink_service.infrastructure.adapters.outbound.realtime_adapters import RedisBatchOutcome
from tests.support.redis_client import parse_address

pytestmark = [
    pytest.mark.module,
    pytest.mark.functional,
    pytest.mark.redis,
    pytest.mark.real_service,
]


@pytest.fixture(autouse=True)
def frozen_columns():
    install(())
    a = Columns(("p", "q"), (0, 1), ("p", "q"), ("1", "1"))
    single = Columns(("p",), (0,), ("p",), ("1",))
    defs = [
        Definition("A", "farm", "col", "source", "d", "table", "business", a, "Q?"),
        Definition("B", "farm", "col", "source", "d", "table", "business", single, "s"),
        Definition(
            "task",
            "farm",
            "c",
            "src",
            "d",
            "t",
            "business",
            Columns(("p", "q"), (0, 1), ("bp", "bq"), ("kW", "1")),
            "d?",
        ),
    ]
    defs.extend(
        Definition("A", "farm", "col", "source", f"d{i}", "table", "business", single, "Q")
        for i in range(35)
    )
    install(tuple(defs))
    yield
    install(())


def sample(
    at: int,
    point: str = "p",
    value: float | int | bool | str | None = 1,
    task: str = "A",
    quality: Literal["good", "bad", "uncertain", "not_collected"] = "good",
    ttl: int = 500,
) -> DeliveryPoint:
    bid = origin(subject("farm", "col", "source", "d"), at)
    i = 0 if point == "p" else 1
    return DeliveryPoint(
        "farm",
        "col",
        "source",
        "wt",
        "d",
        "table",
        bid,
        point,
        f"{bid}.{i}",
        value,
        quality,
        instant(at),
        instant(at),
        None,
        ttl,
        redis_delivery=task,
        data_level="business",
        business_point_id=point,
        unit="1",
    )


def output(address: str, ns: str, target_id: str = "primary") -> DeviceOutput:
    host, port = parse_address(address)
    return DeviceOutput(target_id=target_id, host=host, port=port, namespace=ns, timeout_ms=1000)


def refs(ns: str) -> tuple[str, ...]:
    return tuple(
        reference(f"{ns}:farm:col:d:{p}", task) for p, task in (("q", "A"), ("p", "A"), ("p", "B"))
    )


@pytest.mark.asyncio
async def test_isolation_and_late_replay(redis_service: str) -> None:
    ns = uuid4().hex
    sink = output(redis_service, ns)
    rd = RedisReader(redis_service, timeout_s=1)
    now = time.time_ns() // 1000 - 20000
    a = sample(now, value=2**64 - 1)
    b = sample(now, "q", True)
    other = sample(now, task="B", value="运行")
    try:
        assert (await sink.write_window((a, b, other))).delivered == (0, 1, 2)
        assert (await sink.write_window((a,))).delivered == (0,)
        conflict = await sink.write_window((replace(a, value=12),))
        assert isinstance(conflict, RedisBatchOutcome) and conflict.conflicts == (0,)
        assert (await sink.write_window((sample(now - 10),))).permanent == (0,)
        assert (await sink.write_window((sample(now - 600000),))).permanent == (0,)
        rows = await rd.read_points(refs(ns))
        assert [x["value"] for x in rows if x] == [True, 2**64 - 1, "运行"]
        assert rows[0] and rows[0]["value"] is True
        assert rows[1] and rows[1]["sample_id"] == a.sample_id
        assert await rd.mget((ns + ":farm:col:d:p",)) == [None]
    finally:
        await sink.close()


@pytest.mark.asyncio
async def test_watermark_and_no_lifetime_extension(redis_service: str) -> None:
    ns = uuid4().hex
    sink = output(redis_service, ns)
    rd = RedisReader(redis_service, timeout_s=1)
    key = refs(ns)[1]
    at = time.time_ns() // 1000 - 40000
    try:
        assert (await sink.write_window((sample(at, ttl=200),))).delivered == (0,)
        bad = sample(at + 30000, value=None, quality="bad")
        assert (await sink.write_window((bad,))).delivered == (0,)
        row = (await rd.read_points((key,)))[0]
        assert (
            row
            and row["quality"] == "bad"
            and row["value"] == 1
            and row["quality_sample_id"] == bad.sample_id
        )
        await asyncio.sleep(0.21)
        assert (await rd.read_points((key,))) == [None]
        assert (await sink.write_window((sample(at + 20000),))).permanent == (0,)
        assert (await sink.write_window((sample(time.time_ns() // 1000, value=9),))).delivered == (
            0,
        )
        row = (await rd.read_points((key,)))[0]
        assert row and row["value"] == 9
    finally:
        await sink.close()


@pytest.mark.asyncio
async def test_race_and_session_fence(redis_service: str) -> None:
    ns = uuid4().hex
    a, b = output(redis_service, ns), output(redis_service, ns, "secondary")
    rd = RedisReader(redis_service, timeout_s=1)
    try:
        await asyncio.gather(a.open(), b.open())
        for _ in range(10):
            at = time.time_ns() // 1000 - 1000
            await asyncio.gather(
                a.write_window((sample(at, value=2),)), b.write_window((sample(at + 10, value=3),))
            )
            row = (await rd.read_points((refs(ns)[1],)))[0]
            assert row and row["value"] == 3
        a._token = "expired-session"
        at = time.time_ns() // 1000
        outcome = await a.write_window((sample(at, value=7),))
        assert outcome.native_unknown and not outcome.delivered
        await a.fence_unknown()
        row = (await rd.read_points((refs(ns)[1],)))[0]
        assert row and row["value"] == 3
        assert (await a.write_window((sample(time.time_ns() // 1000, value=10),))).delivered == (0,)
    finally:
        await asyncio.gather(a.close(), b.close())


def test_block_quality_transition_and_layout() -> None:
    at = time.time_ns() // 1000 - 25000
    expiry = at // 1000 + 500
    schema = msgspec.msgpack.encode(Columns(("p", "q"), (0, 1), ("bp", "bq"), ("kW", "1")))
    block = Block(schema, (3.5, False), at, at, expiry, (at, None))
    good = Frame("task", "farm", "c", "src", "d", "t", "business", (), block)
    raw = pack(good)
    key = good.key("wh")
    assert decode(raw, key) == good
    assert merge(good, good, at // 1000)[1] == 2
    with pytest.raises(ValueError):
        decode(raw[:-1], key)
    with pytest.raises(ValueError):
        decode(raw, key + "2")
    bad = Cell(
        "p",
        0,
        "bp",
        "kW",
        None,
        "bad",
        None,
        at + 10000,
        at + 10000,
        expiry + 10,
        at + 10000,
        expiry + 10,
    )
    invalid = msgspec.structs.replace(good, block=None, cells=(bad,))
    retained, code = merge(good, invalid, at // 1000 + 11)
    assert code == 1 and retained.cells[0].expiry == expiry
    data = project((key + ":q", key + ":p"), [pack(retained)])
    assert data[0] and data[0]["value"] is False
    assert data[1] and data[1]["quality"] == "bad" and data[1]["value"] == 3.5
    assert merge(retained, good, at // 1000 + 12)[1] == 0
    recovered = msgspec.structs.replace(
        good, block=msgspec.structs.replace(block, at=at + 15000, expiry=expiry + 15)
    )
    assert merge(retained, recovered, at // 1000 + 16) == (recovered, 1)


@pytest.mark.asyncio
async def test_fenced_owner_cannot_reclaim_on_reconnect(redis_service: str) -> None:
    ns = uuid4().hex
    old, new = output(redis_service, ns), output(redis_service, ns)
    rd = RedisReader(redis_service, timeout_s=1)
    try:
        await old.open()
        at = time.time_ns() // 1000 - 20000
        assert (await old.write_window((sample(at, value=1),))).delivered
        await new.open()
        assert (await new.write_window((sample(at - 1000, value=2),))).permanent == (0,)
        assert (await new.write_window((sample(at + 1000, value=3),))).delivered
        lost = await old.write_window((sample(at + 5000, value=4),))
        assert lost.native_unknown and not lost.delivered
        with pytest.raises(ValueError, match="新实例"):
            await old.fence_unknown()
        assert not (await old.write_window((sample(at + 9000, value=5),))).delivered
        row = (await rd.read_points((refs(ns)[1],)))[0]
        assert row and row["value"] == 3
    finally:
        await asyncio.gather(old.close(), new.close())


@pytest.mark.asyncio
async def test_lost_reply_reconnect_and_watermark(
    redis_service: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    ns = uuid4().hex
    output1 = output(redis_service, ns)
    rd = RedisReader(redis_service, timeout_s=1)
    try:
        await output1.open()
        at = time.time_ns() // 1000 - 30000
        assert (await output1.write_window((sample(at, value=9),))).delivered
        assert output1._reader
        original = output1._reader.readline

        injected = []

        async def lost() -> bytes:
            line = await original()
            if line == b":1\r\n":
                injected.append(True)
                raise ConnectionError("lost response after commit")
            return line

        monkeypatch.setattr(output1._reader, "readline", lost)
        bad = sample(at + 20000, value=None, quality="bad")
        unknown = await output1.write_window((bad,))
        assert injected == [True] and unknown.native_unknown and not unknown.delivered
        await output1.fence_unknown()
        assert (await output1.write_window((sample(at + 10000, value=8),))).permanent == (0,)
        row = (await rd.read_points((refs(ns)[1],)))[0]
        assert row and row["quality"] == "bad" and row["value"] == 9
        assert (await output1.write_window((bad,))).delivered == (0,)
    finally:
        await output1.close()


@pytest.mark.asyncio
async def test_whole_frame_replay_order_conflict_and_quality(redis_service: str) -> None:
    ns = uuid4().hex
    a = output(redis_service, ns)
    rd = RedisReader(redis_service, timeout_s=1)
    at = time.time_ns() // 1000 - 30000
    schema = msgspec.msgpack.encode(Columns(("p", "q"), (0, 1), ("p", "q"), ("1", "1")))

    def device(t: int, v: int, ttl: int = 500):
        x = sample(t, value=v)
        block = Block(schema, (v, True), t, t, t // 1000 + ttl, None)
        return replace(
            x, frame=Frame("A", "farm", "col", "source", "d", "table", "business", (), block)
        )

    try:
        x = device(at, 9)
        assert (await a.write_window((x,))).delivered == (0,)
        assert (await a.write_window((x,))).delivered == (0,)
        assert (await a.write_window((device(at, 10),))).permanent == (0,)
        assert (await a.write_window((device(at - 10, 3),))).permanent == (0,)
        assert (await a.write_window((device(at - 600000, 7),))).permanent == (0,)
        assert (
            await a.write_window((sample(at + 10000, value=None, quality="bad"),))
        ).delivered == (0,)
        assert (await a.write_window((device(at + 5000, 6),))).permanent == (0,)
        rows = await rd.read_points(refs(ns))
        assert rows[1] and rows[1]["quality"] == "bad" and rows[1]["value"] == 9
        assert rows[0] and rows[0]["quality"] == "good" and rows[0]["value"] is True
        assert (await a.write_window((device(at + 20000, 8),))).delivered == (0,)
        rows = await rd.read_points(refs(ns))
        assert rows[1] and rows[1]["quality"] == "good" and rows[1]["value"] == 8
    finally:
        await a.close()


@pytest.mark.asyncio
async def test_bounded_pipeline_and_noscript(
    redis_service: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    ns = uuid4().hex
    a = output(redis_service, ns)
    try:
        await a.open()
        assert a._writer
        original = a._writer.write
        sends = []

        def traced(raw: bytes) -> None:
            sends.append(raw.count(b"EVALSHA"))
            original(raw)

        monkeypatch.setattr(a._writer, "write", traced)
        # 缓存标识不存在，仅 NOSCRIPT 对应片段可以重送。
        a._script = b"0" * 40
        at = time.time_ns() // 1000 - 3000
        schema = msgspec.msgpack.encode(Columns(("p",), (0,), ("p",), ("1",)))

        def make(i: int):
            block = Block(schema, (i,), at, at, at // 1000 + 500, None)
            device = f"d{i}"
            f = Frame("A", "farm", "col", "source", device, "table", "business", (), block)
            return replace(sample(at), device_id=device, frame=f)

        rows = tuple(map(make, range(35)))
        assert (await a.write_window(rows)).delivered == tuple(range(35))
        assert sends == [3, 0, 3]
        sends.clear()
        assert (await a.write_window(rows)).delivered == tuple(range(35))
        assert sends == [3]
    finally:
        await a.close()


def test_static_fields_absent_selective_projection_and_epoch():
    fields = Columns(
        ("active_power_measured", "power_allowed"),
        (12, 77),
        ("active_power", "permit"),
        ("kilowatt", "BOOLEAN"),
    )
    d = Definition(
        "immutable-A", "farm", "col", "source", "machine", "table", "business", fields, "d?"
    )
    install((d,))
    t = time.time_ns() // 1000
    block = Block(
        msgspec.msgpack.encode(fields), (1234.125, False), t, t, t // 1000 + 500, (None, t)
    )
    f = Frame(d.delivery, d.farm, d.collector, d.task, d.device, d.table, d.level, (), block)
    key = f.key("wh")
    refs = (key + ":power_allowed",)
    before = prepare(refs)
    raw = pack(f)
    assert d.delivery.encode() in raw[69:]
    assert all(
        x.encode() not in raw
        for x in (*fields.names, "kilowatt", "permit", "BOOLEAN", "machine", "source")
    )
    assert prepare(refs) is before
    short = pack(msgspec.structs.replace(f, block=msgspec.structs.replace(block, source=None)))
    assert len(raw) - len(short) == 16
    assert decode(raw, key) == f
    projected = project(refs, [raw])[0]
    assert projected is not None and projected["value"] is False
    projected = project(refs, [short])[0]
    assert projected is not None and projected["source_time"] is None
    with pytest.raises(ValueError):
        install((msgspec.structs.replace(d, types="?d"),))
    with pytest.raises(ValueError):
        prepare((key + ":unknown",))
    with pytest.raises(ValueError):
        decode(raw[:-1], key)
    with pytest.raises(ValueError):
        decode(raw, key.replace("immutable-A", "immutable-B"))
    install(())
    with pytest.raises(ValueError):
        prepare(refs)
    projected = project(refs, [raw], before[1])[0]
    assert projected is not None and projected["value"] is False


def test_multiple_delivery_plans_and_generation_retirement() -> None:
    """同风场同设备两条分发故意交换列位；热切换后旧引用可读且能够释放。"""
    import gc
    import weakref

    from contracts.redis_frame import Layout
    from core.configuration.redis_layout import ReadLayouts

    ids = ("meter/fast", "meter/slow")
    names = (("mw", "permit"), ("permit", "mw"))
    defs = tuple(
        Definition(
            tag,
            "farm",
            "c",
            "source",
            "dev",
            "tbl",
            "business",
            Columns(cols, (0, 1), cols, ("kW", "1") if i == 0 else ("1", "kW")),
            "d?" if i == 0 else "?d",
        )
        for i, (tag, cols) in enumerate(zip(ids, names, strict=True))
    )
    keys = tuple(reference("ns:farm:c:dev:mw", x) for x in ids)
    plans = ReadLayouts(defs)
    req = plans.bind(keys)
    assert plans.bind(keys) is req
    # 先验证请求对布局的持有关系，避免全量回收占用样本的有效期。
    pin = weakref.ref(req[1][0].layout)
    del plans
    gc.collect()
    assert pin() is not None and gc.isenabled()
    at = time.time_ns() // 1000
    encoded = []
    for i, d in enumerate(defs):
        writer = Layout(d)
        values = (33.25, False) if i == 0 else (True, 44.125)
        value = Block(writer.schema, values, at, at, at // 1000 + 500, None)
        f = Frame(d.delivery, d.farm, d.collector, d.task, d.device, d.table, d.level, (), value)
        encoded.append(writer.encode(f))
    rows = project(keys, [encoded[0], encoded[1]], req[1])
    assert [item["value"] for item in rows if item] == [33.25, 44.125]
    with pytest.raises(ValueError):
        project(keys, [encoded[1], encoded[0]], req[1])
    del req
    gc.collect()
    assert pin() is None


def test_mixed_numeric_prefix_is_type_preserving() -> None:
    from contracts.ordered_values import decode_values, encode_values

    values = (2.5, 0.0, False, True, False)
    data = encode_values(values, ("good",) * 5)
    got, q = decode_values(data, 5)
    assert tuple(map(type, got)) == tuple(map(type, values)) and got == values
    assert q == ("good",) * 5
    for damaged in (data[:-1], data + b"x"):
        with pytest.raises(ValueError):
            decode_values(damaged, 5)


def test_stable_device_partition() -> None:
    from sink_service.infrastructure.adapters.inbound.nats_consumer import Shard

    for n in (1, 2, 3, 4, 6, 8):
        shards = [Shard(i, n) for i in range(n)]
        assert all(sum(s.owns("farm", f"d{d}") for s in shards) == 1 for d in range(100))
    assert Shard(0, 2).owns("farm", "d0")
    assert Shard(0, 2).owns("farm", "d2")
    assert Shard(1, 2).owns("farm", "d4")
    with pytest.raises(ValueError):
        Shard(2, 2)


@pytest.mark.asyncio
async def test_bounded_inbox() -> None:
    from types import SimpleNamespace
    from typing import Any

    from sink_service.infrastructure.adapters.inbound.nats_consumer import Inbox

    seen: list[bytes] = []
    owner: Any = SimpleNamespace(
        rejected_batches_total=0,
        overflows=0,
        retired=0,
        peak=0,
        batches=[0] * 33,
        _dispatch=lambda msg: seen.append(msg.data),
    )
    box = Inbox(owner, 65, 65)
    try:
        for i in range(66):
            msg: Any = SimpleNamespace(data=bytes([i]))
            await box.receive(msg)
        assert owner.overflows == 1 and box.size == 65
        async with asyncio.timeout(1):
            while box.queue:
                await asyncio.sleep(0)
        assert seen == [bytes([i]) for i in range(65)]
        assert sum(owner.batches) >= 3
        await box.receive(msg)
    finally:
        await box.close()
    assert box.worker.done() and owner.retired == 1 and box.size == 0


@pytest.mark.asyncio
async def test_device_shard_generation(redis_service: str) -> None:
    from tests.support.redis_client import RedisTestClient

    ns = uuid4().hex
    host, port = parse_address(redis_service)

    def make(generation: str, device: str, index: int) -> DeviceOutput:
        return DeviceOutput(
            target_id="rt",
            host=host,
            port=port,
            namespace=ns,
            timeout_ms=1000,
            generation=generation,
            shard_index=index,
            members=frozenset({("farm", device)}),
        )

    a, b = uuid4().hex, uuid4().hex
    old, other, new = make(a, "d", 0), make(a, "other", 1), make(b, "d", 0)
    key = f"{ns}:__owner__:rt"
    async with RedisTestClient(redis_service) as client:
        try:
            await client._request("SET", key, a, "EX", "60")
            await asyncio.gather(old.open(), other.open())
            stamp = time.time_ns() // 1000 - 10000
            assert (await old.write_window((sample(stamp, value=1),))).delivered == (0,)
            assert not (await other.write_window((sample(stamp + 1, value=2),))).delivered
            await client._request("SET", key, b, "EX", "60")
            await new.open()
            assert (await new.write_window((sample(stamp + 2, value=3),))).delivered == (0,)
            assert not (await old.write_window((sample(stamp + 3, value=4),))).delivered
            await old.fence_unknown()
            assert not (await old.write_window((sample(stamp + 4, value=5),))).delivered
            row = (await RedisReader(redis_service, timeout_s=1).read_points((refs(ns)[1],)))[0]
            assert row and row["value"] == 3
        finally:
            await asyncio.gather(old.close(), other.close(), new.close())


def test_device_key_separates_escaped_task_and_device() -> None:
    assert device_key("test:1", "farm", "col", "d:2", "t:1") == "test:1:t%3A1:d%3A2"


def test_string_block_preserves_cell_wire_format() -> None:
    from contracts.redis_frame import Layout

    fields = Columns(("p", "q"), (0, 1), ("p", "q"), ("1", "1"))
    layout = Layout(
        Definition("B", "farm", "col", "source", "d", "table", "business", fields, "s?")
    )
    for value in ("转动", "停止"):
        block = Block(layout.schema, (value, False), 1000000, 1000010, 1500, (999999, None))
        frame = Frame("B", "farm", "col", "source", "d", "table", "business", (), block)
        expected = layout.encode(msgspec.structs.replace(frame, cells=frame.expanded(), block=None))
        assert layout.encode(frame) == expected
