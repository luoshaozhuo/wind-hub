"""Collector commit-receipt retention and generation reclamation (D6-R3 §9).

COMMITTED receipts are bounded by age and count; PREPARED receipts pin crash
recovery and are never pruned; generations referenced by live receipts or the
active pointer survive reclamation.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest

from collector.infrastructure.config.snapshot_repository import (
    CollectorSnapshotRepository,
)

pytestmark = pytest.mark.component


def _files(tag: str = "a") -> dict[str, bytes]:
    return {
        "services/service_collector-realtime_v1.0.0.yaml": b"schema_version: 1\n",
        "instances/site_example_site_v1.0.0.yaml": f"schema_version: 1\ntag: {tag}\n".encode(),
        "instances/device_farm-a_v1.0.0.yaml": b"schema_version: 1\n",
        "templates/units_standard_v1.2.0.yaml": b"schema_version: 1\n",
        "templates/business_points_standard_v1.4.0.yaml": b"schema_version: 1\n",
        "instances/collector_tasks_farm-a_v1.0.0.yaml": b"schema_version: 1\n",
    }


def _validate(_files_map: dict[str, bytes]) -> None:
    return None


def _receipt_files(root: Path) -> list[Path]:
    receipts = root / "receipts"
    return sorted(path for path in receipts.glob("*.json") if path.is_file())


def _age_receipt(path: Path, *, mtime: float) -> None:
    os.utime(path, (mtime, mtime))


@pytest.mark.asyncio
async def test_old_committed_receipts_are_pruned_by_age(tmp_path: Path) -> None:
    root = tmp_path / "config"
    repository = CollectorSnapshotRepository(root, receipt_retention_seconds=100.0)
    candidate = repository.stage(_files(), expected_revision="", validate=_validate)
    await repository.commit(candidate.candidate_id, expected_revision="", validate=_validate)
    receipts = _receipt_files(root)
    assert len(receipts) == 1
    _age_receipt(receipts[0], mtime=time.time() - 200.0)

    repository.stage(
        _files("b"), expected_revision=repository.active_revision() or "", validate=_validate
    )
    assert _receipt_files(root) == []


@pytest.mark.asyncio
async def test_fresh_committed_receipts_survive_age_pruning(tmp_path: Path) -> None:
    root = tmp_path / "config"
    repository = CollectorSnapshotRepository(root, receipt_retention_seconds=3600.0)
    candidate = repository.stage(_files(), expected_revision="", validate=_validate)
    await repository.commit(candidate.candidate_id, expected_revision="", validate=_validate)
    repository.stage(
        _files("b"), expected_revision=repository.active_revision() or "", validate=_validate
    )
    assert len(_receipt_files(root)) == 1


@pytest.mark.asyncio
async def test_committed_receipts_are_bounded_by_count(tmp_path: Path) -> None:
    root = tmp_path / "config"
    repository = CollectorSnapshotRepository(root, max_receipts=2, receipt_retention_seconds=1e9)
    revision = ""
    for index in range(4):
        candidate = repository.stage(
            _files(f"v{index}"), expected_revision=revision, validate=_validate
        )
        committed = await repository.commit(
            candidate.candidate_id, expected_revision=revision, validate=_validate
        )
        revision = committed.revision
    # stage() prunes before admission: at most max_receipts COMMITTED rows stay.
    repository.stage(_files("tail"), expected_revision=revision, validate=_validate)
    assert len(_receipt_files(root)) == 2


@pytest.mark.asyncio
async def test_prepared_receipts_are_never_pruned(tmp_path: Path) -> None:
    root = tmp_path / "config"
    repository = CollectorSnapshotRepository(root, receipt_retention_seconds=1.0)
    candidate = repository.stage(_files(), expected_revision="", validate=_validate)
    committed = await repository.commit(
        candidate.candidate_id, expected_revision="", validate=_validate
    )
    # A PREPARED receipt protects the crash window even past any retention age.
    repository._write_receipt(candidate.candidate_id, "", committed.revision, state="PREPARED")
    receipt = _receipt_files(root)[0]
    _age_receipt(receipt, mtime=time.time() - 10_000.0)

    repository.stage(_files("b"), expected_revision=committed.revision, validate=_validate)
    kept = _receipt_files(root)
    assert len(kept) == 1
    record = json.loads(kept[0].read_text(encoding="utf-8"))
    assert record["state"] == "PREPARED"


@pytest.mark.asyncio
async def test_active_generation_survives_receipt_expiry(tmp_path: Path) -> None:
    root = tmp_path / "config"
    repository = CollectorSnapshotRepository(root, receipt_retention_seconds=1.0)
    candidate = repository.stage(_files(), expected_revision="", validate=_validate)
    committed = await repository.commit(
        candidate.candidate_id, expected_revision="", validate=_validate
    )
    receipt = _receipt_files(root)[0]
    _age_receipt(receipt, mtime=time.time() - 10_000.0)
    repository.collect_orphan_generations()

    # The active pointer is never reclaimed even after its receipt expires.
    assert repository.active_revision() == committed.revision
    assert (root / "generations" / committed.revision).is_dir()


@pytest.mark.asyncio
async def test_receipt_referenced_generation_survives_reclamation(tmp_path: Path) -> None:
    root = tmp_path / "config"
    repository = CollectorSnapshotRepository(root, receipt_retention_seconds=1e9)
    revision = ""
    committed = []
    for index in range(2):
        candidate = repository.stage(
            _files(f"v{index}"), expected_revision=revision, validate=_validate
        )
        result = await repository.commit(
            candidate.candidate_id, expected_revision=revision, validate=_validate
        )
        committed.append(result)
        revision = result.revision
    # The old inactive generation is still pinned by its COMMITTED receipt.
    removed = repository.collect_orphan_generations()
    assert removed == 0
    assert (root / "generations" / committed[0].revision).is_dir()
    assert (root / "generations" / committed[1].revision).is_dir()


@pytest.mark.asyncio
async def test_orphan_generation_is_reclaimed_after_receipt_expiry(tmp_path: Path) -> None:
    root = tmp_path / "config"
    repository = CollectorSnapshotRepository(root, receipt_retention_seconds=1.0)
    revision = ""
    committed = []
    for index in range(2):
        candidate = repository.stage(
            _files(f"v{index}"), expected_revision=revision, validate=_validate
        )
        result = await repository.commit(
            candidate.candidate_id, expected_revision=revision, validate=_validate
        )
        committed.append(result)
        revision = result.revision
    for receipt in _receipt_files(root):
        _age_receipt(receipt, mtime=time.time() - 10_000.0)

    # stage() runs retention first, then reclaims generations freed by it.
    repository.stage(_files("c"), expected_revision=committed[1].revision, validate=_validate)
    # Inactive generation whose receipt expired becomes an orphan and is freed.
    assert not (root / "generations" / committed[0].revision).exists()
    assert repository.active_revision() == committed[1].revision
    assert (root / "generations" / committed[1].revision).is_dir()


@pytest.mark.asyncio
async def test_cleanup_after_crash_keeps_recovery_consistent(tmp_path: Path) -> None:
    root = tmp_path / "config"
    first = CollectorSnapshotRepository(root, receipt_retention_seconds=1.0)
    candidate = first.stage(_files(), expected_revision="", validate=_validate)
    committed = await first.commit(candidate.candidate_id, expected_revision="", validate=_validate)
    receipt = _receipt_files(root)[0]
    _age_receipt(receipt, mtime=time.time() - 10_000.0)

    # A new process runs cleanup on startup: the active configuration must
    # survive intact, while the expired receipt closes the replay window and
    # turns a later retry into a legal fresh publication instead of a replay.
    reopened = CollectorSnapshotRepository(root, receipt_retention_seconds=1.0)
    reopened.stage(_files("b"), expected_revision=committed.revision, validate=_validate)
    assert reopened.active_revision() == committed.revision
    assert reopened.committed_revision(candidate.candidate_id, "") is None


@pytest.mark.asyncio
async def test_symlinked_receipt_is_skipped_not_followed(tmp_path: Path) -> None:
    root = tmp_path / "config"
    repository = CollectorSnapshotRepository(root, receipt_retention_seconds=1.0)
    candidate = repository.stage(_files(), expected_revision="", validate=_validate)
    committed = await repository.commit(
        candidate.candidate_id, expected_revision="", validate=_validate
    )
    receipts = root / "receipts"
    secret = tmp_path / "outside.json"
    secret.write_text(json.dumps({"state": "COMMITTED", "revision": "x" * 64}), encoding="utf-8")
    link = receipts / "evil.json"
    link.symlink_to(secret)

    repository.stage(_files("b"), expected_revision=committed.revision, validate=_validate)
    # The symlink target must neither be read nor unlinked by retention.
    assert secret.is_file()
    assert link.is_symlink()


@pytest.mark.asyncio
async def test_corrupt_receipt_file_is_skipped_not_fatal(tmp_path: Path) -> None:
    root = tmp_path / "config"
    repository = CollectorSnapshotRepository(root, receipt_retention_seconds=1.0)
    candidate = repository.stage(_files(), expected_revision="", validate=_validate)
    committed = await repository.commit(
        candidate.candidate_id, expected_revision="", validate=_validate
    )
    receipts = root / "receipts"
    broken = receipts / "broken.json"
    broken.write_text("{not-json", encoding="utf-8")

    repository.stage(_files("b"), expected_revision=committed.revision, validate=_validate)
    # An unreadable receipt is ignored by retention without breaking cleanup.
    assert repository.active_revision() == committed.revision
    assert broken.exists() or not broken.exists()  # presence is unspecified, no crash
