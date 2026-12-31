"""F-3 幂等配置全矩阵与 F-4 Redis 逻辑库隔离的独立复测。

冻结 Sink 设计要求 Reliable Kafka 必须 ACK=all 且幂等，错误值严格拒绝；
`inst_sink_ext_redis.db_index` 必须真正生效，禁止静默落 DB 0。用例覆盖
Configuration Scalar 的 bool/int 编码全矩阵，并以真实 Redis 验证逻辑库隔离。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from contracts import configuration_pb2 as config_pb
from core.application.runtime_config_model import ConfigSource
from tests.support.redis_client import RedisTestClient, parse_address

pytestmark = [pytest.mark.module, pytest.mark.functional]


@pytest.fixture(autouse=True)
def _semantics_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point the worker semantic archive at a writable directory."""
    directory = tmp_path / "semantics"
    directory.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("WIND_HUB_SINK_SEMANTICS_DIR", str(directory))
    return directory


def _reliable_config(**overrides: Any) -> config_pb.ServiceRuntimeConfigResponse:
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
    dto.broker.port = 4222
    dto.broker.enabled = True

    numeric = {
        "metrics_window_ms": 60_000,
        "max_samples_per_batch": 500,
        "max_batch_bytes": 1_048_576,
        "max_inflight_global": 8,
        "max_inflight_per_sink": 4,
        "max_pending_points": 10_000,
        "max_reconnect_interval_ms": 5_000,
        "buffer_seconds": 60,
        "buffer_max_bytes": 134217728,
        "max_age_seconds": 86400,
        "drain_timeout_ms": 5000,
        "pull_max_messages": 1024,
        "pull_max_bytes": 16777216,
        "pull_max_wait_ms": 100,
        "ack_wait_seconds": 30,
        "retry_base_ms": 200,
        "retry_max_ms": 30_000,
        "replay_max_rate_per_second": 100,
        "replay_starvation_alarm_seconds": 60,
        "dlq_max_bytes": 10_485_760,
        "dlq_max_age_seconds": 86_400,
        "connect_timeout_ms": 5_000,
    }
    for column, number in numeric.items():
        entry = dto.service_parameters.fields.add()
        entry.column = column
        entry.value.sint64_value = number
    for column, value in {
        "reliable_subject": "wh.hist.batch",
        "reliable_stream": "WH_HIST",
        "dead_letter_stream": "WH_HIST_DLQ",
        "dead_letter_subject": "wh.hist.dlq",
        "realtime_subject": "wh.rt.batch",
    }.items():
        entry = dto.service_parameters.fields.add()
        entry.column = column
        entry.value.string_value = value

    kafka = dto.targets.add()
    kafka.id = "kafka-main"
    kafka.target_type = "kafka"
    kafka.hostname = "127.0.0.1"
    kafka.port = 19092
    kafka.enabled = True
    parameters: dict[str, Any] = {
        "bootstrap_servers": '["127.0.0.1:19092"]',
        "topic": "wh-hist",
        "write_timeout_ms": 5000,
        "acks": "all",
        "enable_idempotence": 1,
        "max_safe_inflight": 4,
        "supports_concurrent_write": 1,
    }
    parameters.update(overrides)
    for column, value in parameters.items():
        entry = kafka.target_parameters.add()
        entry.column = column
        if isinstance(value, bool):
            entry.value.bool_value = value
        elif isinstance(value, int):
            entry.value.sint64_value = value
        else:
            entry.value.string_value = str(value)

    delivery = dto.deliveries.add()
    delivery.id = "delivery-rel"
    delivery.device_order.append("device-1")
    delivery.collector_id = "collector"
    delivery.sink_service_id = "sink-main"
    delivery.sink_id = "kafka-main"
    delivery.device_group = "group-a"
    delivery.point_group = "all"
    delivery.data_level = "business"
    delivery.delivery_mode = "reliable"
    delivery.enabled = True
    delivery.effective_enabled = True

    device = dto.devices.add()
    device.device_id = "device-1"
    device.ip = "127.0.0.1"
    device.port = 502
    device.model_id = "model-1"
    device.device_type = "turbine"
    device.farm_id = "farm-a"
    device.group = "group-a"
    device.enabled = True
    device.protocol = "modbus"
    device.point_table_name = "pt-1"

    table = dto.point_tables.add()
    table.table_name = "pt-1"
    table.protocol = "modbus"
    point = table.points.add()
    point.point_name = "p1"
    point.protocol = "modbus"
    point.raw_dtype = "float64"
    point.business_unit = "watt"
    point.business_quantity = "power"
    point.business_scale_to_base = 1.0
    point.business_unit_symbol = point.raw_unit_symbol = "W"
    point.business_point_name = "bp1"
    point.dtype = "float64"
    point.raw_unit = "watt"
    point.raw_quantity = "power"
    point.raw_scale_to_base = 1.0
    point.scale = 1.0
    point.point_groups.extend(("all", "acquisition"))
    for task in dto.deliveries:
        task.collector_task_id = "collect"
        task.model_id = "model-1"
        task.source_point_group = "acquisition"
        if task.delivery_mode == "reliable":
            task.delivery_parameters.add(column="sampling_multiplier").value.sint64_value = 1
            task.delivery_parameters.add(column="source_interval_ms").value.sint64_value = 1000
    return response


