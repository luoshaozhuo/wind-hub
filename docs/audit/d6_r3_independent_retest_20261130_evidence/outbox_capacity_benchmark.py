"""Collector Reliable durable Outbox 容量对照测量（D6-R3 §7/§11）。

对照既有 30 设备目标：30 台 × 10 Hz × 500 点 = 300 批/s 的持久化准入速率
（每批 append 先于受理、PubAck 后 acknowledge）。本脚本只测新 ReliableOutbox
的 SQLite FULL-sync 写入/退役通路，不复用 D5 Sink 证据。

运行：
    python3 docs/audit/d6_r3_independent_retest_20261130_evidence/outbox_capacity_benchmark.py
"""

from __future__ import annotations

import json
import statistics
import sys
import tempfile
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "src"))

from collector.infrastructure.adapters.outbound.reliable_outbox import ReliableOutbox  # noqa: E402
from contracts.sample_batch import SampleBatch, SampleItem  # noqa: E402
from datetime import UTC, datetime  # noqa: E402

DEVICES = 30
RATE_HZ = 10
POINTS_PER_BATCH = 500
DURATION_S = 30.0
TARGET_BATCHES_PER_S = DEVICES * RATE_HZ  # 300 批/s


def _batch(device_index: int, cycle: int) -> SampleBatch:
    now = datetime.now(UTC)
    batch_id = f"bench-{device_index:02d}-{cycle:06d}"
    return SampleBatch(
        batch_id=batch_id,
        mode="reliable",
        wind_farm_id="farm-a",
        collector_id="collector-bench",
        task_id="task-bench",
        device_type="wind_turbine",
        device_id=f"wtg-{device_index:02d}",
        point_table_id="point_table_modbus_wtg_sim_v1.0.0",
        device_config_id=f"device_wtg-{device_index:02d}_v1.0.0",
        sample_time=now,
        publish_time=now,
        samples=tuple(
            SampleItem(
                point_id=f"point-{p:04d}",
                sample_id=f"{batch_id}-p{p:04d}",
                value=1200.0 + p,  # type: ignore[arg-type]
                quality="good",
                sample_time=now,
            )
            for p in range(POINTS_PER_BATCH)
        ),
    )


def main() -> int:
    results: dict[str, object] = {
        "target": {
            "devices": DEVICES,
            "rate_hz": RATE_HZ,
            "points_per_batch": POINTS_PER_BATCH,
            "required_batches_per_s": TARGET_BATCHES_PER_S,
        },
        "duration_s": DURATION_S,
    }
    with tempfile.TemporaryDirectory(prefix="outbox-cap-") as tmp:
        outbox = ReliableOutbox(Path(tmp) / "outbox.sqlite3", capacity=DEVICES * 4)
        latencies: list[float] = []
        appended = 0
        acknowledged = 0
        cycle = 0
        deadline = time.monotonic() + DURATION_S
        steady_start = time.monotonic()
        while time.monotonic() < deadline:
            cycle += 1
            batches = tuple(_batch(d, cycle) for d in range(DEVICES))
            t0 = time.perf_counter()
            outbox.append(batches)
            t1 = time.perf_counter()
            for batch in batches:
                outbox.acknowledge(batch.batch_id)
            t2 = time.perf_counter()
            latencies.append((t2 - t0) * 1000.0)
            appended += len(batches)
            acknowledged += len(batches)
        elapsed = time.monotonic() - steady_start
        outbox.close()
        batch_rate = appended / elapsed
        results["appended"] = appended
        results["acknowledged"] = acknowledged
        results["elapsed_s"] = round(elapsed, 3)
        results["sustained_batches_per_s"] = round(batch_rate, 1)
        results["sustained_values_per_s"] = round(batch_rate * POINTS_PER_BATCH, 1)
        results["cycles_per_s"] = round(cycle / elapsed, 2)
        results["append_plus_ack_latency_ms"] = {
            "mean": round(statistics.fmean(latencies), 3),
            "p50": round(statistics.median(latencies), 3),
            "p99": round(sorted(latencies)[max(0, int(len(latencies) * 0.99) - 1)], 3),
            "max": round(max(latencies), 3),
        }
        results["verdict_vs_target"] = (
            "PASS" if batch_rate >= TARGET_BATCHES_PER_S else "FAIL"
        )
        results["headroom_ratio"] = round(batch_rate / TARGET_BATCHES_PER_S, 2)
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0 if results["verdict_vs_target"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
