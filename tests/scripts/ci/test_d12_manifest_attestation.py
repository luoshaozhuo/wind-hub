"""Independent unit checks for D12 live deployment attestation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from tests.e2e import attest_manifest as signer

pytestmark = [pytest.mark.unit, pytest.mark.functional, pytest.mark.safety]

_SHA = "a" * 40
_IMAGE = "sha256:" + "b" * 64
_VENDOR = "sha256:" + "c" * 64
_RUN = "d10-abcdefghijkl"
_SUFFIX = "abcdefghijkl"


def _draft() -> dict[str, Any]:
    return {
        "isolated": True,
        "run_id": _RUN,
        "business_project": f"windhub-d12-business-{_SUFFIX}",
        "configuration_project": f"windhub-d12-config-{_SUFFIX}",
        "infrastructure_project": f"windhub-d12-infra-{_SUFFIX}",
        "configuration": {
            "container": "config",
            "endpoint": "127.0.0.1:50123",
            "token_env": "WIND_HUB_D12_CONFIGURATION_TOKEN",
            "schema_version": "2.4.0",
            "expected_config_hash": "REPLACE_ACTUAL_CONFIG_HASH",
        },
        "generator": {
            "container": "generator",
            "device_id": "wtg-1",
            "point_id": "p-1",
        },
        "commander": {
            "container": "commander",
            "token_env": "WIND_HUB_D12_COMMANDER_TOKEN",
            "gateway_query_token_env": "WIND_HUB_D12_GATEWAY_QUERY_TOKEN",
        },
        "gateway_g1": {"container": "g1"},
        "gateway_g2": {"container": "g2"},
        "storage": {
            "container": "storage",
            "device_id": "wtg-1",
            "point_id": "p-1",
        },
        "services": {
            name: {"container": name} for name in ("collector-reliable", "sink", "storage")
        },
        "nats": {"container": "nats"},
        "kafka": {"container": "kafka"},
        "redis": {"container": "redis"},
        "tdengine": {"container": "tdengine"},
        "dcems": {
            "compose_project": f"windhub-d12-dcems-{_SUFFIX}",
            "server_container": "vendor-server",
            "db_container": "vendor-db",
        },
        "scenarios": {f"E2E-{i:02d}": {} for i in range(1, 7)},
        "control_cases": {f"CTRL-{i:02d}": {} for i in range(1, 7)},
        "control_safety": {f"CTRL-{i:02d}": {} for i in range(7, 11)},
        "source_sha": "REPLACE_COMMIT_SHA",
        "first_party_image_id": "REPLACE_FIRST_PARTY_ID",
        "vendor_image_id": "REPLACE_VENDOR_ID",
    }


def _observations(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    calls: list[tuple[str, str]] = []

    def observed(name: str, project: str) -> tuple[str, dict[str, object]]:
        calls.append((name, project))
        vendor = name.startswith("vendor-")
        return (
            _VENDOR if vendor else _IMAGE,
            {"Config": {"Labels": {"org.opencontainers.image.revision": _SHA}}},
        )

    monkeypatch.setattr(signer, "_git_sha", lambda: _SHA)
    monkeypatch.setattr(signer, "_image_identity", observed)
    monkeypatch.setattr(
        signer,
        "_configuration_identity",
        lambda _entry: ("2.4.0", "d" * 64),
    )
    return calls


def test_d12_attestation_binds_all_real_roles_and_live_hash(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = _observations(monkeypatch)
    draft = _draft()
    signed = signer.attest(draft)
    assert signed["source_sha"] == _SHA
    assert signed["first_party_image_id"] == _IMAGE
    assert signed["vendor_image_id"] == _VENDOR
    assert signed["configuration"]["expected_config_hash"] == "d" * 64
    assert draft["source_sha"] == "REPLACE_COMMIT_SHA"
    assert len(calls) == 14
    assert ("collector-reliable", draft["business_project"]) in calls
    assert ("config", draft["configuration_project"]) in calls
    assert ("vendor-server", draft["dcems"]["compose_project"]) in calls
    assert ("vendor-db", draft["dcems"]["compose_project"]) in calls


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (lambda d: d.update({"isolated": False}), "isolated"),
        (lambda d: d.update({"business_project": d["configuration_project"]}), "separate"),
        (lambda d: d["services"].pop("storage"), "required"),
        (lambda d: d["scenarios"].pop("E2E-06"), "scenarios"),
        (lambda d: d["storage"].update({"point_id": "p-2"}), "device/point"),
        (lambda d: d["services"]["storage"].update({"container": "other"}), "device/point"),
        (lambda d: d["generator"].update({"scenario_id": "REPLACE_SCENARIO"}), "placeholder"),
        (lambda d: d["dcems"].update({"compose_project": d["business_project"]}), "separate"),
        (lambda d: d["configuration"].update({"schema_version": "1.0.0"}), "schema"),
    ],
)
def test_attestation_rejects_missing_isolation_or_real_inputs(
    monkeypatch: pytest.MonkeyPatch,
    change: Any,
    reason: str,
) -> None:
    _observations(monkeypatch)
    draft = _draft()
    change(draft)
    with pytest.raises(ValueError, match=reason):
        signer.attest(draft)


def test_attestation_rejects_wrong_candidate_revision(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _observations(monkeypatch)

    def wrong(_name: str, _project: str) -> tuple[str, dict[str, object]]:
        return _IMAGE, {"Config": {"Labels": {"org.opencontainers.image.revision": "x" * 40}}}

    monkeypatch.setattr(signer, "_image_identity", wrong)
    with pytest.raises(ValueError, match="revision"):
        signer.attest(_draft())


def test_attestation_rejects_mixed_first_party_images(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _observations(monkeypatch)

    def mixed(name: str, _project: str) -> tuple[str, dict[str, object]]:
        image = _VENDOR if name == "generator" else _IMAGE
        return image, {"Config": {"Labels": {"org.opencontainers.image.revision": _SHA}}}

    monkeypatch.setattr(signer, "_image_identity", mixed)
    with pytest.raises(ValueError, match="different OCI images"):
        signer.attest(_draft())


def test_attestation_signer_never_overwrites_existing_file(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    draft = tmp_path / "draft.json"
    output = tmp_path / "signed.json"
    draft.write_text(json.dumps(_draft()), encoding="utf-8")
    output.write_text("do not replace", encoding="utf-8")
    monkeypatch.setattr(
        "sys.argv",
        ["attest_manifest", "--draft", str(draft), "--output", str(output)],
    )
    with pytest.raises(FileExistsError, match="refusing to replace"):
        signer.main()
    assert output.read_text(encoding="utf-8") == "do not replace"


def test_attestation_signer_writes_private_file_without_secrets(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    _observations(monkeypatch)
    draft = tmp_path / "draft.json"
    output = tmp_path / "signed.json"
    draft.write_text(json.dumps(_draft()), encoding="utf-8")
    monkeypatch.setattr(
        "sys.argv",
        ["attest_manifest", "--draft", str(draft), "--output", str(output)],
    )
    assert signer.main() == 0
    assert output.stat().st_mode & 0o777 == 0o600
    signed = json.loads(output.read_text(encoding="utf-8"))
    assert signed["first_party_image_id"] == _IMAGE
    assert signed["configuration"]["expected_config_hash"] == "d" * 64


@pytest.mark.parametrize(
    ("running", "image", "reason"),
    [
        (False, _IMAGE, "not running"),
        (True, "latest", "invalid OCI image"),
    ],
)
def test_image_attestation_rejects_stopped_or_unpinned_real_container(
    monkeypatch: pytest.MonkeyPatch,
    running: bool,
    image: str,
    reason: str,
) -> None:
    monkeypatch.setattr(
        signer,
        "docker_inspect",
        lambda _name, _project: {"State": {"Running": running}, "Image": image},
    )
    with pytest.raises(ValueError, match=reason):
        signer._image_identity("test-container", f"windhub-d12-business-{_SUFFIX}")


def test_attestation_signer_rejects_symlink_draft(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    original = tmp_path / "draft.json"
    original.write_text(json.dumps(_draft()), encoding="utf-8")
    link = tmp_path / "linked-draft.json"
    link.symlink_to(original)
    output = tmp_path / "manifest.json"
    monkeypatch.setattr(
        "sys.argv",
        ["attest_manifest", "--draft", str(link), "--output", str(output)],
    )
    with pytest.raises(ValueError, match="regular operator-owned"):
        signer.main()
    assert not output.exists()


@pytest.mark.parametrize("reuse", [False, True])
def test_d12_requires_independent_gateway_query_identity(
    reuse: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    _observations(monkeypatch)
    draft = _draft()
    commander = draft["commander"]
    if reuse:
        commander["gateway_query_token_env"] = commander["token_env"]
    else:
        del commander["gateway_query_token_env"]
    with pytest.raises(ValueError, match="separate Gateway-scoped"):
        signer.attest(draft)
