"""验证模块测试分区、批次回读与跨提交回归边界。"""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from scripts import ci_gate as gate
from scripts import gate_regression as regression

pytestmark = [pytest.mark.unit, pytest.mark.functional]


def test_disjoint_actual_pytest(tmp_path, monkeypatch):
    sample = tmp_path / "test_probe.py"
    sample.write_text("""import pytest
def test_local(): pass
@pytest.mark.real_service
def test_adapter(): pass
@pytest.mark.hardware
def test_field(): assert False
""")
    monkeypatch.setitem(gate.MODULE_SUITES, "storage_service", (str(sample),))
    plan = gate._plan("storage_service")
    for stage, case in (("tests", "test_local"), ("adapter", "test_adapter")):
        assert (
            gate._stage(tmp_path, "storage_service", "src", stage, plan[stage], execute=True)
            == "PASS"
        )
        report = (tmp_path / f"{stage}-0.xml").read_text()
        assert case in report and "test_field" not in report
        assert report.count("<testcase ") == 1
    assert gate._plan("storage_service", standalone_tests=True)["tests"][0][-1] == "not hardware"
    assert gate._plan("web_server")["tests"][0][-1] == "not hardware"


def test_batch_shares_only_verified_outputs(tmp_path, monkeypatch):
    names = ("core", "collector")
    monkeypatch.setattr(gate, "MODULE_SUITES", dict.fromkeys(names, ()))
    monkeypatch.setattr(gate, "_clean_revision", lambda: "a" * 40)
    marker = tmp_path / "calls"
    static = [sys.executable, "-c", f"open({str(marker)!r},'a').write('x')"]

    def plan(module):
        return {
            key: [static if key == "static" else [sys.executable, "-c", f"print('{module}.{key}')"]]
            for key in gate._KEYS
        }

    monkeypatch.setattr(gate, "_plan", plan)
    seal = tmp_path / "attestation.json"
    seal.write_text("{}")
    monkeypatch.setenv("WIND_GATE_ATTESTATION_SHA256", gate._digest(seal))
    manifest = tmp_path / "modules.json"
    assert gate.module_gate("all", "all", manifest)
    assert marker.read_text() == "x"
    data = json.loads(manifest.read_bytes())
    assert gate._modules_accepted(data, "a" * 40, tmp_path)
    assert marker.read_text() == "x"
    assert not gate._modules_accepted(data, "b" * 40, tmp_path)
    ref = tmp_path / data["collector"]["bundle"] / "static-0.origin.json"
    ref.write_text("{}")
    data["collector"]["digest"] = gate._bundle(ref.parent)
    assert not gate._modules_accepted(data, "a" * 40, tmp_path)


def test_failure_is_never_cached(tmp_path):
    cache: dict[tuple[str, ...], Path] = {}
    for name in ("a", "b"):
        root = tmp_path / name
        root.mkdir()
        assert (
            gate._stage(
                root,
                name,
                "same",
                "static",
                [[sys.executable, "-c", "raise SystemExit(1)"]],
                execute=True,
                shared=cache,
            )
            == "FAIL"
        )
        assert not cache


@pytest.mark.parametrize(
    "path",
    [
        "src/core/model.py",
        "src/contracts/sample.proto",
        "deploy/config.sqlite3",
        "poetry.lock",
        "tests/conftest.py",
        "tests/fixtures/stack.py",
        "scripts/ci_gate.py",
        "unknown",
    ],
)
def test_shared_inputs_select_every_module(path):
    assert regression.affected([path]) == set(gate.MODULE_SUITES)


def test_changes_are_scoped():
    assert regression.affected(["docs/audit/report.txt"]) == set()
    assert regression.affected(["src/web_admin/src/panel.vue"]) == {"web_admin", "web_server"}
    assert {"sink_service", "storage_service", "energy_evaluator"} <= regression.affected(
        ["src/sink_service/run.py"]
    )
    assert regression.affected(["tests/cli/deployment/test_b8.py"]) == {"deployment", "cli"}
    assert regression.affected(["tests/e2e/test_three_exit.py"]) == {"storage_service"}


