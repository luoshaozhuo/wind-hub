"""CI 门禁分层（模块独立 A / 系统生产准入 B）与选择器自身守卫。

任务要求：模块变更不得被无关完整 E2E 环境阻断；必要的模块测试不得漏选；
NOT_RUN/BLOCKED/SKIPPED/XFAIL 不得计 PASS。本文件只测门禁/选择器逻辑本身，
不运行真实模块测试或外部服务。
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest

pytestmark = [pytest.mark.unit, pytest.mark.functional]

ROOT = Path(__file__).resolve().parents[3]


def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ci_gate = _load("wind_hub_ci_gate", ROOT / "scripts" / "ci_gate.py")
ci_scope = _load("wind_hub_ci_scope", ROOT / "scripts" / "ci_scope.py")


# ---------------------------------------------------------------------------
# 裁决语义：skip/xfail/BLOCKED 绝不计 PASS
# ---------------------------------------------------------------------------


def test_skip_and_xfail_never_count_as_pass() -> None:
    assert ci_gate.verdict_from_counts(10, 0, 0, 0) == "PASS"
    assert ci_gate.verdict_from_counts(10, 0, 0, 1) == "BLOCKED"
    assert ci_gate.verdict_from_counts(10, 0, 1, 0) == "FAIL"
    assert ci_gate.verdict_from_counts(10, 1, 0, 3) == "FAIL"
    assert ci_gate.verdict_from_counts(0, 0, 0, 0) == "NOT_RUN"


def test_junit_blocked_prefix_separates_environment_blocks(tmp_path: Path) -> None:
    report = tmp_path / "junit.xml"
    report.write_text(
        """<?xml version="1.0" encoding="utf-8"?>
<testsuites>
  <testsuite name="suite" tests="3" failures="2" errors="0" skipped="0">
    <testcase classname="t" name="a"><failure message="BLOCKED: set WIND_HUB_D12_MANIFEST"/>
    </testcase>
    <testcase classname="t" name="b"><failure message="real assertion loss"/></testcase>
    <testcase classname="t" name="c"/>
  </testsuite>
</testsuites>
""",
        encoding="utf-8",
    )
    verdict, counts = ci_gate.verdict_from_junit(report, blocked_failure_prefixes=("BLOCKED:",))
    assert counts["blocked"] == 1
    assert counts["failures"] == 1
    assert verdict == "FAIL"

    only_blocked = tmp_path / "blocked.xml"
    only_blocked.write_text(
        """<?xml version="1.0" encoding="utf-8"?>
<testsuites>
  <testsuite name="suite" tests="1" failures="1" errors="0" skipped="0">
    <testcase classname="t" name="a"><failure message="BLOCKED: live stack manifest missing"/>
    </testcase>
  </testsuite>
</testsuites>
""",
        encoding="utf-8",
    )
    verdict, _ = ci_gate.verdict_from_junit(only_blocked, blocked_failure_prefixes=("BLOCKED:",))
    assert verdict == "BLOCKED"


def test_junit_skips_are_reported_blocked(tmp_path: Path) -> None:
    report = tmp_path / "junit.xml"
    report.write_text(
        """<?xml version="1.0" encoding="utf-8"?>
<testsuites>
  <testsuite name="suite" tests="2" failures="0" errors="0" skipped="1">
    <testcase classname="t" name="a"/>
    <testcase classname="t" name="b"><skipped message="[xfail] known gap"/></testcase>
  </testsuite>
