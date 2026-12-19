"""Delivery 到 EM 的真实 Redis 边界，覆盖非恒等比例、偏移与单位。"""

from dataclasses import replace
from uuid import uuid4

import pytest

from core.application.runtime_config_model import ConfigSource
from energy_manager.infrastructure.adapters.outbound.redis_state import (
    RedisPoint,
    RedisStateError,
    RedisStateReader,
)
from sink_service.application.delivery_point import DeliveryPoint
from sink_service.infrastructure.realtime_runtime import CurrentSinkRealtime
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
    runtime = CurrentSinkRealtime(ConfigSource(config_hash=config.config_hash, config=config))
    batch = _batch(config)
    delivery = runtime._engines["delivery-rt"]
    assert delivery.offer(DeliveryPoint.from_batch(batch, batch.samples[0]))
    projected = delivery._latest[("device-1", "p1")][0]
    writer = runtime._target_writer("redis-main")
    await writer.open()
    try:
        assert (await writer.write_batch((projected,))).delivered == (0,)
        reader = RedisStateReader(redis_service, timeout_s=2, db_index=db_index)
        await reader.ping()
        key = f"{prefix}:farm-a:collector-rt:device-1:p1"
        binding = RedisPoint("farm-a", "device-1", "p_meas", key, 5, "kW", "bp1")
        if db_index:
            assert not await RedisStateReader(redis_service, timeout_s=2).read((binding,))
        if level != "business":
            with pytest.raises(RedisStateError):
                await reader.read((binding,))
            return
        sample = (await reader.read((binding,)))[("device-1", "p_meas")]
        assert projected.value == 100.0 and sample.value == 0.1
        assert sample.source_timestamp == batch.sample_time.timestamp()
        assert sample.quality == "GOOD"
        conflict = await writer.write_batch((replace(projected, data_level="protocol"),))
        assert conflict.settled == (0,) and not conflict.delivered
    finally:
        await writer.close()
