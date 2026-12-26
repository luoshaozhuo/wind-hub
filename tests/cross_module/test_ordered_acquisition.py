"""配置副本、真实 NATS 双消费、Kafka 编解码和 Storage 绑定。"""

import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import nats
import pytest

from collector.infrastructure.adapters.outbound.publisher import CollectorPublisher
from collector.infrastructure.runtime_config import collector_plan
from configuration_service.infrastructure.persistence.backup import _check_db
from configuration_service.infrastructure.persistence.sqlite_repository import ConfigurationReader
from configuration_service.infrastructure.persistence.task_compiler import compile_tasks
from configuration_service.infrastructure.persistence.task_revision import validate_bindings
from configuration_service.infrastructure.persistence.view_snapshot import global_config_hash
from contracts import acquisition_frame as frame
from contracts import configuration_pb2 as pb
from contracts import energy_evaluator_config_pb2 as ee
from contracts.ordered_values import decode_values, encode_values, micros
from contracts.sampling import selected_slot
from core.application import ProtocolSample
from core.configuration.semantic_identity import point_table_identity
from core.domain.kafka_wire import WideDataLevel, WideIdentity
from core.domain.ordered_record import OrderedRecord, ordered_payload
from core.infrastructure.runtime_config import CurrentRuntimeConfig
from energy_evaluator.infrastructure.adapters.inbound.business import (
    DeviceSource,
    bind_source,
    decode_business,
)
from scripts.deployment.compile_tasks import compile_copy
from sink_service.domain.services.reliable_policy import select_reliable
from sink_service.infrastructure.worker_process import SinkDataWorker
from storage_service.domain.wide_record import WideRecord
from storage_service.infrastructure.schema_resolver import CurrentStorageResolver

pytestmark = [pytest.mark.cross_module, pytest.mark.functional]


@pytest.fixture
def config(tmp_path: Path) -> Path:
    target = tmp_path / "instance.sqlite3"
    compile_copy(Path("deploy/windhub_configuration.sqlite3"), target)
    return target


