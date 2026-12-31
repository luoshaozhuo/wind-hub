"""真实 NATS Core → Redis 交付链路证据（真实服务，非 Mock）。

Sink Service 冻结设计要求 Realtime 经真实 NATS Core 落到真实 Redis。这些用例
驱动生产 `CurrentSinkRealtime`，向真实 NATS 发布 有序采集帧，并用独立 RESP
客户端在真实 Redis 中核对落地，不以 Mock 冒充端到端验证。
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from uuid import uuid4

import nats
import pytest

from contracts import configuration_pb2 as config_pb
from contracts.redis_frame import Columns, Definition, install, physical, project, reference
from contracts.sample_batch import SampleBatch, SampleItem
from core.application.runtime_config_model import ConfigSource
from core.configuration.semantic_identity import (
    device_config_identity,
    point_table_identity,
)
from sink_service.infrastructure.realtime_runtime import CurrentSinkRealtime
from tests.support.frame import wire
from tests.support.redis_client import RedisTestClient, parse_address

pytestmark = [
    pytest.mark.module,
    pytest.mark.functional,
    pytest.mark.real_service,
    pytest.mark.docker,
]


@pytest.fixture(autouse=True)
def isolate_catalog():
    install(())
    yield
    install(())


def _config(redis_address: str, nats_url: str) -> config_pb.ServiceRuntimeConfigResponse:
    response = config_pb.ServiceRuntimeConfigResponse(
        service_type=config_pb.SERVICE_SINK,
        service_id="sink-main",
        config_hash="a" * 64,
    )
    dto = response.sink
    dto.service.service_id = "sink-main"
    dto.service.hostname = "sink"
    dto.service.bind_host = "0.0.0.0"
    dto.service.port = 50053
    dto.service.enabled = True
    dto.service.farm_id = "farm-a"
    dto.farm.farm_id = "farm-a"
    dto.farm.enabled = True
    dto.broker.id = "broker-1"
    dto.broker.hostname = "127.0.0.1"
    dto.broker.port = int(nats_url.rsplit(":", 1)[-1])
    dto.broker.enabled = True

    host, port = parse_address(redis_address)
    target = dto.targets.add()
    target.id = "redis-main"
    target.target_type = "redis"
    target.hostname = host
    target.port = port
    target.enabled = True
    for column, value in (
        ("key_prefix", "wind-hub"),
        ("write_timeout_ms", 2000),
        ("max_safe_inflight", 4),
        ("supports_concurrent_write", 1),
        ("db_index", 0),
    ):
        entry = target.target_parameters.add()
        entry.column = column
        if isinstance(value, int):
            entry.value.sint64_value = value
        else:
            entry.value.string_value = value

    numeric = {
        "metrics_window_ms": 60_000,
        "max_active_rpcs": 8,
        "max_samples_per_batch": 500,
        "max_batch_bytes": 1_048_576,
        "max_pending_points": 10_000,
        "max_reconnect_interval_ms": 5_000,
        "max_inflight_global": 8,
        "max_inflight_per_sink": 4,
    }
    textual = {"reliable_subject": "wh.hist.batch"}
    for column, value in numeric.items():
        entry = dto.service_parameters.fields.add()
        entry.column = column
        entry.value.sint64_value = value
    for column, value in textual.items():
        entry = dto.service_parameters.fields.add()
        entry.column = column
        entry.value.string_value = value

    delivery = dto.deliveries.add()
    delivery.id = "delivery-rt"
    delivery.collector_task_id = "task-1"
    delivery.model_id = "model-1"
    delivery.source_point_group = "acquisition"
    delivery.sink_service_id = "sink-main"
    delivery.collector_id = "collector-rt"
    delivery.sink_id = "redis-main"
    delivery.device_group = "group-a"
    delivery.point_group = "all"
    delivery.data_level = "protocol"
    delivery.delivery_mode = "realtime"
    delivery.enabled = True
    delivery.effective_enabled = True
    for column, value in (
        ("policy", "periodic"),
        ("sampling_multiplier", 1),
        ("source_interval_ms", 1000),
    ):
        option = delivery.delivery_parameters.add()
        option.column = column
        if isinstance(value, int):
            option.value.sint64_value = value
        else:
            option.value.string_value = value

    device = dto.devices.add()
    device.device_id = "device-1"
    device.farm_id = "farm-a"
    device.group = "group-a"
    device.enabled = True
    device.device_type = "turbine"
    device.model_id = "model-1"
    device.ip = "127.0.0.1"
    device.port = 502
    device.protocol = "modbus"
    device.point_table_name = "pt-1"

    table = dto.point_tables.add()
    table.table_name = "pt-1"
    table.protocol = "modbus"
    point = table.points.add()
    point.point_name = "p1"
    point.business_point_name = "bp1"
    point.dtype = "float64"
    point.raw_unit = "watt"
    point.protocol = "modbus"
    point.raw_dtype = "float64"
    point.raw_unit_symbol = "W"
    point.business_unit = "kilowatt"
    point.business_unit_symbol = "kW"
    point.business_scale_to_base = 1000.0
    point.business_quantity = point.raw_quantity = "active_power"
    point.raw_scale_to_base = 1.0
    point.scale = 2.0
    point.offset = 16.0
    point.point_groups.extend(("all", "acquisition"))
    return response


def _batch(response: config_pb.ServiceRuntimeConfigResponse) -> SampleBatch:
    table = response.sink.point_tables[0]
    device = response.sink.devices[0]
    now = datetime.now(UTC)
    return SampleBatch(
        batch_id="batch-real-link",
        mode="realtime",
        wind_farm_id="farm-a",
        collector_id="collector-rt",
        task_id="task-1",
        device_type="turbine",
        device_id="device-1",
        point_table_id=point_table_identity(table),
        device_config_id=device_config_identity(device, table),
        sample_time=now,
        publish_time=now,
        samples=(
            SampleItem(
                point_id="p1",
                sample_id="s-real-link",
                value=42.0,
                raw_payload_hex="4045000000000000",
                quality="good",
                sample_time=now,
                source_time=now,
                max_staleness_ms=60_000,
            ),
        ),
    )


@pytest.mark.parametrize(
    ("level", "expected"),
    [("protocol", 42.0), ("business", 0.1), ("raw", "4045000000000000")],
)
@pytest.mark.asyncio
async def test_realtime_batch_lands_in_real_redis_through_real_nats(
    redis_service: str, nats_service: str, level: str, expected: str | float
) -> None:
    """真实 NATS Core 发布的 SampleBatch 必须落到真实 Redis 的正确键上。"""
    config = _config(redis_service, nats_service)
    config.sink.deliveries[0].data_level = level
    prefix = f"rt-{uuid4().hex}"
    for parameter in config.sink.targets[0].target_parameters:
        if parameter.column == "key_prefix":
            parameter.value.string_value = prefix
    runtime = CurrentSinkRealtime(ConfigSource(config_hash="a" * 64, config=config))
    await runtime.start(frozenset())
    redis = RedisTestClient(redis_service)
    await redis.connect()
    client = await nats.connect(servers=[nats_service])
    try:
        batch = _batch(config)
        subject = "wh.hist.batch.farm-a.collector-rt.task-1.device-1"
        ref = reference(f"{prefix}:farm-a:collector-rt:device-1:p1", "delivery-rt")
        key = physical(ref)
        assert await redis.get_bytes(key) is None
        payload_bytes = wire(batch)[:-1]
        await client.publish(subject, payload_bytes)
        await client.flush()
        async with asyncio.timeout(5):
            while not runtime.delivery_error("delivery-rt"):
                await asyncio.sleep(0.02)
        assert runtime.delivery_error("delivery-rt")
        assert runtime._ingress.routed_values_total == 0
        assert await redis.get_bytes(key) is None
        await client.publish(subject, wire(batch))
        await client.flush()

        found = None
        for _ in range(100):
            found = await redis.get_bytes(key)
            if found is not None:
                break
            await asyncio.sleep(0.05)
        assert found is not None, f"realtime sample never reached real Redis key {key}"
        payload = project((ref,), [found])[0]
        assert payload is not None
        assert payload["data_level"] == level
        assert payload["value"] == expected
        assert payload["point_id"] == "p1"
        assert payload["business_point_id"] == ("bp1" if level == "business" else None)
        assert payload["unit"] == ("kilowatt" if level == "business" else None)
    finally:
        await client.close()
        await redis.close()
        await runtime.stop()


async def test_supervised_stop_reload_and_diagnose_preserve_delivery_ownership(
    redis_service: str, nats_service: str, tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """用实际双子进程、NATS 和 Redis 观察 STOP、重载及显式恢复。"""
    from sink_service.infrastructure.runtime import SinkRuntime

    directory = tmp_path / "semantics"
    directory.mkdir()
    monkeypatch.setenv("WIND_HUB_SINK_SEMANTICS_DIR", str(directory))
    prefix = f"rt-{uuid4().hex}"
    subject = "wh.hist.batch.farm-a.collector-rt.task-1.device-1"
    delivery = "delivery-rt"

    def source(version: str):
        config = _config(redis_service, nats_service)
        config.config_hash = version * 64
        for field in config.sink.targets[0].target_parameters:
            if field.column == "key_prefix":
                field.value.string_value = f"{prefix}-{version}"
        return ConfigSource(config_hash=config.config_hash, config=config)

    def key(version: str) -> str:
        return physical(reference(f"{prefix}-{version}:farm-a:collector-rt:device-1:p1", delivery))

    first = source("a")
    install(
        (
            Definition(
                "delivery-rt",
                "farm-a",
                "collector-rt",
                "task-1",
                "device-1",
                point_table_identity(first.config.sink.point_tables[0]),
                "protocol",
                Columns(("p1",), (0,), (None,), (None,)),
                "d",
            ),
        )
    )
    runtime = SinkRuntime(first)

    async def wait_state(state: str) -> None:
        async with asyncio.timeout(15):
            while runtime.actual_state(delivery) != state:
                await asyncio.sleep(0.05)

    async def publish(value: float) -> None:
        batch = _batch(runtime.source.config)
        item = batch.samples[0].model_copy(update={"sample_id": uuid4().hex, "value": value})
        updated = batch.model_copy(update={"batch_id": uuid4().hex, "samples": (item,)})
        await client.publish(subject, wire(updated))
        await client.flush()

    async def require_value(version: str, value: float) -> None:
        async with asyncio.timeout(8):
            while True:
                raw = await redis.get_bytes(key(version))
                row = project((key(version) + ":p1",), [raw])[0]
                if row is not None and row["value"] == value:
                    return
                await asyncio.sleep(0.05)

    async with RedisTestClient(redis_service) as redis:
        client = await nats.connect(servers=[nats_service])
        try:
            await runtime.start()
            await wait_state("RUNNING")
            assert set(runtime._children) == {"realtime", "reliable"}
            previous = tuple(runtime._children.values())
            old_pids = {child.process.pid for child in previous}
            await publish(41.0)
            await require_value("a", 41.0)
            original = await redis.get_bytes(key("a"))
            report = await runtime.diagnose(delivery)
            assert report["source_nats"]["status"] == "PASS"
            assert report[f"delivery.{delivery}"]["status"] == "NOT_RUN"
            assert await redis.get_bytes(key("a")) == original
            assert await runtime.set_delivery(delivery, start=False) == "STOPPED"
            await wait_state("STOPPED")
            await publish(51.0)
            # 等待两次真实监督轮询刷新状态，避免固定延时掩盖监控任务死亡。
            child = runtime._children["realtime"]
            async with asyncio.timeout(8):
                for _ in range(2):
                    before = child.status
                    while child.status is before:
                        await asyncio.sleep(0.05)
                    assert runtime.desired_state(delivery) == "STOP"
                    assert child.status[delivery]["state"] == "STOPPED"
            assert await redis.get_bytes(key("a")) == original
            await runtime.apply_configuration(source("b"))
            assert runtime.plan.config_hash == "b" * 64
            assert all(child.connection.closed for child in previous)
            assert set(runtime._children) == {"realtime", "reliable"}
            assert old_pids.isdisjoint(child.process.pid for child in runtime._children.values())
            assert all(child.generation == "b" * 64 for child in runtime._children.values())
            await wait_state("STOPPED")
            assert runtime.desired_state(delivery) == "STOP"
            assert await redis.get_bytes(key("b")) is None
            await runtime.set_delivery(delivery, start=True)
            await wait_state("RUNNING")
            await publish(61.0)
            await require_value("b", 61.0)
            assert await redis.get_bytes(key("a")) == original
        finally:
            try:
                await runtime.stop()
            finally:
                await client.close()
                for version in ("a", "b"):
                    await redis.delete(key(version))
