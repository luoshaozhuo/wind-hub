"""Validate Storage Kafka and TDengine settings from current SQLite DTO."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class CurrentStoragePlan:
    service_id: str
    config_hash: str
    bind_address: str
    farms: tuple[str, ...]
    kafka_servers: tuple[str, ...]
    kafka_topic: str
    kafka_group: str
    tdengine_endpoint: str
    settings: dict[str, Any]


@dataclass(frozen=True, slots=True)
class StorageInput:
    service_id: str
    config_hash: str
    host: str
    port: int
    farms: tuple[str, ...]
    tables: tuple[str, ...]
    devices: tuple[tuple[str, str, str], ...]
    kafka: dict[str, Any]
    settings: dict[str, Any]


def storage_plan(source: StorageInput) -> CurrentStoragePlan:
    """校验本地绑定的身份闭包和下游参数。"""
    farms = tuple(sorted(source.farms))
    if not farms or len(farms) != len(set(farms)):
        raise ValueError("Storage requires distinct enabled Farms")
    table_names = set(source.tables)
    if len(table_names) != len(source.tables):
        raise ValueError("Storage requires unambiguous PointTable identities")
    ids: set[tuple[str, str]] = set()
    for farm, device, table in source.devices:
        key = (farm, device)
        if key in ids or farm not in farms:
            raise ValueError("Storage Device is duplicated or outside assigned Farms")
        ids.add(key)
        if table not in table_names:
            raise ValueError("Storage Device has no complete PointTable closure")
    kafka_settings = source.kafka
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
    values = source.settings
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
        service_id=source.service_id,
        config_hash=source.config_hash,
        bind_address=f"{source.host}:{source.port}",
        farms=farms,
        kafka_servers=tuple(servers),
        kafka_topic=topic,
        kafka_group=group_id,
        tdengine_endpoint=f"{host}:{port}",
        settings=values,
    )
