"""Delivery 到 EM 的真实 Redis 边界，覆盖非恒等比例、偏移与单位。"""

from uuid import uuid4

import pytest

from energy_manager.infrastructure.adapters.outbound.redis_state import (
    RedisPoint,
    RedisStateError,
    RedisStateReader,
)
from tests.sink_service.test_realtime_real_link import _batch, _config

pytestmark = [
    pytest.mark.cross_module,
    pytest.mark.functional,
    pytest.mark.redis,
    pytest.mark.real_service,
]


@pytest.mark.parametrize("db_index", [0, 4])
@pytest.mark.parametrize("level", ["business", "protocol", "raw"])
async def test_energy_manager_accepts_only_business_redis(
    redis_service: str, level: str, db_index: int
) -> None:
    config = _config(redis_service, "nats://127.0.0.1:4222")
    config.sink.deliveries[0].data_level = level
    point = config.sink.point_tables[0].points[0]
    point.business_unit = "watt"
    point.business_unit_symbol = "W"
    point.business_scale_to_base = 1.0
    prefix = f"em-{uuid4().hex}"
    for field in config.sink.targets[0].target_parameters:
        if field.column == "db_index":
            field.value.sint64_value = db_index
        if field.column == "key_prefix":
            field.value.string_value = prefix
    import asyncio

    from collector.application.telemetry import CollectorTelemetry
    from collector.infrastructure.adapters.outbound.dispatch import Limits
    from collector.infrastructure.adapters.outbound.publisher import CollectorPublisher
    from collector.infrastructure.adapters.outbound.redis_sender import RedisSender
    from contracts.redis_frame import install, reference
    from core.application import ProtocolSample
    from tests.support.direct_delivery import direct_config

    install(())
    dto = direct_config(config, prefix, level)
    sender = RedisSender(dto, dto.collector.redis_targets[0], Limits(), CollectorTelemetry())
    publisher = CollectorPublisher(
        servers=["nats://127.0.0.1:4222"],
        site_id="farm-a",
        collector_id="collector-rt",
        delivery="realtime",
        live_tasks=frozenset(),
        redis_senders=(sender,),
    )
    await publisher.start()
    async with asyncio.timeout(3):
        while not sender.connected:
            await asyncio.sleep(0.005)
    batch = _batch(config)
    try:
        await publisher.publish(
            "device-1",
            (
                ProtocolSample(
                    point_id="p1",
                    value=42.0,
                    timestamp=batch.sample_time,
                    raw_payload=bytes.fromhex("4045000000000000"),
                ),
            ),
            device_type="turbine",
            task_id="task-1",
            point_table_id=batch.point_table_id,
            device_config_id=batch.device_config_id,
            sample_time=batch.sample_time,
            expected_point_ids=("p1",),
        )
        await asyncio.wait_for(sender.drain(), 0.45)
        assert sender.counts["submitted"] == 1
        reader = RedisStateReader(redis_service, timeout_s=2, db_index=db_index)
        await reader.ping()
        key = reference(f"{prefix}:farm-a:collector-rt:device-1:p1", "task-1")
        binding = RedisPoint("farm-a", "device-1", "p_meas", key, 5, "kW", "bp1")
        if db_index:
            assert not await RedisStateReader(redis_service, timeout_s=2).read((binding,))
        if level != "business":
            with pytest.raises(RedisStateError):
                await reader.read((binding,))
            return
        sample = (await reader.read((binding,)))[("device-1", "p_meas")]
        assert sample.value == 0.1
        assert sample.source_timestamp == batch.sample_time.timestamp()
        assert sample.quality == "GOOD"
        with pytest.raises(ValueError, match="不可覆盖"):
            direct_config(config, prefix, "protocol")
    finally:
        await publisher.stop()
        install(())
