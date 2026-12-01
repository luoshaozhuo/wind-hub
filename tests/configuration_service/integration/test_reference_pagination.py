"""ListReferences snapshot pagination over the real SQLite Repository (D6-R3 §8).

The first page fixes an immutable watermark; every later page is served from
that snapshot even while new references are committed concurrently. Cursors are
HMAC-signed and bound to one (version, direction) walk.
"""

from __future__ import annotations

import asyncio
import base64
import json
from uuid import uuid4

import grpc
import pytest
import yaml

from contracts import configuration_repository_pb2 as pb
from tests.configuration_service.integration.test_repository_rpc import document
from tests.support.configuration_live import LiveConfiguration

pytestmark = [pytest.mark.integration, pytest.mark.real_service]


async def _current_revision(repository) -> int:
    response = await repository.GetCurrentRevision(pb.GetCurrentRevisionRequest())
    return int(response.revision_id)


async def _stage_and_publish(repository, request_id: str, revision: int | None, documents):
    if revision is None:
        revision = await _current_revision(repository)
    request_id = f"{request_id}-{uuid4().hex[:8]}"
    staged = await repository.CreateCandidate(
        pb.CreateCandidateRequest(
            request_id=f"{request_id}-create",
            expected_revision_id=revision,
            documents=documents,
        )
    )
    assert staged.valid, staged
    result = await repository.PublishCandidate(
        pb.PublishCandidateRequest(
            request_id=f"{request_id}-publish",
            candidate_id=staged.candidate_id,
            expected_revision_id=revision,
        )
    )
    return result


def _with_sources(item, dependencies: list[tuple[str, str]]) -> pb.ConfigDocumentInput:
    payload = yaml.safe_load(item.yaml_bytes)
    payload["config_sources"] = [
        {"config_type": "collector_tasks", "config_id": name, "file_version": version}
        for name, version in dependencies
    ]
    item.yaml_bytes = yaml.safe_dump(payload).encode()
    return item


async def _build_fan_out(repository, tag: str, *, dependency_count: int = 5) -> tuple[str, int]:
    """One version with many outbound edges plus a base revision.

    Every test publishes a distinct tagged universe so repeated runs against
    the shared live service are real publications, not no-op replays.
    """
    dependencies = [document(f"dep-{tag}-{index}", "1.0.0") for index in range(dependency_count)]
    consumer = _with_sources(
        document(f"consumer-{tag}", "1.0.0"),
        [(f"dep-{tag}-{index}", "1.0.0") for index in range(dependency_count)],
    )
    published = await _stage_and_publish(
        repository, f"fanout-{tag}", None, [*dependencies, consumer]
    )
    version_id = next(
        item.version_id
        for item in published.published
        if item.config_id.config_id == f"consumer-{tag}"
    )
    return version_id, published.revision_id


async def _walk(repository, version_id: str, *, page_size: int, token: str = ""):
    seen: list[tuple[str, str, str]] = []
    pages = 0
    while True:
        response = await repository.ListReferences(
            pb.ListReferencesRequest(
                version_id=version_id,
                direction=pb.REFERENCE_DIRECTION_OUTBOUND,
                page_size=page_size,
                page_token=token,
            )
        )
        pages += 1
        seen.extend(
            (edge.source_version_id, edge.target_version_id, edge.relation)
            for edge in response.edges
        )
        token = response.next_page_token
        if not token:
            return seen, pages, ""


@pytest.mark.asyncio
async def test_multi_page_walk_is_complete_and_unique(live: LiveConfiguration) -> None:
    repository, _common, channel = live.stubs("deployer")
    try:
        version_id, _revision = await _build_fan_out(repository, "walk")
        seen, pages, token = await _walk(repository, version_id, page_size=2)
        assert pages == 3, f"expected 3 pages for 5 edges at page_size=2, got {pages}"
        assert token == ""
        assert len(seen) == 5
        assert len(set(seen)) == 5, "duplicate edges across pages"
    finally:
        await channel.close()


