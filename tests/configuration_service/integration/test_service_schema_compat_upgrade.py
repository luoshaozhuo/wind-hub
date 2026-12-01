"""D6-R4 verified v2->v3 Service schema definition compatibility migration."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from copy import deepcopy
from pathlib import Path

import pytest

from configuration_service.application.schema_catalog import iter_schemas
from configuration_service.domain.models import RepositoryConflictError
from configuration_service.infrastructure.adapters.outbound.sqlite.repository import (
    SQLiteRepository,
)
from configuration_service.infrastructure.adapters.outbound.sqlite.schema import (
    _create_v1,
    _migrate_v1,
)
from configuration_service.infrastructure.adapters.outbound.yaml.codec import semantic_hash


def _canonical(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _legacy_service_schemas(path: Path, *, invalid: bool = False) -> dict[int, str]:
    """Build a real v2 database with the previous four immutable schemas."""
    with sqlite3.connect(path) as connection:
        connection.execute("PRAGMA foreign_keys=ON")
        _create_v1(connection, "0.1.0")
        _migrate_v1(connection)
        refs: dict[int, str] = {}
        for spec in iter_schemas():
            if spec.config_type != "service":
                continue
            fields = deepcopy(spec.fields)
            header = deepcopy(spec.header)
            fields["properties"]["security"]["properties"].pop("recovery")
            header["security"]["properties"].pop("recovery")
            if invalid and spec.schema_version == 3:
                fields["properties"]["security"]["additionalProperties"] = True
            definition = _canonical(fields)
            header_json = _canonical(header)
            digest = hashlib.sha256((definition + "\x00" + header_json).encode()).hexdigest()
            identity = {
                "config_type": "service",
                "version": spec.schema_version,
                "fields": fields,
            }
            reference = f"service:{spec.schema_version}:{semantic_hash(identity)[:16]}"
            connection.execute(
                "INSERT INTO config_schemas VALUES(?, ?, ?, ?, ?, ?, ?)",
                (
                    reference,
                    "service",
                    spec.schema_version,
                    definition,
                    header_json,
                    digest,
                    "2026-01-01T00:00:00+00:00",
                ),
            )
            refs[spec.schema_version] = reference
        connection.execute(
            "INSERT INTO config_documents VALUES ('historic-service', 'service', 'commander')"
        )
        connection.execute(
            "INSERT INTO config_versions VALUES (?, ?, ?, ?, ?, ?)",
            (
                "historic-version",
                "historic-service",
                refs[3],
                "1.0.0",
                "f" * 64,
                "2026-01-01T00:00:00+00:00",
            ),
        )
        connection.commit()
    return refs


def test_service_schema_v2_upgrade_preserves_versions_and_is_idempotent(
    tmp_path: Path,
) -> None:
    path = tmp_path / "configuration.sqlite3"
    original = _legacy_service_schemas(path)
    repository = SQLiteRepository(path, application_version="0.1.0")
    repository.initialize()
    try:
        with sqlite3.connect(path) as connection:
            assert connection.execute("PRAGMA user_version").fetchone()[0] == 3
            assert (
                connection.execute(
                    "SELECT schema_ref FROM config_versions WHERE version_id='historic-version'"
                ).fetchone()[0]
                == original[3]
            )
            assert (
                connection.execute(
                    "SELECT COUNT(*) FROM schema_migrations WHERE to_version=3"
                ).fetchone()[0]
                == 1
            )
            with pytest.raises(sqlite3.IntegrityError, match="immutable"):
                connection.execute(
                    "UPDATE config_schemas SET definition_sha256=? WHERE schema_ref=?",
                    ("0" * 64, original[3]),
                )
            connection.rollback()
        for spec in iter_schemas():
            if spec.config_type != "service":
                continue
            spec_identity = {
                "config_type": "service",
                "version": spec.schema_version,
                "fields": spec.fields,
            }
            registered = repository.register_schema(
                schema_ref=f"service:{spec.schema_version}:{semantic_hash(spec_identity)[:16]}",
                config_type="service",
                document_schema_version=spec.schema_version,
                schema_definition=spec.fields,
                header_definition=spec.header,
            )
            assert registered == original[spec.schema_version]
            assert (
                "recovery"
                in repository.get_schema_by_type("service", spec.schema_version)["schema_json"]
            )
        with sqlite3.connect(path) as connection:
            assert connection.execute("PRAGMA foreign_key_check").fetchone() is None
    finally:
        repository.close()
    backups = list(tmp_path.glob("configuration.sqlite3.before-service-schema-v3.*.sqlite3"))
    assert len(backups) == 1
    with sqlite3.connect(backups[0]) as snapshot:
        assert snapshot.execute("PRAGMA user_version").fetchone()[0] == 2
        assert snapshot.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    reopened = SQLiteRepository(path, application_version="0.1.0")
    reopened.initialize()
    reopened.close()
    assert len(list(tmp_path.glob("configuration.sqlite3.before-service-schema-v3.*.sqlite3"))) == 1


def test_schema_upgrade_rejects_unknown_legacy_without_partial_mutation(tmp_path: Path) -> None:
    path = tmp_path / "configuration.sqlite3"
    previous = _legacy_service_schemas(path, invalid=True)
    repository = SQLiteRepository(path, application_version="0.1.0")
    with pytest.raises(RuntimeError, match="approved legacy"):
        repository.initialize()
    with sqlite3.connect(path) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 2
        assert (
            connection.execute(
                "SELECT schema_ref FROM config_versions WHERE version_id='historic-version'"
            ).fetchone()[0]
            == previous[3]
        )
        assert connection.execute("PRAGMA foreign_key_check").fetchone() is None
        assert (
            connection.execute(
                "SELECT COUNT(*) FROM schema_migrations WHERE to_version=3"
            ).fetchone()[0]
            == 0
        )


def test_immutable_service_schema_registration_still_rejects_unapproved_changes(
    tmp_path: Path,
) -> None:
    path = tmp_path / "configuration.sqlite3"
    repo = SQLiteRepository(path, application_version="0.1.0")
    repo.initialize()
    try:
        schema = next(
            spec
            for spec in iter_schemas()
            if spec.config_type == "service" and spec.schema_version == 3
        )
        v3_identity = {
            "config_type": "service",
            "version": 3,
            "fields": schema.fields,
        }
        reference = f"service:3:{semantic_hash(v3_identity)[:16]}"
        original = repo.register_schema(
            schema_ref=reference,
            config_type="service",
            document_schema_version=3,
            schema_definition=schema.fields,
            header_definition=schema.header,
        )
        assert original == reference
        changed = deepcopy(schema.fields)
        changed["properties"]["security"]["additionalProperties"] = True
        with pytest.raises(RepositoryConflictError):
            repo.register_schema(
                schema_ref=reference,
                config_type="service",
                document_schema_version=3,
                schema_definition=changed,
                header_definition=schema.header,
            )
    finally:
        repo.close()
