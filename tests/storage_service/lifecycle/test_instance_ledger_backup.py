"""P1-A：Storage 实例级身份账本离线备份与恢复闭包（任务 §3）。

对真实 MetadataStore + 真实 SQLite 备份/校验流程逐项裁决：活动独占锁拒绝、
未干净退出的 WAL 提交帧纳入、七表完整保留、真实恢复回路保持重放围栏、
工件严格 instance scope、损坏/篡改/越权一律拒绝、失败不留工件。
"""

from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from storage_service.infrastructure.adapters.outbound.metadata_store import (
    MetadataStore,
)
from storage_service.infrastructure.instance_ledger_backup import (
    InstanceLedgerBackupError,
    backup_instance_ledger,
    verify_instance_ledger,
)

pytestmark = [pytest.mark.module, pytest.mark.functional]

_RECORD = "rec_" + "a" * 64


def _store(path: Path) -> MetadataStore:
    return MetadataStore(path)


def _artifact_root(tmp_path: Path) -> Path:
    """备份工件要求与数据库不同父目录的独立受限根（生产 mkdir 仅建叶）。"""
    root = tmp_path / "root-b"
    root.mkdir(exist_ok=True)
    return root


def _populate(store: MetadataStore) -> None:
    """用公开 API + 同连接夹具行填满七张表。"""
    assert store.reserve_kafka_records([(_RECORD, b"payload-1", "windhub-history", 0, 7)]) is None
    assert (
        store.reserve_kafka_records([("rec_" + "b" * 64, b"payload-2", "windhub-history", 1, 3)])
        is None
    )
    # request_partition_retry 是授权恢复入口：被接受会清除同分区阻断，
    # 因此恢复申请走另一分区，保留 partition 0 的阻断证据。
    store.request_partition_retry(
        request_id="retry-1", topic="windhub-history", partition=2, expected_offset=4
    )
    store.block_partition("windhub-history", 0, 9, "TDENGINE_SCHEMA_CONFLICT", b"poison")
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
            "READY",
        ),
    )
    connection.execute("INSERT INTO semantic_pins VALUES (?,?)", ("pt_" + "c" * 64, "e" * 64))
    connection.execute(
        "INSERT INTO device_binding_pins VALUES (?,?,?,?)",
        ("farm", "wtg001", "device.0.0", "pt_" + "c" * 64),
    )
    connection.execute(
        "INSERT INTO tasks VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            "task-1",
            "req-1",
            "d" * 64,
            "BACKUP",
            "farm",
            "owner-1",
            "SUCCEEDED",
            "artifact-1",
            "",
            "",
            "2026-12-09T00:00:00Z",
            "2026-12-09T00:01:00Z",
            123,
            "a" * 64,
        ),
    )


def _counts(path: Path) -> dict[str, int]:
    with sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True) as connection:
        return {
            table: int(connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0])
            for table in (
                "kafka_record_identities",
                "blocked_partitions",
                "storage_objects",
                "semantic_pins",
                "device_binding_pins",
                "delivery_pins",
                "retry_requests",
                "tasks",
            )
        }


def test_backup_refuses_while_store_holds_the_exclusive_lock(tmp_path: Path) -> None:
    """Storage 活动时离线备份必须因独占锁冲突失败（§3.1）。"""
    source = tmp_path / "metadata.sqlite3"
    with _store(source) as store:
        _populate(store)
        with pytest.raises(InstanceLedgerBackupError, match="Storage must be stopped"):
            backup_instance_ledger(source, _artifact_root(tmp_path) / "artifact")


def test_backup_includes_committed_wal_frames_after_unclean_stop(tmp_path: Path) -> None:
    """未干净退出残留的 WAL 提交帧必须经一致性备份正确纳入（§3.2）。"""
    source = tmp_path / "metadata.sqlite3"
    code = (
        "import os, sys\n"
        f"sys.path.insert(0, {str(Path.cwd() / 'src')!r})\n"
        "from pathlib import Path\n"
        "from storage_service.infrastructure.adapters.outbound.metadata_store "
        "import MetadataStore\n"
        f"store = MetadataStore(Path({str(source)!r}))\n"
        "store.open()\n"
        "store.reserve_kafka_records([(" + repr(_RECORD) + ", b'wal-payload', 'topic', 0, 1)])\n"
        "os._exit(0)\n"
    )
    subprocess.run([sys.executable, "-c", code], check=True, timeout=30)
    assert source.with_name(source.name + "-wal").exists(), "夹具前提：WAL 残留未被检查点"
    destination = _artifact_root(tmp_path) / "artifact"
    backup_instance_ledger(source, destination)
    manifest = json.loads((destination / "instance_ledger_manifest.json").read_text())
    assert (
        manifest["row_counts"]["kafka_record_identities"] == 1
    ), "WAL 中的已提交身份行必须纳入备份"


