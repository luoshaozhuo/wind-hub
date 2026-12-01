"""D6-R4 §2 Schema v2→v3 迁移独立验收（真实 SQLite，无 mock）。

覆盖迁移清单中既有用例未闭合的验收面：三方元数据一致、迁移前后全量数据
校验（schema_ref/配置版本/revision/YAML/活动选择）、备份可恢复、不可变触发器
矩阵恢复、非 Service Schema 注册不变、security.recovery 正式发布与读取、
非法定义不可覆盖既有身份、重复重启幂等且不产生多余备份。
"""

from __future__ import annotations

import hashlib
import shutil
import sqlite3
from copy import deepcopy
from pathlib import Path

import pytest
import yaml

from configuration_service.application.schema_catalog import iter_schemas
from configuration_service.application.service import (
    ConfigurationApplication,
    DocumentInput,
)
from configuration_service.domain.models import RepositoryConflictError
from configuration_service.infrastructure.adapters.outbound.sqlite.repository import (
    SQLiteRepository,
)
from configuration_service.infrastructure.adapters.outbound.sqlite.schema import (
    IMMUTABLE_TABLES,
    MIGRATION_ID,
    SCHEMA_VERSION,
)
from configuration_service.infrastructure.adapters.outbound.yaml.codec import (
    semantic_hash,
)
from tests.configuration_service.conftest import document_input, publish_documents
from tests.configuration_service.integration.test_service_schema_compat_upgrade import (
    _canonical,
    _legacy_service_schemas,
)

pytestmark = pytest.mark.integration

_DATA_TABLES = (
    "db_meta",
    "schema_migrations",
    "config_schemas",
    "config_documents",
    "config_versions",
    "revisions",
    "revision_members",
    "revision_files",
    "revision_manifests",
    "config_references",
    "version_events",
)


def _dump_tables(connection: sqlite3.Connection, table: str) -> list[tuple[object, ...]]:
    return [tuple(row) for row in connection.execute(f"SELECT * FROM {table}").fetchall()]


def _meta_state(connection: sqlite3.Connection) -> dict[str, object]:
    meta = connection.execute("SELECT * FROM db_meta WHERE id = 1").fetchone()
    migrations = connection.execute(
        "SELECT migration_id, from_version, to_version FROM schema_migrations "
        "ORDER BY to_version"
    ).fetchall()
    return {
        "db_meta": tuple(meta) if meta is not None else None,
        "migrations": [tuple(row) for row in migrations],
        "user_version": int(connection.execute("PRAGMA user_version").fetchone()[0]),
    }


def _seed_published_history(path: Path) -> dict[int, str]:
    """v2 库：四个历史 Service Schema + 已发布配置版本 + revision/YAML/活动选择。"""
    refs = _legacy_service_schemas(path)
    with sqlite3.connect(path) as connection:
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute(
            "INSERT INTO revisions VALUES (1, NULL, 'publisher', 'seed-rev', "
            "'2026-01-01T00:00:00+00:00')"
        )
        connection.execute(
            "INSERT INTO revision_members VALUES (1, 'historic-service', 'historic-version')"
        )
        connection.execute(
            "INSERT INTO revision_files VALUES (1, 'services/historic.yaml', "
            "'historic-service', 'historic-version', ?, ?)",
            (hashlib.sha256(b"historic: yaml\n").hexdigest(), b"historic: yaml\n"),
        )
        connection.execute(
            "INSERT INTO revision_manifests VALUES (1, ?, 14, 1)",
            (hashlib.sha256(b"manifest").hexdigest(),),
        )
        connection.execute(
            "INSERT INTO config_references VALUES ('historic-version', 'historic-version', 'self')"
        )
        connection.commit()
    return refs


def _v2_legacy_definition(spec) -> tuple[str, str, str, str]:
    """Compute the pre-recovery definition identity of one Service schema."""
    fields = deepcopy(spec.fields)
    header = deepcopy(spec.header)
    fields["properties"]["security"]["properties"].pop("recovery")
    header["security"]["properties"].pop("recovery")
    fields_json = _canonical(fields)
    header_json = _canonical(header)
    digest = hashlib.sha256((fields_json + "\x00" + header_json).encode()).hexdigest()
    identity = {"config_type": "service", "version": spec.schema_version, "fields": fields}
    ref = f"service:{spec.schema_version}:{semantic_hash(identity)[:16]}"
    return ref, fields_json, header_json, digest