</testsuites>
""",
        encoding="utf-8",
    )
    verdict, counts = ci_gate.verdict_from_junit(report)
    assert counts["skipped"] == 1
    assert verdict == "BLOCKED"


# ---------------------------------------------------------------------------
# A 门禁汇总：四键齐全才允许 MODULE_ACCEPTANCE = YES
# ---------------------------------------------------------------------------


def _keys(**overrides: str) -> dict[str, str]:
    keys = {
        "MODULE_DESIGN_COMPLIANCE": "PASS",
        "MODULE_STATIC_CHECK": "PASS",
        "MODULE_TEST": "PASS",
        "MODULE_ADAPTER_VERIFICATION": "PASS",
    }
    keys.update(overrides)
    return keys


def test_module_acceptance_allows_no_real_adapter_modules() -> None:
    assert ci_gate.module_acceptance(_keys(MODULE_ADAPTER_VERIFICATION="NOT_APPLICABLE")) == "YES"


def test_module_acceptance_never_yes_with_unverified_parts() -> None:
    for override in (
        {"MODULE_TEST": "BLOCKED"},
        {"MODULE_TEST": "NOT_RUN"},
        {"MODULE_STATIC_CHECK": "FAIL"},
        {"MODULE_DESIGN_COMPLIANCE": "FAIL"},
        {"MODULE_ADAPTER_VERIFICATION": "NOT_RUN"},
        {"MODULE_ADAPTER_VERIFICATION": "BLOCKED"},
    ):
        assert ci_gate.module_acceptance(_keys(**override)) == "NO", override


def test_every_module_has_a_suite_mapping() -> None:
    expected = {
        "core",
        "configuration_service",
        "collector",
        "commander",
        "sink_service",
        "storage_service",
        "industrial_gateway",
        "data_generator",
        "energy_manager",
        "energy_evaluator",
        "cli",
        "contracts",
        "deployment",
        "web_server",
        "web_admin",
    }
    assert set(ci_gate.MODULE_SUITES) == expected
    for module, suites in ci_gate.MODULE_SUITES.items():
        for suite in suites:
            assert (
                Path(suite).is_file() if module == "web_server" else Path(suite).is_dir()
            ), f"{module}: missing suite {suite}"


# ---------------------------------------------------------------------------
# 选择器：模块变更不被无关 E2E 阻断；必要模块测试不漏选
# ---------------------------------------------------------------------------


def _selected_test_paths(pr_targets: str) -> set[str]:
    paths: set[str] = set()
    for target in filter(None, pr_targets.split(",")):
        paths.update(ci_gate.PR_TARGETS[target])
    return paths


def test_module_change_selects_module_suites_but_never_full_e2e() -> None:
    result = ci_scope.classify(["src/collector/application/acquisition.py"])
    assert result["backend_pr_required"] == "true"
    selected = _selected_test_paths(result["backend_pr_targets"])
    assert any(path.startswith("tests/collector") for path in selected)
    assert all(not path.startswith("tests/e2e/") for path in selected)


def test_energy_manager_change_selects_its_own_suite() -> None:
    result = ci_scope.classify(["src/energy_manager/application/services/control_engine.py"])
    assert "integration-energy-manager" in result["backend_pr_targets"]
    assert ci_gate.PR_TARGETS["integration-energy-manager"] == ("tests/energy_manager",)


def test_pr_target_tables_stay_aligned() -> None:
    produced = set(ci_scope.PR_TARGET_ORDER)
    assert produced <= set(ci_gate.PR_TARGETS), produced - set(ci_gate.PR_TARGETS)
    for name in ci_scope.PR_TARGET_ORDER:
        assert all(Path(path).exists() for path in ci_gate.PR_TARGETS[name]), name


def test_changed_test_file_selects_declared_objectives_without_underselection() -> None:
    _, goals = ci_scope._backend_fast_tests(["tests/sink_service/delivery/test_output_policy.py"])
    assert {"functional", "reliability"} <= goals
    _, goals = ci_scope._backend_fast_tests(
        ["tests/collector/performance/test_batch_throughput.py"]
    )
    assert {"functional", "performance"} <= goals


def test_shared_fixtures_and_helpers_select_all_objectives() -> None:
    for path in (
        "tests/support/wait.py",
        "tests/conftest.py",
        "tests/fixtures/services/compose.py",
    ):
        _, goals = ci_scope._backend_fast_tests([path])
        assert goals == {"functional", "performance", "reliability"}, path


def test_merge_gate_selects_energy_manager_and_skips_full_e2e(monkeypatch) -> None:
    captured: list[list[str]] = []

    def fake_run_many(commands) -> bool:
        captured.extend(command for _, command in commands)
        return True

    monkeypatch.setattr(ci_gate, "_run_many", fake_run_many)
    monkeypatch.setattr(ci_gate, "_run", lambda *a, **k: True)
    monkeypatch.setattr(ci_gate, "_resolve_test_paths", lambda paths: (paths, []))
    passed = ci_gate.merge_gate(["src/energy_manager/application/services/control_engine.py"])
    assert passed
    pytest_commands = [command for command in captured if "pytest" in command]
    assert pytest_commands, captured
    joined = [" ".join(command) for command in pytest_commands]
    assert any("tests/energy_manager" in command for command in joined)
    assert all("tests/e2e" not in command for command in joined)
    # 受影响范围执行不得只跑 functional——reliability/performance 用例同样在册。
    assert "not e2e and not hardware and not requires_int_manifest" in pytest_commands[0]


def test_fast_deduplicates_targets_and_keeps_local_cross_module(monkeypatch) -> None:
    commands = []

    def capture(checks) -> bool:
        commands.extend(checks)
        return True

    monkeypatch.setattr(ci_gate, "_run_many", capture)
    assert ci_gate.fast_gate("backend-tests", "functional,functional,reliability")
    assert [label for label, _ in commands] == ["functional", "reliability"]
    for label, command in commands:
        assert command[-1] == f"{label} and not e2e and not hardware and not requires_int_manifest"


def test_pr_keeps_contract_directory_when_matrix_is_requested(monkeypatch) -> None:
    commands = []

    def capture(label, command) -> bool:
        commands.append(command)
        return True

    monkeypatch.setattr(ci_gate, "_run", capture)
    assert ci_gate.pr_gate("integration-rpc,system-e2e")
    assert commands[0][-2:] == ["-m", "not hardware"]
    assert "tests/contracts" in commands[0]
    assert "tests/configuration_service" in commands[0]
    assert not any(arg.startswith("tests/contracts/") for arg in commands[0])
    monkeypatch.setitem(ci_gate.PR_TARGETS, "missing", ("tests/missing_ci_test.py",))
    assert not ci_gate.pr_gate("integration-rpc,missing")
    assert len(commands) == 1


@pytest.mark.parametrize("gate", ["performance", "soak"])
@pytest.mark.parametrize(
    ("result", "code", "expected"),
    [("", 0, "PASS"), ("<skipped/>", 0, "BLOCKED"), ("", 1, "FAIL"), ("", 2, "FAIL")],
)
def test_qualification_requires_completed_passing_cases(
    gate: str,
    result: str,
    code: int,
    expected: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    output = tmp_path / "out" / "report.xml"
    args = ci_gate.build_parser().parse_args([gate, "--output", str(output)])
    xml = f'<testsuite><testcase name="original">{result}</testcase></testsuite>'
    if gate == "soak":
        xml = f"<testsuites>{xml}</testsuites>"

    def run(command: list[str], **kwargs: object) -> object:
        marker = "performance" if gate == "performance" else "reliability"
        assert command[command.index("-m", 2) + 1] == f"{marker} and not hardware and not e2e"
        Path(command[command.index("--junitxml") + 1]).write_text(xml, encoding="utf-8")
        return ci_gate.subprocess.CompletedProcess(command, code)

    monkeypatch.setattr(ci_gate.subprocess, "run", run)
    assert ci_gate.qualification_gate(args) == expected
    if code:
        verdict, counts = ci_gate.verdict_from_junit(output)
        assert verdict == expected
        assert counts["tests"] == 2 and counts["errors"] == 1
        root = ci_gate.ET.parse(output).getroot()
        assert root.find(".//testcase[@name='original']") is not None
        assert root.find(".//property[@name='pytest_returncode']").get("value") == str(code)
        assert root.find(".//property[@name='junit']").get("value") == "exit_mismatch"
    else:
        assert output.read_text(encoding="utf-8") == xml


@pytest.mark.parametrize("blocked", ["backend-full", "e2e-matrix-contract", "standard-seed", None])
def test_release_runs_all_stages_and_requires_each_to_pass(
    blocked: str | None, monkeypatch: pytest.MonkeyPatch
) -> None:
    labels: list[str] = []

    def run(label: str, command: list[str]) -> bool:
        labels.append(label)
        return label != blocked

    def verdict(label: str, paths: tuple[str, ...], marker: str = "", **kwargs: object):
        labels.append(label)
        if label == "backend-full":
            assert paths == ("tests",)
            assert marker == "functional and not hardware"
            assert kwargs["extra_args"] == (
                "--ignore=tests/e2e",
                "--ignore=tests/contracts/test_d10_matrix_contract.py",
                "--ignore=tests/contracts/test_dcems_vendor_contract.py",
                "--ignore=tests/storage_service/queries/test_reconcile_unit.py",
            )
        else:
            assert not marker
            assert paths == (
                "tests/contracts/test_d10_matrix_contract.py",
                "tests/contracts/test_dcems_vendor_contract.py",
                "tests/storage_service/queries/test_reconcile_unit.py",
            )
        return ("BLOCKED" if label == blocked else "PASS"), {}

    monkeypatch.setattr(ci_gate, "_run", run)
    monkeypatch.setattr(ci_gate, "_run_pytest_verdict", verdict)
    assert ci_gate.release_gate("backend") is (blocked is None)
    assert {
        "standard-seed",
        "dcems-seed",
        "test-collection",
        "backend-full",
        "e2e-matrix-contract",
    } <= set(labels)


def test_pytest_blocked_requires_explicit_message_prefix(tmp_path: Path) -> None:
    """用真实 pytest 序列化断言及夹具异常，回溯和断言上下文不得影响归类。"""
    source = tmp_path / "test_gate_sample.py"
    source.write_text(
        """import pytest

