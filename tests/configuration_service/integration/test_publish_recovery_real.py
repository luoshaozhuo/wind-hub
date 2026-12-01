"""CFG-01 CLI publish recovery over the real SQLite Repository via gRPC.

Unlike the FakeRpcServer test, these cases drive the live CLI subprocess against
the real Configuration process each time, exercising Repository actor-scoped
idempotent replay across real process boundaries. The host-local publication
journal was retired: recovery is served by GetPublishOperation from the
Repository, so retries survive CLI host changes and hostile local state.
XDG_STATE_HOME is isolated per test so no real HOME is touched.
"""

from __future__ import annotations

import asyncio
import json
import sqlite3
from pathlib import Path
from typing import Any

import grpc
import pytest
import yaml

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
    assert retry.get("message") == "request_id already used for different input"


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


def test_no_local_journal_state_is_created(
    live: LiveConfiguration, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The retired host-local journal must leave no state behind after publish."""
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    root = _publish_root(live, "no-journal")
    result = live.cli("config", "publish", "--root", str(root), "--request-id", "no-journal-rec")
    assert result["exit_code"] == 0, result
    assert not (tmp_path / "state" / "wind-hub" / "config-publish").exists()


def test_cross_host_retry_without_local_state_recovers(
    live: LiveConfiguration, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A CLI on another host (fresh state dir) replays the original identity."""
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "host-a"))
    root = _publish_root(live, "cross-host")
    first = live.cli("config", "publish", "--root", str(root), "--request-id", "cross-host-rec")
    assert first["exit_code"] == 0, first
    revision = int(first["data"]["revision_id"])

    # Simulate a different CLI host: a brand-new, empty state directory.
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "host-b"))
    retry = live.cli("config", "publish", "--root", str(root), "--request-id", "cross-host-rec")
    assert retry["exit_code"] == 0, retry
    assert int(retry["data"]["revision_id"]) == revision
    assert _revision(live) == revision


