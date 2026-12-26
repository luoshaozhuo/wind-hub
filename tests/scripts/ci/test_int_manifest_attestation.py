"""Manifest signer is a safe operator tool, not a replacement for real INT."""

from __future__ import annotations

import json
import os
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest

from tests.cross_module import attest_manifest
from tests.cross_module.requirements import DATA_SEGMENTS, REQUIRED_ROLES

pytestmark = [pytest.mark.unit, pytest.mark.functional, pytest.mark.safety]


@pytest.fixture(autouse=True)
def isolated_inputs(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in tuple(os.environ):
        if key.startswith(("WIND_HUB_INT_", "WIND_HUB_D12_", "WIND_HUB_TEST_TDENGINE_")):
            monkeypatch.delenv(key)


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
        "segments": {
            "XMOD-TC-004-01": {
                "protocols": {
                    protocol: {
                        "commander": {
                            "token_env": "WIND_HUB_INT_COMMANDER_TOKEN",
                            "gateway_query_token_env": "WIND_HUB_INT_GATEWAY_QUERY_TOKEN",
                        }
                    }
                    for protocol in ("modbus", "ads", "iec104")
                }
            }
        },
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


@pytest.mark.parametrize(
    ("ready", "config_hash"),
    [(False, "a" * 64), (True, "invalid-hash")],
)
def test_configuration_hash_rejects_unready_or_invalid_response(
    monkeypatch: pytest.MonkeyPatch, ready: bool, config_hash: str
) -> None:
    from types import SimpleNamespace

    class Channel:
        def __enter__(self) -> Channel:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

    class Stub:
        def __init__(self, _channel: object) -> None:
            pass

        def get_database_info(self, _request: object, **_kwargs: object) -> object:
            return SimpleNamespace(ready=ready, config_hash=config_hash)

    # Bind the generated gRPC method name only on this test-local stub.
    monkeypatch.setattr(Stub, "GetDatabaseInfo", Stub.get_database_info, raising=False)

    monkeypatch.setattr(attest_manifest.grpc, "insecure_channel", lambda _endpoint: Channel())
    monkeypatch.setattr(attest_manifest.config_rpc, "ConfigurationServiceStub", Stub)
    monkeypatch.setattr(attest_manifest, "require_token", lambda _name: "x" * 32)
    with pytest.raises(AssertionError):
        attest_manifest._configuration_hash(_draft()["roles"]["configuration"])


def test_manifest_main_creates_private_exclusive_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import os
    import stat
    import sys

    draft = tmp_path / "draft.json"
    output = tmp_path / "manifest.json"
    draft.write_text(json.dumps(_draft()), encoding="utf-8")
    monkeypatch.setattr(
        attest_manifest,
        "attest",
        lambda data, *, data_only: {**data, "source_sha": "a" * 40, "config_hash": "b" * 64},
    )
    monkeypatch.setattr(
        sys, "argv", ["attest_manifest", "--draft", str(draft), "--output", str(output)]
    )
    assert attest_manifest.main() == 0
    signed_output = capsys.readouterr().out
    assert "INT_MANIFEST_SIGNED=YES" in signed_output
    assert f"INT_MANIFEST_PATH={output}" in signed_output
    assert "INT_SOURCE_SHA=" + "a" * 40 in signed_output
    assert "INT_CONFIG_HASH=" + "b" * 64 in signed_output
    assert stat.S_IMODE(os.stat(output).st_mode) == 0o600
    with pytest.raises(FileExistsError):
        attest_manifest.main()
    symlink = tmp_path / "draft-link.json"
    symlink.symlink_to(draft)
    monkeypatch.setattr(
        sys,
        "argv",
        ["attest_manifest", "--draft", str(symlink), "--output", str(tmp_path / "other.json")],
    )
    with pytest.raises(ValueError, match="regular"):
        attest_manifest.main()
    assert not (tmp_path / "other.json").exists()
    assert Path(output).read_text(encoding="utf-8").strip().startswith("{")


def test_manifest_main_rejects_symlink_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import sys

    draft = tmp_path / "draft.json"
    draft.write_text(json.dumps(_draft()), encoding="utf-8")
    actual = tmp_path / "existing.json"
    actual.write_text("unchanged", encoding="utf-8")
    link = tmp_path / "output.json"
    link.symlink_to(actual)
    monkeypatch.setattr(
        sys, "argv", ["attest_manifest", "--draft", str(draft), "--output", str(link)]
    )
    with pytest.raises(FileExistsError):
        attest_manifest.main()
    assert actual.read_text(encoding="utf-8") == "unchanged"


@pytest.mark.parametrize("protocol", ["modbus", "ads", "iec104"])
def test_int_control_requires_each_protocol_and_query_identity(protocol: str) -> None:
    draft = _draft()
    variants = draft["segments"]["XMOD-TC-004-01"]["protocols"]
    commander = variants[protocol]["commander"]
    commander["gateway_query_token_env"] = commander["token_env"]
    with pytest.raises(ValueError, match=f"{protocol} lacks Gateway-scoped"):
        attest_manifest.attest(draft)
    del variants[protocol]
    with pytest.raises(ValueError, match="all three real PLC protocol"):
        attest_manifest.attest(draft)


def test_preflight_collects_all_missing_segments_without_disclosing_secrets(tmp_path, monkeypatch):
    from tests.support.qualification_preflight import manifest_issues

    name = "WIND_HUB_INT_MANIFEST"
    path = tmp_path / "candidate.json"
    monkeypatch.setenv(name, str(path))
    path.write_text('{"isolated":true,"source_sha":"private-value","roles":[]}', encoding="utf-8")
    issues = manifest_issues(name, "b" * 40)
    assert any("SHA mismatch" in item for item in issues)
    for segment in ("001", "003", "004"):
        for protocol in ("modbus", "ads", "iec104"):
            assert f"XMOD-TC-{segment}-01: missing {protocol}" in issues
    assert "private-value" not in str(issues)


def test_qualification_scopes_separate_r5_from_external_probe(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tests.support import qualification_preflight as preflight

    monkeypatch.setattr(preflight.shutil, "which", lambda name: None)
    monkeypatch.setattr(preflight, "mount_issues", lambda: ["mount isolation unavailable"])
    monkeypatch.delenv("WIND_HUB_INT_MANIFEST", raising=False)
    monkeypatch.delenv("WIND_HUB_D12_MANIFEST", raising=False)
    monkeypatch.delenv("WIND_HUB_TEST_TDENGINE_ENDPOINT", raising=False)
    monkeypatch.setenv("WIND_HUB_TEST_TDENGINE_PASSWORD", "private-value")
    sha = "c" * 40
    compose = preflight.input_issues("compose", sha)
    assert compose == ["missing tool: docker"]
    p3 = preflight.input_issues("p3", sha)
    assert "mount isolation unavailable" in p3
    assert "missing tool: taosdump" not in p3
    assert not any("WIND_HUB" in issue for issue in p3)
    recovery = preflight.input_issues("recovery", sha)
    assert set(recovery) == {*p3, "missing tool: taosdump"}
    wide = preflight.input_issues("wide", sha)
    assert "WIND_HUB_TEST_TDENGINE_ENDPOINT" in wide
    system = preflight.input_issues("system", sha)
    assert "int/control: external deployment required" in system
    assert "d12/three_exit: external deployment required" in system
    combined = preflight.input_issues("all", sha)
    assert set(combined) == set(recovery + wide + system)
    assert "private-value" not in str(combined)


def test_mount_guard_rejects_shared_or_unverifiable_namespace(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tests.support.qualification_preflight import mount_issues

    monkeypatch.setattr(Path, "samefile", lambda *_: True)
    assert mount_issues()
    monkeypatch.setattr(Path, "samefile", lambda *_: False)
    monkeypatch.setattr(Path, "read_text", lambda *_: "1 2 0:1 / / rw shared:7 - tmpfs tmpfs rw")
    assert mount_issues()
    monkeypatch.setattr(Path, "read_text", lambda *_: "1 2 0:1 / / rw - tmpfs tmpfs rw")
    assert not mount_issues()

    def denied(*args: object) -> str:
        raise PermissionError

    monkeypatch.setattr(Path, "read_text", denied)
    assert mount_issues()


@pytest.mark.parametrize("tc", DATA_SEGMENTS)
def test_data_only_signature_and_scope_isolation(
    tc: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from tests.support import qualification_preflight as preflight

    draft = _draft()
    draft["segments"] = {
        tc: {"protocols": {p: {"protocol": p} for p in ("modbus", "ads", "iec104")}}
    }
    for role in REQUIRED_ROLES[tc]:
        draft["roles"].setdefault(role, {"container": f"int-{role}"})
    with pytest.raises(ValueError, match="INT-004"):
        attest_manifest.attest(draft)
    partial = deepcopy(draft)
    del partial["roles"]["sink"]
    with pytest.raises(ValueError, match="missing sink"):
        attest_manifest.attest(partial, data_only=True)
    partial = deepcopy(draft)
    del partial["segments"][tc]["protocols"]["ads"]
    with pytest.raises(ValueError, match="missing ads"):
        attest_manifest.attest(partial, data_only=True)

    sha = "b" * 40
    monkeypatch.setattr(attest_manifest, "_git_sha", lambda: sha)
    monkeypatch.setattr(attest_manifest, "_configuration_hash", lambda _: "c" * 64)
    state = {
        "Image": "sha256:" + "a" * 64,
        "State": {"Running": True},
        "Config": {"Labels": {"org.opencontainers.image.revision": sha}},
    }
    monkeypatch.setattr(attest_manifest, "docker_inspect", lambda *_: state)
    draft_path = tmp_path / "draft.json"
    draft_path.write_text(json.dumps(draft), encoding="utf-8")
    path = tmp_path / "data.json"
    monkeypatch.setattr(
        "sys.argv",
        ["attest_manifest", "--data-only", "--draft", str(draft_path), "--output", str(path)],
    )
    assert attest_manifest.main() == 0
    output = capsys.readouterr().out
    assert "INT_DATA_MANIFEST_SIGNED=YES" in output
    assert "INT_MANIFEST_SIGNED=YES" not in output
    signed = json.loads(path.read_text(encoding="utf-8"))
    assert set(signed["segments"]) == {tc}
    assert set(signed["roles"]) == set(REQUIRED_ROLES[tc])
    monkeypatch.setenv("WIND_HUB_INT_MANIFEST", str(path))
    monkeypatch.setenv("WIND_HUB_INT_EVIDENCE_DIR", f"/tmp/windhub-int-evidence-{tmp_path.name}")
    monkeypatch.delenv("WIND_HUB_D12_MANIFEST", raising=False)
    monkeypatch.delenv("WIND_HUB_D12_EVIDENCE_DIR", raising=False)
    monkeypatch.setattr(preflight.shutil, "which", lambda _: None)
    scope = "int-" + tc.split("-")[2]
    assert preflight.input_issues(scope, sha) == ["missing tool: docker"]
    for other in ("int", "int-004", "system"):
        assert "XMOD-TC-004-01: missing dcems" in preflight.input_issues(other, sha)
    d12 = preflight.input_issues("d12", sha)
    assert "d12/three_exit: external deployment required" in d12
    assert not any("EVIDENCE_DIR" in issue for issue in d12)
    assert not any("INT" in issue or "XMOD" in issue for issue in d12)


def test_data_only_rejects_control_and_empty_selection() -> None:
    draft = _draft()
    for segments in (draft["segments"], {}, {"unknown": {}}):
        with pytest.raises(ValueError, match="data-only"):
            attest_manifest.attest({**draft, "segments": segments}, data_only=True)


@pytest.mark.parametrize("role", ["collector", "sink", "energy_manager"])
def test_common_reload_requires_separate_config_identity(
    role: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tests.cross_module.common_rpc.test_common_real import _metadata, _reload_metadata

    example = Path(__file__).parents[2] / "cross_module/manifest.example.json"
    entry = json.loads(example.read_text(encoding="utf-8"))["roles"][role]
    query, config = entry["token_env"], entry["config_token_env"]
    monkeypatch.setenv(query, "q" * 32)
    monkeypatch.setenv(config, "c" * 32)
    with pytest.raises(pytest.fail.Exception, match="no approved"):
        _reload_metadata(role, entry)
    entry["reload_authorized"] = True
    assert _metadata(entry) == (("authorization", "Bearer " + "q" * 32),)
    assert _reload_metadata(role, entry) == (("authorization", "Bearer " + "c" * 32),)
    for invalid in (None, query, "WIND_HUB_D12_OTHER_TOKEN"):
        with pytest.raises(pytest.fail.Exception, match="BLOCKED"):
            _reload_metadata(role, {**entry, "config_token_env": invalid})
    monkeypatch.setenv(config, "q" * 32)
    with pytest.raises(pytest.fail.Exception, match="must differ") as failure:
        _reload_metadata(role, entry)
    assert "q" * 32 not in str(failure.value)
    monkeypatch.delenv(config)
    with pytest.raises(AssertionError, match="missing token environment"):
        _reload_metadata(role, entry)


def test_common_single_identity_still_requires_reload_approval(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tests.cross_module.common_rpc.test_common_real import _metadata, _reload_metadata

    entry: dict[str, Any] = {"token_env": "WIND_HUB_INT_CONFIGURATION_TOKEN"}
    monkeypatch.setenv(entry["token_env"], "x" * 32)
    with pytest.raises(pytest.fail.Exception, match="no approved"):
        _reload_metadata("configuration", entry)
    entry["reload_authorized"] = True
    assert _reload_metadata("configuration", entry) == _metadata(entry)