def test_regression_reads_only_intact_successes(tmp_path, monkeypatch):
    monkeypatch.setattr(gate, "MODULE_SUITES", {"storage_service": (), "web_admin": ()})
    monkeypatch.setattr(gate, "_clean_revision", lambda: "a" * 40)
    monkeypatch.setattr(regression, "changes", lambda *_: ["src/web_admin/src/view.vue"])
    monkeypatch.delenv("WIND_GATE_NODES", raising=False)
    calls = []

    def stage(root, name, source, key, commands, *, execute):
        calls.append(name)
        (root / key).write_text(source)
        return "PASS"

    monkeypatch.setattr(gate, "_stage", stage)
    env = tmp_path / "inputs"
    env.write_text("kafka-cluster-a")
    first = tmp_path / "first"
    assert regression.run(first, env, None, "")
    report = first / "regression.json"
    digest = gate._digest(report)
    calls.clear()
    monkeypatch.setattr(gate, "_clean_revision", lambda: "b" * 40)
    assert regression.run(tmp_path / "second", env, report, digest)
    assert calls == ["web_admin", "web_admin"]
    result = json.loads((tmp_path / "second" / "regression.json").read_bytes())
    assert result["modules"]["storage_service"]["source"] == "a" * 40
    assert result["modules"]["storage_service"]["status"] == "REUSED"
    assert not gate._modules_accepted(result["modules"], "b" * 40, first)
    assert regression.prior_results(report, digest, "changed", "b" * 40) == {}
    (first / "storage_service" / "tests").write_text("corrupt")
    assert regression.prior_results(report, digest, gate._digest(env), "b" * 40) == {}
    with pytest.raises(ValueError, match="digest"):
        regression.prior_results(report, "bad", gate._digest(env), "b" * 40)


def test_system_all_does_not_repeat_technical_world(monkeypatch, capsys):
    calls = []

    def run(label, *args, **kwargs):
        calls.append(label)
        return "PASS", {}

    monkeypatch.setattr(gate, "_run_pytest_verdict", run)
    assert not gate.system_gate("all", None)
    assert calls == ["cross-module-test", "full-chain-e2e", "system-safety"]
    text = capsys.readouterr().out
    assert "TECHNICAL_SYSTEM_EXECUTION = PASS" in text and "PRODUCTION_READINESS = NO" in text


def test_module_evidence_seeds_only_diagnostic_reuse(tmp_path, monkeypatch):
    monkeypatch.setattr(regression, "changes", lambda *_: [])
    origin = tmp_path / "core-run"
    origin.mkdir()
    log = origin / "static-0.log"
    log.write_text("first invocation")
    root = tmp_path / "storage-run"
    root.mkdir()
    (root / "static-0.origin.json").write_text(
        json.dumps({"owner": origin.name, "log": log.name, "sha256": gate._digest(log)})
    )
    prior = tmp_path / "modules.json"
    entry = {
        "SOURCE_SHA": "c" * 40,
        "environment": "env",
        "bundle": root.name,
        "digest": gate._bundle(root),
        "MODULE_ACCEPTANCE": "YES",
        **dict.fromkeys(gate._KEYS.values(), "PASS"),
    }
    prior.write_text(
        json.dumps({"storage_service": entry, "core": {**entry, "MODULE_TEST": "FAIL"}})
    )

    def reusable():
        return regression.prior_results(prior, gate._digest(prior), "env", "d" * 40)

    assert set(reusable()) == {"storage_service"}
    log.write_text("tampered")
    assert reusable() == {}


def test_pinned_change_set_preserves_both_sides_of_rename(monkeypatch):
    commands = []
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: None)

    def output(argv):
        commands.append(argv)
        return b"src/web_admin/a.ts\0src/sink_service/b.py\0"

    monkeypatch.setattr(subprocess, "check_output", output)
    impact = regression.affected(regression.changes("a" * 40, "b" * 40))
    assert "--no-renames" in commands[0]
    assert {"web_admin", "storage_service"} <= impact
    with pytest.raises(ValueError):
        regression.changes("-h", "b" * 40)
