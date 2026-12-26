"""只读核对死信与当前分发绑定，不发布、不确认、不改变源消费者。"""

from __future__ import annotations

import argparse
import asyncio
import base64
import hashlib
import json
from pathlib import Path

import nats
from nats.js.errors import NotFoundError

from configuration_service.infrastructure.persistence.sqlite_repository import ConfigurationReader
from contracts import acquisition_frame as frame
from contracts import configuration_pb2 as pb
from core.application.runtime_config_model import ConfigSource
from sink_service.infrastructure.runtime_config import sink_plan


async def inspect_records(
    *,
    servers: list[str],
    dlq_stream: str,
    delivery_id: str,
    after_sequence: int,
    limit: int,
    configuration: Path,
    service: str,
    max_samples: int = 500,
    max_bytes: int = 1_048_576,
) -> tuple[int, int]:
    """Inspect bounded DLQ sequences without altering the stream."""
    if not delivery_id or limit < 1 or after_sequence < 0 or max_samples <= 0 or max_bytes <= 0:
        raise ValueError("invalid replay bounds")
    dto = ConfigurationReader(configuration).get_runtime_config(pb.SERVICE_SINK, service)
    plan = sink_plan(ConfigSource(dto.config_hash, dto))
    delivery = next(
        (d for d in plan.deliveries if d.delivery_id == delivery_id and d.mode == "reliable"), None
    )
    if delivery is None:
        raise ValueError("unknown reliable delivery")
    layouts = delivery.layouts(dto.sink)
    client = await nats.connect(servers=servers)
    scanned = 0
    verified = 0
    seen_ids: set[str] = set()
    try:
        js = client.jetstream()
        stream = await js.stream_info(dlq_stream)
        first = max(stream.state.first_seq, after_sequence + 1)
        last = min(stream.state.last_seq, first + limit - 1)
        for sequence in range(first, last + 1):
            try:
                raw = await js.get_msg(dlq_stream, seq=sequence)
            except NotFoundError:
                continue
            scanned += 1
            record = json.loads(raw.data.decode("utf-8"))
            if record.get("delivery_id") != delivery_id:
                continue
            dead_letter_id = record.get("dead_letter_id")
            if not isinstance(dead_letter_id, str) or not dead_letter_id:
                print(f"SKIP DLQ record={sequence}; missing stable identity")
                continue
            if dead_letter_id in seen_ids:
                continue
            seen_ids.add(dead_letter_id)
            subject = record["subject"]
            if record.get("part_count") != 1 or record.get("part_index") != 0:
                print(f"SKIP multipart source={sequence}; manual repair required")
                continue
            payload = base64.b64decode(record["payload_base64"], validate=True)
            try:
                if (
                    record.get("config_revision") != dto.config_hash
                    or subject not in layouts
                    or hashlib.sha256(payload).hexdigest() != record.get("payload_sha256")
                ):
                    raise ValueError("unproven delivery")
                frame.decode(
                    payload,
                    mode="reliable",
                    route=subject,
                    layout=layouts[subject],
                    max_samples=max_samples,
                    max_bytes=max_bytes,
                )
            except ValueError:
                print(f"SKIP invalid batch={sequence}; manual repair required")
                continue
            print(f"VERIFIED DLQ sequence={sequence} delivery={delivery_id}")
            verified += 1
        return scanned, verified
    finally:
        await client.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", action="append", required=True)
    parser.add_argument("--dlq-stream", required=True)
    parser.add_argument("--delivery-id", required=True)
    parser.add_argument("--after-sequence", type=int, default=0)
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--max-samples", type=int, default=500)
    parser.add_argument("--max-bytes", type=int, default=1_048_576)
    parser.add_argument("--configuration", type=Path, required=True)
    parser.add_argument("--service", required=True)
    args = parser.parse_args()
    scanned, verified = asyncio.run(
        inspect_records(
            servers=args.server,
            dlq_stream=args.dlq_stream,
            delivery_id=args.delivery_id,
            after_sequence=args.after_sequence,
            limit=args.limit,
            configuration=args.configuration,
            service=args.service,
            max_samples=args.max_samples,
            max_bytes=args.max_bytes,
        )
    )
    print(f"scanned={scanned} verified={verified}")


if __name__ == "__main__":
    main()
