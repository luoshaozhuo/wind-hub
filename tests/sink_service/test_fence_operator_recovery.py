"""FIND-S operator recovery remains explicit, audited and fail-closed."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from sink_service.infrastructure.fence_recovery import recover_operator_active_fences
from tests.sink_service.test_owner_marker_matrix import (
    _dead_identity,
    _fence_dir,
    _live_start,
    _marker,
    _paths,
    _runtime,
)

pytestmark = [pytest.mark.module, pytest.mark.reliability]

_TOKEN = "1" * 32
_HASH = "a" * 64


@pytest.fixture(autouse=True)
def _isolated_fence_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    semantics = tmp_path / "semantics"
    semantics.mkdir()
    monkeypatch.setenv("WIND_HUB_SINK_SEMANTICS_DIR", str(semantics))


def _recover(*, token: str = _TOKEN, acknowledged: bool = True) -> tuple[Path, ...]:
    return recover_operator_active_fences(
        _fence_dir(),
        service_id=_runtime().plan.service_id,
        role="realtime",
        expected_token=token,
        expected_config_hash=_HASH,
        ticket="INC-20261211-001",
        confirm_target_fenced=acknowledged,
        confirm_no_inflight_io=acknowledged,
    )


def test_operator_cannot_clear_live_or_unattested_active_ownership() -> None:
    runtime = _runtime()
    path = _paths(runtime)[0]
    worker_pid, worker_start = _dead_identity()
    _marker(
        path,
        phase="active",
        token=_TOKEN,
        owner_pid=os.getpid(),
        owner_start=_live_start(),
        worker_pid=worker_pid,
        worker_start=worker_start,
    )
    with pytest.raises(ValueError, match="attestations"):
        _recover(acknowledged=False)
    with pytest.raises(RuntimeError, match="cannot be safely reclaimed"):
        _recover()
    assert path.exists()


def test_operator_recovery_requires_exact_token_and_keeps_forensic_archive() -> None:
    runtime = _runtime()
    path = _paths(runtime)[0]
    owner_pid, owner_start = _dead_identity()
    worker_pid, worker_start = _dead_identity()
    _marker(
        path,
        phase="active",
        token=_TOKEN,
        owner_pid=owner_pid,
        owner_start=owner_start,
        worker_pid=worker_pid,
        worker_start=worker_start,
    )
    with pytest.raises(RuntimeError, match="cannot be safely reclaimed"):
        _recover(token="2" * 32)
    assert path.exists()
    archived = _recover()
    assert len(archived) == 1
    assert archived[0].exists()
    assert not path.exists()
    original = json.loads(archived[0].read_text(encoding="utf-8"))
    assert original["token"] == _TOKEN
    audit = [
        json.loads(line)
        for line in (_fence_dir() / "operator-recovery.audit.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    assert [entry["phase"] for entry in audit] == ["AUTHORIZED", "COMPLETED"]
    assert all(entry["ticket"] == "INC-20261211-001" for entry in audit)