def test_fresh_database_walks_v1_v2_v3_with_consistent_meta(tmp_path: Path) -> None:
    """全新库 v0→v1→v2→v3：db_meta / schema_migrations / user_version 三方一致。"""
    path = tmp_path / "configuration.sqlite3"
    repository = SQLiteRepository(path, application_version="0.1.0")
    repository.initialize()
    repository.close()
    with sqlite3.connect(path) as connection:
        state = _meta_state(connection)
        assert state["user_version"] == SCHEMA_VERSION
        assert state["db_meta"] is not None
        assert state["db_meta"][1:3] == (SCHEMA_VERSION, MIGRATION_ID)
        assert [(row[0], row[1], row[2]) for row in state["migrations"]] == [
            ("initial_configuration_repository", 0, 1),
            ("full_directory_snapshot_v2", 1, 2),
            (MIGRATION_ID, 2, 3),
        ]
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert connection.execute("PRAGMA foreign_key_check").fetchone() is None


def test_v2_history_survives_migration_unchanged(tmp_path: Path) -> None:
    """迁移前后：schema_ref/配置版本/revision/YAML/活动选择/引用逐行不变。"""
    path = tmp_path / "configuration.sqlite3"
    refs = _seed_published_history(path)
    with sqlite3.connect(path) as connection:
        before = {table: _dump_tables(connection, table) for table in _DATA_TABLES}
        before_state = _meta_state(connection)
    assert before_state["user_version"] == 2

    repository = SQLiteRepository(path, application_version="0.1.0")
    repository.initialize()
    repository.close()

    with sqlite3.connect(path) as connection:
        after = {table: _dump_tables(connection, table) for table in _DATA_TABLES}
        state = _meta_state(connection)
        assert state["user_version"] == SCHEMA_VERSION
        assert state["db_meta"][1:3] == (SCHEMA_VERSION, MIGRATION_ID)
        assert [row[2] for row in state["migrations"]] == [1, 2, 3]
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert connection.execute("PRAGMA foreign_key_check").fetchone() is None
        # 身份与历史内容零变化（config_schemas 仅定义体更新，键不变）。
        for table in (
            "config_documents",
            "config_versions",
            "revisions",
            "revision_members",
            "revision_files",
            "revision_manifests",
            "config_references",
            "version_events",
        ):
            assert after[table] == before[table], table
        assert [row[0] for row in after["config_schemas"]] == [
            row[0] for row in before["config_schemas"]
        ]
        # 定义体合法更新；身份三元组与注册时刻保持不变。
        assert [(row[1], row[2], row[6]) for row in after["config_schemas"]] == [
            (row[1], row[2], row[6]) for row in before["config_schemas"]
        ]
        # 历史 schema_ref、YAML 字节与活动选择保持原样。
        assert refs[3] in {row[0] for row in after["config_schemas"]}
        version_row = next(row for row in after["config_versions"] if row[0] == "historic-version")
        assert version_row[2] == refs[3]
        assert version_row[4] == "f" * 64
        file_row = next(
            row for row in after["revision_files"] if row[1] == "services/historic.yaml"
        )
        assert file_row[5] == b"historic: yaml\n"
        assert ("historic-service", "historic-version") in {
            (row[1], row[2]) for row in after["revision_members"]
        }
        # 迁移后的定义体必须已容纳 recovery，且历史键不变。
        migrated = connection.execute(
            "SELECT schema_json FROM config_schemas WHERE schema_ref = ?", (refs[3],)
        ).fetchone()[0]
        assert "recovery" in migrated


