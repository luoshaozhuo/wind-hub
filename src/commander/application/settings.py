"""Immutable Commander process settings model."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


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
    shutdown_grace_seconds: float
    persistence_interval_seconds: float = 0.05
    persistence_batch_size: int = 500
    persistence_max_events: int = 100_000
    max_request_id_bytes: int = 128
    accept_commit_timeout: float = 10.0
    continuous_outputs: frozenset[tuple[str, str]] = frozenset()
    service_id: str = "commander"
