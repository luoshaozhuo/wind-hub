"""配置副本、真实 NATS 双消费、Kafka 编解码和 Storage 绑定。"""

import asyncio
import sqlite3
from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import nats
import pytest

from collector.infrastructure.adapters.outbound.publisher import CollectorPublisher
from collector.infrastructure.runtime_config import collector_plan
from configuration_service.infrastructure.persistence.backup import _check_db
from configuration_service.infrastructure.persistence.sqlite_repository import ConfigurationReader
from contracts import acquisition_frame as frame
from contracts import configuration_pb2 as pb
from contracts import energy_evaluator_config_pb2 as ee
from contracts.ordered_values import decode_values, encode_values, micros
from contracts.sampling import selected_slot
from core.application import ProtocolSample
from core.configuration.semantic_identity import point_table_identity
from core.domain.kafka_wire import WideDataLevel, WideIdentity
from core.domain.ordered_record import OrderedRecord, Route, ordered_payload
from core.infrastructure.runtime_config import CurrentRuntimeConfig
from energy_evaluator.infrastructure.adapters.inbound.business import (
    bind_source,
)
from scripts.rehearse_configuration_schema import rehearse
from sink_service.domain.services.reliable_policy import select_reliable
from sink_service.infrastructure.worker_process import SinkDataWorker
from storage_service.domain.wide_record import WideRecord
from storage_service.infrastructure.schema_resolver import CurrentStorageResolver
from tests.support.kafka_wire import single

pytestmark = [pytest.mark.cross_module, pytest.mark.functional]


@pytest.fixture
def config(tmp_path: Path) -> Path:
    target = tmp_path / "instance.sqlite3"
    rehearse(Path("deploy/windhub_configuration.sqlite3"), target)
    return target


def test_immutable_definitions(config: Path) -> None:
    assert _check_db(config) == "wind-hub"
    with closing(sqlite3.connect(config)) as db:
        assert db.execute("SELECT count(*) FROM task_collector WHERE enabled").fetchone() == (5,)
        assert db.execute("SELECT count(*) FROM task_delivery WHERE enabled").fetchone() == (11,)
        for sql in (
            "UPDATE task_collector SET interval_ms=17",
            "DELETE FROM task_delivery",
            "UPDATE task_collector SET point_snapshot=x'11'",
            "UPDATE task_delivery SET data_level='raw'",
            "UPDATE delivery_catalog SET definition=x'11'",
        ):
            with pytest.raises(sqlite3.IntegrityError, match="immutable"):
                db.execute(sql)
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        with pytest.raises(sqlite3.IntegrityError, match="retain delivery"):
            db.execute("DELETE FROM delivery_catalog")
        assert (
            db.execute(
                "SELECT id FROM task_delivery EXCEPT SELECT id FROM delivery_catalog"
            ).fetchall()
            == []
        )


def test_typed_vectors() -> None:
    values = (True, None, -(2**63), 2**64 - 1, 0.25, "风", b"\x00")
    quality = ("good", "not_collected", "uncertain", "good", "bad", "good", "good")
    payload = encode_values(values, quality)
    assert decode_values(payload, len(values)) == (values, quality)
    for invalid in (payload[:-1], payload + b"x", payload[:6] + b"\xff" + payload[7:]):
        with pytest.raises(ValueError):
            decode_values(invalid, len(values))
    with pytest.raises(ValueError):
        encode_values([1], ["not_collected"])
    assert len(encode_values([2.0] * 500, ["good"] * 500)) == 4505


