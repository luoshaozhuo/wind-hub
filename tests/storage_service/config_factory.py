"""测试侧 StorageConfig 构造工厂（按现行生产契约直接校验构造）。

旧 ``load_storage_config`` 与 ``configs/services/*.yaml`` service envelope
已随统一 Configuration 设计退役（生产现从 Configuration 运行配置经
``StorageConfig.model_validate`` 构造）。本工厂以相同方式构造合法基础
配置，参数值取自退役前 ``service_storage-main_v2.0.0.yaml``；其中
``ingestion.batch_wait_ms`` 因模型边界收紧（≤5000）取现行允许的最大值，
其余与退役配置逐值一致。
"""

from __future__ import annotations

from storage_service.application.config import StorageConfig

_TYPE_MAPPING = {
    "bool": "BOOL",
    "int8": "TINYINT",
    "uint8": "TINYINT UNSIGNED",
    "int16": "SMALLINT",
    "uint16": "SMALLINT UNSIGNED",
    "int32": "INT",
    "uint32": "INT UNSIGNED",
    "int64": "BIGINT",
    "uint64": "BIGINT UNSIGNED",
    "float32": "FLOAT",
    "float64": "DOUBLE",
    "string": "VARCHAR",
    "bytes": "VARBINARY",
}

_BASE_VALUES = {
    "service_id": "storage-main",
    "allowed_wind_farms": ["farm-a"],
    "grpc": {
        "listen_host": "127.0.0.1",
        "listen_port": 51110,
        "max_active_rpcs": 64,
        "allow_unauthenticated_status": False,
    },
    "auth": {
        "callers": [
            {
                "token_env": "WIND_HUB_STORAGE_OPERATOR_TOKEN",
                "permissions": [
                    "storage.read",
                    "storage.export",
                    "storage.backup",
                    "storage.inspect",
                    "storage.operate",
                    "storage.admin",
                ],
                "wind_farms": ["farm-a"],
            }
        ]
    },
    "kafka": {
        "bootstrap_servers": "192.168.1.20:9092",
        "topic": "windhub-history",
        "group_id": "storage-main",
        "max_poll_records": 500,
        "max_partition_workers": 4,
        "commit_interval_ms": 1000,
        "commit_timeout_ms": 10000,
        "shutdown_drain_timeout_ms": 120000,
    },
    "tdengine": {
        "endpoint": "127.0.0.1:6041",
        "credential_ref": "env:WIND_HUB_TDENGINE_PASSWORD",
        "database": {
            "precision": "us",
            "duration": "30d",
            "keep": "1095d",
            "vgroups": 4,
            "buffer_mb": 256,
            "replica": 1,
            "comp": 2,
            "cachemodel": "none",
            "wal_level": 2,
            "wal_fsync_period_ms": 0,
        },
        "max_connections": 8,
        "max_inflight_sql": 4,
        "max_concurrent_ddl": 2,
        "ingestion": {
            "batch_max_rows": 1000,
            "batch_max_bytes": 8388608,
            "batch_wait_ms": 5000,
            "buffer_max_rows": 10000,
            "buffer_max_bytes": 134217728,
            "writer_count": 4,
            "write_timeout_ms": 10000,
        },
        "type_mapping": _TYPE_MAPPING,
    },
    "query": {
        "max_page_size": 1000,
        "max_range_days": 31,
        "max_concurrent": 4,
        "timeout_ms": 30000,
    },
    "export": {
        "root": "/var/lib/wind-hub/storage/exports",
        "max_jobs": 2,
        "max_bytes": 1073741824,
    },
    "backup": {
        "enabled": False,
        "root": "/var/lib/wind-hub/storage/backups",
        "max_jobs": 1,
        "max_bytes": 53687091200,
        "timeout_s": 600,
    },
    "retry": {
        "initial_ms": 500,
        "max_ms": 30000,
        "max_attempts": 0,
    },
    "reconciliation": {
        "auto_alter": False,
        "allow_retention_shrink": False,
        "owner_instance_id": "storage-main",
    },
}


def build_storage_config() -> StorageConfig:
    """构造与退役发行配置等值的合法 StorageConfig 基础实例。"""
    return StorageConfig.model_validate(_BASE_VALUES)
