"""Offline, instance-scoped Storage identity-ledger backup and verification.

This is an operator-only filesystem workflow, not a farm-scoped gRPC artifact.
The running Storage process holds the metadata lock, so this refuses to copy
an active database. Never restore this ledger independently of the matching
TDengine history and Kafka recovery position.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from storage_service.infrastructure.identity_archive import (
    ARCHIVE_APPLICATION_ID,
    archive_file,
    archived_state,
)

_REQUIRED = {
    "kafka_record_identities",
    "blocked_partitions",
    "storage_objects",
    "semantic_pins",
    "device_binding_pins",
    "delivery_pins",
    "retry_requests",
    "tasks",
}
_LEDGER = "instance_ledger.sqlite3"
_MANIFEST = "instance_ledger_manifest.json"
_ARCHIVE = "identity_archive.sqlite3"


class InstanceLedgerBackupError(RuntimeError):
    """An instance-wide recovery artifact is unsafe or incomplete."""


def _check_schema(connection: sqlite3.Connection) -> dict[str, int]:
    if connection.execute("PRAGMA integrity_check").fetchone() != ("ok",):
        raise InstanceLedgerBackupError("SQLite integrity check failed")
    version = connection.execute("PRAGMA user_version").fetchone()
    if version != (3,):
        raise InstanceLedgerBackupError("unsupported Storage identity schema version")
    actual = {
        str(row[0])
        for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
    }
    if not _REQUIRED.issubset(actual):
        raise InstanceLedgerBackupError("Storage identity or blocker tables are missing")
    return {
        table: int(connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0])
        for table in sorted(_REQUIRED)
    }


def _check_archive(connection: sqlite3.Connection) -> int:
    if connection.execute("PRAGMA user_version").fetchone() != (1,):
        raise InstanceLedgerBackupError("identity archive version is invalid")
    if connection.execute("PRAGMA integrity_check").fetchone() != ("ok",):
        raise InstanceLedgerBackupError("identity archive integrity failed")
    if connection.execute("PRAGMA journal_mode").fetchone() != ("delete",):
        raise InstanceLedgerBackupError("identity archive must be self-contained")
    names = {
        str(row[1]) for row in connection.execute("PRAGMA table_info(kafka_record_identities)")
    }
    if names != {"record_id", "payload_sha256", "first_topic", "first_partition", "first_offset"}:
        raise InstanceLedgerBackupError("identity archive column contract differs")
    return int(connection.execute("SELECT count(*) FROM kafka_record_identities").fetchone()[0])


def backup_instance_ledger(source: Path, destination: Path) -> str:
    """Make a consistent all-Farm SQLite snapshot only while Storage is stopped.

    The caller must be an instance-level operator with filesystem access.
    The destination must not be inside any Farm-scoped artifact directory.
    """
    if not source.is_absolute() or not destination.is_absolute():
        raise ValueError("absolute source and destination are required")
    if source.is_symlink() or source.parent.is_symlink() or destination.is_symlink():
        raise InstanceLedgerBackupError("symbolic-link paths are not trusted")
    if destination.parent.is_symlink() or destination.parent == source.parent:
        raise InstanceLedgerBackupError("instance backup requires a separate restricted root")
    if not source.is_file() or destination.exists():
        raise InstanceLedgerBackupError("source is absent or destination exists")
    lock_path = source.with_suffix(source.suffix + ".lock")
    lock_fd = os.open(lock_path, os.O_RDWR | os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise InstanceLedgerBackupError(
                "Storage must be stopped for an offline snapshot"
            ) from exc
        destination.mkdir(mode=0o700)
        ledger = destination / _LEDGER
        fd = os.open(ledger, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        os.close(fd)
        try:
            with (
                closing(sqlite3.connect(f"{source.as_uri()}?mode=ro", uri=True)) as src,
                closing(sqlite3.connect(ledger)) as dst,
            ):
                src.backup(dst)
                # 源库 WAL 模式会随页复制进工件；把副本转出 WAL 并把帧
                # 收编入基文件，保证工件自包含、sha 覆盖全部已提交数据、
                # 且验证连接不再产生 -wal/-shm 侧文件。
                dst.execute("PRAGMA journal_mode=DELETE")
                counts = _check_schema(dst)
                archived = archived_state(src, source)
            archive_manifest: dict[str, object] | None = None
            if archived:
                archive_source = archive_file(source)
                archive_dest = destination / _ARCHIVE
                fd_archive = os.open(
                    archive_dest, os.O_CREAT | os.O_EXCL | os.O_RDWR | os.O_NOFOLLOW, 0o600
                )
                os.close(fd_archive)
                with (
                    closing(
                        sqlite3.connect(f"{archive_source.as_uri()}?mode=ro", uri=True)
                    ) as src_archive,
                    closing(sqlite3.connect(archive_dest)) as dst_archive,
                ):
                    src_archive.backup(dst_archive)
                    dst_archive.execute("PRAGMA journal_mode=DELETE")
                    archive_rows = _check_archive(dst_archive)
                with archive_dest.open("rb") as stream:
                    archive_digest = hashlib.file_digest(stream, "sha256").hexdigest()
                archive_manifest = {
                    "file": _ARCHIVE,
                    "sha256": archive_digest,
                    "size_bytes": archive_dest.stat().st_size,
                    "rows": archive_rows,
                }
            with ledger.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            manifest = {
                "format": 1,
                "scope": "instance",
                "sqlite_schema": 3,
                "file": _LEDGER,
                "sha256": digest,
                "size_bytes": ledger.stat().st_size,
                "row_counts": counts,
            }
            if archive_manifest is not None:
                manifest["identity_archive"] = archive_manifest
            with (destination / _MANIFEST).open("x", encoding="utf-8") as output:
                os.fchmod(output.fileno(), 0o600)
                json.dump(manifest, output, sort_keys=True, separators=(",", ":"))
                output.flush()
                os.fsync(output.fileno())
            with ledger.open("rb") as stream:
                os.fsync(stream.fileno())
            directory_fd = os.open(destination, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        except BaseException:
            for child in (destination / _MANIFEST, destination / _ARCHIVE, ledger):
                child.unlink(missing_ok=True)
            destination.rmdir()
            raise
        verify_instance_ledger(destination)
        return digest
    finally:
        os.close(lock_fd)


def verify_instance_ledger(directory: Path) -> str:
    """Validate an all-Farm artifact; never treat it as a Farm backup."""
    if not directory.is_dir() or directory.is_symlink():
        raise InstanceLedgerBackupError("instance backup directory is untrusted")
    actual_names = {item.name for item in directory.iterdir()}
    if actual_names not in ({_LEDGER, _MANIFEST}, {_LEDGER, _MANIFEST, _ARCHIVE}):
        raise InstanceLedgerBackupError("unexpected instance backup contents")
    manifest_path = directory / _MANIFEST
    ledger = directory / _LEDGER
    if manifest_path.is_symlink() or ledger.is_symlink() or not ledger.is_file():
        raise InstanceLedgerBackupError("unsafe instance backup entries")
    if (manifest_path.stat().st_mode & 0o077) or (ledger.stat().st_mode & 0o077):
        raise InstanceLedgerBackupError("instance backup permissions are too broad")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise InstanceLedgerBackupError("invalid instance backup manifest") from exc
    if (
        not isinstance(manifest, dict)
        or set(manifest)
        not in (
            {"format", "scope", "sqlite_schema", "file", "sha256", "size_bytes", "row_counts"},
            {
                "format",
                "scope",
                "sqlite_schema",
                "file",
                "sha256",
                "size_bytes",
                "row_counts",
                "identity_archive",
            },
        )
        or manifest["format"] != 1
        or manifest["scope"] != "instance"
        or manifest["sqlite_schema"] != 3
        or manifest["file"] != _LEDGER
        or type(manifest["size_bytes"]) is not int
        or manifest["size_bytes"] != ledger.stat().st_size
        or not isinstance(manifest["sha256"], str)
        or len(manifest["sha256"]) != 64
    ):
        raise InstanceLedgerBackupError("instance backup scope or format mismatch")
    with ledger.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != manifest["sha256"]:
        raise InstanceLedgerBackupError("instance ledger checksum mismatch")
    try:
        with closing(
            sqlite3.connect(f"{ledger.as_uri()}?mode=ro&immutable=1", uri=True)
        ) as connection:
            counts = _check_schema(connection)
            application_id = int(connection.execute("PRAGMA application_id").fetchone()[0])
            if application_id not in (0, ARCHIVE_APPLICATION_ID):
                raise InstanceLedgerBackupError("unknown Storage metadata application marker")
            is_archived = application_id == ARCHIVE_APPLICATION_ID
    except sqlite3.Error as exc:
        raise InstanceLedgerBackupError("unreadable instance ledger") from exc
    if counts != manifest["row_counts"]:
        raise InstanceLedgerBackupError("instance ledger row-count mismatch")
    if is_archived != ("identity_archive" in manifest):
        raise InstanceLedgerBackupError("identity archive is missing from instance snapshot")
    if (_ARCHIVE in actual_names) != is_archived:
        raise InstanceLedgerBackupError("instance archive file and SQLite marker disagree")
    if is_archived:
        archive = directory / _ARCHIVE
        claim = manifest["identity_archive"]
        if (
            not isinstance(claim, dict)
            or set(claim) != {"file", "sha256", "size_bytes", "rows"}
            or claim["file"] != _ARCHIVE
            or archive.is_symlink()
            or archive.stat().st_mode & 0o077
            or archive.stat().st_size != claim["size_bytes"]
        ):
            raise InstanceLedgerBackupError("identity archive scope or permissions invalid")
        with archive.open("rb") as stream:
            archive_digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if archive_digest != claim["sha256"]:
            raise InstanceLedgerBackupError("identity archive checksum mismatch")
        with closing(
            sqlite3.connect(f"{archive.as_uri()}?mode=ro&immutable=1", uri=True)
        ) as archive_db:
            if _check_archive(archive_db) != claim["rows"]:
                raise InstanceLedgerBackupError("identity archive row count mismatch")
    return digest


def main() -> None:
    """Operator-only command; no gRPC or Farm-scoped download is exposed."""
    import argparse

    parser = argparse.ArgumentParser(description="Offline Storage instance ledger backup")
    parser.add_argument("--source", type=Path, help="Stopped Storage SQLite database")
    parser.add_argument("--destination", required=True, type=Path)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    if args.verify_only:
        digest = verify_instance_ledger(args.destination)
    else:
        if args.source is None:
            parser.error("--source is required unless --verify-only")
        digest = backup_instance_ledger(args.source, args.destination)
    print(digest)


if __name__ == "__main__":
    main()
