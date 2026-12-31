"""Real Configuration Runtime DTO builders for the Sink Modbus outlet tests."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from contracts import configuration_pb2 as config
from contracts.scalar_codec import encode_scalar
from core.application.runtime_config_model import ConfigSource
from sink_service.application.delivery_point import DeliveryPoint

FARM = "simulation"
SINK_ID = "sink-main"
COLLECTOR = "collector"
DEVICE = "wtg-1"
TABLE = "pt-modbus"
UNIT = 7
TARGET = "modbus-view"


def field(column: str, value: Any) -> config.ScalarField:
    return config.ScalarField(column=column, value=encode_scalar(value))


def sample(
    point_id: str,
    value: Any,
    *,
    quality: str = "good",
    sample_id: str = "s1",
    sample_time: datetime | None = None,
    max_staleness_ms: int | None = 60_000,
) -> DeliveryPoint:
    now = sample_time or datetime.now(UTC)
    return DeliveryPoint(
        wind_farm_id=FARM,
        collector_id=COLLECTOR,
        task_id="task-1",
        device_type="turbine",
        device_id=DEVICE,
        point_table_id=TABLE,
        batch_id="batch-1",
        point_id=point_id,
        sample_id=sample_id,
        value=value,
        quality=quality,  # type: ignore[arg-type]
        sample_time=now,
        publish_time=now,
        receive_time=now,
        max_staleness_ms=max_staleness_ms,
    )


def modbus_sink_source(
    *,
    port: int,
    points: tuple[str, ...] = ("p1", "p2"),
    value_start: int = 0,
    quality_start: int = 100,
    unit_id: int = UNIT,
    delivery_count: int = 1,
    target_parameters: list[config.ScalarField] | None = None,
    point_group: str = "all",
    device_group: str = "g1",
    target_type: str = "modbus_tcp",
    delivery_mode: str = "realtime",
    delivery_options: list[config.ScalarField] | None = None,
) -> ConfigSource[Any]:
    """Assemble one complete Sink runtime DTO exactly as Configuration serves it."""
    if target_parameters is None:
        target_parameters = [
            field("unit_id", unit_id),
            field("register_start", value_start),
            field("quality_register_start", quality_start),
            field("value_encoding", "float32_be"),
            field("quality_encoding", "separate_register"),
            field("quality_codes", '{"good": 0, "bad": 1, "uncertain": 2}'),
            # inst_sink_ext_modbus.write_timeout_ms NOT NULL DEFAULT 2000
            # (Configuration_Service_软件设计_v1_38 §15 DDL); every physical
            # target writer is wrapped in the bounded _SerializedTarget.
            field("write_timeout_ms", 2000),
        ]
    if delivery_options is None:
        delivery_options = [
            field("policy", "periodic"),
            field("sampling_multiplier", 1),
            field("source_interval_ms", 1000),
        ]
    table = config.RuntimePointTable(
        table_name=TABLE,
        protocol="modbus",
        points=[
            config.RuntimePoint(point_name=name, point_groups=["acquisition", point_group])
            for name in points
        ],
    )
    device = config.RuntimeDevice(
        device_id=DEVICE,
        farm_id=FARM,
        group=device_group,
        model_id="model-1",
        protocol="modbus",
        ip="127.0.0.1",
        port=1502,
        enabled=True,
        device_type="turbine",
        point_table_name=TABLE,
    )
    deliveries = [
        config.RuntimeDeliveryTask(
            id=f"delivery-{index}",
            collector_task_id="collect",
            model_id="model-1",
            source_point_group="acquisition",
            sink_service_id=SINK_ID,
            collector_id=COLLECTOR,
            sink_id=TARGET,
            device_group=device_group,
            point_group=point_group,
            data_level="protocol",
            delivery_mode=delivery_mode,
            enabled=True,
            effective_enabled=True,
            delivery_parameters=delivery_options,
        )
        for index in range(delivery_count)
    ]
    sink = config.SinkRuntimeConfig(
        service=config.RuntimeServiceBase(
            service_id=SINK_ID,
            hostname="sink-main",
            bind_host="0.0.0.0",
            port=4040,
            enabled=True,
            farm_id=FARM,
        ),
        farm=config.RuntimeFarm(farm_id=FARM, enabled=True),
        broker=config.RuntimeBroker(id="nats-main", hostname="127.0.0.1", port=4222, enabled=True),
        service_parameters=config.ResourceRecord(
            type=config.RESOURCE_SERV_SINK,
            fields=[
                field("reliable_subject", "wh.hist.batch"),
                field("max_samples_per_batch", 500),
                field("max_batch_bytes", 1_048_576),
                field("max_pending_points", 10_000),
                field("metrics_window_ms", 60_000),
                # Configuration 设计 §15 DDL：max_inflight_global /
                # max_inflight_per_sink 为必填 INTEGER（无默认），
                # worker_output_quota 对缺失配置 fail-closed。
                field("max_inflight_global", 8),
                field("max_inflight_per_sink", 4),
            ],
        ),
        targets=[
            config.RuntimeSinkTarget(
                id=TARGET,
                target_type=target_type,
                hostname="127.0.0.1",
                port=port,
                enabled=True,
                target_parameters=target_parameters,
            )
        ],
        deliveries=deliveries,
        point_tables=[table],
        devices=[device],
    )
    response = config.ServiceRuntimeConfigResponse(
        config_hash="a" * 64,
        service_type=config.SERVICE_SINK,
        service_id=SINK_ID,
        sink=sink,
    )
    return ConfigSource(config_hash="a" * 64, config=response)
