"""Immutable Commander process settings model."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def feedback_timeout_ms() -> int:
    value = int(os.environ.get("WIND_HUB_COMMANDER_FEEDBACK_TIMEOUT_MS", "500"))
    if not 1 <= value <= 2147483647:
        raise ValueError("invalid Commander feedback timeout")
    return value


@dataclass(frozen=True, slots=True)
class PermitTarget:
    """G2 的许可端点。协议数据由独立工业连接传输。"""

    gateway_id: str
    endpoint: str
    token_env: str


@dataclass(frozen=True, slots=True)
class ServiceSettings:
    queue_timeout: float
    connect_timeout: float
    write_timeout: float
    idle_timeout: float
    watchdog_interval: float
    global_capacity: int
    max_queued_batches_per_device: int
    max_queued_batches_global: int
    max_batch_points: int
    sqlite_path: Path
    max_storage_bytes: int
    reserved_storage_bytes: int
    admission_stop_ratio: float
    retention_seconds: int
    cleanup_interval_seconds: float
    audit_stream: str
    audit_subject: str
    nats_servers: tuple[str, ...]
    audit_retry_base: float
    audit_retry_max: float
    shutdown_grace_seconds: float
    persistence_interval_seconds: float = 0.05
    persistence_batch_size: int = 500
    persistence_max_events: int = 100_000
    max_request_id_bytes: int = 128
    accept_commit_timeout: float = 10.0
    permit_targets: dict[str, PermitTarget] = field(default_factory=dict)
    permitted_points: dict[str, frozenset[str]] = field(default_factory=dict)
    continuous_outputs: frozenset[tuple[str, str]] = frozenset()
    service_id: str = "commander"
