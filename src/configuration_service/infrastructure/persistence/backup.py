"""Consistent SQLite database export and validated atomic restore."""

from __future__ import annotations

import hashlib
import os
import re
import sqlite3
import tempfile
from collections.abc import Callable, Iterable, Iterator
from contextlib import AbstractContextManager, closing
from pathlib import Path

from configuration_service.infrastructure.persistence.domain_policy import (
    check_policy_transition,
    validate_policies,
)
from configuration_service.infrastructure.persistence.mutations import (
    _validate_cross_resource_contracts,
    _validate_point_identity,
    validate_energy_configs,
)
from configuration_service.infrastructure.persistence.task_revision import (
    check_history,
)
from configuration_service.infrastructure.persistence.view_snapshot import (
    SCHEMA_RESOURCES,
    global_config_hash,
    official_views,
)
from contracts import configuration_pb2 as pb

_BLOCK_SIZE = 1024 * 1024
_MAX_RESTORE_BYTES = 512 * 1024 * 1024


class RestoreConflictError(ValueError):
    """正式库在准备发布期间已变化。"""


def _required_tables() -> set[str]:
    return {
        item.name.removeprefix("RESOURCE_").lower()
        for item in pb.ResourceType.DESCRIPTOR.values
        if item.number in SCHEMA_RESOURCES
    }


def _required_views() -> set[str]:
    return set(official_views())


def _task_guards(db: sqlite3.Connection) -> dict[str, str]:
    guards: dict[str, str] = {}
    for table in ("task_collector", "task_delivery"):
        for action in ("immutable", "retain", "retired"):
            name = f"{table}_{action}"
            row = db.execute(
                "SELECT sql FROM sqlite_schema WHERE type='trigger' AND tbl_name=? AND name=?",
                (table, name),
            ).fetchone()
            if row is None:
                raise ValueError(f"missing task history trigger: {name}")
            guards[name] = row[0]
    # 发行种子的六条触发器按固定顺序核验。当前库与恢复件可能同时损坏。
    digest = hashlib.sha256("\0".join(guards.values()).encode()).hexdigest()
    if digest != "f018b33fd962a3b2f283f4f1bf27905a5ee502a8b6174988e108adfa0aba94be":
        raise ValueError("task history trigger differs from release schema")
    from configuration_service.infrastructure.persistence.delivery_catalog import DDL

    for sql in DDL:
        name = sql.split()[2]
        row = db.execute("SELECT sql FROM sqlite_schema WHERE name=?", (name,)).fetchone()
        if not row or row[0] != sql:
            raise ValueError(f"invalid delivery catalog schema: {name}")
        guards[name] = sql
    return guards