@pytest.mark.asyncio
async def test_first_page_freezes_watermark_against_later_commits(
    live: LiveConfiguration,
) -> None:
    repository, _common, channel = live.stubs("deployer")
    try:
        version_id, _revision = await _build_fan_out(repository, "freeze")
        first = await repository.ListReferences(
            pb.ListReferencesRequest(
                version_id=version_id,
                direction=pb.REFERENCE_DIRECTION_OUTBOUND,
                page_size=2,
            )
        )
        assert len(first.edges) == 2
        assert first.next_page_token

        # A concurrent publication adds new references mid-walk. The full root
        # republishes the pinned universe plus one new referenced document.
        await _build_fan_out(repository, "freeze-extra", dependency_count=6)

        # Every remaining page is served from the first-page snapshot: the new
        # edges never leak in and the original five are neither lost nor doubled.
        edges = [
            (edge.source_version_id, edge.target_version_id, edge.relation) for edge in first.edges
        ]
        token = first.next_page_token
        while token:
            page = await repository.ListReferences(
                pb.ListReferencesRequest(
                    version_id=version_id,
                    direction=pb.REFERENCE_DIRECTION_OUTBOUND,
                    page_size=2,
                    page_token=token,
                )
            )
            edges.extend(
                (edge.source_version_id, edge.target_version_id, edge.relation)
                for edge in page.edges
            )
            token = page.next_page_token
        assert len(edges) == 5
        assert len(set(edges)) == 5
    finally:
        await channel.close()


@pytest.mark.asyncio
async def test_same_cursor_replay_is_deterministic(live: LiveConfiguration) -> None:
    repository, _common, channel = live.stubs("deployer")
    try:
        version_id, _revision = await _build_fan_out(repository, "replay")
        first = await repository.ListReferences(
            pb.ListReferencesRequest(
                version_id=version_id,
                direction=pb.REFERENCE_DIRECTION_OUTBOUND,
                page_size=2,
            )
        )
        token = first.next_page_token
        replay = [
            await repository.ListReferences(
                pb.ListReferencesRequest(
                    version_id=version_id,
                    direction=pb.REFERENCE_DIRECTION_OUTBOUND,
                    page_size=2,
                    page_token=token,
                )
            )
            for _ in range(3)
        ]
        payloads = {
            (
                tuple(
                    (edge.source_version_id, edge.target_version_id, edge.relation)
                    for edge in response.edges
                ),
                response.next_page_token,
            )
            for response in replay
        }
        assert len(payloads) == 1, "replayed cursor returned inconsistent pages"
    finally:
        await channel.close()


@pytest.mark.asyncio
async def test_cursor_is_bound_to_version_and_direction(live: LiveConfiguration) -> None:
    repository, _common, channel = live.stubs("deployer")
    try:
        version_id, _revision = await _build_fan_out(repository, "bind")
        first = await repository.ListReferences(
            pb.ListReferencesRequest(
                version_id=version_id,
                direction=pb.REFERENCE_DIRECTION_OUTBOUND,
                page_size=2,
            )
        )
        token = first.next_page_token
        assert token

        other = document("other-bind", "1.0.0")
        published = await _stage_and_publish(repository, "other-version", None, [other])
        other_version = published.published[0].version_id

        with pytest.raises(grpc.aio.AioRpcError) as wrong_version:
            await repository.ListReferences(
                pb.ListReferencesRequest(
                    version_id=other_version,
                    direction=pb.REFERENCE_DIRECTION_OUTBOUND,
                    page_size=2,
                    page_token=token,
                )
            )
        assert wrong_version.value.code() == grpc.StatusCode.INVALID_ARGUMENT

        with pytest.raises(grpc.aio.AioRpcError) as wrong_direction:
            await repository.ListReferences(
                pb.ListReferencesRequest(
                    version_id=version_id,
                    direction=pb.REFERENCE_DIRECTION_INBOUND,
                    page_size=2,
                    page_token=token,
                )
            )
        assert wrong_direction.value.code() == grpc.StatusCode.INVALID_ARGUMENT
    finally:
        await channel.close()


@pytest.mark.asyncio
async def test_tampered_watermark_breaks_the_signature(live: LiveConfiguration) -> None:
    repository, _common, channel = live.stubs("deployer")
    try:
        version_id, _revision = await _build_fan_out(repository, "tamper")
        first = await repository.ListReferences(
            pb.ListReferencesRequest(
                version_id=version_id,
                direction=pb.REFERENCE_DIRECTION_OUTBOUND,
                page_size=2,
            )
        )
        raw = base64.urlsafe_b64decode(first.next_page_token.encode())
        signature, payload = raw[:32], raw[32:]
        document = json.loads(payload)
        document["watermark"] = document["watermark"] + 1000
        forged = base64.urlsafe_b64encode(
            signature + json.dumps(document, separators=(",", ":"), sort_keys=True).encode()
        ).decode()

        with pytest.raises(grpc.aio.AioRpcError) as caught:
            await repository.ListReferences(
                pb.ListReferencesRequest(
                    version_id=version_id,
                    direction=pb.REFERENCE_DIRECTION_OUTBOUND,
                    page_size=2,
                    page_token=forged,
                )
            )
        assert caught.value.code() == grpc.StatusCode.INVALID_ARGUMENT
    finally:
        await channel.close()


