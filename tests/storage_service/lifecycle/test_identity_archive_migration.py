"""P1-B 集中验收：Storage 身份归档离线迁移与运行时围栏（任务 §4/§7）。

真实 SQLite 活动账本 + 独立文件系统归档卷（bind-mount 于元数据目录下，
st_dev 严格不同），逐项裁决：离线锁、批次先归档后删除的崩溃一致性、
写失败不删、重启幂等、旧 ID 重放/异值冲突、归档缺失损坏替换硬链接
fail-closed、运行中换卷拒绝确认、双卷水位背压、application_id 标记、
实例备份携带归档、Blocked/UNKNOWN 责任保留，并实测迁移吞吐与查询延迟。

归档卷需要可挂载命名空间（unshare -rm 下执行）；无法挂载时按 NOT_RUN
跳过，不以同一文件系统冒充独立卷。
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import subprocess
import time
from contextlib import closing
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from storage_service.infrastructure.adapters.outbound.metadata_store import (
    IdentityCapacityUnavailableError,
    MetadataStore,
)
from storage_service.infrastructure.identity_archive import (
    ARCHIVE_APPLICATION_ID,
    IdentityArchiveError,
    archive_file,
    archived_state,
    migrate_identity_archive,
    open_archive,
)
from storage_service.infrastructure.instance_ledger_backup import (
    InstanceLedgerBackupError,
    backup_instance_ledger,
    verify_instance_ledger,
)
from tests.storage_service.lifecycle.conftest import copy_restricted

pytestmark = [pytest.mark.module, pytest.mark.functional, pytest.mark.safety]

_TOPIC = "windhub-history"


def _record(label: str) -> str:
    return "rec_" + hashlib.sha256(label.encode("utf-8")).hexdigest()


def _identity(
    label: str, *, partition: int = 0, offset: int = 0
) -> tuple[str, bytes, str, int, int]:
    return (_record(label), f"payload-{label}".encode(), _TOPIC, partition, offset)


def _seed(store: MetadataStore, labels: list[str]) -> None:
    batch = [_identity(label, offset=index) for index, label in enumerate(labels)]
    assert store.reserve_kafka_records(batch) is None


def _fresh_store(volume: dict[str, Any], *, name: str | None = None) -> tuple[Path, MetadataStore]:
    path = volume["meta_root"] / f"{name or uuid4().hex[:8]}.sqlite3"
    store = MetadataStore(path)
    store.open()
    return path, store


def _archive_rows(path: Path) -> list[tuple[str, str, str, int, int]]:
    with closing(open_archive(archive_file(path))) as db:
        return [
            (str(a), str(b), str(c), int(d), int(e))
            for a, b, c, d, e in db.execute(
                "SELECT record_id,payload_sha256,first_topic,first_partition,first_offset"
                " FROM kafka_record_identities ORDER BY record_id"
            )
        ]


# ---------------------------------------------------------------------------
# 1/13：原始 v3 零回归、application_id/user_version 契约
# ---------------------------------------------------------------------------


def test_unbound_store_never_creates_archive_and_keeps_v3(volume: dict[str, Any]) -> None:
    """未迁移的 v3 账本零回归：不建归档、不置标记、reserve 原语义（§4.1/§4.13）。"""
    path, store = _fresh_store(volume)
    try:
        _seed(store, [f"u-{index}" for index in range(3)])
    finally:
        store.close()
    assert not archive_file(path).exists()
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (3,)
        assert int(db.execute("PRAGMA application_id").fetchone()[0]) == 0
        assert db.execute("SELECT count(*) FROM kafka_record_identities").fetchone() == (3,)
    # 同内容重放幂等、异值冲突维持原语义。
    with MetadataStore(path) as store:
        assert store.reserve_kafka_records([_identity("u-0", offset=0)]) is None
        assert store.reserve_kafka_records([(_record("u-0"), b"different", _TOPIC, 0, 0)]) == 0


def test_migration_keeps_user_version_and_marks_application_id(volume: dict[str, Any]) -> None:
    """迁移后主库 user_version=3 不变、application_id 标记可靠；归档库 user_version=1（§4.13）。"""
    path, store = _fresh_store(volume)
    store.close()
    _seed_labels = [f"m-{index}" for index in range(5)]
    with MetadataStore(path) as store:
        _seed(store, _seed_labels)
    moved = migrate_identity_archive(path, batch_size=2)
    assert moved == 5
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (3,)
        assert int(db.execute("PRAGMA application_id").fetchone()[0]) == ARCHIVE_APPLICATION_ID
        assert db.execute("SELECT count(*) FROM kafka_record_identities").fetchone() == (0,)
    with closing(open_archive(archive_file(path))) as archive:
        assert archive.execute("PRAGMA user_version").fetchone() == (1,)
        assert archive.execute("SELECT count(*) FROM kafka_record_identities").fetchone() == (5,)


# ---------------------------------------------------------------------------
# 2：Storage 活动时拒绝离线迁移
# ---------------------------------------------------------------------------


def test_migration_refuses_while_storage_holds_the_lock(volume: dict[str, Any]) -> None:
    """活动独占锁下迁移必须拒绝（§4.2）。"""
    path, store = _fresh_store(volume)
    try:
        _seed(store, ["lock-0"])
        with pytest.raises(IdentityArchiveError, match="Storage must be stopped"):
            migrate_identity_archive(path)
    finally:
        store.close()


# ---------------------------------------------------------------------------
# 3/4/13：迁移完整性、批次顺序（先归档后删除）
# ---------------------------------------------------------------------------


def test_migration_preserves_count_hash_and_first_origin(volume: dict[str, Any]) -> None:
    """迁移前后身份数量、payload Hash 与首次来源（topic/partition/offset）逐条一致（§4.3）。"""
    path, store = _fresh_store(volume)
    seeded = [_identity(f"p-{index}", partition=index % 3, offset=index) for index in range(37)]
    assert store.reserve_kafka_records(seeded) is None
    store.close()
    expected = {
        (record_id, hashlib.sha256(payload).hexdigest(), _TOPIC, partition, offset)
        for record_id, payload, topic, partition, offset in seeded
    }
    moved = migrate_identity_archive(path, batch_size=7)
    assert moved == 37
    rows = _archive_rows(path)
    assert len(rows) == 37
    assert set(rows) == expected
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT count(*) FROM kafka_record_identities").fetchone() == (0,)


def test_each_batch_is_durably_archived_before_active_deletion(
    volume: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """批次顺序：归档 COMMIT 先于活动 DELETE；删除失败时两处共存且一致（§4.4）。"""
    path, store = _fresh_store(volume)
    _seed(store, [f"o-{index}" for index in range(4)])
    store.close()
    calls: list[str] = []
    real_connect = sqlite3.connect

    class _Spy:
        def __init__(self, real: sqlite3.Connection) -> None:
            self._real = real

        def executemany(self, sql: str, seq: Any) -> Any:
            if "DELETE" in sql:
                calls.append("main-delete")
                raise sqlite3.OperationalError("injected deletion failure")
            calls.append("other")
            return self._real.executemany(sql, seq)

        def __getattr__(self, name: str) -> Any:
            return getattr(self._real, name)

    def spy_connect(*args: Any, **kwargs: Any) -> Any:
        return _Spy(real_connect(*args, **kwargs))

    monkeypatch.setattr(sqlite3, "connect", spy_connect)
    with pytest.raises(sqlite3.OperationalError, match="injected deletion failure"):
        migrate_identity_archive(path, batch_size=2)
    monkeypatch.undo()
    assert calls and calls[0] == "main-delete", "活动删除必须晚于归档提交"
    # 归档已持久提交 2 条；活动 4 条全在（删除被拒），零丢失。
    assert len(_archive_rows(path)) == 2
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT count(*) FROM kafka_record_identities").fetchone() == (4,)
    # 删除恢复后再次迁移：幂等续迁，不产生重复/冲突。
    assert migrate_identity_archive(path, batch_size=3) == 4
    rows = _archive_rows(path)
    assert len(rows) == 4
    assert len({row[0] for row in rows}) == 4
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT count(*) FROM kafka_record_identities").fetchone() == (0,)


# ---------------------------------------------------------------------------
# 5：归档写入失败不删除活动身份
# ---------------------------------------------------------------------------


def test_archive_write_failure_never_deletes_active_identities(
    volume: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """归档侧写失败时活动身份必须原样保留（§4.5）。"""
    path, store = _fresh_store(volume)
    _seed(store, [f"w-{index}" for index in range(6)])
    store.close()
    real_connect = sqlite3.connect

    class _FailInsert:
        def __init__(self, real: sqlite3.Connection) -> None:
            self._real = real

        def execute(self, sql: str, *args: Any) -> Any:
            if "INSERT INTO kafka_record_identities" in sql:
                raise sqlite3.OperationalError("injected archive write failure")
            return self._real.execute(sql, *args)

        def __getattr__(self, name: str) -> Any:
            return getattr(self._real, name)

    def failing_connect(*args: Any, **kwargs: Any) -> Any:
        return _FailInsert(real_connect(*args, **kwargs))

    monkeypatch.setattr(sqlite3, "connect", failing_connect)
    with pytest.raises(sqlite3.OperationalError, match="injected archive write failure"):
        migrate_identity_archive(path, batch_size=2)
    monkeypatch.undo()
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT count(*) FROM kafka_record_identities").fetchone() == (6,)
    assert migrate_identity_archive(path, batch_size=4) == 6
    assert len(_archive_rows(path)) == 6


# ---------------------------------------------------------------------------
# 6/7：真实进程中断（归档提交后、删除前/删除中断）可安全继续
# ---------------------------------------------------------------------------


def test_real_process_crash_between_archive_commit_and_deletion_is_safe(
    volume: dict[str, Any],
) -> None:
    """kill -9 真实中断迁移后：每条身份在主库或归档至少一处、内容一致、续迁幂等（§4.6/§4.7）。"""
    path, store = _fresh_store(volume)
    labels = [f"c-{index:04d}" for index in range(2000)]
    _seed(store, labels)
    store.close()
    code = (
        "import sys\n"
        "sys.path.insert(0, " + repr("src") + ")\n"
        "from pathlib import Path\n"
        "from storage_service.infrastructure.identity_archive import migrate_identity_archive\n"
        "migrate_identity_archive(Path(" + repr(str(path)) + "), batch_size=100)\n"
    )
    process = subprocess.Popen(
        [os.environ.get("PYTHON", "python3"), "-c", code],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    # 等迁移真正产生部分进度（归档已有行）再杀，命中中断窗口。
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        try:
            if _archive_rows(path):
                break
        except (IdentityArchiveError, OSError):
            pass
        if process.poll() is not None:
            break
        time.sleep(0.01)
    process.kill()
    process.wait(timeout=30)

    with closing(sqlite3.connect(path)) as db:
        active = {
            str(row[0]): (str(row[1]), str(row[2]), int(row[3]), int(row[4]))
            for row in db.execute(
                "SELECT record_id,payload_sha256,first_topic,first_partition,first_offset"
                " FROM kafka_record_identities"
            )
        }
    try:
        archived = {
            record_id: (digest, topic, partition, offset)
            for record_id, digest, topic, partition, offset in _archive_rows(path)
        }
    except (IdentityArchiveError, OSError):
        archived = {}
    expected = {
        _record(label): (
            hashlib.sha256(f"payload-{label}".encode()).hexdigest(),
            _TOPIC,
            0,
            index,
        )
        for index, label in enumerate(labels)
    }
    # 中断不变量：无一条身份丢失或被改写（在主库或归档，或两者，内容恒等）。
    for record_id, content in expected.items():
        sources = [copy[record_id] for copy in (active, archived) if record_id in copy]
        assert sources, f"identity lost during interrupted migration: {record_id}"
        assert all(item == content for item in sources), f"identity mutated: {record_id}"
    # 续迁幂等：全部收敛到归档，主库清空，无重复。
    assert migrate_identity_archive(path, batch_size=333) + len(archived) >= len(labels)
    rows = _archive_rows(path)
    assert len(rows) == len(labels)
    assert len({row[0] for row in rows}) == len(labels)
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT count(*) FROM kafka_record_identities").fetchone() == (0,)


# ---------------------------------------------------------------------------
# 8/9：迁移后旧 ID 重放幂等、异值重发拒绝（含围栏责任）
# ---------------------------------------------------------------------------


def test_replay_and_conflict_semantics_survive_migration(volume: dict[str, Any]) -> None:
    """迁移后旧 ID 同内容重放幂等；异值重发拒绝且保留阻断证据（§4.8/§4.9）。"""
    path, store = _fresh_store(volume)
    _seed(store, ["r-0", "r-1", "r-2"])
    store.close()
    migrate_identity_archive(path)
    with MetadataStore(path) as store:
        # 同内容重放：幂等受理，无冲突。
        assert store.reserve_kafka_records([_identity("r-1", offset=1)]) is None
        # 异值重发：拒绝（返回首个冲突位置），且不得写入任何新身份。
        conflict = store.reserve_kafka_records(
            [(_record("r-2"), b"tampered-content", _TOPIC, 0, 99)]
        )
        assert conflict == 0
        # 分区围栏责任：冲突后 Poison 证据保留可查。
        store.block_partition(_TOPIC, 5, 7, "REPLAY_IDENTITY_CONFLICT", b"tampered-content")
        blocked = store.get_blocked_partition(_TOPIC, 5)
        assert blocked is not None and blocked[0] == 7
    rows = _archive_rows(path)
    assert len(rows) == 3
    assert {row[1] for row in rows} == {
        hashlib.sha256(f"payload-r-{index}".encode()).hexdigest() for index in range(3)
    }


# ---------------------------------------------------------------------------
# 10：归档缺失/损坏/符号链接/硬链接/替换/错误挂载 fail-closed
# ---------------------------------------------------------------------------


def _bound_setup(volume: dict[str, Any]) -> Path:
    path, store = _fresh_store(volume)
    _seed(store, ["f-0", "f-1"])
    store.close()
    migrate_identity_archive(path)
    return path


def test_missing_archive_is_fatal_once_marked(volume: dict[str, Any]) -> None:
    """标记后归档缺失必须 fail-closed，禁止静默转回普通模式（§4.10/§7）。"""
    path = _bound_setup(volume)
    archive_file(path).unlink()
    with (
        closing(sqlite3.connect(path)) as db,
        pytest.raises(IdentityArchiveError, match="missing"),
    ):
        archived_state(db, path)
    with pytest.raises(IdentityArchiveError, match="missing"), MetadataStore(path):
        pass
    # 删除标记前的 stray 归档文件同样拒绝（未绑定+归档存在=需离线对账）。
    path2, store2 = _fresh_store(volume)
    store2.close()
    stray = archive_file(path2)
    stray.parent.mkdir(mode=0o700, exist_ok=True)
    stray.write_bytes(b"")
    with (
        closing(sqlite3.connect(path2)) as db,
        pytest.raises(IdentityArchiveError, match="reconciliation"),
    ):
        archived_state(db, path2)


def test_corrupt_symlink_and_hardlinked_archive_fail_closed(volume: dict[str, Any]) -> None:
    """损坏、符号链接、硬链接归档一律拒绝（§4.10）。"""
    path = _bound_setup(volume)
    target = archive_file(path)
    # 损坏
    data = target.read_bytes()
    target.write_bytes(data[: len(data) // 2])
    with pytest.raises(IdentityArchiveError), MetadataStore(path):
        pass
    target.write_bytes(data)
    with MetadataStore(path):
        pass
    # 硬链接：打开即拒（专属卷围栏）。
    hard = target.parent / "linked.sqlite3"
    os.link(target, hard)
    with (
        pytest.raises(IdentityArchiveError, match="dedicated protected volume"),
        MetadataStore(path),
    ):
        pass
    hard.unlink()
    # 符号链接替换
    real = target.parent / "moved.sqlite3"
    os.rename(target, real)
    target.symlink_to(real)
    with pytest.raises(IdentityArchiveError), MetadataStore(path):
        pass
    target.unlink()
    os.rename(real, target)
    with MetadataStore(path):
        pass


def test_replaced_or_unmounted_archive_volume_blocks_reservations(volume: dict[str, Any]) -> None:
    """运行中替换归档卷/文件：后续身份预约必须 fail-closed（§4.11/§7）。"""
    path = _bound_setup(volume)
    with MetadataStore(path) as store:
        # 换文件（新 inode）＝卷被替换。
        target = archive_file(path)
        data = target.read_bytes()
        target.unlink()
        replacement = target.parent / "replacement.sqlite3"
        replacement.write_bytes(data)
        os.chmod(replacement, 0o600)
        os.rename(replacement, target)
        with pytest.raises(IdentityArchiveError, match="replaced|disappeared"):
            store.reserve_kafka_records([_identity("r-x", offset=1)])
    # 恢复同内容文件后重新打开：合法地重新钉住新代际（内容完好），
    # 但旧会话必须始终拒绝——上面的 reserve 断言已覆盖。
    with MetadataStore(path) as reopened:
        assert reopened.reserve_kafka_records([_identity("f-y", offset=3)]) is None


# ---------------------------------------------------------------------------
# 12：双卷水位背压
# ---------------------------------------------------------------------------


def test_both_volumes_enforce_their_own_safety_watermarks(
    volume: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """归档卷容量触顶拒绝写入；主库页预算独立维持（§4.12）。"""
    path = _bound_setup(volume)
    real_statvfs = os.statvfs

    def starving_statvfs(target: str) -> os.statvfs_result:
        result = real_statvfs(target)
        if str(target).startswith(str(volume["meta_root"])):
            # 归档卷（挂载点）水位耗尽。
            return os.statvfs_result(
                (result[0], result[1], 1, 0, 0, 0, result[6], result[7], 0, result[9])
            )
        return result

    monkeypatch.setattr(os, "statvfs", starving_statvfs)
    with MetadataStore(path) as store, pytest.raises(IdentityCapacityUnavailableError):
        store.reserve_kafka_records([_identity("cap-x", offset=1)])


# ---------------------------------------------------------------------------
# 14：实例备份同时携带主库与归档
# ---------------------------------------------------------------------------


def test_instance_backup_closes_over_main_ledger_and_archive(volume: dict[str, Any]) -> None:
    """备份/校验/恢复必须携带归档，遗漏或篡改拒绝；未迁移工件保持旧格式（§4.14）。"""
    path = _bound_setup(volume)
    root = volume["meta_root"] / "artifact-root"
    root.mkdir()
    artifact = root / "artifact"
    digest = backup_instance_ledger(path, artifact)
    assert len(digest) == 64
    names = {item.name for item in artifact.iterdir()}
    assert "identity_archive.sqlite3" in names
    assert verify_instance_ledger(artifact) == digest
    manifest = json.loads((artifact / "instance_ledger_manifest.json").read_text())
    assert manifest["identity_archive"]["rows"] == 2

    # 恢复回路：主库+归档同时还原后围栏语义延续。
    restored_root = volume["meta_root"] / "restored"
    restored_root.mkdir()
    volume["provision"](restored_root)
    restored_db = restored_root / "metadata.sqlite3"
    os.replace(artifact / "instance_ledger.sqlite3", restored_db)
    copy_restricted(
        artifact / "identity_archive.sqlite3",
        restored_root / "identity_archive" / "records.sqlite3",
    )
    with MetadataStore(restored_db) as store:
        assert store.reserve_kafka_records([_identity("f-0", offset=0)]) is None
        assert store.reserve_kafka_records([(_record("f-0"), b"evil", _TOPIC, 0, 0)]) == 0

    # 篡改/遗漏一律拒绝。
    artifact2 = root / "artifact-2"
    backup_instance_ledger(path, artifact2)
    with (artifact2 / "identity_archive.sqlite3").open("r+b") as stream:
        stream.write(b"X")
    with pytest.raises(InstanceLedgerBackupError):
        verify_instance_ledger(artifact2)
    artifact3 = root / "artifact-3"
    backup_instance_ledger(path, artifact3)
    (artifact3 / "identity_archive.sqlite3").unlink()
    with pytest.raises(InstanceLedgerBackupError, match="archive"):
        verify_instance_ledger(artifact3)


def test_unbound_backup_keeps_the_legacy_two_file_format(volume: dict[str, Any]) -> None:
    """未迁移账本的备份仍是旧双文件格式（§4.1/§4.14 零回归）。"""
    path, store = _fresh_store(volume)
    _seed(store, ["legacy-0"])
    store.close()
    root = volume["meta_root"] / "legacy-root"
    root.mkdir()
    artifact = root / "artifact"
    backup_instance_ledger(path, artifact)
    assert {item.name for item in artifact.iterdir()} == {
        "instance_ledger.sqlite3",
        "instance_ledger_manifest.json",
    }
    assert verify_instance_ledger(artifact)


# ---------------------------------------------------------------------------
# 15：Blocked / UNKNOWN 责任不丢失
# ---------------------------------------------------------------------------


def test_blocked_and_unconfirmed_responsibilities_survive_migration(
    volume: dict[str, Any],
) -> None:
    """迁移只搬身份；Blocked/Retry/未确认登记责任原样保留（§4.15）。"""
    path, store = _fresh_store(volume)
    _seed(store, ["b-0", "b-1"])
    store.block_partition(_TOPIC, 2, 4, "RETRYABLE_SCHEMA_CONFLICT", b"retryable")
    store.block_partition(_TOPIC, 0, 9, "TDENGINE_SCHEMA_CONFLICT", b"poison")
    assert store.request_partition_retry(
        request_id="retry-1", topic=_TOPIC, partition=2, expected_offset=4
    )
    connection = store._db()
    connection.execute(
        "INSERT INTO storage_objects VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (
            "obj-1",
            "f" * 64,
            "{}",
            "s" * 64,
            "h" * 64,
            "farm_db",
            "stable",
            "table",
            "c" * 64,
            "2026-12-09T00:00:00Z",
            "CREATING",
        ),
    )
    store.close()
    migrate_identity_archive(path)
    root = volume["meta_root"] / "blocked-root"
    root.mkdir()
    artifact = root / "artifact"
    backup_instance_ledger(path, artifact)
    manifest = json.loads((artifact / "instance_ledger_manifest.json").read_text())
    assert manifest["row_counts"]["blocked_partitions"] == 1
    assert manifest["row_counts"]["retry_requests"] == 1
    assert manifest["row_counts"]["storage_objects"] == 1
    assert manifest["identity_archive"]["rows"] == 2
    restored_root = volume["meta_root"] / "blocked-restored"
    restored_root.mkdir()
    volume["provision"](restored_root)
    restored_db = restored_root / "metadata.sqlite3"
    os.replace(artifact / "instance_ledger.sqlite3", restored_db)
    copy_restricted(
        artifact / "identity_archive.sqlite3",
        restored_root / "identity_archive" / "records.sqlite3",
    )
    with MetadataStore(restored_db) as store:
        assert store.get_blocked_partition(_TOPIC, 0) is not None
        state = store._db().execute("SELECT state FROM storage_objects").fetchone()[0]
        assert state == "CREATING"


# ---------------------------------------------------------------------------
# 实测：迁移吞吐、两卷占用、身份查询延迟
# ---------------------------------------------------------------------------


def test_migration_measurements(volume: dict[str, Any], capsys: pytest.CaptureFixture[str]) -> None:
    """实测迁移吞吐/归档查询延迟/两卷占用，数字入档不作 PASS 判据（§4 实测要求）。"""
    path, store = _fresh_store(volume)
    labels = [f"perf-{index:06d}" for index in range(20_000)]
    seed_started = time.monotonic()
    for start in range(0, len(labels), 1000):
        _seed(store, labels[start : start + 1000])
    seed_seconds = time.monotonic() - seed_started
    store.close()
    active_bytes = path.stat().st_size
    started = time.monotonic()
    moved = migrate_identity_archive(path, batch_size=2000)
    migration_seconds = time.monotonic() - started
    assert moved == len(labels)
    archive_path = archive_file(path)
    archive_bytes = archive_path.stat().st_size
    with closing(open_archive(archive_path)) as archive:
        probe_started = time.monotonic()
        for label in labels[::2000]:
            row = archive.execute(
                "SELECT payload_sha256 FROM kafka_record_identities WHERE record_id=?",
                (_record(label),),
            ).fetchone()
            assert row is not None
        probe_seconds = time.monotonic() - probe_started
    measurements = {
        "active_rows_seeded": len(labels),
        "seed_seconds": round(seed_seconds, 3),
        "migration_seconds": round(migration_seconds, 3),
        "migration_rows_per_second": round(len(labels) / migration_seconds, 1),
        "active_bytes_before": active_bytes,
        "archive_bytes_after": archive_bytes,
        "archive_lookup_probes": len(labels[::2000]),
        "archive_lookup_seconds": round(probe_seconds, 4),
    }
    with capsys.disabled():
        print("\nIDENTITY_ARCHIVE_MEASUREMENTS=" + json.dumps(measurements, sort_keys=True))


# ---------------------------------------------------------------------------
# 本轮新增围栏（任务 §7）：journal_mode 契约与提交后 inode 复核
# ---------------------------------------------------------------------------


def test_archive_journal_mode_contract_is_enforced(volume: dict[str, Any]) -> None:
    """WAL 模式归档必须被拒：只接受自包含 DELETE 回滚日志（§7）。"""
    path = _bound_setup(volume)
    target = archive_file(path)
    data = target.read_bytes()
    # 把归档库改造成 WAL 模式后重新打开。
    with closing(sqlite3.connect(target)) as db:
        db.execute("PRAGMA journal_mode=WAL")
    with closing(sqlite3.connect(target)) as probe:
        assert probe.execute("PRAGMA journal_mode").fetchone() == ("wal",)
    with (
        pytest.raises(IdentityArchiveError, match="DELETE journal mode|self-contained"),
        MetadataStore(path),
    ):
        pass
    target.write_bytes(data)
    with MetadataStore(path):
        pass


def test_post_commit_archive_identity_change_is_rejected(
    volume: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """预约提交后归档 inode 变化必须拒绝，不得 ACK（§7：提交后复核）。"""
    path = _bound_setup(volume)
    target = archive_file(path)
    real_connect = sqlite3.connect

    class _SwapOnCommit:
        def __init__(self, real: sqlite3.Connection) -> None:
            self._real = real

        def execute(self, sql: str, *args: Any) -> Any:
            result = self._real.execute(sql, *args)
            if sql.strip().upper() == "COMMIT":
                # 事务提交完成的瞬间替换归档文件（等价卷替换）。
                data = target.read_bytes()
                replacement = target.parent / "swap.sqlite3"
                replacement.write_bytes(data)
                os.chmod(replacement, 0o600)
                os.rename(replacement, target)
            return result

        def __getattr__(self, name: str) -> Any:
            return getattr(self._real, name)

    def swapping_connect(*args: Any, **kwargs: Any) -> Any:
        return _SwapOnCommit(real_connect(*args, **kwargs))

    monkeypatch.setattr(sqlite3, "connect", swapping_connect)
    with (
        MetadataStore(path) as store,
        pytest.raises(IdentityArchiveError, match="changed during reservation"),
    ):
        store.reserve_kafka_records([_identity("post-commit", offset=5)])