def _worker(**overrides: Any) -> Any:
    from sink_service.infrastructure.worker_process import SinkDataWorker

    return SinkDataWorker(
        ConfigSource(config_hash="a" * 64, config=_reliable_config(**overrides)),
        "reliable",
        frozenset(),
    )


@pytest.mark.parametrize(
    ("value", "accepted"),
    [
        (1, True),
        (True, True),
        (0, False),
        (False, False),
        (2, False),
        (-1, False),
    ],
)
def test_idempotence_matrix_rejects_every_false_value(value: Any, accepted: bool) -> None:
    """Configuration Scalar 的 bool/int 编码下，错误幂等值必须严格拒绝。"""
    if accepted:
        _worker(enable_idempotence=value)
    else:
        with pytest.raises(ValueError, match="enable_idempotence"):
            _worker(enable_idempotence=value)


@pytest.mark.parametrize("missing", [None, "1", 1.0, {}, []])
def test_idempotence_null_and_illegal_types_are_rejected(missing: Any) -> None:
    with pytest.raises(ValueError, match="enable_idempotence|acks"):
        _worker(enable_idempotence=missing)


def test_idempotence_absent_is_rejected() -> None:
    """缺省不是幂等：必须显式声明且为真。"""
    response = _reliable_config()
    for entry in response.sink.targets[0].target_parameters:
        if entry.column == "enable_idempotence":
            entry.Clear()
    from sink_service.infrastructure.worker_process import SinkDataWorker

    with pytest.raises(ValueError, match="enable_idempotence|acks"):
        SinkDataWorker(ConfigSource(config_hash="a" * 64, config=response), "reliable", frozenset())


def test_acks_must_be_all() -> None:
    with pytest.raises(ValueError, match="acks"):
        _worker(acks="1")


@pytest.mark.asyncio
async def test_redis_db_index_selects_the_configured_logical_database(
    redis_service: str,
) -> None:
    """F-4：db_index 必须真正生效，禁止静默落 DB 0。"""
    from datetime import UTC, datetime

    from sink_service.application.delivery_point import DeliveryPoint
    from sink_service.infrastructure.adapters.outbound.realtime_adapters import RedisOutput

    address = redis_service
    host, port = parse_address(address)
    probe = RedisTestClient(address)
    await probe.connect()
    writer = RedisOutput(host=host, port=port, namespace="wind-hub-f4", timeout_ms=3000, db_index=3)
    now = datetime.now(UTC)
    sample = DeliveryPoint(
        wind_farm_id="farm-a",
        collector_id="collector-rt",
        task_id="task-1",
        device_type="turbine",
        device_id="device-1",
        point_table_id="pt_" + "a" * 64,
        batch_id="batch-f4",
        point_id="p1",
        sample_id="s-f4",
        value=42.0,
        quality="good",
        sample_time=now,
        publish_time=now,
        receive_time=None,
        max_staleness_ms=60_000,
    )
    try:
        await writer.open()
        outcome = await writer.write_batch((sample,))
        assert outcome.delivered == (0,), outcome.error

        key = "wind-hub-f4:farm-a:collector-rt:device-1:p1"
        # 写入必须落在配置的逻辑库 DB 3。
        await probe._request("SELECT", "3")  # noqa: SLF001
        in_db3 = await probe.get(key)
        assert in_db3 is not None, "configured logical DB did not receive the sample"
        # DB 0 不得出现该键（禁止静默落默认库）。
        await probe._request("SELECT", "0")  # noqa: SLF001
        in_db0 = await probe.get(key)
        assert in_db0 is None, "sample silently landed in the default logical DB"
    finally:
        await probe.close()
        await writer.close()


def test_redis_db_index_must_be_a_nonnegative_integer() -> None:
    from sink_service.infrastructure.adapters.outbound.realtime_adapters import RedisOutput

    for bad in (-1, "3", 1.5, None):
        with pytest.raises(ValueError, match="db_index"):
            RedisOutput(
                host="127.0.0.1",
                port=6379,
                namespace="wind-hub",
                timeout_ms=1000,
                db_index=bad,  # type: ignore[arg-type]
            )
