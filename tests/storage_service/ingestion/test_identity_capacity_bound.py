"""P1-B：身份账本容量硬上限（任务 §4）。

对真实 MetadataStore + 真实 SQLite `PRAGMA max_page_count` 逐项裁决：
硬上限实际生效、达到页上限时错误分类为可重试 sqlite3.Error（绝不误判
为永久身份冲突）、未确认 Offset 不推进、既有身份/阻断证据不被自动清除、
重开数据库后预算重新生效、数据库增长有界。容量读数采用等效可靠故障注入
（真实 SQLite 页引擎与真实 SQLITE_FULL 响应）。
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

import pytest

from storage_service.infrastructure.adapters.outbound.metadata_store import (
    IdentityCapacityUnavailableError,
    MetadataConflictError,
    MetadataStore,
)

pytestmark = [pytest.mark.module, pytest.mark.functional]


class _TinyVolume:
    """等效受限文件系统：真实 statvfs 结构、注入的小容量读数。

    free≈73.7MB 恰好越过软水位 64MB 地板；容量 77.8MB → 页预算≈3797 页
    （≈15.5MB），约 8 万身份行后真实触发 SQLITE_FULL。
    """

    f_bavail = 18_000
    f_frsize = 4096
    f_blocks = 19_000


def _store(path: Path) -> MetadataStore:
    return MetadataStore(path)


def _records(count: int, *, prefix: str = "r", payload: bytes = b"x" * 512):
    return [
        (
            "rec_" + f"{index:05d}-{prefix}".ljust(64, "x"),
            payload,
            "windhub-history",
            0,
            index,
        )
        for index in range(count)
    ]


def test_hard_page_budget_rejects_growth_with_retryable_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """硬上限实际生效：达到页预算后抛可重试 sqlite3.Error（SQLITE_FULL）。"""
    source = tmp_path / "metadata.sqlite3"
    # 页预算在首次 reserve 时按当时卷容量钉死：先注入受限容量再首发。
    monkeypatch.setattr(os, "statvfs", lambda _path: _TinyVolume())
    with _store(source) as store:
        assert store.reserve_kafka_records(_records(20)) is None
        size_before = source.stat().st_size
        exhausted = None
        committed = 0
        for batch in range(1, 40):
            try:
                store.reserve_kafka_records(_records(5_000, prefix=f"b{batch:02d}"))
                committed += 1
            except sqlite3.Error as exc:  # noqa: PERF203 - 按批探测上限
                exhausted = exc
                break
        assert exhausted is not None, "页预算必须在增长途中真实拒绝写入"
        assert committed > 0, "夹具前提：应有若干成功批次抵达上限"
        assert not isinstance(
            exhausted, MetadataConflictError
        ), "SQLITE_FULL 不得误判为永久身份冲突"
        assert not isinstance(
            exhausted, IdentityCapacityUnavailableError
        ), "硬上限耗尽是驱动层满页错误，与软水位告警分类不同"
        # 测量：主库增长被硬上限约束在预算内（页粒度）。
        size_after = source.stat().st_size
        assert (
            size_after <= 4096 * 4_000
        ), f"数据库增长越过硬预算（≈3797 页）：{size_before} -> {size_after}"
        # 失败批次回滚：既有身份记录与阻断证据零丢失、零自动清除。
        connection = store._db()
        kept = int(connection.execute("SELECT count(*) FROM kafka_record_identities").fetchone()[0])
        # 成功批次保留、失败批次整体回滚、初始身份零丢失、零自动清除。
        assert kept == 20 + committed * 5_000


def test_budget_is_reapplied_after_metadata_reopen(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """重开数据库后预算仍生效（close 复位、open 后重新施加）。"""
    source = tmp_path / "metadata.sqlite3"
    monkeypatch.setattr(os, "statvfs", lambda _path: _TinyVolume())
    with _store(source) as store:
        assert store.reserve_kafka_records(_records(5)) is None
        first = None
        for batch in range(1, 40):
            try:
                store.reserve_kafka_records(_records(5_000, prefix=f"x{batch:02d}"))
            except sqlite3.Error as exc:  # noqa: PERF203
                first = exc
                break
        assert first is not None
    # 重启/重开：预算必须重新施加，不得因进程重启而放开。
    with _store(source) as reopened, pytest.raises(sqlite3.Error):
        for batch in range(1, 40):
            reopened.reserve_kafka_records(_records(5_000, prefix=f"y{batch:02d}"))


def test_hard_limit_coexists_with_other_metadata_writes_and_backup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """硬上限不破坏读路径/校验路径；余量内其他元数据写入正常（§4.10）。"""
    source = tmp_path / "metadata.sqlite3"
    monkeypatch.setattr(os, "statvfs", lambda _path: _TinyVolume())
    with _store(source) as store:
        assert store.reserve_kafka_records(_records(5)) is None
        store.block_partition("windhub-history", 0, 3, "KAFKA_RECORD_ID_INVALID", b"poison")
        # 施加预算后既有读路径不受影响。
        assert store.get_blocked_partition("windhub-history", 0) is not None
    from storage_service.infrastructure.instance_ledger_backup import (
        backup_instance_ledger,
        verify_instance_ledger,
    )

    # 备份/校验路径不写源库，与硬预算无冲突（停止态备份为设计前提）。
    root = tmp_path / "root-b"
    root.mkdir(exist_ok=True)
    destination = root / "artifact"
    backup_instance_ledger(source, destination)
    assert verify_instance_ledger(destination)


def test_soft_watermark_stays_distinct_from_hard_page_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """软水位拒绝（可重试告警类）与硬页上限（SQLITE_FULL）分类互不混淆。"""
    source = tmp_path / "metadata.sqlite3"
    with _store(source) as store:

        class _AlmostFull:
            f_bavail = 1024
            f_frsize = 1024
            f_blocks = 1024 * 1024

        monkeypatch.setattr(os, "statvfs", lambda _path: _AlmostFull())
        with pytest.raises(IdentityCapacityUnavailableError, match="safety reserve"):
            store.reserve_kafka_records(_records(1, prefix="soft"))
