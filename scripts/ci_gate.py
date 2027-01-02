"""wind-hub 本地与 GitHub CI 共用的质量门禁执行器。"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

# 真实 INT 在系统及发布验收执行，开发验证仍保留可独立运行的跨模块用例。
DEVELOPMENT_MARKER = "not e2e and not hardware and not requires_int_manifest"
RELEASE_MATRIX = (
    "tests/contracts/test_d10_matrix_contract.py",
    "tests/contracts/test_dcems_vendor_contract.py",
    "tests/storage_service/queries/test_reconcile_unit.py",
)

PR_TARGETS: dict[str, tuple[str, ...]] = {
    "integration-protocol": (
        "tests/core/protocol",
        "tests/industrial_gateway",
    ),
    "integration-generator": ("tests/data_generator",),
    "integration-gateway": ("tests/industrial_gateway",),
    "integration-energy-manager": ("tests/energy_manager",),
    "integration-energy-evaluator": ("tests/energy_evaluator",),
    "integration-rpc": ("tests/contracts", "tests/configuration_service"),
    "integration-sinks": ("tests/sink_service",),
    "integration-storage": (
        "tests/storage_service",
        "tests/configuration_service",
        "tests/scripts/deployment",
    ),
    "system-acquisition": ("tests/collector", "tests/contracts/test_d10_matrix_contract.py"),
    "system-command": ("tests/commander", "tests/contracts/test_d10_matrix_contract.py"),
    "system-e2e": (
        "tests/contracts/test_d10_matrix_contract.py",
        "tests/contracts/test_dcems_vendor_contract.py",
    ),
}

BACKEND_PREFIXES = (
    "src/configuration_service/",
    "deploy/",
    "src/evaluation_rules.py",
    "src/contracts/",
    "src/core/",
    "src/collector/",
    "src/commander/",
    "src/cli/",
    "src/windhub_entrypoint.py",
    "src/industrial_gateway/",
    "src/data_generator/",
    "src/energy_manager/",
    "src/energy_evaluator/",
    "src/sink_service/",
    "src/storage_service/",
)
BACKEND_GLOBAL_FILES = {"pyproject.toml", "poetry.lock"}

# 模块独立门禁（A）与系统生产准入门禁（B）的测试归属。
# 业务模块各自的 unit/module 测试目录；contracts 为公共契约表面。
MODULE_SUITES: dict[str, tuple[str, ...]] = {
    "core": ("tests/core",),
    "configuration_service": ("tests/configuration_service",),
    "collector": ("tests/collector",),
    "commander": ("tests/commander",),
    "sink_service": ("tests/sink_service",),
    "storage_service": ("tests/storage_service",),
    "industrial_gateway": ("tests/industrial_gateway",),
    "data_generator": ("tests/data_generator",),
    "energy_manager": ("tests/energy_manager",),
    "energy_evaluator": ("tests/energy_evaluator",),
    "cli": ("tests/cli",),
    "contracts": ("tests/contracts",),
    "deployment": ("tests/cli/deployment", "tests/scripts/deployment"),
    "web_server": ("tests/contracts/test_web_preferences.py",),
    "web_admin": ("src/web_admin",),
}
SYSTEM_SUITES: dict[str, tuple[str, ...]] = {
    "cross_module": ("tests/cross_module",),
    "e2e": ("tests/e2e",),
    "safety": ("tests",),
}


def _run(label: str, command: Sequence[str], *, cwd: Path = REPO_ROOT) -> bool:
    """执行一个门禁命令并保留原始输出。"""
    print(f"\n==> {label}")
    print("$ " + " ".join(command), flush=True)
    try:
        started = time.monotonic()
        completed = subprocess.run(list(command), cwd=cwd, check=False)
        print(f"ELAPSED_SECONDS {label} {time.monotonic() - started:.3f}", flush=True)
    except OSError as exc:
        print(f"[FAIL] {label}: {exc}", file=sys.stderr)
        return False

    if completed.returncode == 0:
        print(f"[PASS] {label}")
        return True

    print(f"[FAIL] {label}: exit={completed.returncode}", file=sys.stderr)
    return False


def _python(*args: str) -> list[str]:
    """使用当前解释器生成 Python 命令。"""
    return [sys.executable, *args]


def _python_module(module: str, *args: str) -> list[str]:
    """使用当前解释器执行 Python module。"""
    prefix: list[str] = []
    if (
        module == "pytest"
        and os.environ.get("WIND_HUB_QUALIFICATION") == "1"
        and "PYTEST_CURRENT_TEST" not in os.environ
        and "--collect-only" not in args
        and any(
            p in {"tests", "tests/storage_service"}
            or p.startswith("tests/storage_service/lifecycle")
            for p in args
        )
    ):
        if str(REPO_ROOT) not in sys.path:
            sys.path.insert(0, str(REPO_ROOT))
        from tests.support.qualification_storage import private_command

        prefix = private_command()
    if (
        module == "pytest"
        and os.environ.get("WIND_GATE_NODES")
        and "PYTEST_CURRENT_TEST" not in os.environ
    ):
        if os.environ.get("WIND_GATE_SOURCE") != _clean_revision():
            raise ValueError("node ledger must match the clean candidate")
        return [*prefix, sys.executable, "-m", module, "-p", "scripts.gate_nodes", *args]
    return [*prefix, sys.executable, "-m", module, *args]


def _tool(name: str, *args: str) -> list[str]:
    """解析与当前 Python 环境同源的 console script。"""
    sibling = Path(sys.executable).with_name(name)
    if sibling.is_file():
        return [str(sibling), *args]
    found = shutil.which(name)
    if found:
        return [found, *args]
    return [name, *args]


def _run_many(commands: Sequence[tuple[str, Sequence[str]]]) -> bool:
    """运行一组检查并汇总结果，不因单项失败隐藏后续问题。"""
    passed = True
    for label, command in commands:
        passed = _run(label, command) and passed
    return passed


def fast_gate(part: str, targets: str) -> bool:
    """执行 Fast Gate。"""
    if part == "backend-static":
        return _run_many(
            [
                ("test-structure", _python("scripts/check_test_structure.py")),
                (
                    "standard-seed",
                    _python_module(
                        "scripts.deployment.align_standard_seed",
                        "--source",
                        "deploy/windhub_configuration.sqlite3",
                        "--verify",
                    ),
                ),
                (
                    "dcems-seed",
                    _python_module(
                        "scripts.deployment.align_dcems_seed",
                        "--source",
                        "deploy/windhub_configuration.sqlite3",
                        "--verify",
                    ),
                ),
                ("ruff", _python_module("ruff", "check", "src", "tests", "scripts")),
                (
                    "ruff-format",
                    _python_module(
                        "ruff",
                        "format",
                        "--check",
                        "src",
                        "tests",
                        "scripts",
                    ),
                ),
                ("mypy", _python_module("mypy", "src")),
                ("import-linter", _tool("lint-imports")),
            ]
        )

    if part == "backend-tests":
        selected = [target.strip() for target in targets.split(",") if target.strip()]
        valid = {"functional", "performance", "reliability"}
        unknown = [target for target in selected if target not in valid]
        if unknown:
            print(f"unknown Fast targets: {', '.join(unknown)}", file=sys.stderr)
            return False
        if not selected:
            print("GATE RESULT: NOT_APPLICABLE")
            return True
        # 测试按业务归属组织，层级由 marker 表达：按 marker 跨业务包选择。
        checks = [
            (
                target,
                _python_module("pytest", "tests", "-q", "-m", f"{target} and {DEVELOPMENT_MARKER}"),
            )
            for target in dict.fromkeys(selected)
        ]
        return _run_many(checks)

    raise ValueError(f"unsupported Fast part: {part}")


def pr_gate(targets: str) -> bool:
    """执行由变更风险选择的后端 integration/system 目标。"""
    selected = [target.strip() for target in targets.split(",") if target.strip()]
    if not selected:
        print("GATE RESULT: NOT_APPLICABLE")
        return True

    unknown = [target for target in selected if target not in PR_TARGETS]
    if unknown:
        print(f"unknown PR targets: {', '.join(unknown)}", file=sys.stderr)
        return False

    paths: list[str] = []
    for target in selected:
        paths.extend(PR_TARGETS[target])

    unique_paths, missing = _resolve_test_paths(paths)
    if missing:
        print(f"missing PR test paths: {missing}", file=sys.stderr)
        return False
    return _run(
        "targeted-pr",
        _python_module("pytest", *unique_paths, "-q", "-m", "not hardware"),
    )


def release_gate(part: str, evidence_dir: Path | None = None) -> bool:
    """执行 Release Gate。"""
    if part not in {"all", "backend"}:
        raise ValueError(f"unknown release part: {part}")
    if evidence_dir is not None:
        # 不覆盖首发证据；同一候选的复测也必须另建目录。
        evidence_dir.mkdir(parents=True, exist_ok=False)
    ledger = os.environ.get("WIND_GATE_NODES")
    if ledger and "PYTEST_CURRENT_TEST" not in os.environ:
        for path in Path(ledger).glob("*.json"):
            if json.loads(path.read_bytes())["collection"]:
                raise ValueError("Release owns full collection. Preserve this run and start fresh")
    static_ok = fast_gate("backend-static", "")
    collected = _run("test-collection", _python_module("pytest", "tests", "--collect-only", "-q"))
    functional, _ = _run_pytest_verdict(
        "backend-full",
        ("tests",),
        "functional and not hardware",
        extra_args=("--ignore=tests/e2e", *(f"--ignore={path}" for path in RELEASE_MATRIX)),
        output=str(evidence_dir / "backend-full.xml") if evidence_dir else None,
        blocked_failure_prefixes=("BLOCKED:",),
    )
    matrix, _ = _run_pytest_verdict(
        "e2e-matrix-contract",
        RELEASE_MATRIX,
        output=str(evidence_dir / "e2e-matrix-contract.xml") if evidence_dir else None,
    )
    return static_ok and collected and functional == matrix == "PASS"


def hardware_gate() -> str:
    """执行真实 ADS hardware 测试。"""
    verdict, _ = _run_pytest_verdict(
        "ads-hardware",
        ("tests/core/protocol/ads",),
        "hardware",
        blocked_failure_prefixes=("BLOCKED:",),
    )
    return verdict


def qualification_gate(args: argparse.Namespace) -> str:
    """按测试目标运行专项检查，保留未执行项和真实依赖阻断证据。"""
    objective = {"performance": "performance", "soak": "reliability"}[args.gate]
    verdict, _ = _run_pytest_verdict(
        args.gate,
        ("tests",),
        f"{objective} and not hardware and not e2e",
        blocked_failure_prefixes=("BLOCKED:",),
        output=args.output,
    )
    return verdict


# ---------------------------------------------------------------------------
# 模块独立门禁（A）与系统生产准入门禁（B）。
# 裁决语义：NOT_RUN、BLOCKED、SKIPPED、XFAIL 均不得记 PASS；环境缺失
# 如实报告 BLOCKED，不用 CI 手段掩盖。
# ---------------------------------------------------------------------------

VERDICT_VALUES = ("PASS", "FAIL", "BLOCKED", "NOT_RUN", "NOT_APPLICABLE")


def verdict_from_counts(
    tests: int, failures: int, errors: int, skipped: int, blocked: int = 0
) -> str:
    """由 JUnit 计数推导裁决；skip/xfail 计入 BLOCKED，绝不计 PASS。"""
    if failures or errors:
        return "FAIL"
    if blocked or skipped:
        return "BLOCKED"
    if not tests:
        return "NOT_RUN"
    return "PASS"


def verdict_from_junit(
    report: Path, *, blocked_failure_prefixes: Sequence[str] = ()
) -> tuple[str, dict[str, int]]:
    """解析 pytest JUnit XML；带指定前缀的 failure/error 归为环境阻断。"""
    root = ET.parse(report).getroot()
    suites = list(root) if root.tag == "testsuites" else [root]
    counts = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0, "blocked": 0}
    for suite in suites:
        for case in suite.iter("testcase"):
            counts["tests"] += 1
            if (
                case.find("./properties/property[@name='control_qualification'][@value='MEASURED']")
                is not None
            ):
                counts["blocked"] += 1
            outcomes = (
                list(case.iter("skipped")) + list(case.iter("failure")) + list(case.iter("error"))
            )
            for outcome in outcomes:
                kind = outcome.tag
                if kind == "skipped":
                    counts["skipped"] += 1
                    continue
                # pytest 把夹具阶段和异常类型包在消息外层。回溯可能包含无关的阻断文案。
                message = outcome.get("message", "")
                if kind == "error":
                    message = message.removeprefix('failed on setup with "')
                for wrapper in ("Failed: ", "AssertionError: "):
                    if message.startswith(wrapper):
                        message = message.removeprefix(wrapper)
                        break
                if any(
                    prefix and message.startswith(prefix) for prefix in blocked_failure_prefixes
                ):
                    counts["blocked"] += 1
                elif kind == "failure":
                    counts["failures"] += 1
                else:
                    counts["errors"] += 1
    verdict = verdict_from_counts(
        counts["tests"],
        counts["failures"],
        counts["errors"],
        counts["skipped"],
        counts["blocked"],
    )
    return verdict, counts


def _write_runner_report(report: Path, label: str, returncode: int, reason: str) -> None:
    """JUnit 缺失、损坏或与退出码冲突时记录执行器结果。"""
    empty = returncode == 5 and reason == "missing"
    suite = ET.Element(
        "testsuite",
        name="ci_gate.runner",
        tests="0" if empty else "1",
        errors="0" if empty else "1",
        failures="0",
        skipped="0",
    )
    properties = ET.SubElement(suite, "properties")
    for name, value in (("gate", label), ("pytest_returncode", str(returncode)), ("junit", reason)):
        ET.SubElement(properties, "property", name=name, value=value)
    if not empty:
        case = ET.SubElement(suite, "testcase", classname="ci_gate.runner", name=label)
        ET.SubElement(
            case,
            "error",
            type="PytestRunnerError",
            message=f"pytest exit={returncode}, JUnit {reason}",
        )
    if reason == "exit_mismatch":
        original = ET.parse(report).getroot()
        root = ET.Element("testsuites")
        root.extend(list(original) if original.tag == "testsuites" else [original])
        root.append(suite)
    else:
        root = suite
    ET.ElementTree(root).write(report, encoding="utf-8", xml_declaration=True)


@contextmanager
def _workspace(label: str) -> Iterator[str]:
    """诊断原件直接写入仓库外独占目录，即使运行器中断也不随临时目录删除。"""
    value = os.environ.get("WIND_GATE_DIAGNOSTICS")
    if value:
        base = Path(value).resolve(strict=True)
        if base.is_relative_to(REPO_ROOT) or not base.is_dir():
            raise ValueError("diagnostics require an external directory")
        path = tempfile.mkdtemp(prefix=label + "-", dir=base)
        print(f"diagnostic evidence: {path}", flush=True)
        yield path
    else:
        with tempfile.TemporaryDirectory(prefix="ci-gate-") as tmp:
            yield tmp


def _run_pytest_verdict(
    label: str,
    paths: Sequence[str],
    marker: str = "",
    *,
    blocked_failure_prefixes: Sequence[str] = (),
    extra_args: Sequence[str] = (),
    output: str | None = None,
) -> tuple[str, dict[str, int]]:
    """运行 pytest 并返回严格裁决与计数。"""
    with _workspace("pytest") as tmp:
        report = Path(tmp) / "junit.xml"
        command = _python_module("pytest", *paths, "-q", "--junitxml", str(report))
        if marker:
            command.extend(["-m", marker])
        command.extend(extra_args)
        print(f"\n==> {label}")
        print("$ " + " ".join(command), flush=True)
        started = time.monotonic()
        completed = subprocess.run(list(command), cwd=REPO_ROOT, check=False)
        print(f"ELAPSED_SECONDS {label} {time.monotonic() - started:.3f}", flush=True)
        try:
            verdict, counts = verdict_from_junit(
                report, blocked_failure_prefixes=blocked_failure_prefixes
            )
        except (FileNotFoundError, ET.ParseError) as exc:
            reason = "missing" if isinstance(exc, FileNotFoundError) else "malformed"
            print(f"pytest exit={completed.returncode}, JUnit {reason}: {label}", flush=True)
            if report.exists():
                report.rename(report.with_suffix(".original.xml"))
            _write_runner_report(report, label, completed.returncode, reason)
            verdict, counts = verdict_from_junit(report)
        if (
            completed.returncode
            and verdict != "FAIL"
            and not (
                (completed.returncode == 1 and counts["blocked"])
                or (completed.returncode == 5 and verdict == "NOT_RUN")
            )
        ):
            shutil.copyfile(report, report.with_suffix(".original.xml"))
            _write_runner_report(report, label, completed.returncode, "exit_mismatch")
            verdict, counts = verdict_from_junit(
                report, blocked_failure_prefixes=blocked_failure_prefixes
            )
        if output:
            destination = Path(output)
            if not destination.is_absolute():
                destination = REPO_ROOT / destination
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(report, destination)
        print(f"[{verdict}] {label}: {counts}", flush=True)
        return verdict, counts


def module_acceptance(keys: dict[str, str]) -> str:
    """A 门禁汇总：四键全部合格才允许 MODULE_ACCEPTANCE = YES。"""
    adapter = keys.get("MODULE_ADAPTER_VERIFICATION", "NOT_RUN")
    if (
        keys.get("MODULE_DESIGN_COMPLIANCE") == "PASS"
        and keys.get("MODULE_STATIC_CHECK") == "PASS"
        and keys.get("MODULE_TEST") == "PASS"
        and adapter in ("PASS", "NOT_APPLICABLE")
    ):
        return "YES"
    return "NO"


def _clean_revision() -> str:
    """拒绝将未提交的测试或产品改动归入已有候选 SHA。"""
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=REPO_ROOT, timeout=10):
        raise ValueError("candidate evidence requires a clean worktree")
    return subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, timeout=10, text=True
    ).strip()


_REVIEWS = {
    "architecture": {f"ARCH-{i:02}" for i in range(1, 16)},
    "deployment": {"design", "engine", "multi_host", "recovery"},
    "web_server": {"design", "https", "authorization", "persistence", "archive"},
    "web_admin": {"design", "workflows", "charts", "roles", "responsive"},
}
_KEYS = {
    "design": "MODULE_DESIGN_COMPLIANCE",
    "static": "MODULE_STATIC_CHECK",
    "tests": "MODULE_TEST",
    "adapter": "MODULE_ADAPTER_VERIFICATION",
}


def _digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _original(root: Path, name: str) -> Path:
    path = (root / name).resolve(strict=True)
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError("evidence outside its bundle")
    return path


def _attested(
    review: Path, source: str, key: str, command: str, nodes: list[str], digest: str
) -> bool:
    """按独立复核人固定的执行索引核对授权范围、实际输出及对应报告。"""
    expected = os.environ.get("WIND_GATE_ATTESTATION_SHA256")
    if not expected:
        return False
    index = _original(review.parent, "attestation.json").read_bytes()
    if hashlib.sha256(index).hexdigest() != expected:
        return False
    data = json.loads(index)
    runs = data["runs"]
    if not isinstance(runs, dict) or any(not isinstance(item, dict) for item in runs.values()):
        return False
    record = runs[key]
    if "plan_sha256" in data:
        if set(runs) != {f"{m}.{i}" for m, items in _REVIEWS.items() for i in items}:
            return False
        if _digest(review) != data["reviews"][key.split(".")[0]]:
            return False
        if _digest(_original(review.parent, key + ".run.json")) != record["run_sha256"]:
            return False
    if any(
        other != key
        and (
            item["output_sha256"] == record["output_sha256"]
            or item["report_sha256"] == record["report_sha256"]
        )
        for other, item in runs.items()
    ):
        return False
    if not isinstance(record, dict) or data["SOURCE_SHA"] != source:
        return False
    output = _original(review.parent, record["output"])
    return (
        record["command"] == command
        and record["expected_nodes"] == nodes == record["executed_nodes"]
        and record["report_sha256"] == digest
        and type(record["exit"]) is int
        and record["exit"] == 0
        and bool(output.read_bytes().strip())
        and record["output_sha256"] != digest
        and _digest(output) == record["output_sha256"]
    )


def _stage_nodes(report: Path) -> list[list[str]]:
    """按实际节点核实阶段计数，拒绝空身份和错配汇总。"""
    root = ET.parse(report).getroot()
    if root.tag not in {"testsuites", "testsuite"}:
        raise ValueError("unexpected report")
    nodes = []
    for suite in root.iter():
        if suite.tag not in {"testsuites", "testsuite"}:
            continue
        for field, tag in (
            ("tests", "testcase"),
            ("failures", "failure"),
            ("errors", "error"),
            ("skipped", "skipped"),
        ):
            if field in suite.attrib and int(suite.attrib[field]) != sum(
                1 for _ in suite.iter(tag)
            ):
                raise ValueError("inconsistent JUnit totals")
        if suite.tag == "testsuite":
            for case in suite.findall("testcase"):
                name = case.get("name", "")
                if not name.strip():
                    raise ValueError("missing test name")
                nodes.append([suite.get("name", ""), case.get("classname", ""), name])
    if len(nodes) != len(list(root.iter("testcase"))):
        raise ValueError("unscoped cases")
    return nodes


def _review_result(module: str, review: Path | None, source: str | None) -> str:
    """独立签署的每项 JUnit 都必须自带范围、命令和可区分的节点。"""
    if not review or not source:
        return "BLOCKED"
    try:
        data = json.loads(review.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data["SOURCE_SHA"] != source or data["module"] != module:
            return "BLOCKED"
        items = _REVIEWS[module]
        if any(
            data.get(i, {}).get("result") == "FAIL" for i in items if isinstance(data.get(i), dict)
        ):
            return "FAIL"
        seen: set[str] = set()
        for i in sorted(items):
            entry = data[i]
            path = _original(review.parent, entry["evidence"])
            digest = _digest(path)
            if digest in seen or digest != entry["sha256"]:
                return "BLOCKED"
            seen.add(digest)
            _stage_nodes(path)
            suite = ET.parse(path).getroot()
            command = entry["command"]
            if (
                suite.tag != "testsuite"
                or suite.get("name") != f"{module}.{i}"
                or suite.get("source") != source
                or not isinstance(command, str)
                or not command.strip()
                or suite.get("command") != command
            ):
                return "BLOCKED"
            nodes = [case.get("name", "") for case in suite.findall("testcase")]
            if (
                not nodes
                or not all(node and node.strip() for node in nodes)
                or len(set(nodes)) != len(nodes)
                or nodes != entry["nodes"]
            ):
                return "BLOCKED"
            if any(int(suite.get(key, "0")) for key in ("failures", "errors")):
                return "FAIL"
            if int(suite.get("skipped", "0")) or int(suite.get("tests", str(len(nodes)))) != len(
                nodes
            ):
                return "BLOCKED"
            result, counts = verdict_from_junit(path)
            if result == "FAIL":
                return "FAIL"
            if not _attested(review, source, f"{module}.{i}", command, nodes, digest):
                return "BLOCKED"
            if result != "PASS" or counts["tests"] != len(nodes) or entry["result"] != "PASS":
                return "BLOCKED"
        return "PASS"
    except (OSError, ValueError, TypeError, KeyError, ET.ParseError, RuntimeError):
        return "BLOCKED"


def _reviewed(module: str, review: Path | None, source: str | None) -> bool:
    return _review_result(module, review, source) == "PASS"


def _plan(module: str, *, standalone_tests: bool = False) -> dict[str, list[list[str]]]:
    """生成和回读共用同一执行计划，报告路径相对独立证据目录。"""
    plan: dict[str, list[list[str]]] = {k: [] for k in _KEYS}
    if module not in _REVIEWS:
        plan["design"] = [
            _python("scripts/check_test_structure.py"),
            _python_module(
                "pytest",
                "tests/scripts/ci/test_module_tc_ledger.py",
                "tests/scripts/ci/test_tc_nodeid_ledger.py",
                "-q",
                "-k",
                module,
            ),
            _python("tests/scripts/ci/test_module_tc_ledger.py", module),
        ]
    if module == "web_admin":
        plan["static"] = [
            ["npm", "run", cmd] for cmd in ("check:api", "lint", "format:check", "build")
        ]
        plan["tests"] = [
            [
                "npm",
                "run",
                "test",
                "--",
                "--reporter=default",
                "--reporter=junit",
                "--outputFile.junit={report}",
            ]
        ]
        plan["adapter"] = [
            ["npm", "run", cmd] for cmd in ("test:e2e", "test:e2e:mock", "test:e2e:real")
        ]
    else:
        plan["static"] = [
            _python_module("ruff", "check", "src", "tests", "scripts"),
            _python_module("ruff", "format", "--check", "src", "tests", "scripts"),
            _python_module("mypy", "src"),
            _tool("lint-imports"),
        ]
        for key, marker in (
            (
                "tests",
                "not hardware"
                if module == "web_server" or standalone_tests
                else "not hardware and not real_service",
            ),
            ("adapter", "real_service and not hardware"),
        ):
            plan[key] = [
                _python_module(
                    "pytest", *MODULE_SUITES[module], "-q", "--junitxml", "{report}", "-m", marker
                )
            ]
        if module == "web_server":
            plan["adapter"] = [["npm", "run", "build"], ["npm", "run", "test:e2e:real"]]
    return plan


def _stage_env(node_file: str | None) -> dict[str, str]:
    """从项目与已安装依赖加载模块，不继承外部监测工具的导入目录。"""
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join((str(REPO_ROOT), str(REPO_ROOT / "src")))
    for name in (
        "WIND_GATE_NODE_FILE",
        "WIND_GATE_AUTHORITY",
        "WIND_GATE_MANIFEST_SHA256",
        "WIND_GATE_ATTESTATION_SHA256",
    ):
        env.pop(name, None)
    if node_file:
        env["WIND_GATE_NODE_FILE"] = node_file
    return env


def _pytest_argv(command: list[str]) -> list[str]:
    """节点仅记录 pytest 参数。完整启动命令仍由阶段原件逐字校验。"""
    from tests.support.qualification_storage import PRIVATE_PREFIX

    prefix = list(PRIVATE_PREFIX)
    argv = command[len(prefix) :] if command[: len(prefix)] == prefix else command
    if argv[:3] != [sys.executable, "-m", "pytest"]:
        raise ValueError("unexpected node ledger launcher")
    return argv[3:]


def _stage(
    root: Path,
    module: str,
    source: str,
    stage: str,
    commands: list[list[str]],
    *,
    execute: bool,
    shared: dict[tuple[str, ...], Path] | None = None,
) -> str:
    """保留命令输出、退出码和原始节点。回读时禁止重新执行。"""
    result = "PASS"
    for index, args in enumerate(commands):
        stem = f"{stage}-{index}"
        report = root / f"{stem}.xml"
        command = [v.replace("{report}", str(report)) for v in args]
        cwd = REPO_ROOT / "src/web_admin" if command[0] == "npm" else REPO_ROOT
        binding = json.dumps([source, module, stem, str(cwd), command], ensure_ascii=False)
        log = root / f"{stem}.log"
        ledger = os.environ.get("WIND_GATE_NODES") if "scripts.gate_nodes" in command else None
        node_file = f"{root.name}-{stem}.json"
        # 只在同一批次复用无 JUnit 的公共命令。原始日志仍归首次执行的模块所有。
        environment_file = os.environ.get("WIND_GATE_ENVIRONMENT_FILE")
        fingerprint = (
            _digest(Path(environment_file)) if shared is not None and environment_file else ""
        )
        key = (source, fingerprint, str(cwd), *command)
        reusable = (
            (
                (stage == "static" and (command[0] != "npm" or command == ["npm", "run", "build"]))
                or command == _python("scripts/check_test_structure.py")
                or command == ["npm", "run", "test:e2e:real"]
            )
            and not ledger
            and not any("{report}" in v for v in args)
        )
        origin = shared.get(key) if reusable and shared is not None else None
        ref = root / f"{stem}.origin.json"
        if origin is not None and (execute or ref.exists()):
            link = {
                "binding": binding,
                "owner": origin.parent.name,
                "log": origin.name,
                "sha256": _digest(origin),
            }
            if execute:
                with ref.open("x") as stream:
                    json.dump(link, stream)
                print(f"[REUSE] {binding} <- {origin}", flush=True)
            elif json.loads(_original(root, ref.name).read_bytes()) != link:
                return "FAIL"
            continue
        if ref.exists():
            return "FAIL"
        if execute:
            print(binding, flush=True)
            started = time.monotonic()
            with log.open("xb") as out:
                out.write((binding + "\n").encode())
                out.flush()
                try:
                    code = subprocess.run(
                        command,
                        cwd=cwd,
                        stdout=out,
                        stderr=subprocess.STDOUT,
                        check=False,
                        env=_stage_env(node_file if ledger else None),
                    ).returncode
                except OSError as exc:
                    out.write(str(exc).encode())
                    code = 127
                digest = _digest(report) if report.is_file() else "-"
                out.write(f"\nelapsed_s={time.monotonic() - started:.6f}".encode())
                out.write(f"\nreport_sha256={digest}\nexit={code}\n".encode())
            print(log.read_text(errors="replace"))
        lines = _original(root, log.name).read_text(errors="replace").splitlines()
        if len(lines) < 3 or lines[0] != binding or not lines[-1].startswith("exit="):
            return "FAIL"
        digest = _digest(_original(root, report.name)) if report.is_file() else "-"
        if lines[-2] != f"report_sha256={digest}":
            return "FAIL"
        code = int(lines[-1][5:])
        status = "PASS"
        nodes: list[list[str]] = []
        reason = ""
        if any("{report}" in v for v in args):
            if not report.exists():
                reason = "missing JUnit"
                status = "NOT_RUN" if code == 5 else "FAIL"
            else:
                try:
                    nodes = _stage_nodes(_original(root, report.name))
                    status, _ = verdict_from_junit(report)
                except (ET.ParseError, ValueError, OSError) as exc:
                    reason = str(exc)
                    status = "FAIL"
                if code and not (code == 5 and status == "NOT_RUN"):
                    status = "FAIL"
        elif code:
            status = "BLOCKED" if stage == "design" and index == 2 and code == 1 else "FAIL"
        node_digest = ""
        if ledger:
            try:
                raw = _original(Path(ledger), node_file).read_bytes()
                node_digest = hashlib.sha256(raw).hexdigest()
                actual = json.loads(raw)
                if (
                    actual["source"] != source
                    or actual["command"][1:] != _pytest_argv(command)
                    or actual["collection"]
                    or actual["exit"] != code
                    or actual["selected"] != len(actual["nodes"])
                    or not actual["nodes"]
                    or set(actual["nodes"].values()) != {"PASS"}
                    or (report.is_file() and len(nodes) != actual["selected"])
                ):
                    raise ValueError("inconsistent or unsuccessful node ledger")
            except (ValueError, OSError, TypeError, KeyError) as exc:
                reason = reason or str(exc)
                if status == "PASS":
                    status = "FAIL"
        receipt = root / f"{stem}.receipt.json"
        record = {
            "binding": binding,
            "exit": code,
            "nodes": nodes,
            "status": status,
            "node_sha256": node_digest,
            "reason": reason,
            "log_sha256": _digest(log),
            "report_sha256": digest,
        }
        if execute:
            with receipt.open("x", encoding="utf-8") as stream:
                json.dump(record, stream, ensure_ascii=False)
        elif json.loads(_original(root, receipt.name).read_bytes()) != record:
            return "FAIL"
        if status == "PASS" and reusable and shared is not None:
            shared.setdefault(key, log)
        if status == "FAIL" or result == "PASS":
            result = status
    return result


def _bundle(root: Path) -> str:
    return hashlib.sha256(
        json.dumps(
            {p.name: _digest(_original(root, p.name)) for p in sorted(root.iterdir())}
        ).encode()
    ).hexdigest()


def _modules_accepted(data: dict[str, dict[str, str]], sha: str, base: Path | None = None) -> bool:
    """拒绝裸汇总。重算各命令、附件和最终准入。"""
    if not isinstance(data, dict) or set(data) != set(MODULE_SUITES) or base is None:
        return False
    try:
        shared: dict[tuple[str, ...], Path] = {}
        for module, entry in data.items():
            if not isinstance(entry, dict):
                return False
            if entry["attestation_sha256"] != os.environ.get("WIND_GATE_ATTESTATION_SHA256"):
                return False
            if entry["SOURCE_SHA"] != sha or entry["MODULE_ACCEPTANCE"] != "YES":
                return False
            root = (base / entry["bundle"]).resolve(strict=True)
            if not root.is_relative_to(base.resolve()) or _bundle(root) != entry["digest"]:
                return False
            if (
                module in _REVIEWS
                and _digest(_original(base, entry["review"])) != entry["review_sha256"]
            ):
                return False
            for stage, commands in _plan(module).items():
                status = (
                    _stage(root, module, sha, stage, commands, execute=False, shared=shared)
                    if commands
                    else _review_result(module, _original(base, entry["review"]), sha)
                )
                if status != "PASS" or entry[_KEYS[stage]] != status:
                    return False
        return True
    except (OSError, KeyError, ValueError, TypeError, ET.ParseError, RuntimeError):
        return False


def module_gate(
    module: str,
    part: str,
    record: Path | None,
    review: Path | None = None,
    *,
    shared: dict[tuple[str, ...], Path] | None = None,
) -> bool:
    """完整执行产生不可覆盖的模块原件；分项诊断不签发准入。"""
    environment = os.environ.get("WIND_GATE_ENVIRONMENT_FILE")
    identity = _digest(Path(environment)) if record and environment else ""
    if module == "all":
        if not record or part != "all" or review or record.exists():
            raise ValueError("batch requires a fresh --record and reviews in its directory")
        batch: dict[tuple[str, ...], Path] = {}
        passed = True
        for name in MODULE_SUITES:
            evidence = record.with_name(f"{name}.json") if name in _REVIEWS else None
            passed = module_gate(name, "all", record, evidence, shared=batch) and passed
        return passed
    if module not in MODULE_SUITES or (record and part != "all"):
        return False
    source = (
        _clean_revision() if record or review or os.environ.get("WIND_GATE_NODES") else "diagnostic"
    )
    data: dict[str, dict[str, str]] = {}
    if record:
        record = record.resolve()
        record.parent.mkdir(parents=True, exist_ok=True)
        expected = os.environ.get("WIND_GATE_ATTESTATION_SHA256")
        if not expected or _digest(_original(record.parent, "attestation.json")) != expected:
            raise ValueError("missing or changed independent attestation")
        if record.exists():
            data = json.loads(record.read_text())
            if module in data or any(
                v["SOURCE_SHA"] != source or v["attestation_sha256"] != expected
                for v in data.values()
            ):
                raise ValueError("use a fresh manifest for a new run")
    with _workspace(module) as tmp:
        root = (
            Path(tempfile.mkdtemp(prefix=module + "-", dir=record.parent)) if record else Path(tmp)
        )
        keys = {}
        plan = _plan(module, standalone_tests=True) if part == "tests" else _plan(module)
        for stage, commands in plan.items():
            if part not in (stage, "all"):
                continue
            keys[_KEYS[stage]] = (
                _stage(root, module, source, stage, commands, execute=True, shared=shared)
                if commands
                else _review_result(module, review, source)
            )
        passed = all(v == "PASS" for v in keys.values()) and bool(keys)
        keys["MODULE_ACCEPTANCE"] = module_acceptance(keys)
        for key, value in keys.items():
            print(f"{key} = {value}")
        if record:
            if source != _clean_revision():
                raise ValueError("module source changed during verification")
            if _digest(_original(record.parent, "attestation.json")) != expected:
                raise ValueError("attestation changed during module run")
            if environment and _digest(Path(environment)) != identity:
                raise ValueError("environment identity changed during module run")
            data[module] = {
                "environment": identity,
                "attestation_sha256": expected,
                **keys,
                "SOURCE_SHA": source,
                "bundle": root.name,
                "digest": _bundle(root),
                "review": str(review.resolve().relative_to(record.parent)) if review else "",
                "review_sha256": _digest(review) if review and review.is_file() else "",
            }
            record.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        return passed


def _verified_manifest(path: Path) -> dict[str, dict[str, str]]:
    """系统回读按独立保存的总清单摘要核对，同一份字节只读取一次。"""
    try:
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != os.environ.get("WIND_GATE_MANIFEST_SHA256"):
            return {}
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _signed_run(root: Path, source: str) -> bool:
    """复算单机审查回执，身份真实性和发布批准由外部复核。"""
    try:
        index = json.loads(_original(root, "attestation.json").read_bytes())
        run_id = index["run_id"]
        if (
            not isinstance(run_id, str)
            or len(run_id) != 32
            or any(c not in "0123456789abcdef" for c in run_id)
        ):
            return False
        registry = root / ("review-" + run_id)
        identities = index["identities"]
        if (
            registry.is_symlink()
            or root.is_relative_to(REPO_ROOT)
            or index["SOURCE_SHA"] != source
            or index["evidence_root"] != str(root)
            or any(
                not isinstance(identities[k], str) or not identities[k].strip()
                for k in ("author", "reviewer", "runner")
            )
            or identities["author"].strip().casefold() == identities["reviewer"].strip().casefold()
        ):
            return False
        proof = json.loads(_original(registry, "verified.json").read_bytes())
        for key in ("WIND_GATE_ATTESTATION_SHA256", "WIND_GATE_MANIFEST_SHA256"):
            raw = _original(registry, key).read_bytes()
            record = json.loads(raw)
            if (
                proof[key] != hashlib.sha256(raw).hexdigest()
                or record["sha256"] != os.environ[key]
                or record["variable"] != key
                or record["plan_sha256"] != index["plan_sha256"]
                or any(record[k] != identities[k] for k in ("author", "reviewer", "runner"))
                or record["attestation_sha256"] != os.environ["WIND_GATE_ATTESTATION_SHA256"]
                or record["SOURCE_SHA"] != source
                or record["run_id"] != run_id
                or record["evidence_root"] != str(root)
            ):
                return False
        return True
    except (KeyError, OSError, ValueError, TypeError):
        return False


def system_gate(part: str, modules_manifest: Path | None) -> bool:
    """执行系统生产准入门禁（B）。模块 PASS 不会自动触发系统 PASS。"""
    keys: dict[str, str] = {}
    parts: tuple[str, ...] = (
        ("cross-module", "e2e", "safety", "readiness") if part == "all" else (part,)
    )

    if part == "execution":
        parts = ("cross-module", "e2e", "safety")
        print("TECHNICAL_EXECUTION_ONLY=YES")
    if not set(parts) <= {"cross-module", "e2e", "safety", "readiness"}:
        raise ValueError("unknown system part")
    source = _clean_revision() if "readiness" in parts and modules_manifest else None
    if "cross-module" in parts:
        verdict, _ = _run_pytest_verdict(
            "cross-module-test",
            SYSTEM_SUITES["cross_module"],
            "not hardware",
            blocked_failure_prefixes=("BLOCKED:",),
        )
        keys["CROSS_MODULE_TEST"] = verdict
    if "e2e" in parts:
        verdict, _ = _run_pytest_verdict(
            "full-chain-e2e",
            SYSTEM_SUITES["e2e"],
            "not hardware",
            blocked_failure_prefixes=("BLOCKED:",),
        )
        keys["FULL_CHAIN_E2E"] = verdict
    if "safety" in parts:
        verdict, _ = _run_pytest_verdict(
            "system-safety", SYSTEM_SUITES["safety"], "safety and not hardware"
        )
        keys["SYSTEM_SAFETY"] = verdict
    if {"cross-module", "e2e", "safety"}.issubset(parts):
        technical = "PASS" if all(v == "PASS" for v in keys.values()) else "FAIL"
        print(f"TECHNICAL_SYSTEM_EXECUTION = {technical}")
    if "readiness" in parts:
        data: dict[str, dict[str, str]] = {}
        if modules_manifest is not None and modules_manifest.exists():
            data = _verified_manifest(modules_manifest)
        accepted = bool(
            source
            and source == _clean_revision()
            and modules_manifest
            and _signed_run(modules_manifest.resolve().parent, source)
            and _modules_accepted(data, source, modules_manifest.resolve().parent)
        )
        keys["ALL_MODULES_ACCEPTED"] = "YES" if accepted else "NO"
        keys["ARCHITECTURE_REVIEW"] = _review_result(
            "architecture",
            modules_manifest.with_name("architecture.json") if modules_manifest else None,
            source,
        )
        production_ready = (
            keys.get("ALL_MODULES_ACCEPTED") == "YES"
            and keys["ARCHITECTURE_REVIEW"] == "PASS"
            and keys.get("CROSS_MODULE_TEST") == "PASS"
            and keys.get("FULL_CHAIN_E2E") == "PASS"
            and keys.get("SYSTEM_SAFETY") == "PASS"
        )
        keys["PRODUCTION_READINESS"] = "YES" if production_ready else "NO"

    print("\n# system gate")
    for name in (
        "ALL_MODULES_ACCEPTED",
        "ARCHITECTURE_REVIEW",
        "CROSS_MODULE_TEST",
        "FULL_CHAIN_E2E",
        "SYSTEM_SAFETY",
        "PRODUCTION_READINESS",
    ):
        if name in keys:
            print(f"{name} = {keys[name]}")
    return keys.get("PRODUCTION_READINESS") == "YES" or (
        "PRODUCTION_READINESS" not in keys and all(value == "PASS" for value in keys.values())
    )


def _resolve_test_paths(patterns: list[str]) -> tuple[list[str], list[str]]:
    """把候选路径或 glob 解析为真实存在的测试路径。

    不存在的普通路径或无匹配的 glob 原样返回，交由调用方按失败处理，
    避免选择器路径漂移被静默当作“无需测试”。
    """
    resolved: list[str] = []
    missing: list[str] = []
    for pattern in dict.fromkeys(patterns):
        if any(char in pattern for char in "*?["):
            matches = sorted(
                path.relative_to(REPO_ROOT).as_posix()
                for path in REPO_ROOT.glob(pattern)
                if path.is_file() or path.is_dir()
            )
            if matches:
                resolved.extend(matches)
            else:
                missing.append(pattern)
        elif (REPO_ROOT / pattern).exists():
            resolved.append(pattern)
        else:
            missing.append(pattern)
    unique = list(dict.fromkeys(resolved))
    # pytest 同时收到目录与其子路径时可能只收集子路径，必须移除被覆盖项。
    roots = [
        path for path in unique if not any(Path(parent) in Path(path).parents for parent in unique)
    ]
    return roots, missing


def merge_gate(paths: list[str]) -> bool:
    """合并前验证受影响范围；未知生产路径保守回退。"""
    changed = sorted({p.strip() for p in paths if p.strip()})
    commands: list[tuple[str, list[str]]] = []
    if any(path.startswith(("tests/", "src/", "deploy/")) for path in changed):
        commands.append(("test-structure", _python("scripts/check_test_structure.py")))
    python_files = [p for p in changed if p.endswith(".py") and (REPO_ROOT / p).is_file()]
    if python_files:
        commands.append(("ruff", _python_module("ruff", "check", *python_files)))
        commands.append(("ruff-format", _python_module("ruff", "format", "--check", *python_files)))

    backend = any(p.startswith(BACKEND_PREFIXES) or p in BACKEND_GLOBAL_FILES for p in changed)
    tooling = any(p.startswith(("scripts/", "ai_shared/agent_config/")) for p in changed)

    if backend:
        commands.extend(
            [
                ("mypy", _python_module("mypy", "src")),
                ("import-linter", _tool("lint-imports")),
            ]
        )
    if tooling:
        commands.append(
            (
                "tooling-syntax",
                _python_module(
                    "compileall",
                    "-q",
                    "scripts",
                    "ai_shared/agent_config/hooks",
                    "ai_shared/agent_config/skills/merge-branch/scripts",
                ),
            )
        )

    # 未知后端生产路径的保守回退：全部业务包 + system + tooling。
    broad_tests = [
        "tests/core",
        "tests/contracts",
        "tests/collector",
        "tests/commander",
        "tests/industrial_gateway",
        "tests/data_generator",
        "tests/energy_manager",
        "tests/energy_evaluator",
        "tests/sink_service",
        "tests/configuration_service",
        "tests/scripts/deployment",
        "tests/cli",
        "tests/storage_service",
        "tests/scripts/ci",
        "tests/contracts/test_d10_matrix_contract.py",
        "tests/cross_module",
    ]
    candidates: list[str] = []
    for p in changed:
        if p.startswith("src/core/infrastructure/protocol/"):
            parts = Path(p).parts
            protocol = parts[4] if len(parts) > 4 else ""
            if protocol in {"ads", "modbus", "iec104"}:
                candidates.append(f"tests/core/protocol/{protocol}")
                if protocol == "ads":
                    candidates.append("tests/contracts/test_d10_matrix_contract.py")
            else:
                candidates.append("tests/core/protocol")
        elif p.startswith("src/sink_service/"):
            # Sink 已独立为 sink_service 包，测试位于 tests/sink_service。
            candidates.append("tests/sink_service")
        elif p.startswith("src/core/infrastructure/rpc/") or "/grpc/" in p:
            # 契约单测归属业务包 rpc/ 子目录；真实跨进程 RPC 在 system/rpc。
            candidates.extend(["tests/configuration_service"])
            # /grpc/ 也存在于 collector/commander/gateway 子树，
            # 不能让 RPC 规则遮蔽各子系统自己的测试。
            if p.startswith("src/collector/"):
                candidates.append("tests/collector")
            elif p.startswith("src/commander/"):
                candidates.append("tests/commander")
            elif p.startswith("src/industrial_gateway/"):
                candidates.append("tests/industrial_gateway")
            elif p.startswith("src/data_generator/"):
                candidates.append("tests/data_generator")
        elif p.startswith("src/collector/"):
            candidates.append("tests/collector")
            if p.startswith("src/collector/application/") or p in {
                "src/collector/main.py",
            }:
                candidates.append("tests/contracts/test_d10_matrix_contract.py")
        elif p.startswith("src/commander/"):
            candidates.append("tests/commander")
            if p.startswith("src/commander/application/"):
                candidates.append("tests/contracts/test_d10_matrix_contract.py")
        elif p == "src/core/infrastructure/runtime_config.py" or p.startswith(
            "src/core/configuration/"
        ):
            candidates.append("tests/configuration_service")
        elif p.startswith("src/cli/"):
            candidates.extend(
                ["tests/cli", "tests/scripts/deployment", "tests/configuration_service"]
            )
        elif p.startswith("src/core/"):
            candidates.append("tests/core")
        elif p.startswith("src/industrial_gateway/"):
            candidates.append("tests/industrial_gateway")
        elif p.startswith("src/data_generator/"):
            candidates.append("tests/data_generator")
        elif p.startswith("src/energy_manager/"):
            candidates.append("tests/energy_manager")
        elif p.startswith("src/energy_evaluator/"):
            candidates.append("tests/energy_evaluator")
        elif p == "src/evaluation_rules.py":
            candidates.extend(
                ["tests/energy_evaluator", "tests/configuration_service", "tests/contracts"]
            )
        elif p.startswith("src/contracts/"):
            candidates.extend(
                [
                    "tests/contracts",
                    "tests/configuration_service",
                    "tests/collector",
                    "tests/commander",
                    "tests/contracts/test_d10_matrix_contract.py",
                ]
            )
        elif p.startswith("src/storage_service/"):
            candidates.extend(
                ["tests/storage_service", "tests/contracts/test_d10_matrix_contract.py"]
            )
        elif p.startswith(("src/configuration_service/", "deploy/")):
            candidates.extend(
                [
                    "tests/configuration_service",
                    "tests/scripts/deployment",
                    "tests/contracts/test_d10_matrix_contract.py",
                ]
            )
        elif p.startswith("src/"):
            candidates.extend(broad_tests)
        elif p.startswith("tests/") and p.endswith(".py"):
            if (REPO_ROOT / p).is_file():
                candidates.append(p)
            else:
                # 提交删除了测试文件（含其父目录被一并删除）时无法自引用；
                # 回退到最近的现存祖先测试目录，既不把删除路径误判为选择器漂移，
                # 也仍要求运行其周边测试。真正的选择器漂移由现存性检查继续 fail-closed。
                ancestor = Path(p).parent
                while ancestor.name and not (REPO_ROOT / ancestor).is_dir():
                    ancestor = ancestor.parent
                candidates.append(ancestor.as_posix())
        elif p in BACKEND_GLOBAL_FILES or (p.startswith("tests/")):
            # 依赖文件影响全局；后端 tests 下的非 py 资源（fixture 等）保守回退；
            candidates.extend(broad_tests)

    if backend and not candidates:
        candidates.extend(broad_tests)
    # 对未知生产目录不可静默判定为不需要测试。
    available, missing = _resolve_test_paths(candidates)
    if missing:
        print(
            f"[FAIL] selected test paths do not exist: {', '.join(missing)}",
            file=sys.stderr,
        )
        return False
    if backend and not available:
        print("[FAIL] no test paths resolved for backend changes", file=sys.stderr)
        return False
    if available:
        commands.append(
            (
                "affected-tests",
                _python_module(
                    "pytest",
                    *available,
                    "--import-mode=importlib",
                    "-q",
                    # 受影响范围执行全部开发目标，
                    # 不得按 functional 单目标漏掉 reliability/performance 用例。
                    "-m",
                    DEVELOPMENT_MARKER,
                ),
            )
        )
    print(
        json.dumps(
            {
                "changed_files": changed,
                "selected_tests": available,
                "checks": [label for label, _ in commands],
            },
            ensure_ascii=False,
        )
    )
    return _run_many(commands)


def build_parser() -> argparse.ArgumentParser:
    """构建 CLI。"""
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="gate", required=True)

    fast = subparsers.add_parser("fast")
    fast.add_argument(
        "--part",
        choices=("backend-static", "backend-tests"),
        required=True,
    )
    fast.add_argument("--targets", default="")

    pr = subparsers.add_parser("pr")
    pr.add_argument("--targets", default="")

    merge = subparsers.add_parser("merge")
    merge.add_argument("--file-list", type=Path, required=True)

    release = subparsers.add_parser("release")
    release.add_argument("--part", choices=("all", "backend"), default="all")

    release.add_argument("--evidence-dir", type=Path, help="新建目录保留两个阶段的 JUnit 原件")

    subparsers.add_parser("hardware")

    performance = subparsers.add_parser(
        "performance",
        help="运行所有适用模块的性能基线测试",
    )
    performance.add_argument(
        "--output",
        help="可选：JUnit XML 测试结果文件路径",
    )

    soak = subparsers.add_parser(
        "soak",
        help="运行所有适用模块的有界负载与资源释放可靠性 pytest 用例",
    )
    soak.add_argument(
        "--output",
        help="可选：JUnit XML 测试结果文件路径",
    )

    module = subparsers.add_parser(
        "module",
        help="模块独立门禁（A）：设计符合性/静态/本模块测试/真实 Adapter 证据",
    )
    module.add_argument("--review", type=Path, help="独立设计与真实边界的同版本 JSON 证据清单")
    module.add_argument("--module", choices=["all", *sorted(MODULE_SUITES)], required=True)
    module.add_argument(
        "--part",
        choices=("all", "design", "static", "tests", "adapter"),
        default="all",
    )
    module.add_argument(
        "--record",
        type=Path,
        help="可选：把裁决键写入 JSON 清单，供 system 门禁汇总 ALL_MODULES_ACCEPTED",
    )

    system = subparsers.add_parser(
        "system",
        help="系统生产准入门禁（B）：跨模块/全链路 E2E/安全/生产准入",
    )
    system.add_argument(
        "--part",
        choices=("all", "execution", "cross-module", "e2e", "safety", "readiness"),
        default="all",
    )
    system.add_argument(
        "--modules-manifest",
        type=Path,
        help="module 门禁 --record 产出的裁决清单（ALL_MODULES_ACCEPTED 依据）",
    )

    return parser


def main() -> int:
    """运行指定 Gate。"""
    args = build_parser().parse_args()

    if sys.version_info[:2] != (3, 12):
        print("BLOCKED: Python 3.12.x required", file=sys.stderr)
        return 2

    if args.gate in {"release", "module", "system", "performance", "soak"}:
        os.environ["WIND_HUB_QUALIFICATION"] = "1"

    if args.gate in {"hardware", "performance", "soak"}:
        verdict = hardware_gate() if args.gate == "hardware" else qualification_gate(args)
        print(f"\nGATE RESULT: {verdict}")
        return 0 if verdict == "PASS" else 1

    if args.gate == "merge":
        passed = merge_gate(args.file_list.read_text(encoding="utf-8").splitlines())
    elif args.gate == "fast":
        passed = fast_gate(args.part, args.targets)
    elif args.gate == "pr":
        passed = pr_gate(args.targets)
    elif args.gate == "release":
        passed = release_gate(args.part, args.evidence_dir)
    elif args.gate == "module":
        passed = module_gate(args.module, args.part, args.record, args.review)
    elif args.gate == "system":
        passed = system_gate(args.part, args.modules_manifest)
    else:
        raise AssertionError(f"unhandled gate: {args.gate}")

    print(f"\nGATE RESULT: {'PASS' if passed else 'FAIL'}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
