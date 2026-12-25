"""Read-only JetStream observation of real Collector samples.

Uses get_last_msg or sequence-fenced get_msg: never creates a consumer,
acknowledges source messages, or injects payloads into production NATS.
"""

from __future__ import annotations

import asyncio
import os
from datetime import datetime
from typing import Any

import nats
from nats.js.errors import NotFoundError

from contracts import acquisition_frame as frame
from contracts.sample_batch import SampleBatch


def _decode(config: dict[str, Any], payload: bytes) -> SampleBatch:
    layout = config.get("layout")
    subject = config["subject"]
    if layout is not None:
        return frame.decode(
            subject, payload, layout, mode="reliable", max_samples=65535, max_bytes=16777216
        )
    return SampleBatch.decode(payload, "reliable", subject=subject)


async def _read_last(config: dict[str, Any]) -> tuple[str, list[dict[str, Any]]]:
    url = os.environ[config["url_env"]]
    assert url.startswith(("nats://127.0.0.1:", "nats://localhost:"))
    stream = config["stream"]
    subject = config["subject"]
    assert subject.startswith("wh.hist.batch.") and "*" not in subject and ">" not in subject
    connection = await nats.connect(servers=[url], connect_timeout=5)
    try:
        try:
            message = await connection.jetstream().get_last_msg(stream, subject)
        except NotFoundError:
            return "", []
        batch = _decode(config, message.data)
        samples = [
            {
                "device_id": batch.device_id,
                "point_id": sample.point_id,
                "value": float(sample.value),
                "time": sample.source_time or sample.sample_time,
                "quality": sample.quality,
            }
            for sample in batch.samples
            if type(sample.value) in (int, float)
        ]
        return batch.batch_id, samples
    finally:
        await connection.drain()


def read_last_collector_batch(
    config: dict[str, Any],
) -> tuple[str, list[dict[str, Any]]]:
    """Read the actual durable Collector batch without touching its consumer."""
    return asyncio.run(_read_last(config))


async def _stream_last_sequence(config: dict[str, Any]) -> int:
    url = os.environ[config["url_env"]]
    assert url.startswith(("nats://127.0.0.1:", "nats://localhost:"))
    connection = await nats.connect(servers=[url], connect_timeout=5)
    try:
        info = await connection.jetstream().stream_info(config["stream"])
        return int(info.state.last_seq)
    finally:
        await connection.drain()


def collector_stream_last_sequence(config: dict[str, Any]) -> int:
    """Capture a read-only sequence fence before fault injection."""
    return asyncio.run(_stream_last_sequence(config))


async def _read_window(
    config: dict[str, Any],
    *,
    after_sequence: int,
    since: datetime,
    until: datetime,
) -> tuple[list[str], list[dict[str, Any]]]:
    """Inspect every stream sequence since the pre-fault fence; no consumer or ACK."""
    url = os.environ[config["url_env"]]
    assert url.startswith(("nats://127.0.0.1:", "nats://localhost:"))
    subject = config["subject"]
    assert subject.startswith("wh.hist.batch.") and "*" not in subject and ">" not in subject
    assert after_sequence >= 0 and since.tzinfo is not None and until.tzinfo is not None
    assert since <= until
    connection = await nats.connect(servers=[url], connect_timeout=5)
    try:
        js = connection.jetstream()
        info = await js.stream_info(config["stream"])
        last_sequence = int(info.state.last_seq)
        first_sequence = int(info.state.first_seq)
        if after_sequence + 1 < first_sequence:
            raise AssertionError("JetStream retention pruned the fault-window sequence range")
        ids: list[str] = []
        rows: list[dict[str, Any]] = []
        for sequence in range(after_sequence + 1, last_sequence + 1):
            try:
                message = await js.get_msg(config["stream"], seq=sequence)
            except NotFoundError:
                # A stream-wide range can contain deleted messages. Absence
                # prevents a complete audit; never silently shrink its denominator.
                raise AssertionError(f"missing JetStream sequence {sequence}") from None
            if message.subject != subject:
                continue
            batch = _decode(config, message.data)
            selected = [
                {
                    "device_id": batch.device_id,
                    "point_id": sample.point_id,
                    "value": float(sample.value),
                    "time": sample.sample_time,
                    "quality": "GOOD",
                    "sample_id": sample.sample_id,
                    "batch_id": batch.batch_id,
                }
                for sample in batch.samples
                if since <= sample.sample_time <= until
                and type(sample.value) in (int, float)
                and sample.quality == "good"
            ]
            if selected:
                ids.append(batch.batch_id)
                rows.extend(selected)
        if len({row["sample_id"] for row in rows}) != len(rows):
            raise AssertionError("duplicate reliable sample identity in JetStream window")
        return ids, rows
    finally:
        await connection.drain()


def read_collector_batches_window(
    config: dict[str, Any],
    *,
    after_sequence: int,
    since: datetime,
    until: datetime,
) -> tuple[list[str], list[dict[str, Any]]]:
    """Return all auditable accepted GOOD numeric samples in a fixed fault window."""
    return asyncio.run(
        _read_window(config, after_sequence=after_sequence, since=since, until=until)
    )
