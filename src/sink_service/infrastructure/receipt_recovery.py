"""停服后按同代 Kafka 物理位点核实未决凭据，不发送数据、不修改源位点。"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path

from sink_service.infrastructure.fence_recovery import _TICKET, _audit, _exclusive_directory
from sink_service.infrastructure.ownership import OwnershipJournal
from sink_service.infrastructure.recovery_window import (
    DeliveryReceipts,
    confirm_offset,
    saved_target_binding,
)


async def reconcile(
    directory: Path, service: str, delivery: str, servers: list[str], ticket: str, evidence: Path
) -> int:
    """全批复核后原子转为 confirmed。仅正常运行时的同源重投可补 ACK。"""
    if not service or not delivery or not servers or not _TICKET.fullmatch(ticket):
        raise ValueError("service, delivery, servers and approved ticket required")
    if directory.stat().st_uid != os.geteuid():
        raise PermissionError("recovery requires service UID")
    with _exclusive_directory(directory, existing_lock=True):
        if any(directory.glob("*.owner")):
            raise RuntimeError("stop services and resolve active ownership first")
        proof = OwnershipJournal.read_fence(evidence)
        binding = proof["binding"]
        if not isinstance(binding, str):
            raise ValueError("exact receipt binding required")
        store = DeliveryReceipts(directory, service, delivery, binding, 8192)
        rows = store.load()
        scope, stream, source, sink, topic, epoch = json.loads(binding)
        if (
            not all((scope, stream, source, sink, topic))
            or list(saved_target_binding(directory, service, sink, topic)) != epoch
        ):
            raise ValueError("recovery generation mismatch")
        entries = proof["entries"]
        if not isinstance(entries, list) or not 0 < len(entries) <= len(rows):
            raise ValueError("invalid settlement count")
        used: set[tuple[int, int]] = set()
        for item in entries:
            seq, part, offset = item["sequence"], item["partition"], item["offset"]
            if (
                not all(type(n) is int and n >= 0 for n in (seq, part, offset))
                or (part, offset) in used
            ):
                raise ValueError("invalid or duplicate position")
            used.add((part, offset))
            digest = item["sha256"]
            if rows.get(seq) != ("pending", digest):
                raise ValueError("pending receipt does not match proof")
            await confirm_offset(
                servers,
                {
                    "cluster_id": epoch[0],
                    "topic_id": epoch[1],
                    "topic": topic,
                    "partition": part,
                    "offset": offset,
                },
                expected_sha256=digest,
            )
            rows[seq] = ("confirmed", digest)
        checksum = hashlib.sha256(json.dumps(proof, sort_keys=True).encode()).hexdigest()
        audit = {
            "ticket": ticket,
            "service": service,
            "delivery": delivery,
            "proof": checksum,
            "count": len(entries),
        }
        _audit(directory, {**audit, "action": "verified_receipts"})
        store.save(rows)
        _audit(directory, {**audit, "action": "confirmed_receipts"})
        return len(entries)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--service", required=True)
    parser.add_argument("--delivery", required=True)
    parser.add_argument("--server", action="append", required=True)
    parser.add_argument("--ticket", required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    print(
        asyncio.run(
            reconcile(
                args.directory, args.service, args.delivery, args.server, args.ticket, args.evidence
            )
        )
    )


if __name__ == "__main__":
    main()
