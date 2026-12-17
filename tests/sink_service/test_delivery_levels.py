"""同一采集样本按 Delivery 分流，控制消费者只接受匹配的业务值。"""

from dataclasses import replace

import pytest

from core.application.runtime_config_model import ConfigSource
from sink_service.application.delivery_point import DeliveryPoint, target_value
from sink_service.infrastructure.realtime_runtime import CurrentSinkRealtime
from tests.sink_service.test_realtime_real_link import _batch, _config

pytestmark = [pytest.mark.unit, pytest.mark.functional]


def test_project_before_threshold_without_mutating_sibling_deliveries() -> None:
    config = _config("127.0.0.1:6379", "nats://127.0.0.1:4222")
    dto = config.sink
    for level in ("business", "raw"):
        target = dto.targets.add()
        target.CopyFrom(dto.targets[0])
        target.id = level
        target.port += len(dto.targets)
        task = dto.deliveries.add()
        task.CopyFrom(dto.deliveries[0])
        task.id = task.sink_id = task.data_level = level
        task.delivery_parameters.add(column="absolute_threshold").value.double_value = 0.01
    runtime = CurrentSinkRealtime(ConfigSource(config_hash=config.config_hash, config=config))
    batch = _batch(config)
    source = DeliveryPoint.from_batch(batch, batch.samples[0])
    business = runtime._engines["business"]
    raw = runtime._engines["raw"]
    protocol = runtime._engines["delivery-rt"]
    assert business.offer(source) and raw.offer(source) and protocol.offer(source)
    key = source.device_id, source.point_id
    result = business._latest[key][0]
    assert result == replace(
        source, data_level="business", business_point_id="bp1", unit="kilowatt", value=0.1
    )
    assert not business._changed(business._project(replace(source, value=43)), result)
    assert business._changed(business._project(replace(source, value=50)), result)
    assert raw._latest[key][0].value == "4045000000000000"
    assert protocol._latest[key][0] == source and source.value == 42.0
    assert not business.offer(result)
    assert not business.offer(replace(source, point_table_id="other"))
    assert not raw.offer(replace(source, raw_payload_hex=None))
    assert raw.dropped_total == 1 and business.dropped_total == 2
    assert business._project(replace(source, quality="bad", value=None)).value is None


@pytest.mark.parametrize("target", ["gateway", "modbus_tcp"])
def test_raw_cannot_be_silently_forwarded_as_protocol(target: str) -> None:
    config = _config("127.0.0.1:6379", "nats://127.0.0.1:4222")
    config.sink.targets[0].target_type = target
    config.sink.deliveries[0].data_level = "raw"
    with pytest.raises(ValueError, match="RAW"):
        CurrentSinkRealtime(ConfigSource(config_hash=config.config_hash, config=config))


def test_conflicting_levels_on_same_output_key_are_rejected() -> None:
    config = _config("127.0.0.1:6379", "nats://127.0.0.1:4222")
    other = config.sink.deliveries.add()
    other.CopyFrom(config.sink.deliveries[0])
    other.id = "other"
    other.data_level = "business"
    with pytest.raises(ValueError, match="conflicting Delivery levels"):
        CurrentSinkRealtime(ConfigSource(config_hash=config.config_hash, config=config))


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
    batch = _batch(config)
    source = DeliveryPoint.from_batch(batch, batch.samples[0])
    for task, expected in (("delivery-rt", 0.042), ("business", 0.1)):
        engine = runtime._engines[task]
        assert engine.offer(source)
        assert engine._latest[("device-1", "p1")][0].target_values == ((task, expected),)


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
