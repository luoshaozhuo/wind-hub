"""CFG-01 CLI publish recovery over the real SQLite Repository via gRPC.

Unlike the FakeRpcServer test, these cases drive the live CLI subprocess against
the real Configuration process each time, exercising the persistent journal and
Repository idempotent replay across real process boundaries. XDG_STATE_HOME is
isolated per test so no real HOME is touched.
"""

from __future__ import annotations

import stat
from pathlib import Path
from typing import Any

import pytest
import yaml

from cli.configuration_commands import _publication_base_revision
from contracts import configuration_repository_pb2 as pb
from tests.support.configuration_live import LiveConfiguration


def _collector_tasks_document(name: str) -> pb.ConfigDocumentInput:
    payload = yaml.safe_dump(
        {"schema_version": 1, "file_version": "1.0.0", "tasks": {}}, sort_keys=False
    ).encode()
    return pb.ConfigDocumentInput(
        config_id=pb.ConfigId(config_type="collector_tasks", config_id=name),
        file_name=f"collector_tasks_{name}_v1.0.0.yaml",
        yaml_bytes=payload,
        relative_path=f"instances/collector_tasks_{name}_v1.0.0.yaml",
    )


def _publish_root(
    live: LiveConfiguration, name: str, *, tasks: dict[str, Any] | None = None
) -> Path:
    directory = live.root / f"recover-root-{name}"
    instances = directory / "instances"
    instances.mkdir(parents=True, exist_ok=True)
    (instances / f"collector_tasks_{name}_v1.0.0.yaml").write_text(
        yaml.safe_dump(
            {"schema_version": 1, "file_version": "1.0.0", "tasks": tasks or {}},
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    return directory


def _revision(live: LiveConfiguration) -> int:
    # revision_id defaults to 0 and is omitted from proto3 JSON when 0.
    return int(live.cli("config", "revision")["data"].get("revision_id", 0))


def test_publish_recovers_same_request_id_across_process_restart(
    live: LiveConfiguration, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    root = _publish_root(live, "real-recovery")
    before = _revision(live)
    first = live.cli("config", "publish", "--root", str(root), "--request-id", "real-rec-a")
    assert first["exit_code"] == 0, first
    revision = int(first["data"]["revision_id"])
    assert revision > before

    # live.cli() always spawns a fresh CLI process, so this is a real restart.
    retry = live.cli("config", "publish", "--root", str(root), "--request-id", "real-rec-a")
    assert retry["exit_code"] == 0, retry
    assert int(retry["data"]["revision_id"]) == revision
    # No new revision is committed by replaying the original publication.
    assert _revision(live) == revision


def test_same_request_id_keeps_original_identity_when_revision_advanced(
    live: LiveConfiguration, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    root_a = _publish_root(live, "kept-identity")
    before = _revision(live)
    first = live.cli("config", "publish", "--root", str(root_a), "--request-id", "kept-rec")
    assert first["exit_code"] == 0, first
    revision_a = int(first["data"]["revision_id"])
    assert revision_a > before

    # Advance the repository with an unrelated publication.
    root_b = _publish_root(live, "advance-identity")
    second = live.cli("config", "publish", "--root", str(root_b), "--request-id", "advance-rec")
    assert second["exit_code"] == 0, second
    assert int(second["data"]["revision_id"]) > revision_a

    # Replaying A must still recover revision_a, not the newer revision.
    retry = live.cli("config", "publish", "--root", str(root_a), "--request-id", "kept-rec")
    assert retry["exit_code"] == 0, retry
    assert int(retry["data"]["revision_id"]) == revision_a


def test_same_request_id_different_documents_is_rejected(
    live: LiveConfiguration, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    root_a = _publish_root(live, "reject-content-a", tasks={"a": 1})
    first = live.cli("config", "publish", "--root", str(root_a), "--request-id", "reject-rec")
    assert first["exit_code"] == 0, first

    root_b = _publish_root(live, "reject-content-b", tasks={"b": 2})
    retry = live.cli(
        "config", "publish", "--root", str(root_b), "--request-id", "reject-rec", check=False
    )
    assert retry["exit_code"] != 0
    assert retry.get("message") == "request-id already belongs to different publication content"


def test_different_request_id_does_not_bypass_revision_cas(
    live: LiveConfiguration, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    root = _publish_root(live, "cas-distinct")
    first = live.cli("config", "publish", "--root", str(root), "--request-id", "cas-distinct-rec")
    assert first["exit_code"] == 0, first
    revision = int(first["data"]["revision_id"])

    # Publishing the same root fresh with a different id is a normal no-op CAS
    # (unchanged content must not create a revision).
    retry = live.cli("config", "publish", "--root", str(root), "--request-id", "cas-distinct-other")
    assert retry["exit_code"] == 0, retry
    assert _revision(live) == revision


def test_publish_without_request_id_still_commits(
    live: LiveConfiguration, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    root = _publish_root(live, "no-request-id")
    before = _revision(live)
    result = live.cli("config", "publish", "--root", str(root))
    assert result["exit_code"] == 0, result
    assert int(result["data"]["revision_id"]) > before


def test_journal_directory_is_private_and_matches_fingerprint(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    doc = _collector_tasks_document("journal")
    endpoint = "127.0.0.1:1"
    # First call stores base revision 7.
    revised = _publication_base_revision(
        request_id="journal-rec",
        endpoint=endpoint,
        documents=[doc],
        validate_only=False,
        current_revision=7,
    )
    assert revised == 7
    journal = tmp_path / "state" / "wind-hub" / "config-publish"
    assert journal.is_dir()
    assert stat.S_IMODE(journal.stat().st_mode) == 0o700
    saved = list(journal.glob("*.json"))
    assert len(saved) == 1
    assert stat.S_IMODE(saved[0].stat().st_mode) == 0o600

    # A later call with a different current revision still recovers 7.
    recovered = _publication_base_revision(
        request_id="journal-rec",
        endpoint=endpoint,
        documents=[doc],
        validate_only=False,
        current_revision=99,
    )
    assert recovered == 7

    # The same request-id with different content is rejected.
    other = _collector_tasks_document("journal-other")
    with pytest.raises(ValueError, match="already belongs to different publication content"):
        _publication_base_revision(
            request_id="journal-rec",
            endpoint=endpoint,
            documents=[other],
            validate_only=False,
            current_revision=1,
        )


def test_journal_rejects_world_writable_or_symlinked_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    doc = _collector_tasks_document("journal-unsafe")
    endpoint = "127.0.0.1:1"

    # A pre-existing world-writable journal directory must fail closed.
    (tmp_path / "state" / "wind-hub").mkdir(parents=True)
    world_writable = tmp_path / "state" / "wind-hub" / "config-publish"
    world_writable.mkdir()
    world_writable.chmod(0o777)
    with pytest.raises(PermissionError, match="must be private"):
        _publication_base_revision(
            request_id="unsafe-rec",
            endpoint=endpoint,
            documents=[doc],
            validate_only=False,
            current_revision=1,
        )

    # A symlinked journal directory must not be followed or trusted.
    symlink_target = tmp_path / "real-journal"
    symlink_target.mkdir()
    world_writable.rmdir()
    (tmp_path / "state" / "wind-hub" / "config-publish").symlink_to(symlink_target)
    with pytest.raises(PermissionError):
        _publication_base_revision(
            request_id="symlink-rec",
            endpoint=endpoint,
            documents=[doc],
            validate_only=False,
            current_revision=1,
        )
