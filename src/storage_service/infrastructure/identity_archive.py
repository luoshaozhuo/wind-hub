"""Durable, no-expiry Kafka identity archive for Storage.

Migration is an explicit offline operator action. The live Storage owner
checks every archived record before admitting a new record_id. Archive loss
is fatal once the main SQLite header has been permanently marked.

This bounds the ACTIVE identity table, not the total immutable history: the
archive needs an independently provisioned, indefinitely retained volume.
"""

from __future__ import annotations

import argparse
import fcntl
import os
import sqlite3
from contextlib import closing
from pathlib import Path

ARCHIVE_APPLICATION_ID = 0x57484152
ARCHIVE_DATABASE = "records.sqlite3"
ARCHIVE_DIRECTORY = "identity_archive"

_CREATE = """
CREATE TABLE IF NOT EXISTS kafka_record_identities (
    record_id TEXT PRIMARY KEY,
    payload_sha256 TEXT NOT NULL,
    first_topic TEXT NOT NULL,
    first_partition INTEGER NOT NULL,
    first_offset INTEGER NOT NULL
)
"""


class IdentityArchiveError(RuntimeError):
    """Archive cannot be trusted; failing closed preserves conflict evidence."""


def archive_file(metadata_path: Path) -> Path:
    return metadata_path.parent / ARCHIVE_DIRECTORY / ARCHIVE_DATABASE


def archived_state(connection: sqlite3.Connection, metadata_path: Path) -> bool:
    application_id = int(connection.execute("PRAGMA application_id").fetchone()[0])
    path = archive_file(metadata_path)
    if application_id not in (0, ARCHIVE_APPLICATION_ID):
        raise IdentityArchiveError("unknown Storage SQLite application identity")
    if application_id == 0 and path.exists():
        raise IdentityArchiveError("unbound identity archive requires offline reconciliation")
    if application_id == ARCHIVE_APPLICATION_ID and not path.is_file():
        raise IdentityArchiveError("required immutable identity archive is missing")
    return application_id == ARCHIVE_APPLICATION_ID


def open_archive(path: Path) -> sqlite3.Connection:
    if (
        path.is_symlink()
        or path.parent.is_symlink()
        or path.stat().st_mode & 0o077
        or path.parent.stat().st_mode & 0o077
    ):
        raise IdentityArchiveError("identity archive storage permissions are unsafe")
    db = sqlite3.connect(path, isolation_level=None, timeout=10, check_same_thread=False)
    try:
        if db.execute("PRAGMA user_version").fetchone() != (1,):
            raise IdentityArchiveError("invalid identity archive schema version")
        columns = {str(row[1]) for row in db.execute("PRAGMA table_info(kafka_record_identities)")}
        if columns != {
            "record_id",
            "payload_sha256",
            "first_topic",
            "first_partition",
            "first_offset",
        }:
            raise IdentityArchiveError("identity archive column contract mismatch")
        journal = db.execute("PRAGMA journal_mode").fetchone()
        if journal != ("delete",):
            raise IdentityArchiveError("identity archive must use DELETE journal mode")
        if db.execute("PRAGMA quick_check").fetchone() != ("ok",):
            raise IdentityArchiveError("identity archive is corrupt")
        db.execute("PRAGMA synchronous=FULL")
    except sqlite3.Error as exc:
        # A truncated or malformed archive must fail closed as an archive
        # trust error, never as a raw driver exception.
        db.close()
        raise IdentityArchiveError("identity archive is corrupt") from exc
    except BaseException:
        db.close()
        raise
    return db