@pytest.fixture
def unavailable():
    pytest.fail("BLOCKED: missing service", pytrace=False)

def test_setup(unavailable):
    pass

def test_blocked():
    assert False, "BLOCKED: missing participant"

def test_failed():
    pytest.fail("BLOCKED: missing credentials", pytrace=False)

def test_comparison():
    assert "BLOCKED:" == "expected"

def test_traceback():
    assert False, "wrong answer"  # BLOCKED: irrelevant

def test_message():
    pytest.fail("unexpected BLOCKED: wrong result")
""",
        encoding="utf-8",
    )
    verdict, counts = ci_gate._run_pytest_verdict(
        "sample", [str(source)], blocked_failure_prefixes=("BLOCKED:",)
    )
    assert verdict == "FAIL"
    assert counts == {"tests": 6, "blocked": 3, "failures": 3, "errors": 0, "skipped": 0}


@pytest.mark.parametrize(
    ("code", "payload", "expected"),
    [
        (-11, None, "FAIL"),
        (139, None, "FAIL"),
        (0, None, "FAIL"),
        (5, None, "NOT_RUN"),
        (2, "<testsuite>", "FAIL"),
        (0, "", "FAIL"),
    ],
)
def test_missing_or_truncated_junit_records_runner_exit(
    code: int, payload: str | None, expected: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    output = tmp_path / "result.xml"
    output.write_text('<testsuite><testcase name="stale"/></testsuite>', encoding="utf-8")

    def run(command: list[str], **kwargs: object) -> object:
        if payload is not None:
            Path(command[command.index("--junitxml") + 1]).write_text(payload, encoding="utf-8")
        return ci_gate.subprocess.CompletedProcess(command, code)

    monkeypatch.setattr(ci_gate.subprocess, "run", run)
    verdict, counts = ci_gate._run_pytest_verdict("soak", ["tests"], output=str(output))
    assert verdict == expected
    assert ci_gate.verdict_from_junit(output) == (verdict, counts)
    root = ci_gate.ET.parse(output).getroot()
    assert root.get("name") == "ci_gate.runner"
    assert root.find(".//property[@name='pytest_returncode']").get("value") == str(code)
    assert root.find(".//property[@name='junit']").get("value") == (
        "missing" if payload is None else "malformed"
    )
    assert counts["errors"] == (0 if code == 5 else 1)
    assert counts["tests"] == counts["errors"]


def test_release_preserves_both_junit_stages(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "first"
    monkeypatch.setattr(ci_gate, "fast_gate", lambda *args: True)
    monkeypatch.setattr(ci_gate, "_run", lambda *args: True)

    def run(label, *args, **kwargs):
        Path(kwargs["output"]).write_text(label, encoding="utf-8")
        return ("BLOCKED" if label == "backend-full" else "PASS"), {}

    monkeypatch.setattr(ci_gate, "_run_pytest_verdict", run)
    assert not ci_gate.release_gate("backend", target)
    with pytest.raises(FileExistsError):
        ci_gate.release_gate("backend", target)
    for label in ("backend-full", "e2e-matrix-contract"):
        assert (target / f"{label}.xml").read_text(encoding="utf-8") == label


def test_readiness_recomputes_each_module_for_same_candidate() -> None:
    sha = "a" * 40
    data = {
        name: {**_keys(), "SOURCE_SHA": sha, "MODULE_ACCEPTANCE": "YES"}
        for name in ci_gate.MODULE_SUITES
    }
    assert not ci_gate._modules_accepted(data, sha)
    assert not ci_gate._modules_accepted(data, "b" * 40)
    for bad in (
        {"MODULE_ACCEPTANCE": "YES"},
        {**data["core"], "MODULE_TEST": "BLOCKED"},
        {**data["core"], "SOURCE_SHA": "b" * 40},
    ):
        assert not ci_gate._modules_accepted({**data, "core": bad}, sha)
    del data["core"]
    assert not ci_gate._modules_accepted(data, sha)


def test_review_scope_and_replay(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sha = "a" * 40
    module = "deployment"
    review = tmp_path / "review.json"
    data: dict[str, object] = {"module": module, "SOURCE_SHA": sha}
    for item in ci_gate._REVIEWS[module]:
        path = tmp_path / f"{item}.xml"
        path.write_text(
            f'<testsuite name="{module}.{item}" source="{sha}" command="probe {item}">'
            f'<testcase name="{item}"/></testsuite>'
        )
        data[item] = {
            "result": "PASS",
            "command": f"probe {item}",
            "nodes": [item],
            "sha256": ci_gate._digest(path),
            "evidence": path.name,
        }
    review.write_text(json.dumps(data))
    assert not ci_gate._reviewed(module, review, sha)
    runs = {}
    for item in ci_gate._REVIEWS[module]:
        log = tmp_path / f"{item}.log"
        log.write_text(f"probe {item} passed")
        runs[f"{module}.{item}"] = {
            "command": f"probe {item}",
            "expected_nodes": [item],
            "executed_nodes": [item],
            "report_sha256": ci_gate._digest(tmp_path / f"{item}.xml"),
            "output": log.name,
            "output_sha256": ci_gate._digest(log),
            "exit": 0,
        }
    index = tmp_path / "attestation.json"
    index.write_text(json.dumps({"SOURCE_SHA": sha, "runs": runs}))
    monkeypatch.setenv("WIND_GATE_ATTESTATION_SHA256", ci_gate._digest(index))
    assert ci_gate._reviewed(module, review, sha)
    original = (tmp_path / "design.log").read_bytes()
    (tmp_path / "design.log").write_text("different run")
    assert not ci_gate._reviewed(module, review, sha)
    (tmp_path / "design.log").write_bytes(original)
    monkeypatch.setattr(ci_gate, "MODULE_SUITES", {module: ()})
    monkeypatch.setattr(ci_gate, "_clean_revision", lambda: sha)
    monkeypatch.setattr(
        ci_gate,
        "_plan",
        lambda _: {
            "design": [],
            **{
                stage: [ci_gate._python("-c", "print(1)")]
                for stage in ("tests", "adapter", "static")
            },
        },
    )
    record = tmp_path / "modules.json"
    assert ci_gate.module_gate(module, "all", record, review)
    manifest = json.loads(record.read_text())
    monkeypatch.delenv("WIND_GATE_MANIFEST_SHA256", raising=False)
    assert not ci_gate._verified_manifest(record)
    monkeypatch.setenv("WIND_GATE_MANIFEST_SHA256", ci_gate._digest(record))
    assert ci_gate._verified_manifest(record) == manifest
    raw = record.read_bytes()
    record.write_bytes(raw + b" ")
    assert not ci_gate._verified_manifest(record)
    record.write_bytes(raw)
    assert ci_gate._modules_accepted(manifest, sha, tmp_path)
    assert not ci_gate._modules_accepted(manifest, "b" * 40, tmp_path)
    for value in ({"engine": data["design"]}, {"engine": data["design"], "design": data["engine"]}):
        review.write_text(json.dumps({**data, **value}))
        assert not ci_gate._modules_accepted(manifest, sha, tmp_path)
    review.write_text(json.dumps({**data, "design": {"result": "FAIL"}}))
    assert ci_gate._review_result(module, review, sha) == "FAIL"
    review.write_text(json.dumps(data))
    (tmp_path / manifest[module]["bundle"] / "tests-0.log").unlink()
    assert not ci_gate._modules_accepted(manifest, sha, tmp_path)


def test_stage_receipt_rejects_changed_results(tmp_path: Path) -> None:
    command = ci_gate._python(
        "-c",
        "import sys;from pathlib import Path;Path(sys.argv[1]).write_text(sys.argv[2])",
        "{report}",
        '<testsuite tests="1"><testcase name="original"/></testsuite>',
    )
    args = (tmp_path, "core", "a" * 40, "tests", [command])
    assert ci_gate._stage(*args, execute=True) == "PASS"
    assert ci_gate._stage(*args, execute=False) == "PASS"
    report = tmp_path / "tests-0.xml"
    log = tmp_path / "tests-0.log"
    text = report.read_text()
    for changed in (text.replace('tests="1"', 'tests="17"'), text.replace("original", "unrelated")):
        old = ci_gate._digest(report)
        report.write_text(changed)
        log.write_text(log.read_text().replace(old, ci_gate._digest(report)))
        assert ci_gate._stage(*args, execute=False) == "FAIL"


def test_failure_receipt_preserves_duplicate_case_events(tmp_path: Path) -> None:
    xml = (
        '<testsuite tests="1" failures="1" errors="1">'
        '<testcase name="same"><failure/></testcase>'
        '<testcase name="same"><error/></testcase></testsuite>'
    )
    command = ci_gate._python(
        "-c", "import sys;open(sys.argv[1],'w').write(sys.argv[2])", "{report}", xml
    )
    args = (tmp_path, "storage_service", "a" * 40, "tests", [command])
    assert ci_gate._stage(*args, execute=True) == "FAIL"
    receipt = json.loads((tmp_path / "tests-0.receipt.json").read_bytes())
    assert receipt["reason"] == "inconsistent JUnit totals"
    assert receipt["status"] == "FAIL"
    assert (tmp_path / "tests-0.xml").read_text() == xml
    assert ci_gate._stage(*args, execute=False) == "FAIL"


@pytest.mark.parametrize("automatic", [False, True])
def test_independent_seals_and_replay(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, automatic: bool
) -> None:
    """只替换隔离样例的命令计划，实际产生、独立移交并回读两份摘要。"""
    import hashlib
    import shlex
    import sys

    from scripts import ci_gate as gate
    from scripts import gate_capture, gate_review

    sha = "1" * 40
    root = tmp_path / "evidence"
    root.mkdir()
    first, second = tmp_path / "first", tmp_path / "second"
    monkeypatch.delenv("WIND_GATE_AUTHORITY", raising=False)
    plan = tmp_path / "approved.json"
    monkeypatch.setattr(gate, "_clean_revision", lambda: sha)
    monkeypatch.setenv("WIND_GATE_SOURCE", sha)
    monkeypatch.setenv("WIND_GATE_NODES", str(root / "nodes"))
    monkeypatch.delenv(gate_review.FIRST, raising=False)
    monkeypatch.delenv(gate_review.SECOND, raising=False)
    probe = tmp_path / "sample.py"
    probe.write_text("""import os, sys, xml.etree.ElementTree as ET
