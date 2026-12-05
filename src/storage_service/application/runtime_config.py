"""Validate Storage Kafka and TDengine settings from current SQLite DTO."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from contracts.scalar_codec import decode_scalar
from core.infrastructure.runtime_config import CurrentRuntimeConfig


@dataclass(frozen=True, slots=True)
class CurrentStoragePlan:
    service_id: str
    revision: int
    config_hash: str
    bind_address: str
    farms: tuple[str, ...]
    kafka_servers: tuple[str, ...]
    kafka_topic: str
    kafka_group: str
    tdengine_endpoint: str
    settings: dict[str, Any]


def storage_plan(source: CurrentRuntimeConfig) -> CurrentStoragePlan:
    """Return fail-closed storage bindings; avoid legacy configuration snapshots."""
    response = source.config
    if response.WhichOneof("config") != "storage":
        raise ValueError("Storage runtime DTO expected")
    dto = response.storage
    if dto.service.service_id != response.service_id:
        raise ValueError("Storage runtime identity mismatch")
    farms = tuple(sorted(farm.farm_id for farm in dto.farms if farm.enabled))
    if not farms or len(farms) != len(set(farms)):
        raise ValueError("Storage requires distinct enabled Farms")
    table_names = {table.table_name for table in dto.point_tables}
    if len(table_names) != len(dto.point_tables):
        raise ValueError("Storage requires unambiguous PointTable identities")
    ids: set[tuple[str, str]] = set()
    for device in dto.devices:
        key = device.farm_id, device.device_id
        if key in ids or device.farm_id not in farms:
            raise ValueError("Storage Device is duplicated or outside assigned Farms")
        ids.add(key)
        if device.point_table_name not in table_names:
            raise ValueError("Storage Device has no complete PointTable closure")
    if dto.kafka.target_type != "kafka" or not dto.kafka.enabled:
        raise ValueError("Storage requires an enabled Kafka Sink")
    kafka_settings = {
        item.column: decode_scalar(item.value) for item in dto.kafka.target_parameters
    }
    raw_servers = kafka_settings.get("bootstrap_servers")
    if not isinstance(raw_servers, str | bytes | bytearray):
        raise ValueError("Kafka bootstrap_servers must be a JSON array")
    try:
        servers = json.loads(raw_servers)
    except (ValueError, TypeError) as exc:
        raise ValueError("Kafka bootstrap_servers must be a JSON array") from exc
    if (
        not isinstance(servers, list)
        or not servers
        or any(not isinstance(item, str) or not item.strip() for item in servers)
    ):
        raise ValueError("Kafka bootstrap_servers must be a nonempty address list")
    topic = kafka_settings.get("topic")
    if not isinstance(topic, str) or not topic:
        raise ValueError("Kafka topic is missing")
    values = {item.column: decode_scalar(item.value) for item in dto.service_parameters.fields}
    host = values.get("tdengine_hostname") or values.get("tdengine_ip")
    port = values.get("tdengine_port")
    if not isinstance(host, str) or not host or type(port) is not int:
        raise ValueError("Storage TDengine endpoint is incomplete")
    if not 1 <= port <= 65535:
        raise ValueError("Storage TDengine port is out of range")
    group_id = values.get("kafka_group_id")
    if not isinstance(group_id, str) or not group_id:
        raise ValueError("Storage Kafka group identity is missing")
    return CurrentStoragePlan(
        service_id=response.service_id,
        revision=source.revision,
        config_hash=source.config_hash,
        bind_address=f"{dto.service.bind_host}:{dto.service.port}",
        farms=farms,
        kafka_servers=tuple(servers),
        kafka_topic=topic,
        kafka_group=group_id,
        tdengine_endpoint=f"{host}:{port}",
        settings=values,
    )