def migrate_identity_archive(metadata_path: Path, *, batch_size: int = 2000) -> int:
    """Offline migrate, copying each batch durably BEFORE deleting active rows.

    The migration is restartable: an interrupted batch either remains in the
    active ledger or has been durably copied to the archive, or both.
    """
    if (
        not metadata_path.is_absolute()
        or metadata_path.is_symlink()
        or metadata_path.parent.is_symlink()
        or not 1 <= batch_size <= 10000
    ):
        raise ValueError("invalid offline identity migration parameters")
    lock_path = metadata_path.with_suffix(metadata_path.suffix + ".lock")
    lock_fd = os.open(lock_path, os.O_RDWR | os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise IdentityArchiveError("Storage must be stopped before archive migration") from exc
        with closing(sqlite3.connect(metadata_path, isolation_level=None, timeout=10)) as main:
            if main.execute("PRAGMA user_version").fetchone() != (3,):
                raise IdentityArchiveError("unsupported Storage metadata schema")
            if main.execute("PRAGMA integrity_check").fetchone() != ("ok",):
                raise IdentityArchiveError("active identity ledger integrity check failed")
            main.execute("PRAGMA synchronous=FULL")
            path = archive_file(metadata_path)
            if path.parent.is_symlink():
                raise IdentityArchiveError("archive root must not be a symlink")
            path.parent.mkdir(mode=0o700, exist_ok=True)
            os.chmod(path.parent, 0o700)
            if os.stat(path.parent).st_dev == os.stat(metadata_path.parent).st_dev:
                raise IdentityArchiveError(
                    "identity archive must be hosted on a separate persistent filesystem"
                )
            if path.is_symlink():
                raise IdentityArchiveError("identity archive path must not be a symlink")
            if not path.exists():
                fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_RDWR | os.O_NOFOLLOW, 0o600)
                os.close(fd)
                with closing(sqlite3.connect(path, isolation_level=None)) as db:
                    db.execute("PRAGMA synchronous=FULL")
                    db.execute("PRAGMA journal_mode=DELETE")
                    db.execute(_CREATE)
                    db.execute("PRAGMA user_version=1")
            with closing(open_archive(path)) as archive:
                archive_stat = os.stat(path)
                archive_identity = (archive_stat.st_dev, archive_stat.st_ino)
                if archive_stat.st_nlink != 1:
                    raise IdentityArchiveError("archive must not have hard links")
                application_id = int(main.execute("PRAGMA application_id").fetchone()[0])
                if application_id not in (0, ARCHIVE_APPLICATION_ID):
                    raise IdentityArchiveError("unknown SQLite application marker")
                if application_id == 0:
                    # Persist the missing-archive fail-closed marker before
                    # any active identity deletion.
                    main.execute(f"PRAGMA application_id={ARCHIVE_APPLICATION_ID}")
                moved = 0
                while True:
                    rows = main.execute(
                        """SELECT record_id,payload_sha256,first_topic,first_partition,first_offset
                           FROM kafka_record_identities ORDER BY record_id LIMIT ?""",
                        (batch_size,),
                    ).fetchall()
                    if not rows:
                        break
                    archive.execute("BEGIN IMMEDIATE")
                    try:
                        for row in rows:
                            existing = archive.execute(
                                """SELECT payload_sha256,first_topic,first_partition,first_offset
                                   FROM kafka_record_identities WHERE record_id=?""",
                                (row[0],),
                            ).fetchone()
                            if existing is not None and existing != row[1:]:
                                raise IdentityArchiveError("immutable historical identity conflict")
                            if existing is None:
                                archive.execute(
                                    "INSERT INTO kafka_record_identities VALUES(?,?,?,?,?)", row
                                )
                        archive.execute("COMMIT")
                    except BaseException:
                        archive.execute("ROLLBACK")
                        raise
                    # Never delete the source if the committed archive file
                    # became unlinked, replaced or its mounted volume vanished.
                    try:
                        current = os.stat(path, follow_symlinks=False)
                    except OSError as exc:
                        raise IdentityArchiveError("archive disappeared after commit") from exc
                    if (
                        path.is_symlink()
                        or current.st_nlink != 1
                        or (current.st_dev, current.st_ino) != archive_identity
                    ):
                        raise IdentityArchiveError(
                            "archive changed before active identity deletion"
                        )
                    # Archived transaction has now reached durable SQLite FULL
                    # commit; a crash before DELETE simply leaves duplicates.
                    main.execute("BEGIN IMMEDIATE")
                    try:
                        main.executemany(
                            "DELETE FROM kafka_record_identities"
                            " WHERE record_id=? AND payload_sha256=?",
                            [(row[0], row[1]) for row in rows],
                        )
                        main.execute("COMMIT")
                    except BaseException:
                        main.execute("ROLLBACK")
                        raise
                    moved += len(rows)
                # Reclaim active pages while no Storage process can run.
                main.execute("VACUUM")
                return moved
    finally:
        os.close(lock_fd)


def main() -> None:
    parser = argparse.ArgumentParser(description="Migrate immutable Storage identities offline")
    parser.add_argument("--metadata", required=True, type=Path)
    parser.add_argument("--batch-size", type=int, default=2000)
    args = parser.parse_args()
    print(migrate_identity_archive(args.metadata, batch_size=args.batch_size))


if __name__ == "__main__":
    import sys

    try:
        main()
    except (IdentityArchiveError, OSError, ValueError, sqlite3.Error) as exc:
        print(f"Storage identity migration rejected: {type(exc).__name__}", file=sys.stderr)
        raise SystemExit(2) from None
