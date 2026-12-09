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
import sqlite3
from collections.abc import Mapping
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from storage_service.domain.wide_schema import WideSchema
from storage_service.infrastructure.adapters.outbound.tdengine_backup import NativeTDengineBackup
from storage_service.infrastructure.instance_ledger_backup import verify_instance_ledger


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
            "topic", "partition", "beginning_offset",
            "committed_next_offset", "end_offset",
        }:
            raise RecoveryPreflightError("Kafka checkpoint fields are incomplete")
        topic = raw["topic"]
        values = (
            raw["partition"], raw["beginning_offset"],
            raw["committed_next_offset"], raw["end_offset"],
        )
        if not isinstance(topic, str) or not topic or any(
            type(value) is not int or value < 0 for value in values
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
    db_file = instance_ledger / "instance_ledger.sqlite3"
    bindings: dict[str, set[tuple[str, str, str, str]]] = {}
    ownership: dict[str, set[tuple[str, str, str]]] = {}
    with closing(
        sqlite3.connect(f"{db_file.as_uri()}?mode=ro&immutable=1", uri=True)
    ) as db:
        for farm, device, config, point_table in db.execute(
            """SELECT wind_farm_id,device_id,device_config_id,point_table_id
               FROM device_binding_pins"""
        ):
            bindings.setdefault(str(farm), set()).add(
                (str(farm), str(device), str(config), str(point_table))
            )
        for database, name, digest, state in db.execute(
            "SELECT physical_database,name,full_sha256,state FROM storage_objects"
        ):
            if state != "READY":
                raise RecoveryPreflightError("unconfirmed physical schema reservation")
            ownership.setdefault(str(database), set()).add(
                (str(name), str(digest), str(state))
            )
        blocks = tuple(db.execute(
            """SELECT topic,partition_id,offset_id FROM blocked_partitions"""
        ))
        identities = tuple(db.execute(
            """SELECT first_topic,first_partition,MAX(first_offset)
               FROM kafka_record_identities
               GROUP BY first_topic,first_partition"""
        ))
    if set(farm_archives) != set(bindings):
        raise RecoveryPreflightError("incomplete or extra Farm archive scopes")
    archives: dict[str, str] = {}
    for farm, directory in sorted(farm_archives.items()):
        if not farm or not directory.is_dir() or directory.is_symlink():
            raise RecoveryPreflightError("untrusted Farm archive scope")
        database = WideSchema.database_name(farm)
        _, digest = NativeTDengineBackup.verify_manifest(directory, database=database)
        manifest = json.loads((directory / "storage_manifest.json").read_text(encoding="utf-8"))
        history = manifest["historical_configuration"]
        saved_bindings = {tuple(item) for item in history["device_bindings"]}
        if saved_bindings != bindings[farm]:
            raise RecoveryPreflightError("Farm historical binding closure mismatch")
        saved_objects = {
            (str(item["name"]), str(item["full_sha256"]), "READY")
            for item in manifest["wide_schema_ownership"]
        }
        if saved_objects != ownership.get(database, set()):
            raise RecoveryPreflightError("Farm physical schema closure mismatch")
        archives[farm] = digest
    by_partition = {(item.topic, item.partition): item for item in checkpoints}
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


def main() -> None:
    parser = argparse.ArgumentParser(description="Storage offline recovery safety preflight")
    parser.add_argument("--ledger", required=True, type=Path)
    parser.add_argument("--kafka-checkpoint", required=True, type=Path)
    parser.add_argument(
        "--farm", required=True, action="append", metavar="FARM_ID=BACKUP_DIRECTORY",
    )
    args = parser.parse_args()
    farms: dict[str, Path] = {}
    for value in args.farm:
        farm, sep, location = value.partition("=")
        if not sep or not farm or not location or farm in farms:
            parser.error("--farm requires a distinct FARM_ID=BACKUP_DIRECTORY")
        farms[farm] = Path(location)
    result = verify_recovery_set(
        instance_ledger=args.ledger,
        farm_archives=farms,
        kafka_checkpoint=args.kafka_checkpoint,
    )
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
