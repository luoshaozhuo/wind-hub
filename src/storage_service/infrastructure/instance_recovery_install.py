"""Install a verified Storage recovery into a stopped, empty instance.

This is an OFFLINE filesystem publication step, not a distributed leader
election. The operator must stop the old Storage and Sink producers and keep
them stopped until the new instance is started under the normal supervisor.
Kafka Empty is an additional check, never proof of old native I/O termination.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import shutil
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from storage_service.infrastructure.instance_recovery_admission import (
    require_empty_kafka_group,
    verify_activation_admission,
)
from storage_service.infrastructure.instance_recovery_preflight import (
    KafkaPartitionEvidence,
    RecoveryPreflightError,
    _read_checkpoint,
    observe_kafka_checkpoint,
    verify_recovery_set,
)
from storage_service.infrastructure.adapters.outbound.tdengine_backup import NativeBackupError
from storage_service.infrastructure.instance_ledger_backup import (
    InstanceLedgerBackupError,
    verify_instance_ledger,
)

PREPARING = b"PREPARING\n"
READY = b"READY\n"
STAGED = b"STAGED_NOT_ACTIVATED\n"


def _digest(path: Path) -> str:
    if path.is_symlink() or not path.is_file():
        raise RecoveryPreflightError("recovery source is not a regular file")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _copy_checked(source: Path, destination: Path) -> None:
    if source.is_symlink() or not source.is_file() or destination.exists():
        raise RecoveryPreflightError("recovery file is missing or destination is occupied")
    fd = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as output, source.open("rb") as original:
        shutil.copyfileobj(original, output)
        output.flush()
        os.fsync(output.fileno())
    if _digest(source) != _digest(destination):
        raise RecoveryPreflightError("recovery file changed during installation")


def _sync_directory(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _write_state(path: Path, contents: bytes) -> None:
    if path.is_symlink():
        raise RecoveryPreflightError("recovery state is a symlink")
    with path.open("wb") as stream:
        stream.write(contents)
        stream.flush()
        os.fsync(stream.fileno())
    _sync_directory(path.parent)


def _check_install_root(target: Path, staged: Path, archive_is_required: bool) -> Path:
    if (
        not target.is_absolute()
        or target.is_symlink()
        or target.parent.is_symlink()
        or not target.is_dir()
        or target.resolve() == staged.resolve()
    ):
        raise RecoveryPreflightError("recovery destination must be a distinct directory")
    allowed = {"identity_archive"} if archive_is_required else set()
    if {entry.name for entry in target.iterdir()} != allowed:
        raise RecoveryPreflightError("recovery destination is not empty")
    archive_mount = target / "identity_archive"
    if archive_is_required:
        if (
            archive_mount.is_symlink()
            or not archive_mount.is_dir()
            or any(archive_mount.iterdir())
            or archive_mount.stat().st_dev == target.stat().st_dev
        ):
            raise RecoveryPreflightError(
                "historical identities require an empty independent persistent volume"
            )
    return archive_mount


async def install_offline_recovery(
    *,
    stage_root: Path,
    data_root: Path,
    instance_ledger: Path,
    farm_archives: Mapping[str, Path],
    kafka_checkpoint: Path,
    kafka_bootstrap: str,
    expected_group_id: str,
    source_host: str,
    source_port: int,
    target_host: str,
    target_port: int,
    tdengine_user: str,
    tdengine_password: str,
    runtime_tdengine_endpoint: str,
) -> dict[str, Any]:
    """Publish a stopped instance's files only after full evidence verification.

    The external supervisor must keep Storage stopped for the entire call.
    On failure the PREPARING marker prevents the modified Storage process from
    opening this data root. Never rolls Kafka offsets backward.
    """
    if (
        stage_root.is_symlink()
        or not stage_root.is_dir()
        or (stage_root / "recovery_state").is_symlink()
        or (stage_root / "recovery_state").read_bytes() != STAGED
    ):
        raise RecoveryPreflightError("isolated recovery is not staged")
    stage_root = stage_root.resolve()
    if not expected_group_id or not kafka_bootstrap:
        raise RecoveryPreflightError("Kafka recovery boundary is missing")
    if (
        not runtime_tdengine_endpoint
        or len(runtime_tdengine_endpoint) > 256
        or any(char in runtime_tdengine_endpoint for char in ("\n", "\r", "\x00"))
    ):
        raise RecoveryPreflightError("Storage runtime TDengine endpoint is invalid")
    immutable = verify_recovery_set(
        instance_ledger=instance_ledger,
        farm_archives=farm_archives,
        kafka_checkpoint=kafka_checkpoint,
        expected_group_id=expected_group_id,
    )
    ledger = stage_root / "recovered_identity.sqlite3"
    archived = stage_root / "identity_archive" / "records.sqlite3"
    archive_required = archived.is_file() and not archived.is_symlink()
    expected_ledger_sha = verify_instance_ledger(instance_ledger)
    if _digest(ledger) != expected_ledger_sha:
        raise RecoveryPreflightError("staged ledger differs from verified backup")
    if archive_required:
        expected_archive = instance_ledger / "identity_archive.sqlite3"
        if _digest(archived) != _digest(expected_archive):
            raise RecoveryPreflightError("staged archive differs from verified backup")
    elif (instance_ledger / "identity_archive.sqlite3").exists():
        raise RecoveryPreflightError("staged historical identity archive is missing")

    _, checkpoints = _read_checkpoint(kafka_checkpoint)
    topics = tuple(sorted({part.topic for part in checkpoints}))

    async def check_group() -> None:
        await require_empty_kafka_group(kafka_bootstrap, expected_group_id)
        result = await observe_kafka_checkpoint(
            bootstrap_servers=kafka_bootstrap,
            group_id=expected_group_id,
            topics=topics,
        )
        actual = tuple(KafkaPartitionEvidence.parse(part) for part in result["partitions"])
        if actual != checkpoints:
            raise RecoveryPreflightError("Kafka recovery boundary changed")

    # The TDengine target must still be the complete isolated restore,
    # compared at value level with the frozen source before publication.
    admission = await verify_activation_admission(
        stage_root=stage_root,
        instance_ledger=instance_ledger,
        farm_archives=farm_archives,
        kafka_checkpoint=kafka_checkpoint,
        kafka_group=expected_group_id,
        kafka_bootstrap=kafka_bootstrap,
        source_host=source_host,
        source_port=source_port,
        target_host=target_host,
        target_port=target_port,
        user=tdengine_user,
        password=tdengine_password,
    )
    if admission["result"] != "HISTORY_VERIFIED_OWNER_FENCE_REQUIRED":
        raise RecoveryPreflightError("physical recovery comparison did not succeed")
    await check_group()
    archive_mount = _check_install_root(data_root, stage_root, archive_required)

    # The service must reject this root until the LAST durable publication.
    state = data_root / "recovery_state"
    descriptor = os.open(state, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "wb") as guard:
        guard.write(PREPARING)
        guard.flush()
        os.fsync(guard.fileno())
    _sync_directory(data_root)
    try:
        _copy_checked(ledger, data_root / "storage_metadata.sqlite3")
        semantics = stage_root / "semantic-bindings"
        if semantics.is_symlink() or not semantics.is_dir():
            raise RecoveryPreflightError("staged semantic archive is unavailable")
        semantic_target = data_root / "semantic-bindings"
        semantic_target.mkdir(mode=0o700)
        expected_bindings: dict[str, str] = {}
        for manifest_root in farm_archives.values():
            document = json.loads((manifest_root / "storage_manifest.json").read_bytes())
            bindings = document["historical_configuration"]["archive_sha256"]
            for binding_id, digest in bindings.items():
                previous = expected_bindings.setdefault(f"{binding_id}.binding", digest)
                if previous != digest:
                    raise RecoveryPreflightError("conflicting historic semantic bindings")
        if {source.name for source in semantics.iterdir()} != set(expected_bindings):
            raise RecoveryPreflightError("staged semantic binding set is incomplete")
        for source in sorted(semantics.iterdir()):
            if source.suffix != ".binding" or _digest(source) != expected_bindings[source.name]:
                raise RecoveryPreflightError("staged semantic binding digest differs")
            _copy_checked(source, semantic_target / source.name)
        _sync_directory(semantic_target)
        if archive_required:
            _copy_checked(archived, archive_mount / "records.sqlite3")
            _sync_directory(archive_mount)
        # Bind the installed data root to the intended Configuration endpoint.
        # Source and target may use different hostnames inside Docker.
        endpoint_path = data_root / "recovery_target_endpoint"
        descriptor = os.open(
            endpoint_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600
        )
        with os.fdopen(descriptor, "wb") as target_file:
            target_file.write(runtime_tdengine_endpoint.encode("utf-8"))
            target_file.flush()
            os.fsync(target_file.fileno())
        _sync_directory(data_root)
        if verify_instance_ledger(instance_ledger) != expected_ledger_sha:
            raise RecoveryPreflightError("ledger evidence changed during installation")
        if verify_recovery_set(
            instance_ledger=instance_ledger,
            farm_archives=farm_archives,
            kafka_checkpoint=kafka_checkpoint,
            expected_group_id=expected_group_id,
        ) != immutable:
            raise RecoveryPreflightError("recovery proof changed during installation")
        if _digest(data_root / "storage_metadata.sqlite3") != expected_ledger_sha:
            raise RecoveryPreflightError("installed metadata was altered")
        if archive_required and _digest(archive_mount / "records.sqlite3") != _digest(archived):
            raise RecoveryPreflightError("installed historical archive was altered")
        await check_group()
        if (stage_root / "recovery_state").read_bytes() != STAGED:
            raise RecoveryPreflightError("stage status changed before publication")
        _write_state(state, READY)
    except BaseException:
        # Keep all partial files inaccessible rather than silently rolling
        # forward a partly restored history.
        _write_state(state, PREPARING)
        raise
    return {
        "result": "OFFLINE_FILES_READY",
        "service_started": False,
        "kafka_offsets_modified": False,
        "history_ledger_sha256": expected_ledger_sha,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Install a verified offline Storage recovery")
    parser.add_argument("--stage-root", type=Path, required=True)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--kafka-bootstrap", required=True)
    parser.add_argument("--group-id", required=True)
    parser.add_argument("--source-host", required=True)
    parser.add_argument("--source-port", type=int, required=True)
    parser.add_argument("--target-host", required=True)
    parser.add_argument("--target-port", type=int, required=True)
    parser.add_argument("--tdengine-user", required=True)
    parser.add_argument("--runtime-tdengine-endpoint", required=True)
    parser.add_argument("--secret-env", required=True)
    parser.add_argument("--farm", action="append", required=True)
    args = parser.parse_args()
    farms: dict[str, Path] = {}
    for value in args.farm:
        farm, sep, path = value.partition("=")
        if not sep or not farm or not path or farm in farms:
            parser.error("invalid or repeated FARM_ID=ARCHIVE_DIRECTORY")
        farms[farm] = Path(path)
    password = os.environ.get(args.secret_env, "")
    if not password or "\n" in password or "\r" in password:
        parser.error("TDengine credentials unavailable")
    result = asyncio.run(
        install_offline_recovery(
            stage_root=args.stage_root,
            data_root=args.data_root,
            instance_ledger=args.ledger,
            farm_archives=farms,
            kafka_checkpoint=args.checkpoint,
            kafka_bootstrap=args.kafka_bootstrap,
            expected_group_id=args.group_id,
            source_host=args.source_host,
            source_port=args.source_port,
            target_host=args.target_host,
            target_port=args.target_port,
            tdengine_user=args.tdengine_user,
            tdengine_password=password,
            runtime_tdengine_endpoint=args.runtime_tdengine_endpoint,
        )
    )
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except (
        RecoveryPreflightError,
        InstanceLedgerBackupError,
        NativeBackupError,
        OSError,
        ValueError,
    ) as exc:
        import sys

        print(f"Storage offline recovery install rejected: {type(exc).__name__}", file=sys.stderr)
        raise SystemExit(2) from None
