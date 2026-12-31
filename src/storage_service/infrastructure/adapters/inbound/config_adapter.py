"""Translate current typed Configuration into actual Storage operational limits."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from contracts.scalar_codec import decode_scalar
from core.infrastructure.runtime_config import CurrentRuntimeConfig, runtime_kind
from storage_service.application.config import StorageConfig
from storage_service.application.runtime_config import (
    CurrentStoragePlan,
    StorageInput,
    storage_plan,
)


def current_storage_config(
    source: CurrentRuntimeConfig,
) -> tuple[StorageConfig, CurrentStoragePlan, Path]:
    """Reject missing or inconsistent SQLite service parameters before I/O."""
    if runtime_kind(source) != "storage":
        raise ValueError("Storage runtime DTO expected")
    dto = source.config.storage
    values: dict[str, Any] = {
        field.column: decode_scalar(field.value) for field in dto.service_parameters.fields
    }
    if dto.service.service_id != source.config.service_id:
        raise ValueError("Storage runtime identity mismatch")
    if dto.kafka.target_type != "kafka" or not dto.kafka.enabled:
        raise ValueError("Storage requires an enabled Kafka Sink")
    plan = storage_plan(
        StorageInput(
            dto.service.service_id,
            source.config_hash,
            dto.service.bind_host,
            dto.service.port,
            tuple(f.farm_id for f in dto.farms if f.enabled),
            tuple(t.table_name for t in dto.point_tables),
            tuple((d.farm_id, d.device_id, d.point_table_name) for d in dto.devices),
            {f.column: decode_scalar(f.value) for f in dto.kafka.target_parameters},
            values,
        )
    )
    archive_root = Path(values["cache_directory"])
    if not archive_root.is_absolute():
        raise ValueError("Storage cache_directory must be an absolute path")
    try:
        types = json.loads(values["type_mapping"])
    except (TypeError, ValueError) as exc:
        raise ValueError("Storage type_mapping must be valid JSON") from exc
    if not isinstance(types, dict):
        raise ValueError("Storage type_mapping must be a JSON object")
    if values["db_precision"] != "us":
        raise ValueError("TDengine wide-table schema requires microsecond precision")
    storage = StorageConfig.model_validate(
        {
            "service_id": plan.service_id,
            "allowed_wind_farms": list(plan.farms),
            "kafka": {
                "bootstrap_servers": ",".join(plan.kafka_servers),
                "topic": plan.kafka_topic,
                "partitions": next(
                    (
                        decode_scalar(f.value)
                        for f in dto.kafka.target_parameters
                        if f.column == "partitions"
                    ),
                    3,
                ),
                "group_id": plan.kafka_group,
                "max_poll_records": values["max_poll_records"],
                "max_partition_workers": values["max_partition_workers"],
                "commit_interval_ms": values["commit_interval_ms"],
            },
            "grpc": {
                "listen_host": dto.service.bind_host,
                "listen_port": dto.service.port,
                "max_active_rpcs": values["max_active_rpcs"],
                "allow_unauthenticated_status": False,
            },
            "auth": {
                "callers": [
                    {
                        "token_env": "WIND_HUB_STORAGE_CLI_TOKEN",
                        "permissions": [
                            "storage.read",
                            "storage.export",
                            "storage.backup",
                            "storage.inspect",
                            "storage.operate",
                            "storage.admin",
                        ],
                        "wind_farms": list(plan.farms),
                    },
                ],
            },
            "tdengine": {
                "endpoint": plan.tdengine_endpoint,
                "credential_ref": "env:TDENGINE_PASSWORD",
                "database": {
                    "precision": "us",
                    "duration": f"{values['db_duration_days']}d",
                    "keep": f"{values['db_keep_days']}d",
                    "vgroups": values["db_vgroups"],
                    "buffer_mb": values["db_buffer_mb"],
                    "replica": values["db_replica"],
                    "comp": values["db_comp"],
                    "cachemodel": values["db_cachemodel"],
                    "wal_level": values["db_wal_level"],
                    "wal_fsync_period_ms": values["db_wal_fsync_period_ms"],
                },
                "max_connections": values["max_connections"],
                "max_inflight_sql": values["max_inflight_sql"],
                "max_concurrent_ddl": values["max_concurrent_ddl"],
                "ingestion": {
                    "batch_max_rows": values["batch_max_rows"],
                    "batch_max_bytes": values["batch_max_bytes"],
                    "batch_wait_ms": values["batch_wait_ms"],
                    "buffer_max_rows": values["buffer_max_rows"],
                    "buffer_max_bytes": values["buffer_max_bytes"],
                    "writer_count": values["writer_count"],
                    "write_timeout_ms": values["write_timeout_ms"],
                },
                "type_mapping": types,
            },
            "query": {
                "max_page_size": values["query_max_page_size"],
                "max_range_days": values["query_max_range_days"],
                "max_concurrent": values["query_max_concurrent"],
                "timeout_ms": values["query_timeout_ms"],
            },
            "export": {
                "root": values["export_root"],
                "max_jobs": values["export_max_jobs"],
                "max_bytes": values["export_max_bytes"],
            },
            "backup": {
                "enabled": bool(values["backup_enabled"]),
                "root": values["backup_root"],
                "max_jobs": values["backup_max_jobs"],
                "max_bytes": values["backup_max_bytes"],
                "timeout_s": values["backup_timeout_s"],
            },
            "retry": {
                "initial_ms": values["retry_initial_ms"],
                "max_ms": values["retry_max_ms"],
                "max_attempts": values["retry_max_attempts"],
            },
            "reconciliation": {
                "owner_instance_id": plan.service_id,
                "auto_alter": bool(values["auto_alter"]),
                "allow_retention_shrink": bool(values["allow_retention_shrink"]),
            },
        }
    )
    return storage, plan, archive_root