def test_hostile_local_state_cannot_influence_recovery(
    live: LiveConfiguration, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Forged legacy journal artifacts must be ignored; the Repository is authoritative."""
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    root = _publish_root(live, "hostile")
    first = live.cli("config", "publish", "--root", str(root), "--request-id", "hostile-rec")
    assert first["exit_code"] == 0, first
    revision = int(first["data"]["revision_id"])

    # Plant a forged world-writable journal from the retired local-journal era.
    journal = tmp_path / "state" / "wind-hub" / "config-publish"
    journal.mkdir(parents=True)
    journal.chmod(0o777)
    forged = journal / "hostile-rec.json"
    forged.write_text(json.dumps({"base_revision": 99}), encoding="utf-8")
    forged.chmod(0o666)

    retry = live.cli("config", "publish", "--root", str(root), "--request-id", "hostile-rec")
    assert retry["exit_code"] == 0, retry
    assert int(retry["data"]["revision_id"]) == revision
    assert _revision(live) == revision


def test_publish_operation_is_actor_scoped_and_read_only(
    live: LiveConfiguration, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    root = _publish_root(live, "actor-scope")
    first = live.cli("config", "publish", "--root", str(root), "--request-id", "actor-rec")
    assert first["exit_code"] == 0, first
    revision = int(first["data"]["revision_id"])

    async def run() -> None:
        deployer, _common_deployer, deployer_channel = live.stubs("deployer")
        ops, _common_ops, ops_channel = live.stubs("ops")
        try:
            # Another actor's request identity is invisible here.
            other = await ops.GetPublishOperation(
                pb.GetPublishOperationRequest(request_id="actor-rec")
            )
            assert other.found is False

            # The owner recovers its own immutable Stage/Commit identity.
            mine = await deployer.GetPublishOperation(
                pb.GetPublishOperationRequest(request_id="actor-rec")
            )
            assert mine.found is True
            assert mine.committed is True
            assert int(mine.committed_revision_id) == revision
            assert int(mine.expected_revision_id) < revision
            assert mine.candidate_id
            assert mine.manifest_sha256

            # Query RPCs never mutate the repository.
            for _ in range(3):
                await deployer.GetPublishOperation(
                    pb.GetPublishOperationRequest(request_id="actor-rec")
                )
                repeated = await deployer.GetCurrentRevision(pb.GetCurrentRevisionRequest())
                assert int(repeated.revision_id) == revision
        finally:
            await deployer_channel.close()
            await ops_channel.close()

    asyncio.run(run())


def test_same_request_id_across_actors_stays_isolated(
    live: LiveConfiguration, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two actors may use one request-id as two independent publication identities."""
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    root = _publish_root(live, "actor-shared")
    first = live.cli("config", "publish", "--root", str(root), "--request-id", "shared-rec")
    assert first["exit_code"] == 0, first
    revision = int(first["data"]["revision_id"])

    async def run() -> None:
        ops, _common_ops, ops_channel = live.stubs("ops")
        try:
            staged = await ops.CreateCandidate(
                pb.CreateCandidateRequest(
                    request_id="shared-rec-stage",
                    expected_revision_id=revision,
                    documents=[_collector_tasks_document("actor-shared")],
                )
            )
            assert staged.valid, staged
            committed = await ops.PublishCandidate(
                pb.PublishCandidateRequest(
                    candidate_id=staged.candidate_id,
                    expected_revision_id=revision,
                    request_id="shared-rec-commit",
                )
            )
            assert int(committed.revision_id) == revision
            mine = await ops.GetPublishOperation(
                pb.GetPublishOperationRequest(request_id="shared-rec")
            )
            assert mine.found is True
            assert mine.candidate_id == staged.candidate_id
        finally:
            await ops_channel.close()

    asyncio.run(run())
    # The deployer's identity for the same request-id is untouched.
    assert _revision(live) == revision


def test_publication_replay_record_is_immutable_and_corruption_fails_closed(
    live: LiveConfiguration, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    root = _publish_root(live, "corrupt-record")
    result = live.cli("config", "publish", "--root", str(root), "--request-id", "corrupt-rec")
    assert result["exit_code"] == 0, result

    # Stored Stage/Commit replays are immutable: UPDATE and DELETE are rejected
    # by schema triggers, so a corrupted identity cannot replace a good one.
    with sqlite3.connect(live.database_path) as connection:
        with pytest.raises(sqlite3.IntegrityError, match="immutable configuration record"):
            connection.execute(
                "UPDATE idempotency_requests SET response_json = '{}' "
                "WHERE operation = 'CreateCandidate' AND request_id = 'corrupt-rec-stage'"
            )
        with pytest.raises(sqlite3.IntegrityError, match="immutable configuration record"):
            connection.execute(
                "DELETE FROM idempotency_requests "
                "WHERE operation = 'CreateCandidate' AND request_id = 'corrupt-rec-stage'"
            )

    # A corrupted record that reached the table must fail closed on recovery.
    with sqlite3.connect(live.database_path) as connection:
        connection.execute(
            "INSERT INTO idempotency_requests VALUES (?, ?, ?, ?, ?, ?)",
            (
                "client-deployer",
                "CreateCandidate",
                "injected-corrupt-stage",
                "deadbeef" * 8,
                "{}",
                "2026-01-01T00:00:00+00:00",
            ),
        )
        connection.commit()

    async def run() -> None:
        deployer, _common, channel = live.stubs("deployer")
        try:
            with pytest.raises(grpc.aio.AioRpcError) as caught:
                await deployer.GetPublishOperation(
                    pb.GetPublishOperationRequest(request_id="injected-corrupt")
                )
            assert caught.value.code() == grpc.StatusCode.INTERNAL
        finally:
            await channel.close()

    asyncio.run(run())


def test_expired_candidate_retry_fails_closed(
    live: LiveConfiguration, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    root = _publish_root(live, "expired-candidate")
    instances = root / "instances"

    async def run() -> None:
        deployer, _common, channel = live.stubs("deployer")
        try:
            current = await deployer.GetCurrentRevision(pb.GetCurrentRevisionRequest())
            base = int(current.revision_id)
            document = pb.ConfigDocumentInput(
                config_id=pb.ConfigId(config_type="collector_tasks", config_id="expired-candidate"),
                file_name="collector_tasks_expired-candidate_v1.0.0.yaml",
                yaml_bytes=(
                    instances / "collector_tasks_expired-candidate_v1.0.0.yaml"
                ).read_bytes(),
                relative_path="instances/collector_tasks_expired-candidate_v1.0.0.yaml",
            )
            staged = await deployer.CreateCandidate(
                pb.CreateCandidateRequest(
                    request_id="expired-rec-stage",
                    expected_revision_id=base,
                    documents=[document],
                )
            )
            assert staged.valid, staged

            # Force the staged candidate past its TTL.
            with sqlite3.connect(live.database_path) as connection:
                connection.execute(
                    "UPDATE candidates SET expires_at = '2000-01-01T00:00:00+00:00' "
                    "WHERE candidate_id = ?",
                    (staged.candidate_id,),
                )
                connection.commit()

            with pytest.raises(grpc.aio.AioRpcError) as caught:
                await deployer.PublishCandidate(
                    pb.PublishCandidateRequest(
                        candidate_id=staged.candidate_id,
                        expected_revision_id=base,
                        request_id="expired-rec-commit",
                    )
                )
            assert caught.value.code() == grpc.StatusCode.FAILED_PRECONDITION
            assert "expired" in (caught.value.details() or "")
        finally:
            await channel.close()

    asyncio.run(run())