def test_backup_is_complete_and_restorable(tmp_path: Path) -> None:
    """升级前备份完整、可恢复：恢复副本可再次初始化并保持历史。"""
    path = tmp_path / "configuration.sqlite3"
    _seed_published_history(path)
    with sqlite3.connect(path) as connection:
        before = {table: _dump_tables(connection, table) for table in _DATA_TABLES}
    repository = SQLiteRepository(path, application_version="0.1.0")
    repository.initialize()
    repository.close()
    with sqlite3.connect(path) as connection:
        migrated = {table: _dump_tables(connection, table) for table in _DATA_TABLES}
    backups = list(tmp_path.glob("configuration.sqlite3.before-service-schema-v3.*.sqlite3"))
    assert len(backups) == 1
    with sqlite3.connect(backups[0]) as snapshot:
        assert {table: _dump_tables(snapshot, table) for table in _DATA_TABLES} == before
        assert snapshot.execute("PRAGMA foreign_key_check").fetchone() is None
        assert snapshot.execute("PRAGMA user_version").fetchone()[0] == 2
        assert snapshot.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert tuple(snapshot.execute("SELECT * FROM revisions").fetchall()) == (
            (1, None, "publisher", "seed-rev", "2026-01-01T00:00:00+00:00"),
        )
        rows = snapshot.execute("SELECT yaml_bytes FROM revision_files").fetchall()
        assert rows[0][0] == b"historic: yaml\n"
    restored = tmp_path / "restored.sqlite3"
    shutil.copyfile(backups[0], restored)
    revived = SQLiteRepository(restored, application_version="0.1.0")
    revived.initialize()
    revived.close()
    with sqlite3.connect(restored) as connection:
        # 恢复副本重新迁移会记录新的迁移时间，业务历史与定义体必须完全一致。
        for table in _DATA_TABLES:
            if table not in {"db_meta", "schema_migrations"}:
                assert _dump_tables(connection, table) == migrated[table], table
        state = _meta_state(connection)
        assert state["user_version"] == SCHEMA_VERSION
        assert [row[2] for row in state["migrations"]] == [1, 2, 3]
        assert tuple(connection.execute("SELECT * FROM revisions").fetchall()) == (
            (1, None, "publisher", "seed-rev", "2026-01-01T00:00:00+00:00"),
        )


def test_tampered_legacy_definition_rolls_back_every_table(tmp_path: Path) -> None:
    """旧定义被篡改：拒绝迁移、事务完整回滚、无部分写入。"""
    path = tmp_path / "configuration.sqlite3"
    _legacy_service_schemas(path, invalid=True)
    with sqlite3.connect(path) as connection:
        before = {table: _dump_tables(connection, table) for table in _DATA_TABLES}
        before_state = _meta_state(connection)
    repository = SQLiteRepository(path, application_version="0.1.0")
    with pytest.raises(RuntimeError, match="approved legacy"):
        repository.initialize()
    repository.close()
    with sqlite3.connect(path) as connection:
        after = {table: _dump_tables(connection, table) for table in _DATA_TABLES}
        state = _meta_state(connection)
        assert state == before_state
        for table in _DATA_TABLES:
            assert after[table] == before[table], table
        assert connection.execute("PRAGMA foreign_key_check").fetchone() is None


def test_immutable_trigger_matrix_is_restored_after_migration(tmp_path: Path) -> None:
    """迁移后不可变触发器矩阵整体恢复：全表触发器在位，有行表实测拒绝写。"""
    path = tmp_path / "configuration.sqlite3"
    _seed_published_history(path)
    repository = SQLiteRepository(path, application_version="0.1.0")
    repository.initialize()
    repository.close()
    with sqlite3.connect(path) as connection:
        connection.execute("PRAGMA foreign_keys=ON")
        for table in IMMUTABLE_TABLES:
            for operation in ("UPDATE", "DELETE"):
                name = f"immutable_{table}_{operation.lower()}"
                row = connection.execute(
                    "SELECT sql FROM sqlite_master WHERE type = 'trigger' AND name = ?",
                    (name,),
                ).fetchone()
                assert row is not None, name
                assert row[0].startswith(f"CREATE TRIGGER {name} "), name
                assert "RAISE(ABORT, 'immutable configuration record')" in row[0], name
        # 有行的受保护表：触发器实际拒绝 UPDATE/DELETE。
        for table in (
            "schema_migrations",
            "config_schemas",
            "config_documents",
            "config_versions",
            "revisions",
            "revision_members",
            "config_references",
            "revision_files",
            "revision_manifests",
        ):
            assert connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] > 0, table
            columns = [
                row[1] for row in connection.execute(f"PRAGMA table_info({table})").fetchall()
            ]
            probe = columns[0]
            with pytest.raises(sqlite3.IntegrityError, match="immutable"):
                connection.execute(f"UPDATE {table} SET {probe} = {probe}")
            connection.rollback()
            with pytest.raises(sqlite3.IntegrityError, match="immutable"):
                connection.execute(f"DELETE FROM {table}")
            connection.rollback()