def test_real_restore_roundtrip_preserves_all_tables_and_replay_fence(tmp_path: Path) -> None:
    """真实恢复回路：账本工件还原后七表完整、身份围栏继续工作（§3.3~3.5）。"""
    source = tmp_path / "metadata.sqlite3"
    with _store(source) as store:
        _populate(store)
    before = _counts(source)
    destination = _artifact_root(tmp_path) / "artifact"
    digest = backup_instance_ledger(source, destination)
    assert len(digest) == 64
    assert verify_instance_ledger(destination) == digest
    # 验证必须幂等且不得改变工件目录（无 -wal/-shm 侧文件滋生）。
    assert verify_instance_ledger(destination) == digest
    assert {item.name for item in destination.iterdir()} == {
        "instance_ledger.sqlite3",
        "instance_ledger_manifest.json",
    }

    # 操作员恢复：以工件账本替换停止中的数据库文件。
    os.replace(destination / "instance_ledger.sqlite3", source)
    with _store(source) as restored:
        assert _counts(source) == before
        # 重放安全：同 ID 同内容幂等；异值冲突仍被识别。
        assert (
            restored.reserve_kafka_records([(_RECORD, b"payload-1", "windhub-history", 0, 7)])
            is None
        )
        conflicting = restored.reserve_kafka_records(
            [(_RECORD, b"different", "windhub-history", 0, 7)]
        )
        assert conflicting == 0
        blocked = restored.get_blocked_partition("windhub-history", 0)
        assert blocked is not None and blocked[0] == 9
        assert isinstance(conflicting, int)


def test_artifact_is_strictly_instance_scoped(tmp_path: Path) -> None:
    """独立工件严格标记 instance scope；拒绝与库同根与同目录（§3.6/3.7）。"""
    source = tmp_path / "metadata.sqlite3"
    with _store(source) as store:
        _populate(store)
    with pytest.raises(InstanceLedgerBackupError, match="separate restricted root"):
        backup_instance_ledger(source, tmp_path / "artifact-same-root")
    destination = _artifact_root(tmp_path) / "artifact"
    backup_instance_ledger(source, destination)
    manifest = json.loads((destination / "instance_ledger_manifest.json").read_text())
    assert manifest["scope"] == "instance"
    assert (
        "farm" not in manifest and "wind_farm_id" not in manifest
    ), "实例工件不得携带任何 Farm 范围语义"


def test_farm_scoped_backup_never_carries_the_instance_ledger() -> None:
    """单 Farm taosdump 不含实例账本（§3.6 回归守卫）。"""
    from storage_service.infrastructure.adapters.outbound import tdengine_backup

    source_text = Path(tdengine_backup.__file__).read_text(encoding="utf-8")
    assert "instance_ledger" not in source_text
    assert "metadata_ledger" not in source_text
    assert "snapshot_backup" not in source_text


@pytest.mark.parametrize(
    "tamper",
    ["symlink-ledger", "corrupt-ledger", "hash-mismatch", "scope-mismatch", "permissions"],
)
def test_verify_rejects_unsafe_artifacts(tmp_path: Path, tamper: str) -> None:
    """非法权限、符号链接、损坏文件、Hash 错误及 scope 不符均拒绝（§3.8）。"""
    source = tmp_path / "metadata.sqlite3"
    with _store(source) as store:
        _populate(store)
    destination = _artifact_root(tmp_path) / "artifact"
    backup_instance_ledger(source, destination)
    ledger = destination / "instance_ledger.sqlite3"
    manifest_path = destination / "instance_ledger_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    if tamper == "symlink-ledger":
        target = tmp_path / "elsewhere.sqlite3"
        ledger.rename(target)
        ledger.symlink_to(target)
    elif tamper == "corrupt-ledger":
        with ledger.open("r+b") as stream:
            stream.seek(4096 % ledger.stat().st_size)
            stream.write(b"CORRUPTION")
    elif tamper == "hash-mismatch":
        manifest["sha256"] = "0" * 64
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    elif tamper == "scope-mismatch":
        manifest["scope"] = "farm"
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    elif tamper == "permissions":
        os.chmod(ledger, 0o644)
    with pytest.raises(InstanceLedgerBackupError):
        verify_instance_ledger(destination)


def test_failed_backup_leaves_no_misleading_artifact(tmp_path: Path, monkeypatch) -> None:
    """备份失败不得产生可误认为成功的工件（§3.9）。"""
    source = tmp_path / "metadata.sqlite3"
    with _store(source) as store:
        _populate(store)
    destination = _artifact_root(tmp_path) / "artifact"

    def broken_check(_connection: object) -> dict[str, int]:
        raise InstanceLedgerBackupError("injected schema failure")

    monkeypatch.setattr(
        "storage_service.infrastructure.instance_ledger_backup._check_schema", broken_check
    )
    with pytest.raises(InstanceLedgerBackupError, match="injected schema failure"):
        backup_instance_ledger(source, destination)
    assert not destination.exists(), "失败后备份目录必须整体回收"


def test_backup_rejects_symlinked_or_existing_destinations(tmp_path: Path) -> None:
    source = tmp_path / "metadata.sqlite3"
    with _store(source) as store:
        _populate(store)
    root_b = _artifact_root(tmp_path)
    existing = root_b / "artifact"
    existing.mkdir()
    with pytest.raises(InstanceLedgerBackupError, match="destination exists"):
        backup_instance_ledger(source, existing)
    link = root_b / "linked"
    link.symlink_to(existing, target_is_directory=True)
    with pytest.raises(InstanceLedgerBackupError, match="symbolic-link"):
        backup_instance_ledger(source, link)
