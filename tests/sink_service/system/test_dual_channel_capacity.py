"""Single-instance, real three-process Realtime + Reliable capacity qualification.

R14 remains Reliable-only. This test publishes both channels concurrently and
observes Redis/Kafka, JetStream, /proc and authorized gRPC from outside Sink.
"""

from __future__ import annotations

import asyncio
import json
import os
import time
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from multiprocessing import get_context
from pathlib import Path
from typing import Any

import nats
import pytest
import yaml
from aiokafka import AIOKafkaConsumer
from aiokafka.admin import AIOKafkaAdminClient, NewTopic

from contracts import common_pb2, common_pb2_grpc
from tests.sink_service.system.conftest import (
    COLLECTOR_ID,
    DELIVERIES_INSTANCE,
    REALTIME_DELIVERY,
    REDIS_SINK,
    SINKS_INSTANCE,
    WIND_FARM_ID,
    SinkSystemHarness,
    make_system_batch,
    template_doc,
    template_path,
    worker_pid_set,
)
from tests.sink_service.system.test_capacity_r14_sustained import (
    _audit_duplicates,
    _fetch_metrics,
    _grpc_probe,
    _kafka_total_offset,
    _proc_cpu_rss,
    _stop_audit_consumer,
)
from tests.sink_service.system.test_concurrent_delivery_e2e import (
    _consumer_infos,
    _delivery_id,
    _durable_name,
    _write_concurrent_root,
)

pytestmark = [
    pytest.mark.system,
    pytest.mark.performance,
    pytest.mark.real_service,
    pytest.mark.docker,
    pytest.mark.slow,
]

DURATION_S = float(os.environ.get("D5_DUAL_DURATION_S", "600"))
RATE = float(os.environ.get("D5_DUAL_BATCH_RATE", "200"))
DEGREE = 30
POINTS = {"realtime": 100, "reliable": 500}
RESULT_DIR = Path(os.environ.get("D5_DUAL_RESULT_DIR", "/tmp"))
CLK_TCK = os.sysconf("SC_CLK_TCK")


def _devices() -> list[str]:
    return [f"WT{index:03d}" for index in range(1, DEGREE + 1)]


def _encode(
    token: str, mode: str, seq: int, device: str, points: int, now: datetime
) -> tuple[str, bytes]:
    batch = make_system_batch(mode, seq, points, token=token, device_id=device, now=now)
    return batch.subject(), batch.encode()


def _write_dual_root(harness: SinkSystemHarness, devices: list[str]) -> list[str]:
    delivery_ids = [_delivery_id(index) for index in range(len(devices))]
    _write_concurrent_root(
        harness,
        devices=devices,
        delivery_ids=delivery_ids,
        kafka_max_safe_inflight=16,
        kafka_max_batch_size=131072,
        kafka_linger_ms=10,
    )
    redis_host, _, redis_port = harness.stack.redis.rpartition(":")
    redis_template = template_doc("redis_realtime")
    redis_template["connection"] = {"host": redis_host, "port": int(redis_port)}
    redis_template["output"]["namespace"] = harness.namespace
    for path, document in (
        (template_path("redis_realtime"), redis_template),
        (template_path("realtime_power"), template_doc("realtime_power")),
    ):
        target = harness.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")

    sinks_path = harness.root / SINKS_INSTANCE
    sinks = yaml.safe_load(sinks_path.read_text(encoding="utf-8"))
    sinks["sinks"][REDIS_SINK] = {
        "template_id": "redis_realtime",
        "template_version": "1.0.0",
        "connection": {"host": redis_host, "port": int(redis_port)},
        "overrides": {},
    }
    sinks_path.write_text(yaml.safe_dump(sinks, sort_keys=False), encoding="utf-8")
    deliveries_path = harness.root / DELIVERIES_INSTANCE
    deliveries = yaml.safe_load(deliveries_path.read_text(encoding="utf-8"))
    deliveries["deliveries"][REALTIME_DELIVERY] = {
        "template_id": "realtime_power",
        "template_version": "1.0.0",
        "sink_id": REDIS_SINK,
        "desired_state": "START",
        "source": {
            "wind_farm_id": WIND_FARM_ID,
            "collector_id": COLLECTOR_ID,
            "devices": [],
            "points": [],
        },
        "overrides": {},
    }
    deliveries_path.write_text(yaml.safe_dump(deliveries, sort_keys=False), encoding="utf-8")
    return delivery_ids


