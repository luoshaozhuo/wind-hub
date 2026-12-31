"""Sink→Storage Kafka binary 线契约编解码性能基线（无 broker/TDengine I/O）。

被测对象是 Sink 编码器与 Storage 严格解码器这一对冻结线契约实现（跨两个
模块的公共契约表面），不含 Collector 管线。按 testing.md §6：无正式 SLA
时只建立 baseline 并报告实测环境与分布，不虚构生产阈值。
"""

from __future__ import annotations

import time
from datetime import UTC, datetime
from typing import Any

import pytest

from collector.application.batch_builder import BatchBuilder
from core.application import ProtocolSample
from sink_service.application.delivery_point import project_cycle
from sink_service.infrastructure.adapters.outbound.kafka_wire import encode_kafka_wide
from storage_service.domain.wide_record import WideRecord
from tests.support.frame import unpack
from tests.support.kafka_wire import decoded

# 合成语义身份：线协议只接受内容哈希 ID，不使用已退役的版本字符串。
_POINT_TABLE_ID = "pt_" + "a" * 64
_DEVICE_CONFIG_ID = "dev_" + "b" * 64

pytestmark = [pytest.mark.module, pytest.mark.performance]


def _samples(points: int) -> tuple[ProtocolSample, ...]:
    now = datetime.now(UTC)
    return tuple(
        ProtocolSample(point_id=f"turbine.point.{i:04d}", value=i * 0.5, timestamp=now)
        for i in range(points)
    )


def _percentiles(values: list[float]) -> dict[str, float]:
    ordered = sorted(values)

    def pct(p: float) -> float:
        index = min(len(ordered) - 1, int(len(ordered) * p))
        return ordered[index]

    return {"p50": pct(0.50), "p95": pct(0.95), "p99": pct(0.99)}


def test_kafka_binary_encode_and_storage_validation_baseline(record_property: Any) -> None:
    """Isolate actual 500-point Sink JSON encoding and Storage validation."""
    points = 500
    batches = 600
    samples = _samples(points)
    batch = BatchBuilder(
        site_id="farm-a",
        collector_id="collector-1",
        delivery="reliable",
        max_staleness_ms=500,
        max_samples_per_batch=points,
        max_batch_bytes=1024 * 1024,
    ).pack(
        "wtg-01",
        samples,
        device_type="wtg",
        point_table_id=_POINT_TABLE_ID,
        task_id="task-load",
        device_config_id=_DEVICE_CONFIG_ID,
        sample_time=samples[0].timestamp,
        expected_point_ids=tuple(sample.point_id for sample in samples),
    )[0]
    batch = unpack(batch)
    physical_points = tuple(sample.point_id for sample in batch.samples)
    point_types = {point_id: "float64" for point_id in physical_points}
    encode_latency_ms: list[float] = []
    decode_latency_ms: list[float] = []
    payload = b""
    encode_started = time.perf_counter()
    for _ in range(batches):
        started = time.perf_counter()
        payload = encode_kafka_wide(
            project_cycle(batch, batch.samples, "protocol"),
            delivery_id="history",
            device_index=0,
            device_config_id=batch.device_config_id,
            physical_points=physical_points,
            point_types=point_types,
        )
        encode_latency_ms.append((time.perf_counter() - started) * 1000)
    encode_elapsed = time.perf_counter() - encode_started
    decode_started = time.perf_counter()
    for _ in range(batches):
        started = time.perf_counter()
        row = WideRecord.from_ordered(decoded(payload, batch), physical_points)
        decode_latency_ms.append((time.perf_counter() - started) * 1000)
        assert row.values == tuple(sample.value for sample in batch.samples)
    decode_elapsed = time.perf_counter() - decode_started
    for name, elapsed, latencies in (
        ("sink_json_v3_encode", encode_elapsed, encode_latency_ms),
        ("storage_json_v3_validation", decode_elapsed, decode_latency_ms),
    ):
        baseline = {
            "stage": name,
            "rows": batches,
            "points_per_row": points,
            "rows_per_second": round(batches / elapsed, 2),
            "points_per_second": round(batches * points / elapsed, 2),
            "payload_mb_per_second": round(len(payload) * batches / elapsed / 1e6, 3),
            "payload_bytes_per_row": len(payload),
            "latency_ms": {k: round(v, 4) for k, v in _percentiles(latencies).items()},
            "environment": "in-process only; no broker or TDengine I/O",
        }
        record_property(f"{name}_rows_per_second", baseline["rows_per_second"])
        record_property(f"{name}_points_per_second", baseline["points_per_second"])
        print(f"\n[kafka-v3-baseline] {baseline}")
