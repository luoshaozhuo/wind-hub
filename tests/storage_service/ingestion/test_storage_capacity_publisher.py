"""独立 Kafka 发布器的 500 点完整设备行 ACK 容量验收，不启动 Storage。"""

from __future__ import annotations

import asyncio
import json
import math
import os
import time
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from aiokafka import AIOKafkaProducer
from aiokafka.admin import AIOKafkaAdminClient, NewTopic
from aiokafka.structs import RecordMetadata

from core.domain.kafka_wire import WideDataLevel
from storage_service.domain.quality_bitmap import unpack_quality_bitmap
from storage_service.domain.wide_record import WideRecord
from tests.fixtures.services.r5_stack import R5Stack, docker_available, down_stack, up_stack
from tests.support.kafka_wire_v3 import wire_record_id
from tests.support.semantic_identity import synthetic_device_config_id, synthetic_point_table_id

pytestmark = [
    pytest.mark.module,
    pytest.mark.performance,
    pytest.mark.real_service,
    pytest.mark.docker,
    pytest.mark.kafka,
]

_WIND_FARM_ID = "e2e-final"
# 冻结设计：线身份是内容哈希（dev_/pt_），不使用已退役的版本字符串。
_DEVICE_CONFIG_ID = synthetic_device_config_id("device_e2e-final")
_POINT_TABLE_ID = synthetic_point_table_id("point_table_capacity_publisher")
_TOPIC = "windhub.e2e.history"
_POINT_COUNT = 500
_DEVICE_COUNT = 300
_CYCLES = 600
_MINIMUM_ROWS_PER_SECOND = 2850.0
_POINT_IDS = tuple(f"capacity_point_{index:03d}" for index in range(_POINT_COUNT))
_DEVICES = tuple(f"CAP_WTG{index:03d}" for index in range(_DEVICE_COUNT))


def _wide_value(point_index: int, cycle: int) -> float:
    return float(cycle * 1000 + point_index) + 0.25


def _nearest_rank_ms(values: list[float], percentile: float) -> float:
    assert values
    ordered = sorted(values)
    rank = max(1, math.ceil(percentile * len(ordered)))
    return ordered[rank - 1] * 1000


@pytest.fixture
async def kafka_stack() -> AsyncIterator[tuple[R5Stack, str]]:
    """每次档位使用独立 R5Stack 和唯一 topic，结束后销毁 Kafka 数据及整个栈。"""
    assert docker_available(), "BLOCKED: Kafka 容量验收要求 Docker daemon"
    stack = up_stack()
    topic = f"{_TOPIC}.publisher.{uuid.uuid4().hex}"
    admin = AIOKafkaAdminClient(bootstrap_servers=stack.kafka)
    await admin.start()
    try:
        await admin.create_topics([NewTopic(topic, num_partitions=1, replication_factor=1)])
        yield stack, topic
    finally:
        try:
            await admin.delete_topics([topic])
        finally:
            await admin.close()
            down_stack(stack)


def _verify_sample(raw: bytes, *, device: str, cycle: int, sample_time_us: int) -> None:
    """严格解码抽检行，并逐点核对值、顺序和 500 个 GOOD 质量位。"""
    record = WideRecord.from_kafka_json(raw, physical_points=_POINT_IDS)
    assert record.wind_farm_id == _WIND_FARM_ID
    assert record.device_config_id == _DEVICE_CONFIG_ID
    assert record.device_id == device
    assert record.data_level == WideDataLevel.PROTOCOL
    assert record.sample_time_us == sample_time_us
    assert record.point_ids == _POINT_IDS
    assert record.values == tuple(_wide_value(index, cycle) for index in range(_POINT_COUNT))
    qualities = unpack_quality_bitmap(record.quality_bitmap, _POINT_COUNT)
    assert tuple(int(quality) for quality in qualities) == (1,) * _POINT_COUNT


