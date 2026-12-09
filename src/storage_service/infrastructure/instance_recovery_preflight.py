"""Fail-closed offline Storage recovery preflight.

This module validates the consistency of an instance-wide identity ledger,
farm-scoped TDengine archives and an independently captured Kafka recovery
position. It NEVER modifies Kafka offsets, TDengine or a live metadata DB.
Physical restoration must occur in an isolated environment and is NOT made
atomic merely by successfully running this preflight.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
from collections.abc import Mapping, Sequence
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from storage_service.domain.wide_schema import WideSchema
from storage_service.infrastructure.adapters.outbound.tdengine_backup import NativeTDengineBackup
from storage_service.infrastructure.instance_ledger_backup import (
    InstanceLedgerBackupError,
    verify_instance_ledger,
)
from storage_service.infrastructure.adapters.outbound.tdengine_backup import NativeBackupError


class RecoveryPreflightError(RuntimeError):
    """An offline recovery set cannot be proven safe to use."""


@dataclass(frozen=True, slots=True)
class KafkaPartitionEvidence:
    topic: str
    partition: int
    beginning_offset: int
    committed_next_offset: int
    end_offset: int

    @classmethod
    def parse(cls, raw: Mapping[str, Any]) -> KafkaPartitionEvidence:
        if set(raw) != {
            "topic",
            "partition",
            "beginning_offset",
            "committed_next_offset",
            "end_offset",
        }:
            raise RecoveryPreflightError("Kafka checkpoint fields are incomplete")
        topic = raw["topic"]
        values = (
            raw["partition"],
            raw["beginning_offset"],
            raw["committed_next_offset"],
            raw["end_offset"],
        )
        if (
            not isinstance(topic, str)
            or not topic
            or any(type(value) is not int or value < 0 for value in values)
        ):
            raise RecoveryPreflightError("invalid Kafka checkpoint identity or offset")
        partition, beginning, committed, end = values
        if beginning > committed or committed > end:
            raise RecoveryPreflightError("Kafka checkpoint is outside retained log bounds")
        return cls(topic, partition, beginning, committed, end)


def _sha256_file(path: Path) -> str:
    if not path.is_file() or path.is_symlink():
        raise RecoveryPreflightError("recovery evidence file is untrusted")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _read_checkpoint(path: Path) -> tuple[str, tuple[KafkaPartitionEvidence, ...]]:
    if path.is_symlink() or not path.is_file():
        raise RecoveryPreflightError("Kafka checkpoint must be a regular file")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RecoveryPreflightError("Kafka checkpoint is unreadable") from exc
    if (
        not isinstance(payload, dict)
        or set(payload) != {"format", "scope", "group_id", "partitions"}
        or payload["format"] != 1
        or payload["scope"] != "instance"
        or not isinstance(payload["group_id"], str)
        or not payload["group_id"]
        or not isinstance(payload["partitions"], list)
        or not payload["partitions"]
    ):
        raise RecoveryPreflightError("Kafka checkpoint scope or format mismatch")
    if any(not isinstance(item, dict) for item in payload["partitions"]):
        raise RecoveryPreflightError("Kafka checkpoint partition evidence is invalid")
    evidence = tuple(KafkaPartitionEvidence.parse(item) for item in payload["partitions"])
    keys = [(item.topic, item.partition) for item in evidence]
    if len(keys) != len(set(keys)):
        raise RecoveryPreflightError("Kafka checkpoint contains duplicate partitions")
    return payload["group_id"], evidence


def verify_recovery_set(
    *,
    instance_ledger: Path,
    farm_archives: Mapping[str, Path],
    kafka_checkpoint: Path,
    expected_group_id: str,
) -> dict[str, Any]:
    """Check all immutable evidence without authorizing or performing a restore.

    The operator must have stopped both Sink producers and Storage, captured
    the backup set at a single controlled recovery boundary, and kept Kafka's
    group positions unchanged. This cannot establish those external facts.
    """
    if not farm_archives:
        raise RecoveryPreflightError("all instance farms must have a backup")
    ledger_sha = verify_instance_ledger(instance_ledger)
    group_id, checkpoints = _read_checkpoint(kafka_checkpoint)
    if not expected_group_id or group_id != expected_group_id:
        raise RecoveryPreflightError("Kafka checkpoint is not for the approved Storage group")
    db_file = instance_ledger / "instance_ledger.sqlite3"
    bindings: dict[str, set[tuple[str, str, str, str]]] = {}
    ownership: dict[str, set[tuple[str, str, str]]] = {}
    semantic_pins: dict[str, str] = {}
    with closing(sqlite3.connect(f"{db_file.as_uri()}?mode=ro&immutable=1", uri=True)) as db:
        for farm, device, config, point_table in db.execute(
            """SELECT wind_farm_id,device_id,device_config_id,point_table_id
               FROM device_binding_pins"""
        ):
            bindings.setdefault(str(farm), set()).add(
                (str(farm), str(device), str(config), str(point_table))
            )
        for database, name, digest, state, table_name in db.execute(
            "SELECT physical_database,name,full_sha256,state,table_name FROM storage_objects"
        ):
            if state != "READY":
                raise RecoveryPreflightError("unconfirmed physical schema reservation")
            # Farm manifests index subtable ownership only (names qualified
            # with the physical database); bare database and supertable rows
            # are provenance, not manifest entries.
            if table_name:
                ownership.setdefault(str(database), set()).add((str(name), str(digest), str(state)))
        semantic_pins = {
            str(key): str(digest)
            for key, digest in db.execute(
                "SELECT point_table_id,semantic_sha256 FROM semantic_pins"
            )
        }
        blocks = tuple(
            db.execute("""SELECT topic,partition_id,offset_id FROM blocked_partitions""")
        )
        identities = tuple(
            db.execute(
                """SELECT first_topic,first_partition,MAX(first_offset)
               FROM kafka_record_identities
               GROUP BY first_topic,first_partition"""
            )
        )
    archive_file = instance_ledger / "identity_archive.sqlite3"
    if archive_file.exists():
        if archive_file.is_symlink():
            raise RecoveryPreflightError("untrusted historical identity archive")
        with closing(
            sqlite3.connect(f"{archive_file.as_uri()}?mode=ro&immutable=1", uri=True)
        ) as archive_db:
            archived_partitions = tuple(
                archive_db.execute(
                    """SELECT first_topic,first_partition,MAX(first_offset)
                       FROM kafka_record_identities
                       GROUP BY first_topic,first_partition"""
                )
            )
        by_source: dict[tuple[str, int], int] = {
            (str(topic), int(partition)): int(offset)
            for topic, partition, offset in identities
        }
        for topic, partition, offset in archived_partitions:
            key = (str(topic), int(partition))
            by_source[key] = max(by_source.get(key, -1), int(offset))
        identities = tuple(
            (topic, partition, offset)
            for (topic, partition), offset in sorted(by_source.items())
        )
    if set(farm_archives) != set(bindings):
        raise RecoveryPreflightError("incomplete or extra Farm archive scopes")
    archives: dict[str, str] = {}
    for farm, directory in sorted(farm_archives.items()):
        if not farm or not directory.is_dir() or directory.is_symlink():
            raise RecoveryPreflightError("untrusted Farm archive scope")
        database = WideSchema.database_name(farm)
        _, digest = NativeTDengineBackup.verify_manifest(directory, database=database)
        manifest_path = directory / "storage_manifest.json"
        semantic_directory = directory / "semantic-bindings"
        if (
            manifest_path.is_symlink()
            or manifest_path.stat().st_mode & 0o077
            or semantic_directory.is_symlink()
            or semantic_directory.stat().st_mode & 0o077
        ):
            raise RecoveryPreflightError("Farm historical metadata permissions are unsafe")
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError) as exc:
            raise RecoveryPreflightError("Farm manifest changed during validation") from exc
        claimed = manifest.pop("sha256", None)
        unsigned = json.dumps(
            manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        if claimed != digest or hashlib.sha256(unsigned).hexdigest() != digest:
            raise RecoveryPreflightError("Farm manifest changed after native verification")
        history = manifest["historical_configuration"]
        for binding_name in history["archive_sha256"]:
            binding_file = semantic_directory / f"{binding_name}.binding"
            if binding_file.is_symlink() or binding_file.stat().st_mode & 0o077:
                raise RecoveryPreflightError("Farm semantic metadata permissions are unsafe")
        saved_bindings = {tuple(item) for item in history["device_bindings"]}
        if saved_bindings != bindings[farm]:
            raise RecoveryPreflightError("Farm historical binding closure mismatch")
        if history["semantic_pins"] != semantic_pins:
            raise RecoveryPreflightError("immutable PointTable semantic pins differ")
        saved_objects = {
            (str(item["name"]), str(item["full_sha256"]), "READY")
            for item in manifest["wide_schema_ownership"]
        }
        if saved_objects != ownership.get(database, set()):
            raise RecoveryPreflightError("Farm physical schema closure mismatch")
        # A second native verification detects mutation during cross-manifest
        # comparisons. No restore may consume artifacts without rechecking.
        _, second_digest = NativeTDengineBackup.verify_manifest(directory, database=database)
        if second_digest != digest:
            raise RecoveryPreflightError("Farm native archive changed during preflight")
        archives[farm] = digest
    by_partition = {(item.topic, item.partition): item for item in checkpoints}
    witnessed = {
        (str(topic), int(partition)) for topic, partition, _ in blocks
    } | {
        (str(topic), int(partition)) for topic, partition, _ in identities
    }
    for checkpoint in checkpoints:
        if (
            (checkpoint.topic, checkpoint.partition) not in witnessed
            and checkpoint.committed_next_offset > checkpoint.beginning_offset
        ):
            raise RecoveryPreflightError(
                "committed Kafka prefix has no durable identity or blocker evidence"
            )
    for topic, partition, blocked_offset in blocks:
        checkpoint = by_partition.get((topic, partition))
        if checkpoint is None or checkpoint.committed_next_offset > blocked_offset:
            raise RecoveryPreflightError("blocked Kafka prefix was skipped or omitted")
    for topic, partition, max_reserved in identities:
        checkpoint = by_partition.get((topic, partition))
        if checkpoint is None:
            raise RecoveryPreflightError("identity ledger partition is not in Kafka checkpoint")
        if checkpoint.committed_next_offset > max_reserved + 1:
            raise RecoveryPreflightError(
                "Kafka committed position exceeds ledger reservation evidence"
            )
        if max_reserved >= checkpoint.end_offset:
            raise RecoveryPreflightError("identity reservation exceeds Kafka log end")
    return {
        "result": "PREFLIGHT_ONLY",
        "restoration_authorized": False,
        "group_id": group_id,
        "instance_ledger_sha256": ledger_sha,
        "kafka_checkpoint_sha256": _sha256_file(kafka_checkpoint),
        "farms": archives,
        "checked_partitions": len(checkpoints),
        "blocked_partitions": len(blocks),
    }


async def observe_kafka_checkpoint(
    *,
    bootstrap_servers: str,
    group_id: str,
    topics: Sequence[str],
) -> dict[str, Any]:
    """Read broker offsets twice without subscription, seek or commit.

    Repeated matching observations reduce accidental races but do not prove
    that producers and other members are stopped. A frozen deployment is still
    a precondition of the recovery checkpoint.
    """
    from aiokafka import AIOKafkaConsumer, TopicPartition
    from aiokafka.admin import AIOKafkaAdminClient

    if not bootstrap_servers or not group_id or not topics:
        raise RecoveryPreflightError("Kafka bootstrap, group and topics are mandatory")
    if any(not topic for topic in topics) or len(set(topics)) != len(topics):
        raise RecoveryPreflightError("Kafka topic set is incomplete or duplicated")
    # Partition discovery uses the read-only admin view: the consumer's own
    # metadata cache is not guaranteed to list topics it never subscribed to.
    admin = AIOKafkaAdminClient(bootstrap_servers=bootstrap_servers)
    await admin.start()
    try:
        described = await admin.describe_topics(sorted(topics))
    finally:
        await admin.close()
    by_topic = {str(entry["topic"]): entry for entry in described}
    partitions: list[TopicPartition] = []
    for topic in sorted(topics):
        entry = by_topic.get(topic)
        ids = [] if entry is None else list(entry.get("partitions") or [])
        if (
            entry is None
            or entry.get("error_code", 0) != 0
            or not ids
            or any(int(part.get("error_code", 0)) != 0 for part in ids)
        ):
            raise RecoveryPreflightError("Kafka checkpoint Topic does not exist")
        partitions.extend(
            TopicPartition(topic, int(part["partition"]))
            for part in sorted(ids, key=lambda part: int(part["partition"]))
        )
    consumer = AIOKafkaConsumer(
        bootstrap_servers=bootstrap_servers,
        group_id=group_id,
        enable_auto_commit=False,
        auto_offset_reset="none",
    )
    await consumer.start()
    try:

        async def observe() -> tuple[KafkaPartitionEvidence, ...]:
            beginnings = await consumer.beginning_offsets(partitions)
            ends = await consumer.end_offsets(partitions)
            result: list[KafkaPartitionEvidence] = []
            for tp in partitions:
                committed = await consumer.committed(tp)
                if committed is None:
                    raise RecoveryPreflightError(
                        "Kafka consumer group has no provable committed prefix"
                    )
                raw = {
                    "topic": tp.topic,
                    "partition": tp.partition,
                    "beginning_offset": beginnings[tp],
                    "committed_next_offset": committed,
                    "end_offset": ends[tp],
                }
                result.append(KafkaPartitionEvidence.parse(raw))
            return tuple(result)

        first = await observe()
        second = await observe()
        if first != second:
            raise RecoveryPreflightError("Kafka recovery position changed during capture")
        return {
            "format": 1,
            "scope": "instance",
            "group_id": group_id,
            "partitions": [
                {
                    "topic": item.topic,
                    "partition": item.partition,
                    "beginning_offset": item.beginning_offset,
                    "committed_next_offset": item.committed_next_offset,
                    "end_offset": item.end_offset,
                }
                for item in first
            ],
        }
    finally:
        await consumer.stop()


def write_kafka_checkpoint(destination: Path, checkpoint: Mapping[str, Any]) -> None:
    """Create a restricted immutable input file for later offline preflight."""
    if not destination.is_absolute() or destination.parent.is_symlink():
        raise RecoveryPreflightError("Kafka checkpoint destination is untrusted")
    encoded = json.dumps(checkpoint, sort_keys=True, separators=(",", ":")).encode("utf-8")
    if len(encoded) > 1024 * 1024:
        raise RecoveryPreflightError("Kafka checkpoint evidence exceeds byte budget")
    fd = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb") as output:
            output.write(encoded)
            output.flush()
            os.fsync(output.fileno())
    except BaseException:
        destination.unlink(missing_ok=True)
        raise


def main() -> None:
    """Two read-only operator actions; never issue a restore or Kafka commit."""
    import asyncio

    parser = argparse.ArgumentParser(description="Storage offline recovery evidence")
    commands = parser.add_subparsers(dest="command", required=True)
    capture = commands.add_parser("capture-kafka")
    capture.add_argument("--bootstrap", required=True)
    capture.add_argument("--group-id", required=True)
    capture.add_argument("--topic", required=True, action="append")
    capture.add_argument("--output", required=True, type=Path)
    preflight = commands.add_parser("preflight")
    preflight.add_argument("--ledger", required=True, type=Path)
    preflight.add_argument("--kafka-checkpoint", required=True, type=Path)
    preflight.add_argument("--expected-group-id", required=True)
    preflight.add_argument(
        "--farm", required=True, action="append", metavar="FARM_ID=BACKUP_DIRECTORY"
    )
    preflight.add_argument("--verify-bootstrap")
    args = parser.parse_args()
    if args.command == "capture-kafka":
        evidence = asyncio.run(
            observe_kafka_checkpoint(
                bootstrap_servers=args.bootstrap,
                group_id=args.group_id,
                topics=args.topic,
            )
        )
        write_kafka_checkpoint(args.output, evidence)
        print(_sha256_file(args.output))
        return
    farms: dict[str, Path] = {}
    for value in args.farm:
        farm, sep, location = value.partition("=")
        if not sep or not farm or not location or farm in farms:
            parser.error("--farm requires a distinct FARM_ID=BACKUP_DIRECTORY")
        farms[farm] = Path(location)
    if args.verify_bootstrap:
        group, checkpoint = _read_checkpoint(args.kafka_checkpoint)
        topics = sorted({item.topic for item in checkpoint})
        live = asyncio.run(
            observe_kafka_checkpoint(
                bootstrap_servers=args.verify_bootstrap,
                group_id=group,
                topics=topics,
            )
        )
        observed = tuple(KafkaPartitionEvidence.parse(item) for item in live["partitions"])
        if observed != checkpoint:
            raise RecoveryPreflightError("live Kafka offsets differ from recovery checkpoint")
    print(
        json.dumps(
            verify_recovery_set(
                instance_ledger=args.ledger,
                farm_archives=farms,
                kafka_checkpoint=args.kafka_checkpoint,
                expected_group_id=args.expected_group_id,
            ),
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    import sys

    try:
        main()
    except (
        RecoveryPreflightError,
        InstanceLedgerBackupError,
        NativeBackupError,
        OSError,
        ValueError,
        sqlite3.Error,
    ) as exc:
        print(f"Storage recovery rejected: {type(exc).__name__}", file=sys.stderr)
        raise SystemExit(2) from None
