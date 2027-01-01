"""同一采集样本按 Delivery 分流，控制消费者只接受匹配的业务值。"""

import pytest

from core.application.runtime_config_model import ConfigSource
from sink_service.application.delivery_point import target_value
from sink_service.infrastructure.realtime_runtime import CurrentSinkRealtime
from tests.sink_service.test_realtime_real_link import _config

pytestmark = [pytest.mark.unit, pytest.mark.functional]


def test_redis_levels_are_excluded_from_sink():
    config = _config("127.0.0.1:6379", "nats://127.0.0.1:4222")
    for level in ("protocol", "business", "raw"):
        config.sink.deliveries[0].data_level = level
        runtime = CurrentSinkRealtime(ConfigSource(config.config_hash, config))
        assert not runtime._engines and not runtime._writers


@pytest.mark.parametrize("target", ["gateway", "modbus_tcp"])
def test_raw_cannot_be_silently_forwarded_as_protocol(target: str) -> None:
    config = _config("127.0.0.1:6379", "nats://127.0.0.1:4222")
    config.sink.targets[0].target_type = target
    config.sink.deliveries[0].data_level = "raw"
    with pytest.raises(ValueError, match="RAW"):
        CurrentSinkRealtime(ConfigSource(config_hash=config.config_hash, config=config))


def test_conflicting_levels_on_same_output_key_are_rejected() -> None:
    from tests.sink_service.modbus.modbus_dto import modbus_sink_source

    source = modbus_sink_source(port=15020, delivery_count=2)
    source.config.sink.deliveries[0].data_level = "protocol"
    source.config.sink.deliveries[1].data_level = "business"
    with pytest.raises(ValueError, match="conflicting Delivery levels"):
        CurrentSinkRealtime(source)


def test_gateway_mappings_are_prepared_by_each_delivery_before_output() -> None:
    config = _config("127.0.0.1:6379", "nats://127.0.0.1:4222")
    dto = config.sink
    target = dto.targets[0]
    target.target_type = "gateway"
    target.target_parameters.add(column="gateway_id").value.string_value = "gateway"
    target.target_parameters.add(column="lease_ms").value.sint64_value = 6000
    target.target_parameters.add(column="max_batch_size").value.sint64_value = 10
    other = dto.deliveries.add()
    other.CopyFrom(dto.deliveries[0])
    other.id = other.data_level = "business"
    for delivery in dto.deliveries:
        mapping = delivery.delivery_parameters.add(column="target_mappings")
        conversion = ',"conversion":"w_to_kw"' if delivery.data_level == "protocol" else ""
        mapping.value.string_value = (
            '[{"source_device_id":"device-1","source_point_id":"p1",'
            f'"variable_id":"{delivery.id}"{conversion}}}]'
        )
    runtime = CurrentSinkRealtime(ConfigSource(config_hash=config.config_hash, config=config))
    assert not runtime._engines and not runtime._writers
    from time import time_ns

    from contracts import configuration_pb2 as pb
    from contracts.redis_frame import Block, Frame, project, reference
    from core.configuration.redis_layout import ReadLayouts

    inputs = [
        pb.FrozenDelivery(
            delivery_id=t.id,
            collector_id=t.collector_id,
            collector_task_id=t.collector_task_id,
            farm_id="farm-a",
            devices=dto.devices,
            point_table=dto.point_tables[0],
            point_group="all",
            source_point_group="acquisition",
            data_level=t.data_level,
        )
        for t in dto.deliveries
    ]
    plans = ReadLayouts.from_frozen(inputs, "a" * 64)
    refs = tuple(reference("wh:farm-a:collector-rt:device-1:p1", d.delivery_id) for d in inputs)
    keys, selections = plans.bind(refs)
    assert keys == ("wh:task-1:device-1",)
    source = selections[0].layout
    d = source.d
    at = time_ns() // 1000
    frame = Frame(
        d.task,
        d.farm,
        d.collector,
        d.task,
        d.device,
        d.table,
        d.level,
        (),
        Block(source.schema, (42.0,), at, at, at // 1000 + 500, None),
    )
    protocol, business = project(refs, [source.encode(frame)], selections)
    assert protocol and target_value(protocol["value"], "w_to_kw", "watt") == 0.042
    assert business and business["value"] == 0.1 and business["unit"] == "kilowatt"


def test_explicit_target_conversion_does_not_rescale_kilowatts() -> None:
    assert target_value(100, "w_to_kw", "watt") == 0.1
    assert target_value(1, "int01_to_bool", "none") is True
    with pytest.raises(ValueError, match="watt business point"):
        target_value(0.1, "w_to_kw", "kilowatt")


def test_reactive_conversion_rejects_unit_drift() -> None:
    assert target_value(-2500, "var_to_kvar", "var") == -2.5
    for unit in ("kvar", "watt"):
        with pytest.raises(ValueError, match="var business point"):
            target_value(1, "var_to_kvar", unit)
