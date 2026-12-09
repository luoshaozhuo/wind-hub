"""Read-only JetStream observation of real Collector samples.

Uses get_last_msg: never creates a consumer, acknowledges source messages, or
injects any fabricated payload into the production NATS stream.
"""

from __future__ import annotations

import asyncio
import os
from datetime import datetime
from typing import Any

import nats
from nats.js.errors import NotFoundError

from contracts.sample_batch import SampleBatch


async def _read_last(config: dict[str, str]) -> tuple[str, list[dict[str, Any]]]:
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
        batch = SampleBatch.decode(message.data, "reliable", subject=subject)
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
    config: dict[str, str],
) -> tuple[str, list[dict[str, Any]]]:
    """Read the actual durable Collector batch without touching its consumer."""
    return asyncio.run(_read_last(config))
