"""Crash-recoverable single-owner SQLite metadata and idempotent tasks."""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import sqlite3
import threading
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from types import TracebackType
from typing import BinaryIO, Literal, Self

from core.configuration.semantic_archive import SemanticBinding
from storage_service.domain.errors import WideTableNotCreatedError
from storage_service.domain.tasks import TaskRecord
from storage_service.infrastructure.identity_archive import (
    IdentityArchiveError,
    archive_file,
    archived_state,
    open_archive,
)


@dataclass(frozen=True, slots=True)
class ObjectRegistration:
    """Physical name and full identity must never be silently rebound."""

    name: str
    full_sha256: str
    identity_json: str
    schema_fingerprint: str
    state: Literal["CREATING", "READY"]


class MetadataConflictError(RuntimeError):
    """Existing durable ownership or request-id arguments conflict."""


class IdentityCapacityUnavailableError(RuntimeError):
    """Retryable metadata-volume exhaustion; never a record identity conflict."""


class MetadataStore:
    """One SQLite owner, fenced by an exclusive OS lock for the process lifetime."""

    def __init__(self, path: Path) -> None:
        if not path.is_absolute():
            raise ValueError("metadata path must be absolute")
        self._path = path
        self._lock_file: BinaryIO | None = None
        self._connection: sqlite3.Connection | None = None
        self._archive_connection: sqlite3.Connection | None = None
        self._archive_identity: tuple[int, int] | None = None
        self._mutex = threading.RLock()
        self._identity_page_limit_set = False
        self._metadata_page_limit_set = False

    def __enter__(self) -> Self:
        self.open()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()

    def open(self) -> None:
        if self._connection is not None:
            raise RuntimeError("metadata store is already open")
        self._path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self._path.is_symlink() or self._path.parent.is_symlink():
            raise ValueError("Storage metadata path must not use symbolic links")
        lock_path = self._path.with_suffix(self._path.suffix + ".lock")
        fd_number = os.open(lock_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        fd = os.fdopen(fd_number, "a+b")
        try:
            fcntl.flock(fd.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            connection = sqlite3.connect(
                self._path, isolation_level=None, timeout=10.0, check_same_thread=False
            )
            os.chmod(self._path, 0o600)
            try:
                connection.execute("PRAGMA journal_mode=WAL")
                connection.execute("PRAGMA synchronous=FULL")
                connection.execute("PRAGMA foreign_keys=ON")
                self._create_schema(connection)
                archive_path = archive_file(self._path)
                archive_connection = (
                    open_archive(archive_path) if archived_state(connection, self._path) else None
                )
                archive_identity: tuple[int, int] | None = None
                if archive_connection is not None:
                    state = os.stat(archive_path)
                    if (
                        state.st_nlink != 1
                        or os.stat(archive_path.parent).st_dev == os.stat(self._path.parent).st_dev
                    ):
                        archive_connection.close()
                        raise IdentityArchiveError(
                            "archive storage is not a dedicated protected volume"
                        )
                    archive_identity = (state.st_dev, state.st_ino)
            except BaseException:
                connection.close()
                raise
        except BaseException:
            fd.close()
            raise
        self._lock_file = fd
        self._connection = connection
        self._archive_connection = archive_connection
        self._archive_identity = archive_identity

    @staticmethod
    def _create_schema(connection: sqlite3.Connection) -> None:
        version = connection.execute("PRAGMA user_version").fetchone()
        if version is None or version[0] not in (0, 3):
            raise MetadataConflictError("unsupported SQLite metadata schema")
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS storage_objects (
                name TEXT PRIMARY KEY,
                full_sha256 TEXT NOT NULL,
                identity_json TEXT NOT NULL,
                schema_fingerprint TEXT NOT NULL,
                logical_identity_hash TEXT NOT NULL,
                physical_database TEXT NOT NULL,
                stable_name TEXT NOT NULL,
                table_name TEXT NOT NULL,
                closure_hash TEXT NOT NULL,
                created_at TEXT NOT NULL,
                state TEXT NOT NULL CHECK (state IN ('CREATING', 'READY'))
            );
            CREATE TABLE IF NOT EXISTS kafka_record_identities (
                record_id TEXT PRIMARY KEY,
                payload_sha256 TEXT NOT NULL,
                first_topic TEXT NOT NULL,
                first_partition INTEGER NOT NULL,
                first_offset INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS blocked_partitions (
                topic TEXT NOT NULL,
                partition_id INTEGER NOT NULL,
                offset_id INTEGER NOT NULL,
                reason TEXT NOT NULL,
                payload_sha256 TEXT NOT NULL,
                payload BLOB NOT NULL,
                PRIMARY KEY (topic, partition_id)
            );
            CREATE TABLE IF NOT EXISTS tasks (
                task_id TEXT PRIMARY KEY,
                request_id TEXT UNIQUE NOT NULL,
                request_sha256 TEXT NOT NULL,
                kind TEXT NOT NULL CHECK (kind IN ('EXPORT', 'BACKUP')),
                wind_farm_id TEXT NOT NULL,
                owner_id TEXT NOT NULL,
                state TEXT NOT NULL,
                artifact_id TEXT NOT NULL DEFAULT '',
                error_code TEXT NOT NULL DEFAULT '',
                message TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                finished_at TEXT,
                size_bytes INTEGER NOT NULL DEFAULT 0,
                sha256 TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS semantic_pins (
                point_table_id TEXT PRIMARY KEY,
                semantic_sha256 TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS device_binding_pins (
                wind_farm_id TEXT NOT NULL,
                device_id TEXT NOT NULL,
                device_config_id TEXT NOT NULL,
                point_table_id TEXT NOT NULL,
                PRIMARY KEY (wind_farm_id, device_id, device_config_id)
            );
            CREATE TABLE IF NOT EXISTS delivery_pins (
                delivery_id TEXT PRIMARY KEY,
                definition BLOB NOT NULL
            );
            CREATE TABLE IF NOT EXISTS retry_requests (
                request_id TEXT PRIMARY KEY,
                topic TEXT NOT NULL,
                partition_id INTEGER NOT NULL,
                offset_id INTEGER NOT NULL
            );
            PRAGMA user_version=3;
            """
        )
        expected = {
            "name",
            "full_sha256",
            "identity_json",
            "schema_fingerprint",
            "logical_identity_hash",
            "physical_database",
            "stable_name",
            "table_name",
            "closure_hash",
            "created_at",
            "state",
        }
        observed = {
            str(row[1])
            for row in connection.execute("PRAGMA table_info(storage_objects)").fetchall()
        }
        if observed != expected:
            raise MetadataConflictError(
                "existing Storage metadata schema requires an explicit migration"
            )
        for table, columns in (
            ("semantic_pins", {"point_table_id", "semantic_sha256"}),
            (
                "device_binding_pins",
                {"wind_farm_id", "device_id", "device_config_id", "point_table_id"},
            ),
        ):
            present = {str(row[1]) for row in connection.execute(f"PRAGMA table_info({table})")}
            if present != columns:
                raise MetadataConflictError(
                    f"Storage {table} uses the retired YAML semantic schema; "
                    "explicit offline metadata migration is required"
                )

    def _db(self) -> sqlite3.Connection:
        if self._connection is None:
            raise RuntimeError("metadata store is not open")
        return self._connection

    def reserve_object(
        self,
        name: str,
        full_sha256: str,
        identity_json: str,
        schema_fingerprint: str,
        *,
        physical_database: str,
        stable_name: str,
        table_name: str,
        closure_hash: str,
    ) -> ObjectRegistration:
        """Reserve full logical/physical identity before issuing any TDengine DDL."""
        details = (
            full_sha256,
            identity_json,
            schema_fingerprint,
            full_sha256,
            physical_database,
            stable_name,
            table_name,
            closure_hash,
        )
        if any(
            not isinstance(value, str) or not value
            for value in (
                name,
                full_sha256,
                identity_json,
                schema_fingerprint,
                physical_database,
                closure_hash,
            )
        ):
            raise ValueError("physical object metadata is incomplete")
        with self._mutex:
            db = self._db()
            db.execute("BEGIN IMMEDIATE")
            try:
                record = db.execute(
                    """SELECT full_sha256, identity_json, schema_fingerprint,
                              logical_identity_hash, physical_database,
                              stable_name, table_name, closure_hash, state
                       FROM storage_objects WHERE name = ?""",
                    (name,),
                ).fetchone()
                if record is None:
                    db.execute(
                        """INSERT INTO storage_objects
                           (name, full_sha256, identity_json, schema_fingerprint,
                            logical_identity_hash, physical_database,
                            stable_name, table_name, closure_hash, created_at, state)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'CREATING')""",
                        (name, *details, datetime.now(UTC).isoformat()),
                    )
                    state: Literal["CREATING", "READY"] = "CREATING"
                else:
                    if tuple(record[:8]) != details:
                        raise MetadataConflictError(f"physical object identity collision: {name}")
                    state = record[8]
                db.execute("COMMIT")
            except BaseException:
                db.execute("ROLLBACK")
                raise
            return ObjectRegistration(name, full_sha256, identity_json, schema_fingerprint, state)

    def require_ready_wide_table(
        self, *, name: str, fingerprint: str, identity_sha256: str
    ) -> None:
        """Require durable exact physical ownership before any historical read."""
        with self._mutex:
            row = (
                self._db()
                .execute(
                    """SELECT full_sha256, schema_fingerprint, state
                   FROM storage_objects WHERE name = ?""",
                    (name,),
                )
                .fetchone()
            )
        if row is None:
            raise WideTableNotCreatedError("historical wide table was never registered")
        if row != (identity_sha256, fingerprint, "READY"):
            raise MetadataConflictError(
                "wide historical table is not READY under the requested immutable identity"
            )

    def mark_ready(self, registration: ObjectRegistration, *, verified: bool) -> None:
        """Only call after live TDengine schema and ownership have been checked."""
        with self._mutex:
            if not verified:
                raise ValueError("live TDengine verification is mandatory")
            db = self._db()
            cursor = db.execute(
                """UPDATE storage_objects SET state = 'READY'
                   WHERE name = ? AND full_sha256 = ?
                     AND identity_json = ? AND schema_fingerprint = ?""",
                (
                    registration.name,
                    registration.full_sha256,
                    registration.identity_json,
                    registration.schema_fingerprint,
                ),
            )
            if cursor.rowcount != 1:
                raise MetadataConflictError("reservation changed or disappeared")

    def reserve_kafka_records(self, records: list[tuple[str, bytes, str, int, int]]) -> int | None:
        """Atomically reserve one flush of immutable Kafka record identities.

        Return the first conflicting input index without making ANY reservations from
        this flush. An identical replay preserves its existing reservation.
        Reservations are never TDengine completion or committed-offset evidence.
        """
        if not records:
            return None
        for record_id, payload, topic, partition, offset in records:
            if (
                not record_id.startswith("rec_")
                or len(record_id) != 68
                or not topic
                or partition < 0
                or offset < 0
                or not isinstance(payload, bytes)
            ):
                raise ValueError("invalid immutable Kafka record ownership")
        with self._mutex:
            # Serialize the admission estimate with other identity writes.
            # This is a conservative watermark, not reserved filesystem space.
            archive = self._archive_connection
            if archive is not None:
                path = archive_file(self._path)
                try:
                    state = os.stat(path, follow_symlinks=False)
                except OSError as exc:
                    raise IdentityArchiveError("required identity archive disappeared") from exc
                if (
                    path.is_symlink()
                    or path.parent.is_symlink()
                    or state.st_nlink != 1
                    or (state.st_dev, state.st_ino) != self._archive_identity
                ):
                    raise IdentityArchiveError("identity archive was replaced during operation")
            disk = os.statvfs(
                archive_file(self._path).parent if archive is not None else self._path.parent
            )
            free_bytes = disk.f_bavail * disk.f_frsize
            capacity_bytes = disk.f_blocks * disk.f_frsize
            safety_reserve = max(64 * 1024 * 1024, capacity_bytes // 20)
            if free_bytes <= safety_reserve + len(records) * 512:
                raise IdentityCapacityUnavailableError(
                    "Storage Kafka identity metadata volume has exhausted its safety reserve"
                )
            db = self._db()
            identity_db = archive if archive is not None else db
            if archive is not None and not self._metadata_page_limit_set:
                metadata_fs = os.statvfs(self._path.parent)
                metadata_page_size = int(db.execute("PRAGMA page_size").fetchone()[0])
                metadata_pages = int(db.execute("PRAGMA page_count").fetchone()[0])
                metadata_limit = max(
                    metadata_pages,
                    min(
                        4_294_967_294,
                        (metadata_fs.f_blocks * metadata_fs.f_frsize // 5) // metadata_page_size,
                    ),
                )
                actual_metadata = db.execute(f"PRAGMA max_page_count={metadata_limit}").fetchone()
                if actual_metadata is None or int(actual_metadata[0]) != metadata_limit:
                    raise IdentityCapacityUnavailableError(
                        "Storage metadata hard page budget could not be applied"
                    )
                self._metadata_page_limit_set = True
            if not self._identity_page_limit_set:
                # Bound this SQLite database to a fraction of its backing
                # filesystem. The limit is an emergency admission ceiling,
                # not permission to purge replay/UNKNOWN identity evidence.
                page_size = int(identity_db.execute("PRAGMA page_size").fetchone()[0])
                page_count = int(identity_db.execute("PRAGMA page_count").fetchone()[0])
                budget_pages = max(
                    page_count,
                    min(4_294_967_294, (capacity_bytes // 5) // page_size),
                )
                actual = identity_db.execute(f"PRAGMA max_page_count={budget_pages}").fetchone()
                if actual is None or int(actual[0]) != budget_pages:
                    raise IdentityCapacityUnavailableError(
                        "Storage SQLite metadata hard page budget could not be applied"
                    )
                self._identity_page_limit_set = True
            identity_db.execute("BEGIN IMMEDIATE")
            try:
                for position, (record_id, payload, topic, partition, offset) in enumerate(records):
                    digest = hashlib.sha256(payload).hexdigest()
                    previous = identity_db.execute(
                        """SELECT payload_sha256 FROM kafka_record_identities
                           WHERE record_id = ?""",
                        (record_id,),
                    ).fetchone()
                    # Partial offline migrations may retain earlier records
                    # in the main ledger. Both copies must agree.
                    main_previous = (
                        db.execute(
                            """SELECT payload_sha256 FROM kafka_record_identities
                               WHERE record_id=?""",
                            (record_id,),
                        ).fetchone()
                        if archive is not None
                        else None
                    )
                    if (previous is not None and previous[0] != digest) or (
                        main_previous is not None and main_previous[0] != digest
                    ):
                        identity_db.execute("ROLLBACK")
                        return position
                    if previous is None and main_previous is None:
                        identity_db.execute(
                            """INSERT INTO kafka_record_identities
                               (record_id, payload_sha256, first_topic,
                                first_partition, first_offset)
                               VALUES (?, ?, ?, ?, ?)""",
                            (record_id, digest, topic, partition, offset),
                        )
                identity_db.execute("COMMIT")
            except BaseException:
                if identity_db.in_transaction:
                    identity_db.execute("ROLLBACK")
                raise
            if archive is not None:
                # The durable write itself may race with archive replacement.
                # Fencing only before BEGIN would allow a false Kafka ACK.
                path = archive_file(self._path)
                try:
                    after = os.stat(path, follow_symlinks=False)
                except OSError as exc:
                    raise IdentityArchiveError(
                        "identity archive disappeared after reservation"
                    ) from exc
                if (
                    path.is_symlink()
                    or path.parent.is_symlink()
                    or after.st_nlink != 1
                    or (after.st_dev, after.st_ino) != self._archive_identity
                ):
                    raise IdentityArchiveError("identity archive changed during reservation")
        return None

    def block_partition(
        self, topic: str, partition: int, offset: int, reason: str, payload: bytes
    ) -> None:
        """Retain the original poison record; never replace an earlier blocker."""
        with self._mutex:
            import hashlib

            if not topic or partition < 0 or offset < 0 or len(payload) > 16 * 1024 * 1024:
                raise ValueError("invalid blocked partition evidence")
            digest = hashlib.sha256(payload).hexdigest()
            db = self._db()
            db.execute("BEGIN IMMEDIATE")
            try:
                previous = db.execute(
                    """SELECT offset_id, payload_sha256 FROM blocked_partitions
                       WHERE topic = ? AND partition_id = ?""",
                    (topic, partition),
                ).fetchone()
                if previous is not None and previous != (offset, digest):
                    raise MetadataConflictError("cannot overwrite an earlier blocked Kafka record")
                if previous is None:
                    db.execute(
                        """INSERT INTO blocked_partitions
                           (topic, partition_id, offset_id, reason, payload_sha256, payload)
                           VALUES (?, ?, ?, ?, ?, ?)""",
                        (topic, partition, offset, reason, digest, payload),
                    )
                db.execute("COMMIT")
            except BaseException:
                db.execute("ROLLBACK")
                raise

    def get_blocked_partition(self, topic: str, partition: int) -> tuple[int, str] | None:
        with self._mutex:
            row = (
                self._db()
                .execute(
                    """SELECT offset_id, reason FROM blocked_partitions
                   WHERE topic = ? AND partition_id = ?""",
                    (topic, partition),
                )
                .fetchone()
            )
            return (int(row[0]), str(row[1])) if row is not None else None

    def register_task(
        self,
        *,
        task_id: str,
        request_id: str,
        request_sha256: str,
        kind: str,
        wind_farm_id: str,
        owner_id: str,
    ) -> str:
        """Create idempotently: same request ID with different content is fatal."""
        with self._mutex:
            db = self._db()
            db.execute("BEGIN IMMEDIATE")
            try:
                row = db.execute(
                    """SELECT task_id, request_sha256, kind, wind_farm_id, owner_id
                       FROM tasks WHERE request_id = ?""",
                    (request_id,),
                ).fetchone()
                if row is not None:
                    if row[1:] != (request_sha256, kind, wind_farm_id, owner_id):
                        raise MetadataConflictError("request_id reused with different parameters")
                    result = str(row[0])
                else:
                    db.execute(
                        """INSERT INTO tasks
                           (task_id, request_id, request_sha256, kind,
                            wind_farm_id, owner_id, state, created_at)
                           VALUES (?, ?, ?, ?, ?, ?, 'QUEUED', ?)""",
                        (
                            task_id,
                            request_id,
                            request_sha256,
                            kind,
                            wind_farm_id,
                            owner_id,
                            datetime.now(UTC).isoformat(),
                        ),
                    )
                    result = task_id
                db.execute("COMMIT")
            except BaseException:
                db.execute("ROLLBACK")
                raise
            return result

    def request_partition_retry(
        self, *, request_id: str, topic: str, partition: int, expected_offset: int
    ) -> bool:
        """Transactionally unlock only the exact blocked offset, idempotently."""
        if not request_id or not topic or partition < 0 or expected_offset < 0:
            raise ValueError("invalid partition retry request")
        with self._mutex:
            db = self._db()
            db.execute("BEGIN IMMEDIATE")
            try:
                previous = db.execute(
                    """SELECT topic, partition_id, offset_id
                       FROM retry_requests WHERE request_id=?""",
                    (request_id,),
                ).fetchone()
                requested = (topic, partition, expected_offset)
                if previous is not None:
                    if tuple(previous) != requested:
                        raise MetadataConflictError(
                            "retry request ID reused with different arguments"
                        )
                    db.execute("COMMIT")
                    return True
                current = db.execute(
                    """SELECT offset_id FROM blocked_partitions
                       WHERE topic=? AND partition_id=?""",
                    (topic, partition),
                ).fetchone()
                if current is None or current[0] != expected_offset:
                    db.execute("COMMIT")
                    return False
                db.execute(
                    """INSERT INTO retry_requests
                       (request_id, topic, partition_id, offset_id) VALUES (?,?,?,?)""",
                    (request_id, topic, partition, expected_offset),
                )
                db.execute(
                    """DELETE FROM blocked_partitions
                       WHERE topic=? AND partition_id=? AND offset_id=?""",
                    (topic, partition, expected_offset),
                )
                db.execute("COMMIT")
                return True
            except BaseException:
                db.execute("ROLLBACK")
                raise

    def list_blocked(
        self, *, page_size: int, after: tuple[str, int] | None = None
    ) -> list[tuple[str, int, int, str]]:
        """List blocked partitions in deterministic order."""
        if not 1 <= page_size <= 1001:
            raise ValueError("invalid page size")
        cursor = after or ("", -1)
        with self._mutex:
            rows = (
                self._db()
                .execute(
                    """SELECT topic, partition_id, offset_id, reason
                   FROM blocked_partitions
                   WHERE topic > ? OR (topic = ? AND partition_id > ?)
                   ORDER BY topic, partition_id LIMIT ?""",
                    (cursor[0], cursor[0], cursor[1], page_size),
                )
                .fetchall()
            )
            return [(str(a), int(b), int(c), str(d)) for a, b, c, d in rows]

    def list_ready_wide_tables(self, *, database: str) -> tuple[ObjectRegistration, ...]:
        """Return only exact-hash-verified wide subtable ownership for one farm."""
        if (
            not isinstance(database, str)
            or re.fullmatch(r"wh_[a-z0-9_]+_[0-9a-f]{16}", database) is None
        ):
            raise ValueError("invalid wide database identity")
        with self._mutex:
            rows = (
                self._db()
                .execute(
                    """SELECT name, full_sha256, identity_json, schema_fingerprint, state,
                          physical_database, table_name
                   FROM storage_objects
                   WHERE physical_database = ? AND table_name <> ''
                         AND state = 'READY' ORDER BY name""",
                    (database,),
                )
                .fetchall()
            )
        result: list[ObjectRegistration] = []
        for name, digest, identity_json, schema, state, db_name, table_name in rows:
            if (
                not isinstance(name, str)
                or not isinstance(digest, str)
                or not isinstance(identity_json, str)
                or hashlib.sha256(identity_json.encode("utf-8")).hexdigest() != digest
                or not name == f"{database}.{table_name}"
                or db_name != database
                or re.fullmatch(r"tb_[a-z0-9_]+_[0-9a-f]{16}", table_name) is None
            ):
                raise MetadataConflictError("wide subtable registry ownership is corrupt")
            try:
                parts = json.loads(identity_json)
            except (TypeError, ValueError) as exc:
                raise MetadataConflictError("wide subtable identity is malformed") from exc
            # Subtable identities are composed by the TDengine backend as
            # (wind_farm_id, device_id, point_table_id, data_level, fingerprint)
            # in both the DDL and verification paths; do not demand an arity
            # the writer never produces.
            if (
                not isinstance(parts, list)
                or len(parts) != 5
                or any(not isinstance(item, str) or not item for item in parts)
            ):
                raise MetadataConflictError("wide subtable full identity is incomplete")
            result.append(ObjectRegistration(name, digest, identity_json, schema, state))
        return tuple(result)

    def register_deliveries(self, definitions: dict[str, bytes]) -> None:
        """原子登记完整字典，数据库重启后仍能拒绝同名异义的任务。"""
        if not definitions:
            return
        with self._mutex:
            db = self._db()
            db.execute("BEGIN IMMEDIATE")
            try:
                for name, data in definitions.items():
                    row = db.execute(
                        "SELECT definition FROM delivery_pins WHERE delivery_id=?", (name,)
                    ).fetchone()
                    if row is None:
                        db.execute("INSERT INTO delivery_pins VALUES (?,?)", (name, data))
                    elif row[0] != data:
                        raise MetadataConflictError("历史分发定义冲突")
                db.commit()
            except BaseException:
                db.rollback()
                raise

    def list_deliveries(self) -> dict[str, bytes]:
        with self._mutex:
            return dict(self._db().execute("SELECT delivery_id,definition FROM delivery_pins"))

    def register_semantic_binding(self, binding: SemanticBinding) -> None:
        """Persist exact immutable source identity before any Kafka acceptance."""
        semantic_id = binding.point_table_id
        device_id = binding.device_config_id
        if not semantic_id.startswith("pt_") or not device_id.startswith("dev_"):
            raise MetadataConflictError("semantic binding must be content-addressed")
        row_key = (
            binding.device.farm_id,
            binding.device.device_id,
            binding.device_config_id,
        )
        with self._mutex:
            db = self._db()
            db.execute("BEGIN IMMEDIATE")
            try:
                old = db.execute(
                    "SELECT semantic_sha256 FROM semantic_pins WHERE point_table_id=?",
                    (semantic_id,),
                ).fetchone()
                if old is not None and old[0] != semantic_id[3:]:
                    raise MetadataConflictError("immutable PointTable binding changed")
                if old is None:
                    db.execute(
                        "INSERT INTO semantic_pins(point_table_id,semantic_sha256) VALUES(?,?)",
                        (semantic_id, semantic_id[3:]),
                    )
                prior = db.execute(
                    """SELECT point_table_id FROM device_binding_pins
                       WHERE wind_farm_id=? AND device_id=? AND device_config_id=?""",
                    row_key,
                ).fetchone()
                if prior is not None and prior[0] != semantic_id:
                    raise MetadataConflictError("immutable Device binding changed")
                if prior is None:
                    db.execute(
                        """INSERT INTO device_binding_pins(
                           wind_farm_id,device_id,device_config_id,point_table_id
                           ) VALUES(?,?,?,?)""",
                        (*row_key, semantic_id),
                    )
                db.execute("COMMIT")
            except BaseException:
                db.execute("ROLLBACK")
                raise

    def has_device_binding(self, farm: str, device: str, config_id: str, table_id: str) -> bool:
        """按复合键检查当前注册，不在每条消息上构造全场历史清单。"""
        with self._mutex:
            return (
                self._db()
                .execute(
                    """SELECT 1 FROM device_binding_pins WHERE wind_farm_id=? AND device_id=?
                   AND device_config_id=? AND point_table_id=?""",
                    (farm, device, config_id, table_id),
                )
                .fetchone()
                is not None
            )

    def list_device_bindings(self) -> tuple[tuple[str, str, str, str], ...]:
        """List immutable Farm/Device/semantic ID tuples for grouped history."""
        with self._mutex:
            return tuple(
                tuple(row)
                for row in self._db().execute(
                    """SELECT wind_farm_id,device_id,device_config_id,point_table_id
                       FROM device_binding_pins
                       ORDER BY wind_farm_id,device_id,device_config_id"""
                )
            )

    def list_semantic_pins(self) -> dict[str, str]:
        """Only an exact content hash is accepted as a historical identity."""
        with self._mutex:
            return {
                str(key): str(digest)
                for key, digest in self._db().execute(
                    "SELECT point_table_id,semantic_sha256 FROM semantic_pins"
                )
            }

    def get_task(self, task_id: str, *, kind: str, owner_id: str) -> TaskRecord | None:
        if not task_id or kind not in {"EXPORT", "BACKUP"}:
            raise ValueError("invalid task query")
        with self._mutex:
            row = (
                self._db()
                .execute(
                    """SELECT task_id, kind, wind_farm_id, owner_id,
                          state, created_at, finished_at,
                          artifact_id, size_bytes, sha256, error_code, message
                   FROM tasks WHERE task_id=? AND kind=? AND owner_id=?""",
                    (task_id, kind, owner_id),
                )
                .fetchone()
            )
            return TaskRecord(*row) if row else None

    def set_task_state(
        self,
        task_id: str,
        *,
        state: str,
        artifact_id: str = "",
        size_bytes: int = 0,
        sha256: str = "",
        error_code: str = "",
        message: str = "",
    ) -> None:
        """Persistent state transition; terminal jobs cannot be reopened."""
        valid = {
            "QUEUED": {"RUNNING", "FAILED", "INTERRUPTED"},
            "RUNNING": {"SUCCEEDED", "FAILED", "INTERRUPTED"},
        }
        if state not in {"RUNNING", "SUCCEEDED", "FAILED", "INTERRUPTED"}:
            raise ValueError("invalid task state transition")
        with self._mutex:
            db = self._db()
            db.execute("BEGIN IMMEDIATE")
            try:
                row = db.execute("SELECT state FROM tasks WHERE task_id=?", (task_id,)).fetchone()
                if row is None or state not in valid.get(row[0], set()):
                    raise MetadataConflictError("task state transition is not allowed")
                terminal = state != "RUNNING"
                db.execute(
                    """UPDATE tasks
                       SET state=?, artifact_id=?, size_bytes=?, sha256=?,
                           error_code=?, message=?, finished_at=?
                       WHERE task_id=?""",
                    (
                        state,
                        artifact_id,
                        size_bytes,
                        sha256,
                        error_code,
                        message[:1024],
                        datetime.now(UTC).isoformat() if terminal else None,
                        task_id,
                    ),
                )
                db.execute("COMMIT")
            except BaseException:
                db.execute("ROLLBACK")
                raise

    def interrupt_unfinished(self) -> int:
        """On crash recovery, durable QUEUED/RUNNING jobs must not remain stuck."""
        with self._mutex:
            result = self._db().execute(
                """UPDATE tasks SET state='INTERRUPTED',
                    finished_at=?, error_code='PROCESS_RESTART'
                   WHERE state IN ('QUEUED', 'RUNNING')""",
                (datetime.now(UTC).isoformat(),),
            )
            return int(result.rowcount)

    def close(self) -> None:
        with self._mutex:
            if self._archive_connection is not None:
                self._archive_connection.close()
                self._archive_connection = None
                self._archive_identity = None
            if self._connection is not None:
                self._connection.close()
                self._connection = None
                self._identity_page_limit_set = False
                self._metadata_page_limit_set = False
            fd = getattr(self, "_lock_file", None)
            if fd is not None:
                fcntl.flock(fd.fileno(), fcntl.LOCK_UN)
                fd.close()
                self._lock_file = None