def _slope(points: list[tuple[float, float]]) -> float:
    if len(points) < 2:
        return 0.0
    mean_x = sum(x for x, _ in points) / len(points)
    mean_y = sum(y for _, y in points) / len(points)
    denominator = sum((x - mean_x) ** 2 for x, _ in points)
    return sum((x - mean_x) * (y - mean_y) for x, y in points) / denominator if denominator else 0.0


def _rate(samples: list[dict[str, Any]], key: str, started: float) -> float:
    selected = [
        sample
        for sample in samples
        if started + 0.1 * DURATION_S <= sample["t"] <= started + 0.9 * DURATION_S
    ]
    if len(selected) < 2:
        return 0.0
    elapsed = selected[-1]["t"] - selected[0]["t"]
    return (selected[-1][key] - selected[0][key]) / elapsed if elapsed > 0 else 0.0


async def _delivery_metrics(harness: SinkSystemHarness) -> dict[str, float]:
    async with harness.channel() as channel:
        response = await common_pb2_grpc.CommonServiceStub(channel).GetMetrics(
            common_pb2.GetMetricsRequest(window_ms=60000, scope="delivery"), timeout=5
        )
    return {metric.name: metric.value for metric in response.metrics}


async def _enlarge_history(harness: SinkSystemHarness) -> None:
    from nats.js.api import StreamConfig

    client = await nats.connect(servers=harness.stack.nats, connect_timeout=10)
    try:
        js = client.jetstream()
        info = await js.stream_info(harness.history_stream)
        config = info.config
        config.max_bytes = 32 * 1024**3
        config.max_age = 900
        assert isinstance(config, StreamConfig)
        await js.update_stream(config)
    finally:
        await client.drain()


