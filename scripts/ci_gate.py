"""wind-hub 本地与 GitHub CI 共用的质量门禁执行器。"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

PR_TARGETS: dict[str, tuple[str, ...]] = {
    "integration-protocol": (
        "tests/core/protocol",
        "tests/industrial_gateway",
    ),
    "integration-generator": ("tests/data_generator", "tests/cross_module/acquisition_delivery"),
    "integration-gateway": ("tests/industrial_gateway", "tests/cross_module/acquisition_delivery"),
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
    "src/contracts/",
    "src/core/",
    "src/collector/",
    "src/commander/",
    "src/cli/",
    "src/windhub_entrypoint.py",
    "src/industrial_gateway/",
    "src/data_generator/",
    "src/sink_service/",
    "src/storage_service/",
)
BACKEND_GLOBAL_FILES = {"pyproject.toml", "poetry.lock"}


def _run(label: str, command: Sequence[str], *, cwd: Path = REPO_ROOT) -> bool:
    """执行一个门禁命令并保留原始输出。"""
    print(f"\n==> {label}")
    print("$ " + " ".join(command), flush=True)
    try:
        completed = subprocess.run(list(command), cwd=cwd, check=False)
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
    return [sys.executable, "-m", module, *args]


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
                    _python(
                        "deploy/align_standard_seed.py",
                        "--source",
                        "deploy/windhub_configuration.sqlite3",
                        "--verify",
                    ),
                ),
                (
                    "dcems-seed",
                    _python(
                        "deploy/align_dcems_seed.py",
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
                _python_module(
                    "pytest", "tests", "-q", "-m", f"{target} and not e2e and not hardware"
                ),
            )
            for target in selected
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

    unique_paths = list(dict.fromkeys(paths))
    return _run(
        "targeted-pr",
        _python_module("pytest", *unique_paths, "-q"),
    )


def release_gate(part: str) -> bool:
    """执行 Release Gate。"""
    commands: dict[str, list[tuple[str, Sequence[str]]]] = {
        "backend": [
            ("test-structure", _python("scripts/check_test_structure.py")),
            ("test-collection", _python_module("pytest", "tests", "--collect-only", "-q")),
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
            (
                "backend-full",
                _python_module(
                    "pytest",
                    "tests",
                    "--ignore=tests/e2e",
                    "-q",
                    "-m",
                    "functional and not hardware",
                ),
            ),
            (
                "e2e-matrix-contract",
                _python_module(
                    "pytest",
                    "tests/contracts/test_d10_matrix_contract.py",
                    "tests/contracts/test_dcems_vendor_contract.py",
                    "tests/storage_service/queries/test_reconcile_unit.py",
                    "-q",
                ),
            ),
        ],
    }
    selected = commands if part == "all" else {part: commands[part]}
    return all(_run_many(items) for items in selected.values())


def hardware_gate() -> bool:
    """执行真实 ADS hardware 测试。"""
    return _run(
        "ads-hardware",
        _python_module(
            "pytest",
            "tests/core/protocol/ads",
            "-q",
            "-m",
            "hardware",
        ),
    )


def performance_gate(args: argparse.Namespace) -> bool:
    """执行 SampleBatch v2 批次管线性能基线（pytest 用例，非旧版 netem Benchmark）。"""
    command = _python_module(
        "pytest", "tests", "-q", "-m", "performance and not hardware and not e2e"
    )
    if args.output:
        command.extend(["--junitxml", args.output])
    return _run("performance", command)


def soak_gate(args: argparse.Namespace) -> bool:
    """执行 v2 批次管线有界负载与资源释放可靠性测试。"""
    command = _python_module(
        "pytest",
        "tests",
        "-q",
        "-m",
        "reliability and not hardware and not e2e",
    )
    if args.output:
        command.extend(["--junitxml", args.output])
    return _run("soak", command)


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
                    "-m",
                    "functional and not e2e and not hardware",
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

    subparsers.add_parser("hardware")

    performance = subparsers.add_parser(
        "performance",
        help="运行 tests/collector/performance 下的 v2 批次管线性能基线 pytest 用例",
    )
    performance.add_argument(
        "--output",
        help=(
            "可选：JUnit XML 测试结果文件路径（透传 pytest --junitxml），"
            "不是性能 Markdown/JSON 报告"
        ),
    )

    soak = subparsers.add_parser(
        "soak",
        help="运行所有适用模块的有界负载与资源释放可靠性 pytest 用例",
    )
    soak.add_argument(
        "--output",
        help="可选：JUnit XML 测试结果文件路径（透传 pytest --junitxml）",
    )

    return parser


def main() -> int:
    """运行指定 Gate。"""
    args = build_parser().parse_args()

    if args.gate == "merge":
        passed = merge_gate(args.file_list.read_text(encoding="utf-8").splitlines())
    elif args.gate == "fast":
        passed = fast_gate(args.part, args.targets)
    elif args.gate == "pr":
        passed = pr_gate(args.targets)
    elif args.gate == "release":
        passed = release_gate(args.part)
    elif args.gate == "hardware":
        passed = hardware_gate()
    elif args.gate == "performance":
        passed = performance_gate(args)
    elif args.gate == "soak":
        passed = soak_gate(args)
    else:
        raise AssertionError(f"unhandled gate: {args.gate}")

    print(f"\nGATE RESULT: {'PASS' if passed else 'FAIL'}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