def _check_db(path: Path) -> str:
    with closing(sqlite3.connect(f"file:{path.resolve()}?mode=ro", uri=True)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        if db.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise ValueError("SQLite integrity check failed")
        if db.execute("PRAGMA foreign_key_check").fetchone() is not None:
            raise ValueError("SQLite foreign key check failed")
        versions = db.execute("SELECT version FROM meta_db_version").fetchall()
        if versions != [("wind-hub",)]:
            raise ValueError("invalid Wind Hub database format")
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not _required_tables().issubset(tables):
            raise ValueError("SQLite Configuration source schema is incomplete")
        views = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='view'")}
        if not _required_views().issubset(views):
            raise ValueError("SQLite Configuration read-only View schema is incomplete")
        # A restored database is a new authoritative configuration domain.
        # Referential FKs alone cannot prove cross-Service physical ownership.
        _validate_point_identity(db)
        _validate_cross_resource_contracts(db)
        db.row_factory = sqlite3.Row
        validate_energy_configs(db)
        validate_policies(db)
        return str(versions[0][0])


class DatabaseTransfer:
    """Perform file transfer without revealing server-only filesystem paths."""

    def __init__(self, database: Path, lock: AbstractContextManager[object]) -> None:
        self._database = database
        self._lock = lock

    def export(self) -> Iterator[pb.DatabaseChunk]:
        with tempfile.TemporaryDirectory(prefix="configuration-export-") as directory:
            target = Path(directory) / "configuration.sqlite3"
            with (
                self._lock,
                closing(sqlite3.connect(self._database)) as source,
                closing(sqlite3.connect(target)) as destination,
            ):
                source.backup(destination)
            version = _check_db(target)
            total = target.stat().st_size
            digest = hashlib.sha256()
            with target.open("rb") as stream:
                while block := stream.read(_BLOCK_SIZE):
                    digest.update(block)
            yield pb.DatabaseChunk(
                header=pb.DatabaseFileHeader(
                    total_size_bytes=total,
                    sha256_hex=digest.hexdigest(),
                    schema_version=version,
                )
            )
            with target.open("rb") as stream:
                while block := stream.read(_BLOCK_SIZE):
                    yield pb.DatabaseChunk(data=block)

    def restore(
        self, stream: Iterable[pb.DatabaseChunk], *, on_restored: Callable[[], None] | None = None
    ) -> pb.DatabaseRestoreResult:
        self._database.parent.mkdir(parents=True, exist_ok=True)
        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb",
                prefix=".configuration-restore-",
                suffix=".sqlite3",
                dir=self._database.parent,
                delete=False,
            ) as temporary:
                temporary_path = Path(temporary.name)
                iterator = iter(stream)
                header = next(iterator, None)
                if header is None or header.WhichOneof("content") not in (
                    "header",
                    "conditional_header",
                ):
                    raise ValueError("RestoreDatabase requires a first header chunk")
                expected = None
                if header.HasField("conditional_header"):
                    expected = header.conditional_header.expected_config_hash
                    if not re.fullmatch("[0-9a-f]{64}", expected):
                        raise ValueError("invalid expected configuration hash")
                    specification = header.conditional_header.file
                else:
                    specification = header.header
                if (
                    specification.schema_version != "wind-hub"
                    or not 0 < specification.total_size_bytes <= _MAX_RESTORE_BYTES
                    or len(specification.sha256_hex) != 64
                ):
                    raise ValueError("invalid database restore header")
                digest = hashlib.sha256()
                size = 0
                for chunk in iterator:
                    if chunk.WhichOneof("content") != "data":
                        raise ValueError("restore stream contains a non-data chunk")
                    block = chunk.data
                    if not block or len(block) > _BLOCK_SIZE:
                        raise ValueError("invalid restore data chunk size")
                    size += len(block)
                    if size > specification.total_size_bytes:
                        raise ValueError("restore exceeds declared database size")
                    digest.update(block)
                    temporary.write(block)
                if size != specification.total_size_bytes:
                    raise ValueError("incomplete database restore stream")
                if digest.hexdigest() != specification.sha256_hex:
                    raise ValueError("database restore SHA-256 does not match")
                temporary.flush()
                os.fsync(temporary.fileno())
            version = _check_db(temporary_path)
            if version != specification.schema_version:
                raise ValueError("schema version does not match backup")
            with self._lock:
                # Keep the previously valid database available for rollback
                # until the replacement has been reopened and verified.
                if self._database.is_symlink():
                    raise ValueError("Configuration database must not be a symlink")
                rollback_path: Path | None = None
                replaced = False
                try:
                    with closing(sqlite3.connect(self._database)) as current:
                        if expected is not None:
                            current.execute("BEGIN IMMEDIATE")
                            try:
                                if global_config_hash(current) != expected:
                                    raise RestoreConflictError(
                                        "configuration changed before restore"
                                    )
                            finally:
                                current.rollback()
                        checkpoint = current.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
                        if checkpoint is None or checkpoint[0] != 0:
                            raise sqlite3.OperationalError("database WAL checkpoint is busy")
                        with closing(sqlite3.connect(temporary_path)) as candidate:
                            current.row_factory = candidate.row_factory = sqlite3.Row
                            if _task_guards(current) != _task_guards(candidate):
                                raise ValueError("task history trigger mismatch")
                            check_history(current, candidate)
                            check_policy_transition(
                                validate_policies(current),
                                validate_policies(candidate),
                                restore=True,
                            )
                        current.execute("PRAGMA journal_mode=DELETE")
                    with tempfile.NamedTemporaryFile(
                        prefix=".configuration-rollback-",
                        suffix=".sqlite3",
                        dir=self._database.parent,
                        delete=False,
                    ) as rollback:
                        rollback_path = Path(rollback.name)
                    rollback_path.unlink()
                    os.link(self._database, rollback_path)
                    os.replace(temporary_path, self._database)
                    temporary_path = None
                    replaced = True
                    _check_db(self._database)
                    if on_restored is not None:
                        on_restored()
                except Exception:
                    if replaced and rollback_path is not None:
                        os.replace(rollback_path, self._database)
                        rollback_path = None
                        _check_db(self._database)
                    raise
                finally:
                    if rollback_path is not None:
                        rollback_path.unlink(missing_ok=True)
            return pb.DatabaseRestoreResult(
                restored=True,
                schema_version=version,
                message="database restored; business Service reload remains explicit",
            )
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
