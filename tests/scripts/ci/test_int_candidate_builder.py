"""INT OCI provenance builder must never use a dirty tree or production tags."""

from __future__ import annotations

import pytest

from tests.cross_module import build_candidate

pytestmark = [pytest.mark.unit, pytest.mark.functional, pytest.mark.safety]


def test_int_builder_binds_source_revision_and_image_identity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sha = "a" * 40
    commands: list[tuple[str, ...]] = []

    def invoke(*args: str) -> str:
        commands.append(args)
        if args[:2] == ("git", "rev-parse"):
            return sha
        if args[:2] == ("git", "status"):
            return ""
        if args[:2] == ("docker", "build"):
            return ""
        if args[-2] == "{{.Id}}" and args[-1].startswith("windhub-int:" + sha[:12] + "-"):
            return "sha256:" + "b" * 64
        return sha

    monkeypatch.setattr(build_candidate, "_run", invoke)
    image, source, tag = build_candidate.build()
    assert (image, source) == ("sha256:" + "b" * 64, sha)
    build = next(cmd for cmd in commands if cmd[:2] == ("docker", "build"))
    assert f"WIND_HUB_SOURCE_SHA={sha}" in build
    assert tag in build
    assert build_candidate.build()[2] != tag
    assert "windhub-business" not in " ".join(build)


def test_dirty_tree_cannot_be_misrepresented_as_a_pinned_image(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    commands: list[tuple[str, ...]] = []

    def invoke(*args: str) -> str:
        commands.append(args)
        if args[:2] == ("git", "rev-parse"):
            return "a" * 40
        return " M src/deployment/service.py"

    monkeypatch.setattr(build_candidate, "_run", invoke)
    with pytest.raises(AssertionError, match="clean committed tree"):
        build_candidate.build()
    assert not any(cmd[:2] == ("docker", "build") for cmd in commands)


@pytest.mark.parametrize(
    ("image_id", "revision", "reason"),
    [
        ("not-a-sha256-id", "a" * 40, "AssertionError"),
        ("sha256:" + "b" * 64, "f" * 40, "provenance"),
    ],
)
def test_builder_rejects_invalid_image_identity_or_revision(
    monkeypatch: pytest.MonkeyPatch,
    image_id: str,
    revision: str,
    reason: str,
) -> None:
    sha = "a" * 40

    def invoke(*args: str) -> str:
        if args[:2] == ("git", "rev-parse"):
            return sha
        if args[:2] == ("git", "status"):
            return ""
        if args[:2] == ("docker", "build"):
            return ""
        if args[-2] == "{{.Id}}" and args[-1].startswith("windhub-int:" + sha[:12] + "-"):
            return image_id
        return revision

    monkeypatch.setattr(build_candidate, "_run", invoke)
    with pytest.raises(AssertionError, match="provenance" if reason == "provenance" else None):
        build_candidate.build()
