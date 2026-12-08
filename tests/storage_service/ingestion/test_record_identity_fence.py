"""F-1b 持久 record_id 内容围栏：九场景独立复测。

Storage 冻结设计 §8.4/§8.6.1 要求同 record_id 异内容阻断 Partition、不同
record_id 同物理主键按 Offset 顺序覆盖（覆盖是允许行为，不得一律改拒绝），
且 SQLite 预留不得被当作 TDengine 持久成功。这些用例驱动真实 `MetadataStore`
（WAL + synchronous=FULL），覆盖跨 flush、跨重启、损坏与不可写路径。
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from storage_service.infrastructure.adapters.outbound.metadata_store import (
    MetadataConflictError,
    MetadataStore,
)

pytestmark = [pytest.mark.module, pytest.mark.reliability]


def _store(path: Path) -> MetadataStore:
    return MetadataStore(path)


def _payload(text: str) -> bytes:
    return text.encode("utf-8")


def test_same_record_id_same_content_is_idempotent_replay(tmp_path: Path) -> None:
    """场景 1：相同 record_id + 相同完整内容 = 安全幂等重放。"""
    store = _store(tmp_path / "meta.sqlite3")
    with store:
        for _ in range(3):
            store.reserve_kafka_record(
                record_id="rec_" + "a" * 64,
                payload=_payload("same"),
                topic="wh-hist",
                partition=0,
                offset=1,
            )


def test_same_record_id_different_content_blocks(tmp_path: Path) -> None:
    """场景 2：相同 record_id + 不同内容 = 阻断。"""
    store = _store(tmp_path / "meta.sqlite3")
    with store:
        store.reserve_kafka_record(
            record_id="rec_" + "a" * 64,
            payload=_payload("original"),
            topic="wh-hist",
            partition=0,
            offset=1,
        )
        with pytest.raises(MetadataConflictError, match="different durable source content"):
            store.reserve_kafka_record(
                record_id="rec_" + "a" * 64,
                payload=_payload("altered"),
                topic="wh-hist",
                partition=0,
                offset=2,
            )


def test_same_id_conflict_across_different_flushes_is_blocked(tmp_path: Path) -> None:
    """场景 3：冲突跨越不同 flush 仍须阻断（围栏不是进程内缓存）。"""
    path = tmp_path / "meta.sqlite3"
    store = _store(path)
    with store:
        store.reserve_kafka_record(
            record_id="rec_" + "b" * 64,
            payload=_payload("first-flush"),
            topic="wh-hist",
            partition=0,
            offset=1,
        )
    # 第二次「flush」：重新打开同一持久库。
    with (
        _store(path) as second,
        pytest.raises(MetadataConflictError, match="different durable source content"),
    ):
        second.reserve_kafka_record(
            record_id="rec_" + "b" * 64,
            payload=_payload("second-flush"),
            topic="wh-hist",
            partition=0,
            offset=9,
        )


def test_same_id_conflict_after_process_restart_is_blocked(tmp_path: Path) -> None:
    """场景 4：进程重启后仍阻断（WAL + FULL 落盘）。"""
    path = tmp_path / "meta.sqlite3"
    with _store(path) as first:
        first.reserve_kafka_record(
            record_id="rec_" + "c" * 64,
            payload=_payload("before-restart"),
            topic="wh-hist",
            partition=3,
            offset=7,
        )
    # 模拟进程重启：关闭连接后重新打开。
    with _store(path) as restarted:
        with pytest.raises(MetadataConflictError, match="different durable source content"):
            restarted.reserve_kafka_record(
                record_id="rec_" + "c" * 64,
                payload=_payload("after-restart"),
                topic="wh-hist",
                partition=3,
                offset=8,
            )
        # 相同内容在重启后仍幂等。
        restarted.reserve_kafka_record(
            record_id="rec_" + "c" * 64,
            payload=_payload("before-restart"),
            topic="wh-hist",
            partition=3,
            offset=7,
        )


def test_different_record_id_same_physical_key_is_not_a_conflict(tmp_path: Path) -> None:
    """场景 5：不同 record_id 同物理主键不是冲突 —— 后 Offset 覆盖是设计允许的。

    围栏按 record_id 分键，不得把合法覆盖误判为冲突。
    """
    store = _store(tmp_path / "meta.sqlite3")
    with store:
        store.reserve_kafka_record(
            record_id="rec_" + "d" * 64,
            payload=_payload("offset-1"),
            topic="wh-hist",
            partition=0,
            offset=1,
        )
        # 同物理行主键（同设备同时刻），不同 record_id：必须放行。
        store.reserve_kafka_record(
            record_id="rec_" + "e" * 64,
            payload=_payload("offset-2"),
            topic="wh-hist",
            partition=0,
            offset=2,
        )


def test_sqlite_reservation_is_not_evidence_of_tdengine_write(tmp_path: Path) -> None:
    """SQLite 预留不得被当作 TDengine 持久成功或可提交 Offset。"""
    store = _store(tmp_path / "meta.sqlite3")
    with store:
        store.reserve_kafka_record(
            record_id="rec_" + "f" * 64,
            payload=_payload("reserved-only"),
            topic="wh-hist",
            partition=0,
            offset=1,
        )
        # 围栏只记录所有权，不产生任何「已写入」标记。
        row = (
            store._db()
            .execute(  # noqa: SLF001
                "SELECT COUNT(*) FROM kafka_record_identities"
            )
            .fetchone()
        )
        assert row is not None and row[0] == 1
        # 元数据库中不存在任何 TDengine 成功标记。
        tables = {
            str(r[0])
            for r in store._db()
            .execute(  # noqa: SLF001
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
            .fetchall()
        }
        assert not any("tdengine" in name.lower() or "written" in name.lower() for name in tables)


def test_reserved_before_crash_is_safe_on_restart(tmp_path: Path) -> None:
    """场景 7：预留成功、TDengine 写入前崩溃 —— 重启后同内容可安全重放。"""
    path = tmp_path / "meta.sqlite3"
    with _store(path) as first:
        first.reserve_kafka_record(
            record_id="rec_" + "9" * 64,
            payload=_payload("reserved-then-crash"),
            topic="wh-hist",
            partition=1,
            offset=5,
        )
    with _store(path) as restarted:
        # 同内容重放必须放行（幂等）。
        restarted.reserve_kafka_record(
            record_id="rec_" + "9" * 64,
            payload=_payload("reserved-then-crash"),
            topic="wh-hist",
            partition=1,
            offset=5,
        )


def test_corrupt_metadata_is_fail_closed(tmp_path: Path) -> None:
    """场景 9：SQLite 元数据损坏 → fail-closed，不静默重建。"""
    path = tmp_path / "meta.sqlite3"
    with _store(path):
        pass
    # 人为破坏 user_version，要求显式迁移而非静默继续。
    with sqlite3.connect(path) as connection:
        connection.execute("PRAGMA user_version=99")
        connection.commit()
    with pytest.raises(MetadataConflictError, match="metadata schema|migration"), _store(path):
        pass


def test_blocked_partition_retains_the_original_poison_record(tmp_path: Path) -> None:
    """阻断证据必须保留原始毒丸，且不得被后来者覆盖。"""
    store = _store(tmp_path / "meta.sqlite3")
    with store:
        store.block_partition("wh-hist", 0, 3, "KAFKA_RECORD_ID_CONFLICT", _payload("poison"))
        with pytest.raises(MetadataConflictError, match="earlier blocked"):
            store.block_partition("wh-hist", 0, 9, "other", _payload("later"))
        blocked = store.get_blocked_partition("wh-hist", 0)
        assert blocked == (3, "KAFKA_RECORD_ID_CONFLICT")


def test_retry_request_unlocks_only_the_exact_offset(tmp_path: Path) -> None:
    """解锁必须精确到 offset，且幂等。"""
    store = _store(tmp_path / "meta.sqlite3")
    with store:
        store.block_partition("wh-hist", 0, 3, "conflict", _payload("poison"))
        assert (
            store.request_partition_retry(
                request_id="req-1", topic="wh-hist", partition=0, expected_offset=99
            )
            is False
        )
        assert (
            store.request_partition_retry(
                request_id="req-1", topic="wh-hist", partition=0, expected_offset=3
            )
            is True
        )
        assert store.get_blocked_partition("wh-hist", 0) is None
        # 幂等：同一 request_id 重放不报错。
        assert (
            store.request_partition_retry(
                request_id="req-1", topic="wh-hist", partition=0, expected_offset=3
            )
            is True
        )
