"""Manifest signer is a safe operator tool, not a replacement for real INT."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest

from tests.cross_module import attest_manifest

pytestmark = [pytest.mark.unit, pytest.mark.functional, pytest.mark.safety]


def _draft() -> dict[str, Any]:
    return {
        "isolated": True,
        "run_id": "int-20261210-unique-test",
        "project": "windhub-int-business-20261210-unique-test",
        "roles": {
            "configuration": {
                "container": "int-configuration",
                "project": "windhub-int-config-20261210-unique-test",
                "endpoint": "127.0.0.1:50051",
                "token_env": "WIND_HUB_INT_CONFIGURATION_TOKEN",
            },
            "generator": {
                "container": "int-generator",
                "project": "windhub-int-business-20261210-unique-test",
            },
        },
        "segments": {},
    }


def test_signer_uses_real_inspected_container_image_and_configuration_hash(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    inspected: list[tuple[str, str]] = []

    def inspect(container: str, project: str) -> dict[str, Any]:
        inspected.append((container, project))
        return {
            "State": {"Running": True},
            "Image": "sha256:" + "a" * 64,
            "Config": {"Labels": {"org.opencontainers.image.revision": "b" * 40}},
        }

    monkeypatch.setattr(attest_manifest, "docker_inspect", inspect)
    monkeypatch.setattr(attest_manifest, "_git_sha", lambda: "b" * 40)
    monkeypatch.setattr(attest_manifest, "_configuration_hash", lambda _entry: "c" * 64)
    signed = attest_manifest.attest(_draft())
    assert signed["source_sha"] == "b" * 40
    assert signed["config_hash"] == "c" * 64
    assert signed["roles"]["generator"]["image_id"] == "sha256:" + "a" * 64
    assert len(inspected) == 2


@pytest.mark.parametrize(
    "mutation",
    [
        lambda d: d.update(project="windhub-business"),
        lambda d: d.update(project="windhub-int-other-unique-run"),
        lambda d: d["roles"]["generator"].update(project="windhub-int-unsafe-other"),
        lambda d: d["roles"]["generator"].update(container="REPLACE_DOCKER_NAME"),
    ],
)
def test_signer_rejects_nonisolated_or_unprovisioned_inputs(
    monkeypatch: pytest.MonkeyPatch, mutation: Any
) -> None:
    monkeypatch.setattr(
        attest_manifest,
        "docker_inspect",
        lambda _container, _project: {
            "State": {"Running": True},
            "Image": "sha256:" + "a" * 64,
            "Config": {"Labels": {"org.opencontainers.image.revision": "b" * 40}},
        },
    )
    monkeypatch.setattr(attest_manifest, "_git_sha", lambda: "b" * 40)
    monkeypatch.setattr(attest_manifest, "_configuration_hash", lambda _entry: "c" * 64)
    draft = deepcopy(_draft())
    mutation(draft)
    with pytest.raises(AssertionError):
        attest_manifest.attest(draft)


def test_signer_refuses_stopped_real_container(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(attest_manifest, "_git_sha", lambda: "b" * 40)
    monkeypatch.setattr(
        attest_manifest,
        "docker_inspect",
        lambda _container, _project: {
            "State": {"Running": False},
            "Image": "sha256:" + "a" * 64,
        },
    )
    with pytest.raises(AssertionError, match="not running"):
        attest_manifest.attest(_draft())


def test_signer_refuses_image_built_from_other_commit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        attest_manifest,
        "docker_inspect",
        lambda _container, _project: {
            "State": {"Running": True},
            "Image": "sha256:" + "a" * 64,
            "Config": {"Labels": {"org.opencontainers.image.revision": "d" * 40}},
        },
    )
    monkeypatch.setattr(attest_manifest, "_git_sha", lambda: "b" * 40)
    with pytest.raises(AssertionError, match="image revision"):
        attest_manifest.attest(_draft())
