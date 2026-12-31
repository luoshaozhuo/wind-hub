"""Validated runtime parameters of the current Storage Service.

All fields represent actual Kafka, TDengine, query, export and control policy.
No YAML, file version, Configuration Candidate or Repository-specific types.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, validate_default=True)


class KafkaConfig(_StrictModel):
    partitions: int = Field(default=3, strict=True, ge=1, le=65535)
    bootstrap_servers: str = Field(min_length=1, max_length=2048)
    topic: str = Field(min_length=1, max_length=256)
    group_id: str = Field(min_length=1, max_length=256)
    max_poll_records: int = Field(default=500, ge=1, le=5000)
    max_partition_workers: int = Field(default=4, ge=1, le=64)
    commit_interval_ms: int = Field(default=1000, ge=100, le=10000)
    commit_timeout_ms: int = Field(default=10000, ge=100, le=120000)
    shutdown_drain_timeout_ms: int = Field(default=120000, strict=True, ge=1000, le=600000)


class DatabaseConfig(_StrictModel):
    precision: Literal["us"] = "us"
    duration: str = "30d"
    keep: str = "1095d"
    cachemodel: Literal["none", "last_row", "last_value", "both"] = "none"
    vgroups: int = Field(default=4, strict=True, ge=1)
    buffer_mb: int = Field(default=256, strict=True, ge=1)
    replica: Literal[1] = 1
    comp: Literal[0, 1, 2] = 2
    wal_level: Literal[2] = 2
    wal_fsync_period_ms: Literal[0] = 0

    @model_validator(mode="after")
    def validate_retention(self) -> DatabaseConfig:
        pattern = r"[1-9][0-9]*d"
        if not re.fullmatch(pattern, self.duration) or not re.fullmatch(pattern, self.keep):
            raise ValueError("retention requires positive integer days")
        duration_days = int(self.duration[:-1])
        keep_days = int(self.keep[:-1])
        if keep_days < 3 * duration_days:
            raise ValueError("KEEP must cover at least three DURATION intervals")
        return self


class IngestionConfig(_StrictModel):
    batch_max_rows: int = Field(default=2000, strict=True, ge=1, le=2000)
    batch_max_bytes: int = Field(default=8388608, strict=True, ge=4096, le=8388608)
    batch_wait_ms: int = Field(default=5000, strict=True, ge=0, le=5000)
    buffer_max_rows: int = Field(default=10000, strict=True, ge=100, le=100000)
    buffer_max_bytes: int = Field(default=134217728, strict=True, ge=1048576, le=536870912)
    writer_count: int = Field(default=4, strict=True, ge=1, le=32)
    write_timeout_ms: int = Field(default=10000, strict=True, ge=100, le=120000)

    @model_validator(mode="after")
    def check_budget(self) -> IngestionConfig:
        if self.batch_max_rows > self.buffer_max_rows:
            raise ValueError("batch rows exceed buffer")
        if self.batch_max_bytes >= self.buffer_max_bytes:
            raise ValueError("buffer must include batch and driver overhead")
        return self


class TypeMapping(_StrictModel):
    bool: Literal["BOOL"]
    int8: Literal["TINYINT", "SMALLINT", "INT", "BIGINT"]
    uint8: Literal["TINYINT UNSIGNED", "SMALLINT UNSIGNED", "INT UNSIGNED", "BIGINT UNSIGNED"]
    int16: Literal["SMALLINT", "INT", "BIGINT"]
    uint16: Literal["SMALLINT UNSIGNED", "INT UNSIGNED", "BIGINT UNSIGNED"]
    int32: Literal["INT", "BIGINT"]
    uint32: Literal["INT UNSIGNED", "BIGINT UNSIGNED"]
    int64: Literal["BIGINT"]
    uint64: Literal["BIGINT UNSIGNED"]
    float32: Literal["FLOAT", "DOUBLE"]
    float64: Literal["DOUBLE"]
    string: Literal["VARCHAR"]
    bytes: Literal["VARBINARY"]


class TDengineConfig(_StrictModel):
    endpoint: str = Field(min_length=1, max_length=256)
    credential_ref: str
    database: DatabaseConfig
    max_connections: int = Field(default=8, ge=1, le=64)
    max_inflight_sql: int = Field(default=4, ge=1, le=32)
    max_concurrent_ddl: int = Field(default=2, ge=1, le=8)
    ingestion: IngestionConfig
    type_mapping: TypeMapping

    @field_validator("credential_ref")
    @classmethod
    def check_credential_reference(cls, value: str) -> str:
        if not re.fullmatch(r"env:[A-Z_][A-Z0-9_]*", value):
            raise ValueError("credential_ref must be a controlled env:NAME reference")
        return value

    @model_validator(mode="after")
    def check_limits(self) -> TDengineConfig:
        if self.max_inflight_sql > self.max_connections:
            raise ValueError("max_inflight_sql exceeds max_connections")
        if self.ingestion.writer_count > self.max_inflight_sql:
            raise ValueError("writer_count exceeds max_inflight_sql")
        return self


class QueryConfig(_StrictModel):
    max_page_size: int = Field(default=1000, ge=1, le=1000)
    max_range_days: int = Field(default=31, ge=1, le=365)
    max_concurrent: int = Field(default=4, ge=1, le=32)
    timeout_ms: int = Field(default=30000, ge=100, le=120000)


class ExportConfig(_StrictModel):
    root: Path
    max_jobs: int = Field(default=2, ge=1, le=16)
    max_bytes: int = Field(default=1073741824, ge=1048576, le=10737418240)

    @field_validator("root")
    @classmethod
    def absolute_root(cls, value: Path) -> Path:
        if not value.is_absolute() or ".." in value.parts:
            raise ValueError("export.root must be absolute without parent traversal")
        return value


class BackupConfig(_StrictModel):
    enabled: bool = False
    root: Path
    max_jobs: int = Field(default=1, ge=1, le=4)
    max_bytes: int = Field(default=53687091200, ge=1048576, le=1099511627776)
    timeout_s: int = Field(default=600, ge=30, le=14400)

    @field_validator("root")
    @classmethod
    def absolute_root(cls, value: Path) -> Path:
        if not value.is_absolute() or ".." in value.parts:
            raise ValueError("backup.root must be absolute without parent traversal")
        return value


class RetryConfig(_StrictModel):
    initial_ms: int = Field(default=500, ge=100, le=60000)
    max_ms: int = Field(default=30000, ge=1000, le=600000)
    max_attempts: int = Field(default=0, ge=0, le=100)

    @model_validator(mode="after")
    def check_interval(self) -> RetryConfig:
        if self.max_ms < self.initial_ms:
            raise ValueError("max_ms must not be below initial_ms")
        return self


class ReconciliationConfig(_StrictModel):
    auto_alter: bool = False
    allow_retention_shrink: bool = False
    owner_instance_id: str = Field(min_length=1, max_length=256)


class GrpcConfig(_StrictModel):
    listen_host: str = Field(min_length=1)
    listen_port: int = Field(default=51110, ge=1, le=65535)
    max_active_rpcs: int = Field(default=64, ge=1, le=512)
    allow_unauthenticated_status: bool = False


class CallerPermission(_StrictModel):
    token_env: str
    permissions: list[
        Literal[
            "storage.read",
            "storage.trace",
            "storage.export",
            "storage.backup",
            "storage.inspect",
            "storage.operate",
            "storage.admin",
        ]
    ] = Field(min_length=1)
    wind_farms: list[str] = Field(min_length=1)

    @field_validator("token_env")
    @classmethod
    def validate_token_env(cls, value: str) -> str:
        if re.fullmatch(r"[A-Z_][A-Z0-9_]*", value) is None:
            raise ValueError("caller token_env must be an environment variable name")
        return value


class AuthConfig(_StrictModel):
    callers: list[CallerPermission] = Field(min_length=1)


class StorageConfig(_StrictModel):
    service_id: str = Field(min_length=1, max_length=256)
    allowed_wind_farms: list[str] = Field(min_length=1)
    kafka: KafkaConfig
    grpc: GrpcConfig
    auth: AuthConfig
    tdengine: TDengineConfig
    query: QueryConfig
    export: ExportConfig
    backup: BackupConfig
    retry: RetryConfig
    reconciliation: ReconciliationConfig

    @model_validator(mode="after")
    def check_identity(self) -> StorageConfig:
        if any(
            not farm or len(farm.encode("utf-8")) > 256 for farm in self.allowed_wind_farms
        ) or len(set(self.allowed_wind_farms)) != len(self.allowed_wind_farms):
            raise ValueError("allowed_wind_farms must be unique bounded identities")
        names = [item.token_env for item in self.auth.callers]
        if len(names) != len(set(names)):
            raise ValueError("caller token environment names must be unique")
        if self.service_id != self.reconciliation.owner_instance_id:
            raise ValueError("Storage owner_instance_id must equal service_id")
        if self.kafka.max_poll_records > self.tdengine.ingestion.buffer_max_rows:
            raise ValueError("Kafka fetch records exceed bounded row buffer")
        if self.export.root == self.backup.root:
            raise ValueError("export and backup roots must not be identical")
        return self