def test_immutable_definitions(config: Path) -> None:
    assert _check_db(config) == "2.5.0"
    with closing(sqlite3.connect(config)) as db:
        assert db.execute("SELECT count(*) FROM task_collector WHERE enabled").fetchone() == (5,)
        assert db.execute("SELECT count(*) FROM task_delivery WHERE enabled").fetchone() == (11,)
        for sql in (
            "UPDATE task_collector SET interval_ms=17",
            "DELETE FROM task_delivery",
            "UPDATE task_collector SET point_snapshot=x'11'",
            "UPDATE task_delivery SET data_level='raw'",
        ):
            with pytest.raises(sqlite3.IntegrityError, match="immutable"):
                db.execute(sql)
        assert not db.execute("PRAGMA foreign_key_check").fetchall()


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
                    "SELECT * FROM task_delivery WHERE id='power_history_sim-wtg_sim_physical'"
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
            db.commit()
    reader = ConfigurationReader(config)
    c = reader.get_runtime_config(pb.SERVICE_COLLECTOR, "collector-reliable")
    s = reader.get_runtime_config(pb.SERVICE_SINK, "sink-main")
    assert c.config_hash == s.config_hash
    plan = collector_plan(c)
    source = CurrentRuntimeConfig(config_hash=s.config_hash, config=s)
    history = SinkDataWorker(source, "reliable")
    live = SinkDataWorker(source, "realtime")._realtime
    assert live
    selected = next(p for p in plan.devices if str(p.device.device_id) == "WTG_SIM01")
    device = str(selected.device.device_id)
    farm = c.collector.farm.farm_id
    route = frame.subject(farm, c.service_id, selected.task_id, device)
    runtime = next(r for r in history._reliable.values() if route in r._selector["layouts"])
    layout = runtime._selector["layouts"][route]
    assert layout == live._ingress._layouts[route]
    client = await nats.connect(nats_service)
    js = client.jetstream()
    stream = "AR161_" + uuid4().hex
    await js.add_stream(name=stream, subjects=[route])
    pub = CollectorPublisher(
        servers=[nats_service],
        site_id=farm,
        collector_id=c.service_id,
        delivery="reliable",
        confirmed_tasks=frozenset(t.id for t in c.collector.tasks if t.requires_ack),
    )
    try:
        sub = await client.subscribe(route)
        await client.flush()
        await pub.start()
        stamp = datetime.now(UTC)
        if subset:
            interval = runtime._selector["source_interval_ms"]
            assert runtime._selector["sampling_multiplier"] == 3
            while not selected_slot(stamp, interval, 3):
                stamp -= timedelta(milliseconds=interval)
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
        await pub.stop()
        msg = await sub.next_msg(timeout=2)
        assert pub.pubacked == 1 and (await js.stream_info(stream)).state.messages == 1
        stored = await js.get_msg(stream, seq=1)
        assert stored.data == msg.data
        assert b"sample_id" not in msg.data and layout.names[0].encode() not in msg.data
        await live._ingress._on_message(msg)
        await live._ingress._on_message(msg)
        assert live._ingress.received_batches_total == 1
        batch = frame.decode(
            route, msg.data, layout, mode="reliable", max_samples=500, max_bytes=1048576
        )
        assert batch.sample_time == stamp
        assert sum(p.quality == "not_collected" for p in batch.samples) == len(layout.names) - int(
            nonempty
        )
        (encoded,) = await runtime._encode_kafka_wide(batch, batch.samples)
        record = OrderedRecord.decode(encoded)
        names = layout.names
        if subset:
            assert select_reliable(batch, runtime._selector).items
            off = batch.model_copy(update={"sample_time": stamp + timedelta(milliseconds=interval)})
            assert not select_reliable(off, runtime._selector).items
            storage = reader.get_runtime_config(pb.SERVICE_STORAGE, "storage-main").storage
            bindings = CurrentStorageResolver.validate_current(
                storage.devices,
                storage.point_tables,
                frozenset(f.farm_id for f in storage.farms),
                tuple(storage.projections),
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


def test_ordered_business_rejects_wrong_source() -> None:
    revision = "dev_" + "a" * 64
    identity = WideIdentity("farm", revision, "wtg", WideDataLevel.BUSINESS)
    binding = DeviceSource(
        "collector", frozenset({"task"}), revision, "table", "wind", {"p": ("power", "kW")}, "dist"
    )
    at = 1760000000123456
    for delivery, task in (("dist", "task"), ("other", "task"), ("dist", "old")):
        payload = ordered_payload(identity, delivery, "collector", task, at, [12.5], ["good"])
        if delivery == "dist" and task == "task":
            row = decode_business("farm", {"wtg": binding}, b"farm:wtg", payload)
            assert row.sample_time_us == at
            assert row.points["p"]["value"] == 12.5 and row.points["p"]["unit"] == "kW"
        else:
            with pytest.raises(ValueError):
                decode_business("farm", {"wtg": binding}, b"farm:wtg", payload)


def test_default_bootstrap_and_history(
    config: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from configuration_service.infrastructure.persistence.task_revision import check_history
    from configuration_service.main import _initialize_database

    monkeypatch.setenv("WIND_HUB_REQUIRE_ORDERED_TASKS", "1")
    seed = Path("deploy/windhub_configuration.sqlite3")
    path = tmp_path / "new.sqlite3"
    _initialize_database(path, seed)
    assert _check_db(path) == "2.5.0"
    _initialize_database(path, seed)
    with closing(sqlite3.connect(path)) as current, closing(sqlite3.connect(config)) as candidate:
        check_history(current, candidate)
        current.execute("UPDATE task_delivery SET enabled=0,retired=1 WHERE enabled=1")
        with pytest.raises(ValueError, match="复活"):
            check_history(current, candidate)
        current.rollback()
        candidate.execute("DROP TRIGGER task_collector_immutable")
        candidate.execute("UPDATE task_collector SET interval_ms=interval_ms+1")
        with pytest.raises(ValueError, match="覆盖"):
            check_history(current, candidate)
    old = tmp_path / "old.sqlite3"
    old.write_bytes(seed.read_bytes())
    with pytest.raises(ValueError, match="停机备份"):
        _initialize_database(old, seed)
    assert old.read_bytes() == seed.read_bytes()


def test_multi_group_conflict(config: Path) -> None:
    with closing(sqlite3.connect(config)) as db:
        db.row_factory = sqlite3.Row
        db.execute("INSERT INTO dev_group VALUES('second','second','simulation')")
        previous = global_config_hash(db)
        db.execute("INSERT INTO dev_group_member VALUES('simulation','second','WTG_SIM01')")
        assert previous != global_config_hash(db)
        task = dict(
            db.execute("SELECT * FROM task_collector WHERE model_id='wtg_sim_physical'").fetchone()
        )
        task.update(id="other", device_group="second", enabled=0)
        db.execute(
            f"INSERT INTO task_collector VALUES({','.join('?' for _ in task)})",
            tuple(task.values()),
        )
        validate_bindings(db)
        db.execute("UPDATE task_collector SET enabled=1 WHERE id='other'")
        with pytest.raises(ValueError, match="WTG_SIM01.*other"):
            validate_bindings(db)


def test_slot_phase() -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    for i in [0, 1, 5, 6, 12, 11, 6]:
        assert selected_slot(start + timedelta(milliseconds=i * 100 + 99), 100, 3) == (i % 3 == 0)
    for n in [0, -1, True, 2147483648]:
        with pytest.raises(ValueError):
            selected_slot(start, 100, n)


def test_bad_period_rolls_back_whole_upgrade() -> None:
    with (
        closing(sqlite3.connect("deploy/windhub_configuration.sqlite3")) as seed,
        closing(sqlite3.connect(":memory:")) as db,
    ):
        seed.backup(db)
        db.execute(
            "UPDATE task_delivery SET policy='periodic',period_ms=17 "
            "WHERE policy='change_with_heartbeat'"
        )
        db.commit()
        with pytest.raises(ValueError, match="正整数倍"):
            compile_tasks(db)
        assert db.execute("SELECT version FROM meta_db_version").fetchone()[0] == "2.3.0"
        assert not db.execute("PRAGMA foreign_key_check").fetchall()


def test_web_template_matches_runtime(config: Path) -> None:
    sql = Path("src/web_admin/src/native-config/template-2.5.0.sql").read_text()
    with closing(sqlite3.connect(config)) as actual, closing(sqlite3.connect(":memory:")) as web:
        web.executescript(sql)
        query = "SELECT name,sql FROM sqlite_schema WHERE name NOT GLOB 'sqlite_*' ORDER BY name"
        assert web.execute(query).fetchall() == actual.execute(query).fetchall()


def test_generator_group_without_active_collector(config: Path) -> None:
    """停采设备仍保留真实组，不能因此使整个发生器拒绝启动。"""
    with closing(sqlite3.connect(config)) as db:
        db.execute("UPDATE task_collector SET enabled=0 WHERE model_id='wtg_sim_physical'")
        db.commit()
    reader = ConfigurationReader(config)
    runtime = reader.get_runtime_config(pb.SERVICE_DATA_GENERATOR, "data-generator")
    device = next(d for d in runtime.data_generator.devices if d.device_id == "WTG_SIM01")
    assert device.group == "simulation"