@pytest.mark.asyncio
async def test_single_instance_dual_channel_capacity(
    sink_harness: SinkSystemHarness,
) -> None:
    if DURATION_S < 60 or DURATION_S > 3600 or not 1 <= RATE <= 300:
        raise ValueError("dual capacity requires 60..3600s and 1..300 batches/s/channel")
    RESULT_DIR.mkdir(parents=True, exist_ok=True)
    devices = _devices()
    delivery_ids = _write_dual_root(sink_harness, devices)
    await sink_harness.provision_streams()
    await _enlarge_history(sink_harness)
    admin = AIOKafkaAdminClient(bootstrap_servers=sink_harness.stack.kafka)
    await admin.start()
    try:
        await admin.create_topics(
            [NewTopic(sink_harness.kafka_topic, num_partitions=4, replication_factor=1)]
        )
    finally:
        await admin.close()
    await sink_harness.start()
    publisher = await nats.connect(servers=sink_harness.stack.nats, connect_timeout=10)
    consumer = AIOKafkaConsumer(
        bootstrap_servers=sink_harness.stack.kafka,
        client_id=f"qa-dual-{sink_harness.token}",
    )
    pool = ProcessPoolExecutor(max_workers=4, mp_context=get_context("spawn"))
    loop = asyncio.get_running_loop()
    published = {"realtime": 0, "reliable": 0}
    scheduled = int(DURATION_S * RATE)
    names = {_durable_name(f"qa-{sink_harness.token}", delivery_id) for delivery_id in delivery_ids}
    samples: list[dict[str, Any]] = []
    samples_path = RESULT_DIR / "dual_channel_samples.jsonl"
    samples_path.write_text("", encoding="utf-8")
    result_path = RESULT_DIR / "dual_channel_result.json"
    tasks: list[asyncio.Task[None]] = []
    try:
        await consumer.start()
        baseline = await _kafka_total_offset(consumer, sink_harness.kafka_topic)
        # The consumer has no subscription, so use explicit topic partitions for audit.
        from aiokafka import TopicPartition

        baseline_partitions = {
            tp.partition: offset
            for tp, offset in (
                await consumer.end_offsets(
                    [TopicPartition(sink_harness.kafka_topic, p) for p in range(4)]
                )
            ).items()
        }
        started = time.monotonic()

        async def publish_channel(mode: str) -> None:
            js = publisher.jetstream()
            pending: deque[asyncio.Task[None]] = deque()
            previous: dict[str, asyncio.Task[None]] = {}

            async def ordered(
                prior: asyncio.Task[None] | None, seq: int, device: str, now: datetime
            ) -> None:
                subject, payload = await loop.run_in_executor(
                    pool, _encode, sink_harness.token, mode, seq, device, POINTS[mode], now
                )
                if prior is not None:
                    await prior
                if mode == "reliable":
                    ack = await js.publish(subject, payload, timeout=10)
                    assert ack.stream == sink_harness.history_stream
                else:
                    await publisher.publish(subject, payload)
                    await publisher.flush(timeout=10)
                published[mode] += 1

            try:
                for seq in range(scheduled):
                    due = started + seq / RATE
                    await asyncio.sleep(max(0.0, due - time.monotonic()))
                    device = devices[seq % DEGREE]
                    task = asyncio.create_task(
                        ordered(previous.get(device), seq, device, datetime.now(UTC))
                    )
                    previous[device] = task
                    pending.append(task)
                    if len(pending) >= 240:
                        await pending.popleft()
                while pending:
                    await pending.popleft()
            finally:
                for task in pending:
                    task.cancel()
                if pending:
                    await asyncio.gather(*pending, return_exceptions=True)

        tasks = [asyncio.create_task(publish_channel(mode)) for mode in POINTS]
        main_pid = sink_harness.process.proc.pid  # type: ignore[union-attr]
        while not all(task.done() for task in tasks):
            pids = worker_pid_set(main_pid) | {main_pid}
            ticks, rss_kb = _proc_cpu_rss(pids)
            infos = await _consumer_infos(sink_harness)
            ok, grpc_ms = await _grpc_probe(sink_harness)
            service_metrics = await _fetch_metrics(sink_harness)
            delivery_metrics = await _delivery_metrics(sink_harness)
            frame = {
                "t": time.monotonic(),
                "published_realtime": published["realtime"],
                "published_reliable": published["reliable"],
                "kafka_offset": await _kafka_total_offset(consumer, sink_harness.kafka_topic),
                "reliable_pending": sum(
                    info.num_pending + info.num_ack_pending
                    for name, info in infos.items()
                    if name in names
                ),
                "cpu_ticks": ticks,
                "rss_kb": rss_kb,
                "worker_pids": sorted(worker_pid_set(main_pid)),
                "grpc_ok": ok,
                "grpc_ms": grpc_ms,
                "realtime_lag_p99_ms": service_metrics.get("realtime_event_loop_lag_ms_p99"),
                "reliable_lag_p99_ms": service_metrics.get("reliable_event_loop_lag_ms_p99"),
                "realtime_delivered": delivery_metrics.get(
                    f"delivery.{REALTIME_DELIVERY}.delivered_total", 0.0
                ),
                "realtime_dropped": delivery_metrics.get(
                    f"delivery.{REALTIME_DELIVERY}.dropped_total", 0.0
                ),
                "realtime_received": delivery_metrics.get(
                    f"delivery.{REALTIME_DELIVERY}.received_total", 0.0
                ),
                "realtime_failed": delivery_metrics.get(
                    f"delivery.{REALTIME_DELIVERY}.failed_total", 0.0
                ),
                "reliable_delivered": sum(
                    delivery_metrics.get(f"delivery.{did}.delivered_total", 0.0)
                    for did in delivery_ids
                ),
                "reliable_failed": sum(
                    delivery_metrics.get(f"delivery.{did}.failed_total", 0.0)
                    for did in delivery_ids
                ),
            }
            samples.append(frame)
            with samples_path.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(frame, separators=(",", ":")) + "\n")
            await asyncio.sleep(1.0)
        await asyncio.gather(*tasks)
        drain_started = time.monotonic()
        drain_deadline = drain_started + 120.0
        while time.monotonic() < drain_deadline:
            infos = await _consumer_infos(sink_harness)
            pending = sum(
                info.num_pending + info.num_ack_pending
                for name, info in infos.items()
                if name in names
            )
            if pending == 0:
                break
            await asyncio.sleep(0.5)
        drain_seconds = time.monotonic() - drain_started
        await sink_harness.stop()
        final_offset = await _kafka_total_offset(consumer, sink_harness.kafka_topic)
        final_pending = sum(
            info.num_pending + info.num_ack_pending
            for name, info in (await _consumer_infos(sink_harness)).items()
            if name in names
        )
        latest_realtime = {}
        for device in devices:
            value = await sink_harness.wait_redis_value(
                sink_harness.redis_key("p000", device_id=device), timeout=10
            )
            assert value["device_id"] == device and value["quality"] == "good"
            latest_realtime[device] = value["sample_id"]
        # Read the Redis latest-value boundary before the slower full Kafka audit;
        # the production TTL must continue to expire keys normally afterwards.
        duplicate_audit = await _audit_duplicates(
            sink_harness, published["reliable"] * POINTS["reliable"], baseline_partitions
        )
        dlq = await sink_harness.dlq_count()

        first, last = samples[0], samples[-1]
        process_seconds = last["t"] - first["t"]
        cpu_seconds = (last["cpu_ticks"] - first["cpu_ticks"]) / CLK_TCK
        backlog_points = [(s["t"], float(s["reliable_pending"])) for s in samples]
        confirmed_batches = final_offset - baseline
        result = {
            "duration_s": DURATION_S,
            "degree": DEGREE,
            "reference_batches_per_s_per_channel": 300,
            "actual_target_batches_per_s_per_channel": RATE,
            "points_per_batch": POINTS,
            "scheduled_batches_per_channel": scheduled,
            "published": published,
            "publisher_batches_per_s_steady": {
                mode: _rate(samples, f"published_{mode}", started) for mode in POINTS
            },
            "reliable_confirmed_batches": confirmed_batches,
            "reliable_confirmed_batches_per_s_steady": _rate(samples, "kafka_offset", started),
            "reliable_confirmed_values_per_s_steady": _rate(samples, "kafka_offset", started)
            * POINTS["reliable"],
            "realtime_delivered_values": last["realtime_delivered"],
            "realtime_delivered_values_per_s_steady": _rate(samples, "realtime_delivered", started),
            "realtime_dropped_values": last["realtime_dropped"],
            "realtime_received_values": last["realtime_received"],
            "realtime_drop_or_overwrite_ratio_of_offered": last["realtime_dropped"]
            / (published["realtime"] * POINTS["realtime"]),
            "realtime_failed_values": last["realtime_failed"],
            "reliable_failed_values": last["reliable_failed"],
            "reliable_backlog_slope_batches_per_s": _slope(backlog_points),
            "reliable_final_pending": final_pending,
            "drain_seconds_after_publish": drain_seconds,
            "duplicate_audit": duplicate_audit,
            "dlq_count": dlq,
            "latest_realtime_keys_verified": len(latest_realtime),
            "cpu_percent_of_one_core": 100 * cpu_seconds / process_seconds,
            "rss_max_mib": max(s["rss_kb"] for s in samples) / 1024,
            "realtime_event_loop_lag_p99_max_ms": max(
                s["realtime_lag_p99_ms"] or 0.0 for s in samples
            ),
            "reliable_event_loop_lag_p99_max_ms": max(
                s["reliable_lag_p99_ms"] or 0.0 for s in samples
            ),
            "grpc_failures": sum(not s["grpc_ok"] for s in samples),
            "worker_respawned": len({tuple(s["worker_pids"]) for s in samples}) > 1,
            "samples_path": str(samples_path),
        }
        result_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
        assert all(count == scheduled for count in published.values()), result
        assert all(
            rate >= RATE * 0.95 for rate in result["publisher_batches_per_s_steady"].values()
        ), result
        assert result["reliable_confirmed_batches_per_s_steady"] >= RATE * 0.95, result
        assert result["reliable_backlog_slope_batches_per_s"] <= RATE * 0.02, result
        assert result["realtime_delivered_values_per_s_steady"] >= (
            RATE * POINTS["realtime"] * 0.95
        ), result
        assert final_pending == 0 and dlq == 0, result
        assert duplicate_audit["audit_distinct_identities"] == scheduled, result
        assert duplicate_audit["audit_duplicate_identities"] == 0, result
        assert last["realtime_failed"] == 0, result
        assert last["reliable_failed"] == 0, result
        assert result["grpc_failures"] == 0 and not result["worker_respawned"], result
        assert len(latest_realtime) == DEGREE, result
    finally:
        for task in tasks:
            if not task.done():
                task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        await publisher.drain()
        stop_error, consumer_closed = await _stop_audit_consumer(consumer)
        if not consumer_closed:
            raise RuntimeError(f"Kafka audit consumer did not close: {stop_error}")
        pool.shutdown(wait=True, cancel_futures=True)
        await sink_harness.stop()