@pytest.mark.asyncio
async def test_invalid_watermark_and_position_are_rejected(live: LiveConfiguration) -> None:
    repository, _common, channel = live.stubs("deployer")
    try:
        version_id, _revision = await _build_fan_out(repository, "invalid")
        first = await repository.ListReferences(
            pb.ListReferencesRequest(
                version_id=version_id,
                direction=pb.REFERENCE_DIRECTION_OUTBOUND,
                page_size=2,
            )
        )
        assert first.next_page_token

        # Reproduce the cursor body with invalid fields while keeping the outer
        # base64 shape; the signed decode still rejects each malformed document.
        for patch in (
            {"watermark": -1},
            {"watermark": "high"},
            {"after": ["only-one"]},
            {"after": [1, 2, 3]},
            {"version": "other"},
            {
                "inbound": not json.loads(
                    base64.urlsafe_b64decode(first.next_page_token.encode())[32:]
                )["inbound"]
            },
        ):
            raw = base64.urlsafe_b64decode(first.next_page_token.encode())
            body = json.loads(raw[32:])
            body.update(patch)
            forged = base64.urlsafe_b64encode(
                raw[:32] + json.dumps(body, separators=(",", ":"), sort_keys=True).encode()
            ).decode()
            with pytest.raises(grpc.aio.AioRpcError) as caught:
                await repository.ListReferences(
                    pb.ListReferencesRequest(
                        version_id=version_id,
                        direction=pb.REFERENCE_DIRECTION_OUTBOUND,
                        page_size=2,
                        page_token=forged,
                    )
                )
            assert caught.value.code() == grpc.StatusCode.INVALID_ARGUMENT, patch
    finally:
        await channel.close()


@pytest.mark.asyncio
async def test_empty_result_and_last_page_have_no_cursor(live: LiveConfiguration) -> None:
    repository, _common, channel = live.stubs("deployer")
    try:
        lonely = await _stage_and_publish(
            repository, "lonely", None, [document("lonely-empty", "1.0.0")]
        )
        version_id = lonely.published[0].version_id
        empty = await repository.ListReferences(
            pb.ListReferencesRequest(
                version_id=version_id,
                direction=pb.REFERENCE_DIRECTION_OUTBOUND,
                page_size=2,
            )
        )
        assert empty.edges == []
        assert empty.next_page_token == ""

        fan_out, _revision = await _build_fan_out(repository, "lastpage")
        _seen, _pages, token = await _walk(repository, fan_out, page_size=2)
        assert token == ""
    finally:
        await channel.close()


@pytest.mark.asyncio
async def test_concurrent_commits_keep_walk_stable(live: LiveConfiguration) -> None:
    repository, _common, channel = live.stubs("deployer")
    try:
        version_id, _revision = await _build_fan_out(repository, "stable")
        first = await repository.ListReferences(
            pb.ListReferencesRequest(
                version_id=version_id,
                direction=pb.REFERENCE_DIRECTION_OUTBOUND,
                page_size=2,
            )
        )
        edges = [
            (edge.source_version_id, edge.target_version_id, edge.relation) for edge in first.edges
        ]
        token = first.next_page_token

        async def churn(index: int) -> None:
            dep = document(f"churn-stable-{index}", "1.0.0")
            for attempt in range(10):
                try:
                    await _stage_and_publish(repository, f"churn-{index}", None, [dep])
                    return
                except grpc.aio.AioRpcError as exc:
                    if exc.code() != grpc.StatusCode.ABORTED or attempt == 9:
                        raise

        consumers = [asyncio.create_task(churn(index)) for index in range(3)]
        while token:
            page = await repository.ListReferences(
                pb.ListReferencesRequest(
                    version_id=version_id,
                    direction=pb.REFERENCE_DIRECTION_OUTBOUND,
                    page_size=2,
                    page_token=token,
                )
            )
            edges.extend(
                (edge.source_version_id, edge.target_version_id, edge.relation)
                for edge in page.edges
            )
            token = page.next_page_token
        await asyncio.gather(*consumers)

        assert len(edges) == 5
        assert len(set(edges)) == 5, "concurrent commits leaked into a frozen walk"
    finally:
        await channel.close()
