"""逐项确认和原生结果不确定性。"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BatchOutcome:
    """Zero-based per-sample indexes: delivered has confirmed business updates."""

    delivered: tuple[int, ...]
    settled: tuple[int, ...]
    error: str = ""
    successful_attempts: int = 0
    failed_attempts: int = 0
    successful_latencies_ms: tuple[float, ...] = ()
    permanent: tuple[int, ...] = ()
    successful_latency_weights: tuple[tuple[float, int], ...] = ()
    # Kafka-only: device lock, metadata, send submission, confirmation wall seconds.
    kafka_stage_seconds: tuple[float, float, float, float] | None = None
    # QuotaWriter global quota, physical Sink quota, native I/O wait in seconds.
    quota_stage_seconds: tuple[float, float, float] | None = None
    # Native result was not proven negative or committed; do not release the
    # physical endpoint owner even when the adapter returned normally.
    native_unknown: bool = False