def test_non_service_schema_registration_is_unchanged_by_migration(tmp_path: Path) -> None:
    """非 Service Schema 注册语义迁移前后一致：幂等复用、异义冲突。"""
    path = tmp_path / "configuration.sqlite3"
    repository = SQLiteRepository(path, application_version="0.1.0")
    repository.initialize()
    try:
        site = next(spec for spec in iter_schemas() if spec.config_type == "site")
        identity = {"config_type": "site", "version": site.schema_version, "fields": site.fields}
        ref = f"site:{site.schema_version}:{semantic_hash(identity)[:16]}"
        first = repository.register_schema(
            schema_ref=ref,
            config_type="site",
            document_schema_version=site.schema_version,
            schema_definition=site.fields,
            header_definition=site.header,
        )
        assert first == ref
        again = repository.register_schema(
            schema_ref=ref,
            config_type="site",
            document_schema_version=site.schema_version,
            schema_definition=site.fields,
            header_definition=site.header,
        )
        assert again == ref
        changed = deepcopy(site.fields)
        changed["name"] = {"type": "string"}
        with pytest.raises(RepositoryConflictError):
            repository.register_schema(
                schema_ref=ref,
                config_type="site",
                document_schema_version=site.schema_version,
                schema_definition=changed,
                header_definition=site.header,
            )
    finally:
        repository.close()


def test_migration_restart_is_idempotent_without_extra_backups(tmp_path: Path) -> None:
    """重复重启幂等：迁移记录唯一、无多余备份、定义体稳定。"""
    path = tmp_path / "configuration.sqlite3"
    _seed_published_history(path)
    repository = SQLiteRepository(path, application_version="0.1.0")
    repository.initialize()
    repository.close()
    with sqlite3.connect(path) as connection:
        first_schemas = _dump_tables(connection, "config_schemas")
        first_meta = _meta_state(connection)
    restarted = SQLiteRepository(path, application_version="0.1.0")
    restarted.initialize()
    restarted.close()
    with sqlite3.connect(path) as connection:
        assert _dump_tables(connection, "config_schemas") == first_schemas
        assert _meta_state(connection) == first_meta
        assert (
            connection.execute(
                "SELECT COUNT(*) FROM schema_migrations WHERE to_version = 3"
            ).fetchone()[0]
            == 1
        )
    assert len(list(tmp_path.glob("configuration.sqlite3.before-service-schema-v3.*.sqlite3"))) == 1


def _service_with_recovery() -> DocumentInput:
    """schema_version=3 的 Service 文档，携带运行时契约的 security.recovery。"""
    item = document_input("service", "commander-migration", "1.0.0")
    payload = yaml.safe_load(item.yaml_bytes)
    payload["schema_version"] = 3
    payload["security"] = {
        "callers": [
            {"caller_id": "ems", "token_env": "WIND_HUB_EMS_TOKEN", "permissions": ["control"]}
        ],
        "recovery": {
            "url": "https://control-fencing.example.invalid:8443/verify-and-fence",
            "instance_id": "commander-site-a-instance-1",
            "ca_cert": "/etc/wind-hub/certs/fencing-authority-ca.pem",
            "client_cert": "/etc/wind-hub/certs/commander.pem",
            "client_key": "/etc/wind-hub/certs/commander.key",
            "timeout_seconds": 5.0,
        },
    }
    return DocumentInput(
        identity=item.identity,
        file_name=item.file_name,
        yaml_bytes=yaml.safe_dump(payload, allow_unicode=True, sort_keys=False).encode(),
        relative_path=item.relative_path,
    )


def test_security_recovery_publishes_and_reads_back(app: ConfigurationApplication) -> None:
    """security.recovery 可正式发布并读取：完整形状经校验入库、逐字节还原。"""
    item = _service_with_recovery()
    revision, versions = publish_documents(
        app, (item,), expected_revision=0, request_id="recovery-publish"
    )
    assert revision > 0
    assert len(versions) == 1
    version_id = app.repository.resolve_version(item.identity, "1.0.0")
    restored = app.get_config(item.identity, version_id=version_id)
    assert restored.yaml_bytes == item.yaml_bytes
    parsed = yaml.safe_load(restored.yaml_bytes)
    assert parsed["security"]["recovery"]["instance_id"] == "commander-site-a-instance-1"
    assert parsed["security"]["recovery"]["url"].startswith("https://")
    assert parsed["security"]["recovery"]["timeout_seconds"] == 5.0