@pytest.mark.asyncio
@pytest.mark.real_service
@pytest.mark.parametrize(("nonempty", "subset"), [(False, False), (True, False), (True, True)])
async def test_single_publish_dual_consumers(
    nonempty: bool,
    subset: bool,
    nats_service: str,
    redis_service: str,
    config: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("WIND_HUB_SINK_SEMANTICS_DIR", str(tmp_path / "pins"))
    if subset:
        with closing(sqlite3.connect(config)) as db:
            db.row_factory = sqlite3.Row
            task = dict(
                db.execute(
                    "SELECT * FROM task_delivery WHERE id='power_history_sim-wtg_sim_physical-acq'"
                ).fetchone()
            )
            db.execute("UPDATE task_delivery SET enabled=0 WHERE id=?", (task["id"],))
            task.update(
                id="selected",
                point_group="measurement",
                sampling_multiplier=3,
                data_level="business",
            )
            db.execute(
                f"INSERT INTO task_delivery VALUES({','.join('?' for _ in task)})",
                tuple(task.values()),
            )
            from configuration_service.infrastructure.persistence.delivery_catalog import catalog

            catalog(db, register=True)
            db.commit()
    reader = ConfigurationReader(config)
    c = reader.get_runtime_config(pb.SERVICE_COLLECTOR, "collector")
    s = reader.get_runtime_config(pb.SERVICE_SINK, "sink-main")
    assert c.config_hash == s.config_hash
    plan = collector_plan(c)
    source = CurrentRuntimeConfig(config_hash=s.config_hash, config=s)
    history = SinkDataWorker(source, "reliable")
    from collector.application.telemetry import CollectorTelemetry
    from collector.infrastructure.adapters.outbound.dispatch import Limits
    from collector.infrastructure.adapters.outbound.redis_sender import RedisSender
    from tests.support.redis_client import RedisTestClient, parse_address

    target = c.collector.redis_targets[0]
    target.hostname, target.port = parse_address(redis_service)
    for param in target.target_parameters:
        if param.column == "key_prefix":
            param.value.string_value = uuid4().hex
            for policy in c.policies:
                if policy.resource_spec.sink_id == target.id:
                    policy.resource_spec.key_prefix = param.value.string_value
    sender = RedisSender(c, target, Limits(), CollectorTelemetry())
    selected = next(p for p in plan.devices if str(p.device.device_id) == "WTG_SIM01")
    device = str(selected.device.device_id)
    farm = c.collector.farm.farm_id
    route = frame.subject(farm, c.service_id, selected.task_id, device)
    runtime = next(r for r in history._reliable.values() if route in r._selector["layouts"])
    layout = runtime._selector["layouts"][route]
    slot = next(s for s in sender.slots if s.layout.route == route)
    assert layout.names == slot.layout.d.fields.names
    client = await nats.connect(nats_service)
    js = client.jetstream()
    stream = "AR161_" + uuid4().hex
    await js.add_stream(name=stream, subjects=[route])
    pub = CollectorPublisher(
        servers=[nats_service],
        stream=stream,
        redis_senders=(sender,),
        live_tasks=frozenset(),
        site_id=farm,
        collector_id=c.service_id,
        delivery="reliable",
        confirmed_tasks=frozenset(t.id for t in c.collector.tasks if t.requires_ack),
    )
    try:
        sub = await client.subscribe(route)
        await client.flush()
        await pub.start()
        async with asyncio.timeout(3):
            while not sender.connected:
                await asyncio.sleep(0.005)
        stamp = datetime.now(UTC)
        if subset:
            interval = runtime._selector["source_interval_ms"]
            assert runtime._selector["sampling_multiplier"] == 3
            while not selected_slot(stamp, interval, 3):
                await asyncio.sleep(0.01)
                stamp = datetime.now(UTC)
        name = "sim_active_power__wtg_sim"
        sample = ProtocolSample(name, 23.0, stamp, receive_time=stamp, raw_payload=b"abc")
        await pub.publish(
            device,
            (sample,) if nonempty else (),
            device_type=selected.device_type,
            point_table_id=selected.point_table_id,
            task_id=selected.task_id,
            device_config_id=selected.device_config_id,
            sample_time=stamp,
            expected_point_ids=tuple(selected.point_table.points),
        )
        await asyncio.wait_for(sender.drain(), 0.45)
        async with RedisTestClient(redis_service) as redis:
            raw = await redis.get_bytes(slot.key)
            assert raw and 0 < await redis.pttl(slot.key) <= 500
            snapshot = slot.layout.frame(raw)
            assert snapshot.task == selected.task_id and snapshot.device == device
            assert snapshot.width == len(layout.names)
            assert sum(c.quality == "not_collected" for c in snapshot.expanded()) == len(
                layout.names
            ) - int(nonempty)
        await pub.stop()
        msg = await sub.next_msg(timeout=2)
        assert pub.pubacked == 1 and (await js.stream_info(stream)).state.messages == 1
        stored = await js.get_msg(stream, seq=1)
        assert stored.data == msg.data
        assert b"sample_id" not in msg.data and layout.names[0].encode() not in msg.data
        assert sender.counts["submitted"] == 1
        columns = frame.decode_columns(
            route, msg.data, layout, mode="reliable", max_samples=500, max_bytes=1048576
        )
        batch = frame.materialize(columns)
        assert batch.sample_time == stamp
        assert sum(p.quality == "not_collected" for p in batch.samples) == len(layout.names) - int(
            nonempty
        )
        encoded = await runtime.encode_history(columns)
        from storage_service.infrastructure.adapters.outbound.metadata_store import MetadataStore

        storage = reader.get_runtime_config(pb.SERVICE_STORAGE, "storage-main").storage
        with MetadataStore(tmp_path / "meta.db") as meta:
            resolver = CurrentStorageResolver(tmp_path / "storage", meta)
            resolver.pin_current(
                storage.devices,
                storage.point_tables,
                frozenset(f.farm_id for f in storage.farms),
                tuple(storage.history),
            )
            (record,) = OrderedRecord.decode_batch(
                single(encoded, runtime._definition.delivery_id),
                resolver.routes,
                runtime._selector["partitions"][device],
            )
        names = layout.names
        if subset:
            assert not select_reliable(columns, runtime._selector).filter_reason
            off = replace(columns, sample_time=stamp + timedelta(milliseconds=interval))
            assert select_reliable(off, runtime._selector).filter_reason == "sampling_slot"
            storage = reader.get_runtime_config(pb.SERVICE_STORAGE, "storage-main").storage
            bindings = CurrentStorageResolver.validate_current(
                storage.devices,
                storage.point_tables,
                frozenset(f.farm_id for f in storage.farms),
                tuple(storage.history),
            )
            projected = [
                t for d, t in bindings if d.device_id == device and len(t.points) < len(names)
            ]
            assert len(projected) == 1
            source_ee = bind_source(
                farm,
                ee.DeliverySource(
                    delivery_id="selected",
                    data_level="business",
                    device_ids=[device],
                    point_table_ids=[point_table_identity(projected[0])],
                ),
                c.collector,
                "simulation",
                "measurement",
            )[device]
            assert point_table_identity(projected[0]) == source_ee.table_id
            assert source_ee.device_config_id == record.identity.device_config_id
            names = tuple(sorted(source_ee.points))
            assert name in names and len(names) < len(layout.names)
        row = WideRecord.from_ordered(record, names)
        assert row.sample_time_us == micros(stamp)
        if nonempty:
            idx = names.index(name)
            assert row.values[idx] == 23.0
            assert batch.samples[layout.names.index(name)].raw_payload_hex == b"abc".hex()
        else:
            assert not any(row.quality_bitmap)
            assert row.values == (None,) * len(layout.names)
        with pytest.raises(ValueError):
            frame.decode(
                route + "bad", msg.data, layout, mode="reliable", max_samples=500, max_bytes=1048576
            )
    finally:
        await pub.stop()
        await js.delete_stream(stream)
        await client.close()


def test_ordered_business_preserves_source_and_timestamp() -> None:
    from core.domain.ordered_record import OrderedRecord

    identity = WideIdentity("farm", "dev_" + "a" * 64, "wtg", WideDataLevel.BUSINESS)
    at = 1760000000123456
    for delivery, task in (("dist", "task"), ("other", "task"), ("dist", "old")):
        raw = single(ordered_payload(0, at, [12.5], ["good"]), delivery)
        (record,) = OrderedRecord.decode_batch(
            raw, {delivery: (Route(identity, "collector", task, 0),)}, 0
        )
        assert record.delivery == delivery
        row = record.business({"p": ("power", "kW")}, "table", "wind")
        assert row.sample_time_us == at and row.task_id == task
        assert row.points["p"]["value"] == 12.5 and row.points["p"]["unit"] == "kW"


def test_default_bootstrap_and_history(
    config: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from configuration_service.infrastructure.persistence.task_revision import check_history
    from configuration_service.main import _initialize_database

    seed = Path("deploy/windhub_configuration.sqlite3")
    path = tmp_path / "new.sqlite3"
    _initialize_database(path, seed)
    assert _check_db(path) == "wind-hub"
    _initialize_database(path, seed)
    with closing(sqlite3.connect(path)) as current, closing(sqlite3.connect(config)) as candidate:
        check_history(current, candidate)
        current.execute("UPDATE task_delivery SET enabled=0,retired=1 WHERE enabled=1")
        with pytest.raises(ValueError, match="复活"):
            check_history(current, candidate)
        current.rollback()
        candidate.execute("DROP TRIGGER task_collector_immutable")
        candidate.execute("UPDATE task_collector SET interval_ms=interval_ms+1 WHERE NOT retired")
        with pytest.raises(ValueError, match="覆盖"):
            check_history(current, candidate)
    damaged = tmp_path / "damaged.sqlite3"
    damaged.write_bytes(seed.read_bytes())
    with closing(sqlite3.connect(damaged)) as db:
        db.execute("DROP TABLE dev_group_member")
    before = damaged.read_bytes()
    with pytest.raises((ValueError, sqlite3.DatabaseError)):
        _initialize_database(damaged, seed)
    assert damaged.read_bytes() == before


@pytest.mark.parametrize("multiple", [0, -1, 1.5, 2147483648])
def test_invalid_sampling_multiplier(config: Path, multiple: float) -> None:
    with closing(sqlite3.connect(config)) as db:
        db.row_factory = sqlite3.Row
        row = dict(db.execute("select * from task_delivery where enabled limit 1").fetchone())
        row.update(id="invalid", sampling_multiplier=multiple)
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(
                f"insert into task_delivery values({','.join('?' for _ in row)})",
                tuple(row.values()),
            )
        assert not db.execute("select 1 from task_delivery where id='invalid'").fetchall()
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        with pytest.raises(sqlite3.IntegrityError, match="retain delivery"):
            db.execute("DELETE FROM delivery_catalog")
        assert (
            db.execute(
                "SELECT id FROM task_delivery EXCEPT SELECT id FROM delivery_catalog"
            ).fetchall()
            == []
        )


def test_web_template_matches_runtime(config: Path) -> None:
    sql = Path("src/web_admin/src/native-config/configuration.sql").read_text()
    with closing(sqlite3.connect(config)) as actual, closing(sqlite3.connect(":memory:")) as web:
        web.executescript(sql)
        query = "SELECT name,sql FROM sqlite_schema WHERE name NOT GLOB 'sqlite_*' ORDER BY name"
        assert web.execute(query).fetchall() == actual.execute(query).fetchall()


def test_generator_group_without_active_collector(config: Path) -> None:
    """停采设备仍保留真实组，不能因此使整个发生器拒绝启动。"""
    with closing(sqlite3.connect(config)) as db:
        db.execute(
            "UPDATE task_collector SET enabled=0 WHERE NOT retired AND model_id='wtg_sim_physical'"
        )
        db.commit()
    reader = ConfigurationReader(config)
    runtime = reader.get_runtime_config(pb.SERVICE_DATA_GENERATOR, "data-generator")
    device = next(d for d in runtime.data_generator.devices if d.device_id == "WTG_SIM01")
    assert device.group == "simulation"


def test_disabled_collector_preserves_one_stop_per_device(config: Path) -> None:
    """两个停用定义不得让设备消失或下发两次 STOP。"""
    with closing(sqlite3.connect(config)) as db:
        db.row_factory = sqlite3.Row
        db.execute(
            "UPDATE task_collector SET enabled=0 WHERE NOT retired AND model_id='wtg_sim_physical'"
        )
        task = dict(
            db.execute(
                "SELECT * FROM task_collector WHERE NOT retired AND model_id='wtg_sim_physical'"
            ).fetchone()
        )
        task["id"] = "inactive-copy"
        db.execute(
            f"INSERT INTO task_collector VALUES ({','.join('?' for _ in task)})",
            tuple(task.values()),
        )
        db.commit()
    runtime = ConfigurationReader(config).get_runtime_config(pb.SERVICE_COLLECTOR, "collector")
    states = [
        d.desired_state
        for d in collector_plan(runtime).devices
        if str(d.device.device_id) == "WTG_SIM01"
    ]
    assert states == ["STOP"]


def test_actual_receipt_preserves_history_without_refreshing_live_data(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from collector.application.batch_builder import BatchBuilder
    from energy_manager.domain.value_objects.device import Sample
    from web_server.infrastructure.adapters.outbound import observations
    from web_server.infrastructure.persistence.store import database

    builder = BatchBuilder(
        site_id="farm",
        collector_id="cc",
        delivery="reliable",
        max_staleness_ms=500,
        max_samples_per_batch=2,
        max_batch_bytes=4096,
    )
    start = datetime(2026, 12, 28, tzinfo=UTC)
    identity = WideIdentity("farm", "dev_" + "a" * 64, "wtg", WideDataLevel.BUSINESS)
    rows = []
    with closing(database(tmp_path, "business")) as db:
        for offset, age in ((127, 150), (168, 500), (130, 100)):
            at = start + timedelta(milliseconds=offset)
            (packed,) = builder.pack(
                "device",
                (ProtocolSample("p", 42, at, receive_time=at),),
                device_type="wtg",
                point_table_id="pt_" + "b" * 64,
                task_id="task",
                device_config_id=identity.device_config_id,
                sample_time=at,
                expected_point_ids=("p",),
            )
            batch = frame.decode(
                packed.route,
                packed.payload,
                packed.layout,
                mode="realtime",
                max_samples=2,
                max_bytes=4096,
            )
            (item,) = batch.samples
            assert item.receive_time == batch.sample_time == at
            received = micros(at) // 1000 + age
            monkeypatch.setattr(observations, "now", lambda now_ms=received: now_ms)
            observations.record(db, "farm", batch, {"p"}, "v")
            measurement = Sample(42, at.timestamp(), "GOOD", 0.4)
            assert measurement.valid_at(at.timestamp() + age / 1000) == (age < 400)
            raw = single(
                ordered_payload(0, micros(batch.sample_time), [item.value], [item.quality]), "dist"
            )
            (record,) = OrderedRecord.decode_batch(
                raw, {"dist": (Route(identity, "cc", "task", 0),)}, 0
            )
            rows.append(WideRecord.from_ordered(record, ("p",)).sample_time_us)
        assert rows == [micros(start) + n for n in (127000, 168000, 130000)]
        assert (
            db.execute("SELECT watermark_ms FROM monitor_cursor").fetchone()[0]
            == micros(start) // 1000 + 168
        )
        assert (
            db.execute("SELECT start_ms FROM quality_event WHERE end_ms IS NULL").fetchone()[0]
            == micros(start) // 1000 + 168
        )


@pytest.mark.parametrize("width", [30, 500])
@pytest.mark.parametrize("mixed", [False, True])
def test_protocol_block_projection(width: int, mixed: bool) -> None:
    """寄存器块时标和原始数据跨段后仍须与每一列逐项对应。"""
    import struct

    names = tuple(f"p{i:03}" for i in range(width))
    layout = frame.Layout("wtg", "dev_" + "a" * 64, "pt_" + "b" * 64, names, "farm", "cc")
    route = frame.subject("farm", "cc", "task", "wtg")
    base = datetime(2026, 1, 1, tzinfo=UTC)
    received = [base + timedelta(milliseconds=i // 62) for i in range(width)]
    source = received.copy()
    raw: list[bytes | None] = [struct.pack(">f", i) for i in range(width)]
    quality = ["good"] * width
    if mixed:
        source[-1] += timedelta(microseconds=1)
        raw[-1] = b"ab"
        quality[-1] = "uncertain"
    payload = frame.encode_columns(
        route,
        frame.binding("farm", "cc", layout.device_config_id),
        micros(base),
        micros(base) + 10000,
        values=[float(i) for i in range(width)],
        qualities=quality,
        source=list(source),
        received=list(received),
        raw=raw,
        max_bytes=65536,
        ttl=500,
    )
    result = frame.decode_columns(
        route, payload, layout, mode="reliable", max_samples=width, max_bytes=65536
    )
    assert result.received == tuple(received)
    assert result.source == tuple(source)
    assert result.raw == tuple(v.hex() if v else None for v in raw)
    assert result.qualities == tuple(quality)
    assert result.values == tuple(float(i) for i in range(width))
    identity = WideIdentity("farm", layout.device_config_id, "wtg", WideDataLevel.PROTOCOL)
    record = OrderedRecord(
        identity,
        "history",
        "cc",
        "task",
        micros(base),
        encode_values(result.values, result.qualities),
    )
    row = WideRecord.from_ordered(record, names)
    assert row.values == result.values
    assert row.quality_bitmap[-1] == (
        13 if mixed and width == 30 else 213 if mixed else 5 if width == 30 else 85
    )