@pytest.mark.asyncio
async def test_storage_capacity_publisher(kafka_stack: tuple[R5Stack, str]) -> None:
    """测量真实 broker 全副本幂等 ACK，不以入队完成或 Storage 持久化代替。"""
    stack, topic = kafka_stack
    max_inflight = int(os.environ.get("STORAGE_WIDE_PRODUCER_MAX_INFLIGHT", "64"))
    if max_inflight not in {64, 128, 256}:
        raise ValueError("STORAGE_WIDE_PRODUCER_MAX_INFLIGHT must be 64, 128, or 256")
    result_dir = Path(os.environ.get("STORAGE_WIDE_RESULT_DIR", "/tmp"))
    result_dir = result_dir / uuid.uuid4().hex
    result_dir.mkdir(mode=0o700, parents=True, exist_ok=False)
    result_path = result_dir / f"publisher_{max_inflight}.json"

    # 与 Storage 容量用例相同：同周期的 500 点不可变 JSON 片段在计时前编码。
    # 冻结设计 §8.10.1.6：points 为按 UTF-8 point_id 升序的七成员对象数组。
    point_payloads = tuple(
        json.dumps(
            [
                {
                    "point_id": point_id,
                    "sample_id": f"s{index:03d}",
                    "business_point_id": None,
                    "unit": None,
                    "quality": "good",
                    "value_type": "f64",
                    "value": _wide_value(index, cycle),
                }
                for index, point_id in enumerate(_POINT_IDS)
            ],
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode()
        for cycle in range(_CYCLES)
    )
    sample_start_us = (int(datetime.now(UTC).timestamp() * 1000) + 1000) * 1000
    producer = AIOKafkaProducer(
        bootstrap_servers=stack.kafka,
        acks="all",
        enable_idempotence=True,
        linger_ms=5,
        max_batch_size=1048576,
    )
    pending: dict[asyncio.Future[RecordMetadata], tuple[float, int]] = {}
    confirmed_offsets: set[int] = set()
    ack_latencies: list[float] = []
    acknowledged_rows = 0
    published_payload_bytes = 0
    peak_pending = 0
    encoding_seconds = enqueue_seconds = 0.0
    cpu_start = time.process_time()
    verified_samples = 0

    def collect(done: set[asyncio.Future[RecordMetadata]]) -> None:
        nonlocal acknowledged_rows, published_payload_bytes
        for receipt in done:
            confirmation = receipt.result()
            send_started, size = pending.pop(receipt)
            assert confirmation.topic == topic and confirmation.partition == 0
            assert confirmation.offset >= 0 and confirmation.offset not in confirmed_offsets
            confirmed_offsets.add(confirmation.offset)
            # 采用观察到回执的时刻，包含入队和调度等待。
            ack_latencies.append(time.perf_counter() - send_started)
            acknowledged_rows += 1
            published_payload_bytes += size

    await producer.start()
    started_at = time.monotonic()
    try:
        for sequence in range(_DEVICE_COUNT * _CYCLES):
            encoding_start = time.perf_counter()
            device = _DEVICES[sequence % _DEVICE_COUNT]
            cycle = sequence // _DEVICE_COUNT
            sample_time_us = sample_start_us + cycle * 100_000
            sample_time = (
                datetime.fromtimestamp(sample_time_us // 1_000_000, UTC)
                .replace(microsecond=sample_time_us % 1_000_000)
                .isoformat(timespec="microseconds")
                .replace("+00:00", "Z")
            )
            batch_id = f"capacity-{cycle}"
            record_id = wire_record_id(
                batch_id=batch_id,
                data_level="protocol",
                wind_farm_id=_WIND_FARM_ID,
                device_id=device,
                device_config_id=_DEVICE_CONFIG_ID,
                point_table_id=_POINT_TABLE_ID,
            )
            raw = (
                b'{"schema_version":3,"record_id":'
                + json.dumps(record_id).encode()
                + b',"batch_id":'
                + json.dumps(batch_id).encode()
                + b',"wind_farm_id":'
                + json.dumps(_WIND_FARM_ID).encode()
                + b',"collector_id":"capacity","task_id":"capacity",'
                + b'"device_id":'
                + json.dumps(device).encode()
                + b',"device_type":"wind_turbine","device_config_id":'
                + json.dumps(_DEVICE_CONFIG_ID).encode()
                + b',"point_table_id":'
                + json.dumps(_POINT_TABLE_ID).encode()
                + b',"data_level":"protocol","sample_time":'
                + json.dumps(sample_time).encode()
                + b',"publish_time":'
                + json.dumps(sample_time).encode()
                + b',"points":'
                + point_payloads[cycle]
                + b"}"
            )
            if device in {_DEVICES[0], _DEVICES[-1]} and cycle in {0, _CYCLES - 1}:
                _verify_sample(raw, device=device, cycle=cycle, sample_time_us=sample_time_us)
                verified_samples += 1
            # 单分区只用一个入队者，避免并发发送竞争同一批次的剩余空间。
            # 仍按逐条 Broker 回执计数，延迟包含等待入队的时间。
            send_started = time.perf_counter()
            receipt = await producer.send(
                topic, key=f"{_WIND_FARM_ID}:{device}".encode(), value=raw
            )
            encoding_seconds += send_started - encoding_start
            enqueue_seconds += time.perf_counter() - send_started
            assert receipt not in pending
            pending[receipt] = (send_started, len(raw))
            peak_pending = max(peak_pending, len(pending))
            if len(pending) >= max_inflight:
                done, _ = await asyncio.wait(pending, return_when=asyncio.FIRST_COMPLETED)
                collect(done)
        while pending:
            done, _ = await asyncio.wait(pending, return_when=asyncio.FIRST_COMPLETED)
            collect(done)
    finally:
        # 失败时也要有界取消全部在途回执，再停止 producer 和销毁真实服务栈。
        for task in pending:
            task.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)
        await producer.stop()
    publish_seconds = time.monotonic() - started_at
    rows_per_second = acknowledged_rows / publish_seconds
    result = {
        "test": "independent Kafka publisher / 500-point complete device rows",
        "storage_started": False,
        "encoding_and_sample_seconds": encoding_seconds,
        "enqueue_seconds": enqueue_seconds,
        "publisher_cpu_seconds": time.process_time() - cpu_start,
        "kafka": {
            "bootstrap_servers": stack.kafka,
            "topic": topic,
            "acks": "all",
            "enable_idempotence": True,
            "key": "wind_farm_id:device_id",
            "max_inflight": max_inflight,
            "peak_pending_tasks": peak_pending,
            "unique_ack_offsets": len(confirmed_offsets),
            "linger_ms": 5,
            "max_batch_size": 1048576,
        },
        "device_count": _DEVICE_COUNT,
        "cycles_per_device": _CYCLES,
        "points_per_complete_row": _POINT_COUNT,
        "schema_version": 3,
        "device_config_id": _DEVICE_CONFIG_ID,
        "data_level": "protocol",
        "expected_rows": _DEVICE_COUNT * _CYCLES,
        "expected_points": _DEVICE_COUNT * _CYCLES * _POINT_COUNT,
        "acknowledged_rows": acknowledged_rows,
        "strict_samples_verified": verified_samples,
        "good_quality_values_verified_individually": verified_samples * _POINT_COUNT,
        "publish_seconds": publish_seconds,
        "acknowledged_rows_per_second": rows_per_second,
        "acknowledged_points_per_second": rows_per_second * _POINT_COUNT,
        "published_payload_MB_per_second": published_payload_bytes / 1e6 / publish_seconds,
        "published_payload_MB": published_payload_bytes / 1e6,
        "ack_latency_p95_ms": _nearest_rank_ms(ack_latencies, 0.95),
        "ack_latency_p99_ms": _nearest_rank_ms(ack_latencies, 0.99),
        "ack_latency_percentile_method": "nearest-rank",
        "minimum_rows_per_second": _MINIMUM_ROWS_PER_SECOND,
        "pass": rows_per_second >= _MINIMUM_ROWS_PER_SECOND,
    }
    with result_path.open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2)
    print(f"STORAGE_WIDE_RESULT={result_path}")
    print(json.dumps(result, indent=2))
    assert acknowledged_rows == _DEVICE_COUNT * _CYCLES, result
    assert peak_pending <= max_inflight, result
    assert verified_samples == 4, result
    assert rows_per_second >= _MINIMUM_ROWS_PER_SECOND, result
