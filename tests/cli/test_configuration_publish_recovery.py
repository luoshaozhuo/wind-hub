"""CLI publish recovery after a lost commit response."""

from __future__ import annotations

from typing import Any

import grpc
import pytest

from contracts import configuration_repository_pb2 as pb

pytestmark = pytest.mark.contract


def test_publish_same_request_id_recovers_after_commit_response_loss(
    cli_env: Any, tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The publish journal must never touch the real user HOME.
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    root = tmp_path / "root"
    services = root / "services"
    services.mkdir(parents=True)
    (services / "service_storage-main_v1.1.0.yaml").write_text(
        "schema_version: 2\nfile_version: 1.1.0\nservice_id: storage-main\n",
        encoding="utf-8",
    )
    state = {"revision": 0, "base_revision": 0, "staged": False, "committed": False}
    service = "ConfigurationRepositoryService"

    async def recover(
        request: pb.GetPublishOperationRequest, _context: Any
    ) -> pb.GetPublishOperationResponse:
        # Actor-scoped replay: the staged identity survives any local CLI state.
        if not state["staged"]:
            return pb.GetPublishOperationResponse(found=False)
        return pb.GetPublishOperationResponse(
            found=True,
            expected_revision_id=state["base_revision"],
            candidate_id="candidate-1",
            committed=state["committed"],
            committed_revision_id=state["revision"] if state["committed"] else 0,
        )

    async def current(_request: Any, _context: Any) -> pb.GetCurrentRevisionResponse:
        return pb.GetCurrentRevisionResponse(revision_id=state["revision"])

    async def create(
        request: pb.CreateCandidateRequest, context: Any
    ) -> pb.CreateCandidateResponse:
        if request.request_id == "publish-recovery-stage":
            if state["base_revision"] != request.expected_revision_id:
                await context.abort(
                    grpc.StatusCode.ALREADY_EXISTS,
                    "same stage request has a different expected revision",
                )
            state["base_revision"] = request.expected_revision_id
            state["staged"] = True
        return pb.CreateCandidateResponse(valid=True, candidate_id="candidate-1")

    async def commit(
        _request: pb.PublishCandidateRequest, _context: Any
    ) -> pb.PublishCandidateResponse:
        # The first commit succeeds, but the caller loses this response.
        state["revision"] = 1
        state["committed"] = True
        return pb.PublishCandidateResponse(revision_id=1, already_applied=False)

    for method, behavior in (
        ("GetPublishOperation", recover),
        ("GetCurrentRevision", current),
        ("CreateCandidate", create),
        ("PublishCandidate", commit),
    ):
        cli_env.server.respond(cli_env.server.method_path(service, method), behavior)

    arguments = ("config", "publish", "--root", str(root), "--request-id", "publish-recovery")
    first = cli_env.invoke(*arguments)
    assert first.exit_code == 0, first.stdout

    # Retry must replay the original stage/commit identities and recover revision 1.
    retry = cli_env.invoke(*arguments)
    assert retry.exit_code == 0, retry.stdout
    assert retry.json()["data"]["revision_id"] == 1


def test_publish_recovers_after_stage_response_loss(
    cli_env: Any, tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    root = tmp_path / "root"
    (root / "services").mkdir(parents=True)
    (root / "services" / "service_storage-main_v1.1.0.yaml").write_text(
        "schema_version: 2\nfile_version: 1.1.0\nservice_id: storage-main\n",
        encoding="utf-8",
    )
    state = {"revision": 0, "stage_failed": True, "staged": False, "committed": False}
    service = "ConfigurationRepositoryService"

    async def recover(
        request: pb.GetPublishOperationRequest, _context: Any
    ) -> pb.GetPublishOperationResponse:
        if not state["staged"]:
            return pb.GetPublishOperationResponse(found=False)
        return pb.GetPublishOperationResponse(
            found=True,
            expected_revision_id=0,
            candidate_id="candidate-stage",
            committed=state["committed"],
            committed_revision_id=state["revision"] if state["committed"] else 0,
        )

    async def current(_request: Any, _context: Any) -> pb.GetCurrentRevisionResponse:
        return pb.GetCurrentRevisionResponse(revision_id=state["revision"])

    async def create(
        request: pb.CreateCandidateRequest, context: Any
    ) -> pb.CreateCandidateResponse:
        # The first stage RPC is lost after the server commits the candidate.
        if state["stage_failed"]:
            state["stage_failed"] = False
            state["staged"] = True
            await context.abort(grpc.StatusCode.UNAVAILABLE, "stage response lost")
        return pb.CreateCandidateResponse(valid=True, candidate_id="candidate-stage")

    async def commit(
        _request: pb.PublishCandidateRequest, _context: Any
    ) -> pb.PublishCandidateResponse:
        state["revision"] = 1
        state["committed"] = True
        return pb.PublishCandidateResponse(revision_id=1, already_applied=False)

    for method, behavior in (
        ("GetPublishOperation", recover),
        ("GetCurrentRevision", current),
        ("CreateCandidate", create),
        ("PublishCandidate", commit),
    ):
        cli_env.server.respond(cli_env.server.method_path(service, method), behavior)

    arguments = ("config", "publish", "--root", str(root), "--request-id", "stage-recovery")
    first = cli_env.invoke(*arguments)
    assert first.exit_code == 3, first.stdout  # UNAVAILABLE maps to DEADLINE/UNKNOWN

    retry = cli_env.invoke(*arguments)
    assert retry.exit_code == 0, retry.stdout
    assert retry.json()["data"]["revision_id"] == 1
