"""隔离双场景只读旁路。持续输出兼容 AR91 的 J/P/K 行，不加入业务消费组。"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

import nats
from aiokafka import AIOKafkaConsumer, TopicPartition
from aiokafka.admin import AIOKafkaAdminClient

from configuration_service.infrastructure.persistence.sqlite_repository import ConfigurationReader
from contracts import acquisition_frame as frame
from contracts import configuration_pb2 as pb
from contracts.ordered_values import instant as utc_stamp
from core.application.runtime_config_model import ConfigSource
from core.domain.ordered_record import PREFIX, OrderedRecord
from sink_service.infrastructure.runtime_config import sink_plan

_STREAM = "WH_HISTORY"
_TOPICS = ("windhub-history", "windhub-evaluation")


def read_layouts(path: Path) -> dict[str, frame.Layout]:
    dto = ConfigurationReader(path).get_runtime_config(pb.SERVICE_SINK, "sink-main")
    plan = sink_plan(ConfigSource(dto.config_hash, dto))
    layouts: dict[str, frame.Layout] = {}
    for delivery in plan.deliveries:
        if delivery.enabled:
            for route, layout in delivery.layouts(dto.sink).items():
                if layouts.setdefault(route, layout) != layout:
                    raise ValueError("ambiguous layout")
    return layouts


def source_lines(
    seq: int, subject: str, msg_id: str, data: bytes, layouts: dict[str, frame.Layout] | None = None
) -> list[str]:
    """保留批次身份、点质量和独立功率反馈，禁止仅以时标齐全代表有效。"""
    if layouts:
        decoded = frame.decode(
            subject, data, layouts[subject], mode="reliable", max_samples=65535, max_bytes=16777216
        )
        batch = decoded.model_dump(mode="json")
    else:
        batch = json.loads(data)
    device = batch["device_id"]
    instant = batch["sample_time"]
    samples = batch["samples"]
    if (
        not msg_id
        or msg_id != batch["batch_id"]
        or not samples
        or (not layouts and subject != f"wh.hist.batch.simulation.collector-reliable.{device}")
    ):
        raise ValueError("unexpected source identity")
    names = ",".join(x["point_id"] for x in samples)
    qualities = "".join(x["quality"][0] for x in samples)
    clocks = {x["sample_time"] for x in samples}
    mismatch = sum(x["sample_time"] != instant for x in samples)
    result = [
        f"J {seq} {msg_id} {subject} {hashlib.sha256(data).hexdigest()}",
        f"P {seq} {device} {instant} {batch['publish_time']} {names} "
        f"{qualities} {len(clocks)} {mismatch}",
    ]
    for point in samples:
        if any(
            key in point["point_id"]
            for key in (
                "power",
                "feedback",
                "pitch",
                "wind_speed",
                "rotor_speed",
                "generator_speed",
                "frequency",
                "torque",
                "fault",
                "running_status",
                "control_mode",
                "grid_connected",
            )
        ):
            result.append(f"V {seq} {device} " + json.dumps(point, separators=(",", ":")))
    return result


async def jetstream(end: float) -> None:
    layouts = read_layouts(Path("/world/configuration.sqlite3"))
    client = await nats.connect("nats://nats:4222")
    try:
        js = client.jetstream()
        seq = 1
        while True:
            final = time.monotonic() >= end
            state = (await js.stream_info(_STREAM)).state
            if state.first_seq > seq or state.last_seq < seq - 1:
                raise ValueError("JetStream history incomplete or reset")
            while seq <= state.last_seq:
                msg = await js.get_msg(_STREAM, seq=seq)
                if msg.seq != seq or not msg.data or not msg.subject or not msg.headers:
                    raise ValueError(f"invalid JetStream readback {seq}")
                for line in source_lines(
                    seq, msg.subject, msg.headers["Nats-Msg-Id"], msg.data, layouts
                ):
                    print(line)
                seq += 1
            sys.stdout.flush()
            if final:
                print("JEND", seq - 1, flush=True)
                return
            await asyncio.sleep(0.5)
    finally:
        await client.close()


def capture_partitions(metadata: list[dict[str, Any]]) -> list[TopicPartition]:
    """从同一份集群元数据中取两路分区，拒绝缺失、重复或故障分区。"""
    result: list[TopicPartition] = []
    for topic in _TOPICS:
        rows = [r for r in metadata if r["topic"] == topic]
        if len(rows) != 1 or rows[0]["error_code"] or not rows[0]["partitions"]:
            raise ValueError(f"missing simulation topic {topic}")
        parts = rows[0]["partitions"]
        ids = sorted(p["partition"] for p in parts)
        if any(p["error_code"] for p in parts) or ids != list(range(len(parts))):
            raise ValueError(f"incomplete simulation partitions {topic}")
        result.extend(TopicPartition(topic, i) for i in ids)
    return result


async def kafka(end: float) -> None:
    client = AIOKafkaConsumer(
        bootstrap_servers="kafka:9092",
        group_id=None,
        enable_auto_commit=False,
        isolation_level="read_committed",
        auto_offset_reset="none",
    )
    try:
        await client.start()
        # topics() 返回独立快照，不会填充未订阅消费者的分区缓存。
        admin = AIOKafkaAdminClient(bootstrap_servers="kafka:9092")
        try:
            await admin.start()
            partitions = capture_partitions(await admin.describe_topics())
        finally:
            await admin.close()
        client.assign(partitions)
        starts = await client.beginning_offsets(partitions)
        for part in partitions:
            if starts[part] != 0:
                raise ValueError("requires fresh isolated topics")
            client.seek(part, 0)
        ends = None
        while True:
            if ends is None and time.monotonic() >= end:
                ends = await client.end_offsets(partitions)
            pages = await client.getmany(timeout_ms=500, max_records=300)
            for tp, records in pages.items():
                for row in records:
                    if ends is not None and row.offset >= ends[tp]:
                        break
                    if row.value.startswith(PREFIX):
                        record = OrderedRecord.decode(row.value)
                        identity = record.identity
                        route = frame.subject(
                            identity.wind_farm_id, record.collector, record.task, identity.device_id
                        )
                        v = {
                            "device_id": identity.device_id,
                            "data_level": identity.data_level.value,
                            "batch_id": frame.origin(route, record.at),
                            "sample_time": utc_stamp(record.at).isoformat(),
                            "record_id": record.record_id,
                        }
                    else:
                        v = json.loads(row.value)
                    print(
                        "K",
                        tp.topic,
                        tp.partition,
                        row.offset,
                        hashlib.sha256(row.value).hexdigest(),
                        v["device_id"],
                        v["data_level"],
                        v["batch_id"],
                        v["sample_time"],
                        row.timestamp,
                        v["record_id"],
                    )
            sys.stdout.flush()
            if ends is not None:
                positions = [await client.position(p) for p in partitions]
                if all(pos >= ends[p] for pos, p in zip(positions, partitions, strict=True)):
                    print("KEND", flush=True)
                    return
                if time.monotonic() > end + 30:
                    raise TimeoutError("Kafka readback incomplete")
    finally:
        await client.stop()


async def main(seconds: int) -> None:
    if os.getenv("AR100_ISOLATED") != "simulation" or seconds < 600:
        raise ValueError("requires authorized simulation and complete observation interval")
    end = time.monotonic() + seconds
    print("CAPTURE", time.time_ns(), seconds, flush=True)
    async with asyncio.TaskGroup() as group:
        group.create_task(jetstream(end))
        group.create_task(kafka(end))
    print("END", time.time_ns(), flush=True)


if __name__ == "__main__":
    asyncio.run(main(int(sys.argv[1])))