key=sys.argv[1]
assert key==os.environ["WIND_GATE_KEY"]
assert "WIND_GATE_ATTESTATION_SHA256" not in os.environ
assert "WIND_GATE_MANIFEST_SHA256" not in os.environ
suite=ET.Element("testsuite",name=key,source=os.environ["WIND_GATE_SOURCE"],
                 command=os.environ["WIND_GATE_COMMAND"],tests="1")
ET.SubElement(suite,"testcase",name=key)
ET.ElementTree(suite).write(os.environ["WIND_GATE_REPORT"])
print("sample",key)
""")
    runs = {}
    for module, items in gate._REVIEWS.items():
        for item in items:
            key = f"{module}.{item}"
            command = shlex.join([sys.executable, str(probe), key])
            runs[key] = {"command": command, "expected_nodes": [key]}
    assert len(runs) == 29
    plan.write_text(
        json.dumps(
            {
                "SOURCE_SHA": sha,
                "author": "test",
                "reviewer": "review",
                "runner": "isolated",
                "run_id": "0123456789ab4def8123456789abcdef",
                "evidence_root": str(root.resolve()),
                "runs": runs,
            }
        )
    )
    with pytest.raises(ValueError):
        gate_capture.capture(root, plan, "deployment.design", [sys.executable, "-V"])
    for key in runs:
        assert gate_capture.capture(root, plan, key, [sys.executable, str(probe), key]) == 0
    with pytest.raises(FileExistsError):
        gate_capture.capture(root, plan, key, [sys.executable, str(probe), key])
    with pytest.raises(ValueError):
        gate_review.process("attest", root, plan, root / "first")
    log = root / "deployment.design.log"
    original = log.read_bytes()
    log.write_bytes((root / "deployment.engine.log").read_bytes())
    with pytest.raises(ValueError):
        gate_review.process("attest", root, plan, first)
    assert not first.exists()
    log.write_bytes(original)
    sample = tmp_path / "test_evidence_sample.py"
    sample.write_text("def test_probe():\n    assert 2 + 3 == 5\n")

    def fixture_plan(module: str) -> dict[str, list[list[str]]]:
        stages = {
            stage: []
            if stage == "design" and module in gate._REVIEWS
            else [gate._python("-c", f"print('{module}.{stage}')")]
            for stage in gate._KEYS
        }

        if module == "core":
            stages["tests"] = [
                gate._python_module(
                    "pytest",
                    "-p",
                    "scripts.gate_nodes",
                    str(sample),
                    "-q",
                    "--junitxml",
                    "{report}",
                )
            ]
        return stages

    monkeypatch.setattr(gate, "_plan", fixture_plan)
    if automatic:
        output = tmp_path / "batch-result"
        gate_review.batch(root, plan, output)
        from scripts.gate_run import bind_receipt

        result = json.loads(output.read_bytes())
        assert bind_receipt(root, output, sha) == {
            k: result[k] for k in (gate_review.FIRST, gate_review.SECOND)
        }
        assert result["production_authorized"] is False
        assert result["scope"] == "single-engine"
        for variable in (gate_review.FIRST, gate_review.SECOND):
            monkeypatch.setenv(variable, result[variable])
        assert gate._signed_run(root, sha)
        return
    gate_review.process("attest", root, plan, first)
    import shutil

    duplicate = tmp_path / "duplicate"
    shutil.copytree(root, duplicate)
    with pytest.raises(ValueError):
        gate_review.process("attest", duplicate, plan, tmp_path / "rescoped")
    with pytest.raises(FileExistsError):
        gate_review.process("attest", root, plan, tmp_path / "second-issue")
    index = root / "attestation.json"
    manifest = root / "modules.json"
    digest = json.loads(first.read_bytes())["sha256"]
    assert digest == hashlib.sha256(index.read_bytes()).hexdigest()
    with pytest.raises(ValueError):
        gate.module_gate("core", "all", manifest)
    monkeypatch.setenv(gate_review.FIRST, digest)

    for module in gate.MODULE_SUITES:
        review = root / f"{module}.json" if module in gate._REVIEWS else None
        assert gate.module_gate(module, "all", manifest, review)
    assert len(json.loads(manifest.read_bytes())) == 15
    gate_review.process("manifest", root, plan, second)
    with pytest.raises(ValueError):
        gate_review.process("verify", root, None, None)
    approved = json.loads(second.read_bytes())
    assert approved["sha256"] == hashlib.sha256(manifest.read_bytes()).hexdigest()
    assert approved["attestation_sha256"] == digest
    monkeypatch.setenv(gate_review.SECOND, approved["sha256"])
    gate_review.process("verify", root, None, None)
    with pytest.raises(FileExistsError):
        gate_review.verify(root, first, second, second)
    assert not gate._signed_run(root, sha)
    gate_review.verify(root, first, second, tmp_path / "check")
    assert json.loads((tmp_path / "check").read_bytes())["result"] == "PASS"
    assert gate._signed_run(root, sha)
    original_first = first.read_bytes()
    for number, invalid in enumerate(
        (None, "bad", approved["recorded_at"], "2000-01-01T00:00:00+00:00")
    ):
        mutated = json.loads(original_first)
        if invalid is None:
            del mutated["recorded_at"]
        else:
            mutated["recorded_at"] = invalid
        first.write_text(json.dumps(mutated))
        rejected = tmp_path / f"bad-time-{number}"
        with pytest.raises(ValueError):
            gate_review.verify(root, first, second, rejected)
        assert json.loads(rejected.read_bytes())["result"] == "FAIL"
    first.write_bytes(original_first)
    gate_review.verify(root, first, second, tmp_path / "readonly-recheck")
    with pytest.raises(ValueError):
        gate_review.verify(root, second, first, tmp_path / "swapped")
    assert json.loads((tmp_path / "swapped").read_bytes())["result"] == "FAIL"
    for path in (
        log,
        index,
        manifest,
        next(root.glob("core-*/tests-0.log")),
        next((root / "nodes").glob("core-*-tests-0.json")),
        root / "architecture.json",
        root / "architecture.ARCH-01.run.json",
    ):
        raw = path.read_bytes()
        path.write_bytes(raw + b" ")
        with pytest.raises(ValueError):
            gate_review.process("verify", root, None, None)
        path.write_bytes(raw)
    monkeypatch.delenv(gate_review.FIRST)
    with pytest.raises(ValueError):
        gate_review.verify(root, first, second, tmp_path / "missing")
    assert json.loads((tmp_path / "missing").read_bytes())["result"] == "BLOCKED"
    with pytest.raises(ValueError):
        gate_review.process("verify", root, None, None)


def test_release_single_inventory_and_worst_verdict(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    from scripts import gate_nodes

    monkeypatch.setenv("WIND_GATE_NODES", str(tmp_path))
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    command = ["pytest", "-p", "scripts.gate_nodes", "tests", "--collect-only", "-q"]
    inventory = {
        "source": "sha",
        "command": command,
        "collection": True,
        "exit": 0,
        "selected": 2,
        "nodes": {"n": "software", "h": "hardware"},
    }
    (tmp_path / "inventory.json").write_text(json.dumps(inventory))
    with pytest.raises(ValueError, match="Release owns"):
        ci_gate.release_gate("all")
    for i, status in enumerate(("FAIL", "PASS", "BLOCKED")):
        (tmp_path / f"{i}.json").write_text(
            json.dumps(
                {
                    "source": "sha",
                    "collection": False,
                    "exit": int(status == "FAIL"),
                    "selected": 1,
                    "nodes": {"n": status},
                }
            )
        )
    assert gate_nodes.reconcile(tmp_path, "sha") == {"n": "FAIL", "h": "HARDWARE_NOT_RUN"}
    with pytest.raises(ValueError, match="mixed"):
        gate_nodes.reconcile(tmp_path, "other")
    (tmp_path / "duplicate.json").write_text(json.dumps(inventory))
    with pytest.raises(ValueError, match="one full"):
        gate_nodes.reconcile(tmp_path, "sha")


def test_diagnostic_artifacts_survive_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("WIND_GATE_DIAGNOSTICS", str(tmp_path))
    monkeypatch.setenv("PYTHONPATH", str(tmp_path / "observer"))
    monkeypatch.setenv("WIND_GATE_AUTHORITY", str(tmp_path / "authority"))
    child = ci_gate._stage_env(None)
    assert "observer" not in child["PYTHONPATH"]
    assert "WIND_GATE_AUTHORITY" not in child
    with pytest.raises(InterruptedError), ci_gate._workspace("web_admin") as folder:
        report = Path(folder) / "tests-0.xml"
        report.write_bytes(b"<partial")
        raise InterruptedError
    assert report.read_bytes() == b"<partial"
    with ci_gate._workspace("web_admin") as other:
        assert Path(other) != report.parent
