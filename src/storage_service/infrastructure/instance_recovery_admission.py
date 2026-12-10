"""Offline source-to-staged Storage history verification before owner cutover.

The source must already be physically fenced and made read-only by the
deployment operator. This module never grants ownership or activates a host.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from collections.abc import Iterator, Mapping, Sequence
from importlib import import_module
from itertools import zip_longest
from pathlib import Path
from typing import Any

from storage_service.domain.wide_schema import WideSchema
from storage_service.infrastructure.kafka_cluster_identity import (\n    KafkaClusterIdentityError,\n    verify_kafka_bootstrap_cluster,\n)\nfrom storage_service.infrastructure.instance_recovery_preflight import (
    KafkaPartitionEvidence,
    RecoveryPreflightError,
    _read_checkpoint,
    observe_kafka_checkpoint,
    verify_recovery_set,
)


def _iter_rows(connection: Any, sql: str) -> Iterator[tuple[Any, ...]]:
    """Materialize each taosws row as a typed tuple of native values."""
    for row in connection.query(sql):
        yield tuple(row)


def _open_readonly_tdengine(host: str, port: int, user: str, password: str) -> Any:
    if not host or not 1 <= port <= 65535 or not user or not password:
        raise RecoveryPreflightError("TDengine comparison endpoint is incomplete")
    connector = import_module("taosws")
    return connector.connect(user=user, password=password, host=host, port=port, read_timeout="30s")


def compare_frozen_history(
    *,
    source_host: str,
    source_port: int,
    target_host: str,
    target_port: int,
    user: str,
    password: str,
    farm_tables: Mapping[str, Sequence[str]],
    max_rows: int = 10_000_000,
) -> dict[str, int]:
    """Compare every restored physical row and schema with frozen source.

    A row-level comparison covers timestamp, NULL, quality bitmap, tags and
    typed point values. Any mismatch fails closed; no sampling is used.
    """
    if (
        source_host == target_host
        and source_port == target_port
        or not farm_tables
        or not 1 <= max_rows <= 100_000_000
    ):
        raise RecoveryPreflightError("TDengine source and target must differ")
    source = _open_readonly_tdengine(source_host, source_port, user, password)
    try:
        target = _open_readonly_tdengine(target_host, target_port, user, password)
        try:
            counts: dict[str, int] = {}
            rows_seen = 0
            for farm, tables in sorted(farm_tables.items()):
                database = WideSchema.database_name(farm)
                if not tables:
                    raise RecoveryPreflightError("no physical tables for a recovery Farm")
                for table in tables:
                    if not table.startswith(database + ".") or any(
                        not (char.isascii() and (char.isalnum() or char in "._")) for char in table
                    ):
                        raise RecoveryPreflightError("invalid historical table identifier")
                    source_schema = tuple(_iter_rows(source, f"DESCRIBE {table}"))
                    target_schema = tuple(_iter_rows(target, f"DESCRIBE {table}"))
                    if source_schema != target_schema:
                        raise RecoveryPreflightError("restored physical table schema mismatch")
                    source_tags = tuple(_iter_rows(source, f"SHOW TAGS FROM {table}"))
                    target_tags = tuple(_iter_rows(target, f"SHOW TAGS FROM {table}"))
                    if source_tags != target_tags:
                        raise RecoveryPreflightError("restored physical table tags mismatch")
                    count = 0
                    source_rows = _iter_rows(source, f"SELECT * FROM {table} ORDER BY ts ASC")
                    target_rows = _iter_rows(target, f"SELECT * FROM {table} ORDER BY ts ASC")
                    # Rows are tuples; None marks an exhausted side (missing
                    # or extra rows fail closed like any value mismatch).
                    for lhs, rhs in zip_longest(source_rows, target_rows, fillvalue=None):
                        if lhs is None or rhs is None or lhs != rhs:
                            raise RecoveryPreflightError("restored physical history differs")
                        rows_seen += 1
                        count += 1
                        if rows_seen > max_rows:
                            raise RecoveryPreflightError("physical comparison row budget exhausted")
                    counts[table] = count
            return counts
        finally:
            target.close()
    finally:
        source.close()


async def require_empty_kafka_group(bootstrap: str, group_id: str) -> None:
    """Reject an active consumer generation; NOT a physical writer fence."""
    from aiokafka.admin import AIOKafkaAdminClient

    admin = AIOKafkaAdminClient(bootstrap_servers=bootstrap)
    await admin.start()
    try:
        replies = await admin.describe_consumer_groups([group_id])
        groups = [group for reply in replies for group in reply.to_object().get("groups", [])]
        if len(groups) != 1:
            raise RecoveryPreflightError("Kafka group ownership evidence is ambiguous")
        group = groups[0]
        if (
            group.get("error_code") != 0
            or group.get("group_id", group.get("group")) != group_id
            or group.get("group_state", group.get("state")) != "Empty"
            or group.get("members") != []
        ):
            raise RecoveryPreflightError("old Kafka consumer generation remains active")
    finally:
        await admin.close()


async def verify_activation_admission(
    *,
    stage_root: Path,
    instance_ledger: Path,
    farm_archives: Mapping[str, Path],
    kafka_checkpoint: Path,
    kafka_group: str,
    kafka_bootstrap: str,
    source_host: str,
    source_port: int,
    target_host: str,
    target_port: int,
    user: str,
    password: str,
    max_rows: int = 10_000_000,
) -> dict[str, object]:
    """Verify staged history; deliberately do not transfer service ownership.

    The deployment authority must separately prove old-owner process death,
    host isolation, and ownership of every participating host. Kafka group
    position alone is NOT a TDengine or cross-host fencing primitive.
    """
    if stage_root.is_symlink() or not stage_root.is_dir():
        raise RecoveryPreflightError("isolated stage directory is not trusted")
    state_path = stage_root / "recovery_state"
    if state_path.is_symlink() or state_path.read_bytes() != b"STAGED_NOT_ACTIVATED\n":
        raise RecoveryPreflightError("physical history is not safely staged")
    preflight = verify_recovery_set(
        instance_ledger=instance_ledger,
        farm_archives=farm_archives,
        kafka_checkpoint=kafka_checkpoint,
        expected_group_id=kafka_group,
    )
    _, captured = _read_checkpoint(kafka_checkpoint)
    # Observe every supplied Bootstrap node independently, rather than assuming
    # disjoint addresses imply different clusters. This is an identity guard,
    # NOT a physical writer fence.
    try:
        cluster_id = await verify_kafka_bootstrap_cluster(
            tuple(part.strip() for part in kafka_bootstrap.split(","))
        )
    except KafkaClusterIdentityError as exc:
        raise RecoveryPreflightError("Kafka cluster identity cannot be verified") from exc

    async def current_positions() -> None:
        observed = await observe_kafka_checkpoint(
            bootstrap_servers=kafka_bootstrap,
            group_id=kafka_group,
            topics=tuple(sorted({part.topic for part in captured})),
        )
        actual = tuple(KafkaPartitionEvidence.parse(item) for item in observed["partitions"])
        if actual != captured:
            raise RecoveryPreflightError("Kafka recovery boundary moved during admission")

    await require_empty_kafka_group(kafka_bootstrap, kafka_group)
    await current_positions()
    farms: dict[str, tuple[str, ...]] = {}
    for farm, archive in farm_archives.items():
        # verify_recovery_set already checks every manifest against the ledger;
        # recheck exact unsigned digest at the end, never trust this copy alone.
        document = json.loads((archive / "storage_manifest.json").read_bytes())
        farms[farm] = tuple(str(item["name"]) for item in document["wide_schema_ownership"])
    counts = await asyncio.to_thread(
        compare_frozen_history,
        source_host=source_host,
        source_port=source_port,
        target_host=target_host,
        target_port=target_port,
        user=user,
        password=password,
        farm_tables=farms,
        max_rows=max_rows,
    )
    if (
        verify_recovery_set(
            instance_ledger=instance_ledger,
            farm_archives=farm_archives,
            kafka_checkpoint=kafka_checkpoint,
            expected_group_id=kafka_group,
        )
        != preflight
    ):
        raise RecoveryPreflightError("recovery archive changed during admission")
    await current_positions()
    await require_empty_kafka_group(kafka_bootstrap, kafka_group)
    return {
        "result": "HISTORY_VERIFIED_OWNER_FENCE_REQUIRED",
        "restoration_authorized": False,
        "history_rows_verified": counts,
        "kafka_cluster_id": cluster_id,
        "kafka_offsets_modified": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify physical recovery before owner cutover")
    parser.add_argument("--stage-root", required=True, type=Path)
    parser.add_argument("--ledger", required=True, type=Path)
    parser.add_argument("--checkpoint", required=True, type=Path)
    parser.add_argument("--group-id", required=True)
    parser.add_argument("--kafka-bootstrap", required=True)
    parser.add_argument("--farm", action="append", required=True)
    parser.add_argument("--source-host", required=True)
    parser.add_argument("--source-port", type=int, required=True)
    parser.add_argument("--target-host", required=True)
    parser.add_argument("--target-port", type=int, required=True)
    parser.add_argument("--tdengine-user", required=True)
    parser.add_argument("--secret-env", required=True)
    parser.add_argument("--max-rows", type=int, default=10_000_000)
    args = parser.parse_args()
    password = os.environ.get(args.secret_env, "")
    if not password or "\n" in password or "\r" in password:
        parser.error("TDengine credentials are unavailable")
    farms: dict[str, Path] = {}
    for entry in args.farm:
        farm, equal, directory = entry.partition("=")
        if not equal or not farm or not directory or farm in farms:
            parser.error("each Farm must have one distinct archive directory")
        farms[farm] = Path(directory)
    result = asyncio.run(
        verify_activation_admission(
            stage_root=args.stage_root,
            instance_ledger=args.ledger,
            farm_archives=farms,
            kafka_checkpoint=args.checkpoint,
            kafka_group=args.group_id,
            kafka_bootstrap=args.kafka_bootstrap,
            source_host=args.source_host,
            source_port=args.source_port,
            target_host=args.target_host,
            target_port=args.target_port,
            user=args.tdengine_user,
            password=password,
            max_rows=args.max_rows,
        )
    )
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    import sys

    try:
        main()
    except (RecoveryPreflightError, OSError, ValueError) as exc:
        print(f"Storage activation admission rejected: {type(exc).__name__}", file=sys.stderr)
        raise SystemExit(2) from None
