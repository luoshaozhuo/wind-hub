"""按变更路径识别 Fast/PR Gate 所需的最小验证范围。"""

from __future__ import annotations

import argparse
from pathlib import Path

BACKEND_PREFIXES = (
    "src/configuration_service/",
    "deploy/",
    "src/evaluation_rules.py",
    "src/contracts/",
    "src/core/",
    "src/collector/",
    "src/commander/",
    "src/cli/",
    "src/industrial_gateway/",
    "src/data_generator/",
    "src/energy_manager/",
    "src/energy_evaluator/",
    "src/storage_service/",
    "src/sink_service/",
)

TOOLING_PREFIXES = (
    "scripts/",
    ".github/",
    ".claude/",
    ".codex/",
    ".agents/",
    "ai_shared/agent_config/hooks/",
)
GOVERNANCE_PREFIXES = ("ai_shared/",)
GOVERNANCE_FILES = {"CLAUDE.md", "AGENTS.md", "README.md", ".gitignore"}
BACKEND_GLOBAL_FILES = {"pyproject.toml", "poetry.lock"}

FAST_TEST_ORDER = ("functional", "performance", "reliability")
# 只保留 _backend_pr_targets 能产生、且 ci_gate.PR_TARGETS 能消费的目标；
# 两张表必须保持一致，否则 PR Gate 会以 unknown targets 失败。
PR_TARGET_ORDER = (
    "integration-protocol",
    "integration-generator",
    "integration-gateway",
    "integration-energy-manager",
    "integration-energy-evaluator",
    "integration-rpc",
    "integration-sinks",
    "integration-storage",
    "system-acquisition",
    "system-command",
    "system-e2e",
)


def _starts(path: str, *prefixes: str) -> bool:
    """判断路径是否命中任一前缀。"""
    return path.startswith(prefixes)


def _backend_pr_targets(path: str) -> set[str]:
    """Select integration and system suites from current production ownership."""
    targets: set[str] = set()

    if _starts(
        path,
        "src/core/infrastructure/protocol/",
        "tests/core/protocol/",
        "tests/industrial_gateway/",
    ):
        targets.add("integration-protocol")

    if _starts(
        path,
        "src/data_generator/",
        "tests/data_generator/",
    ):
        targets.add("integration-generator")

    if _starts(path, "src/energy_manager/", "tests/energy_manager/"):
        targets.add("integration-energy-manager")
    if _starts(path, "src/evaluation_rules.py", "src/energy_evaluator/", "tests/energy_evaluator/"):
        targets.add("integration-energy-evaluator")

    if _starts(path, "src/industrial_gateway/", "tests/industrial_gateway/"):
        targets.add("integration-gateway")

    if (
        _starts(
            path,
            "src/core/infrastructure/runtime_config.py",
            "src/collector/infrastructure/adapters/inbound/grpc/",
            "src/commander/infrastructure/adapters/inbound/grpc/",
            "src/sink_service/infrastructure/service.py",
            "tests/collector/",
        )
        or "/grpc/" in path
    ):
        targets.add("integration-rpc")

    if _starts(
        path,
        "src/sink_service/",
        "src/collector/infrastructure/adapters/outbound/publisher.py",
        "src/collector/application/batch_builder.py",
        "tests/sink_service/",
    ):
        targets.add("integration-sinks")

    if _starts(
        path,
        "src/configuration_service/",
        "tests/configuration_service/",
        "deploy/",
        "tests/scripts/deployment/",
        "src/storage_service/",
        "tests/storage_service/ingestion/",
        "src/contracts/storage_service",
    ) or path in {
        "src/contracts/configuration.proto",
        "src/core/infrastructure/runtime_config.py",
        "tests/configuration_service/resources/test_current_sqlite_grpc.py",
    }:
        targets.add("integration-storage")

    if _starts(
        path,
        "src/collector/application/",
    ) or path in {
        "src/collector/main.py",
        "src/collector/infrastructure/runtime_config.py",
    }:
        targets.add("system-acquisition")

    if _starts(
        path,
        "src/commander/application/",
    ) or path in {
        "src/commander/assembly.py",
        "src/commander/main.py",
        "src/commander/infrastructure/runtime_config.py",
    }:
        targets.add("system-command")

    if _starts(
        path, "tests/e2e/", "src/configuration_service/", "deploy/", "src/contracts/", "src/cli/"
    ):
        targets.add("system-e2e")

    if _starts(
        path,
        "tests/configuration_service/",
        "src/configuration_service/",
        "src/contracts/",
        "src/evaluation_rules.py",
        "src/cli/",
    ):
        targets.add("integration-rpc")
        targets.add("system-e2e")

    return targets


_OBJECTIVE_MARKERS = frozenset({"functional", "performance", "reliability"})


def _declared_objectives(path: str) -> set[str]:
    """AST 扫描测试文件里显式声明的目标 marker，不执行测试。"""
    source = Path(path)
    if not source.is_file():
        return set()
    import ast

    try:
        tree = ast.parse(source.read_text(encoding="utf-8"), filename=path)
    except (OSError, SyntaxError):
        return set()
    found: set[str] = set()
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Attribute)
            and isinstance(node.value, ast.Attribute)
            and isinstance(node.value.value, ast.Name)
            and node.value.value.id == "pytest"
            and node.value.attr == "mark"
            and node.attr in _OBJECTIVE_MARKERS
        ):
            found.add(node.attr)
    return found


def _backend_fast_tests(paths: list[str]) -> tuple[bool, set[str]]:
    """Select test goals from declared markers and layout, never narrower.

    A changed test file selects every goal its own markers declare plus the
    layout-derived default, so reliability/performance cases in a mixed file
    are never dropped.  Shared fixtures, helpers and conftest may influence
    any goal and therefore select all of them.
    """
    static_required = False
    goals: set[str] = set()
    for path in paths:
        if (
            path in BACKEND_GLOBAL_FILES
            or path.startswith(BACKEND_PREFIXES)
            or path.startswith("src/")
        ):
            static_required = True
            goals.add("functional")
        elif path.startswith("tests/") and path.endswith(".py"):
            static_required = True
            if path.startswith(("tests/fixtures/", "tests/support/")) or not Path(
                path
            ).name.startswith("test_"):
                goals.update(_OBJECTIVE_MARKERS)
                continue
            # functional 恒选（文件内可能有未显式标注的用例）；
            # 显式声明的目标与目录推断目标并集，禁止窄于实际声明。
            goals.add("functional")
            goals.update(_declared_objectives(path))
            if "/performance/" in path:
                goals.add("performance")
            if "/reliability/" in path:
                goals.add("reliability")
    return static_required, goals


def classify(paths: list[str]) -> dict[str, str]:
    """返回 Gate 所需的稳定字符串输出。"""
    normalized = [path.strip().replace("\\", "/") for path in paths if path.strip()]

    backend_static, fast_targets = _backend_fast_tests(normalized)

    pr_targets: set[str] = set()
    for path in normalized:
        pr_targets.update(_backend_pr_targets(path))

    tooling = any(path.startswith(TOOLING_PREFIXES) for path in normalized)
    governance = any(
        path in GOVERNANCE_FILES or path.startswith(GOVERNANCE_PREFIXES) for path in normalized
    )

    ordered_fast = [target for target in FAST_TEST_ORDER if target in fast_targets]
    ordered_pr = [target for target in PR_TARGET_ORDER if target in pr_targets]

    product = backend_static or bool(ordered_fast) or bool(ordered_pr)

    return {
        "product": _bool(product),
        "backend_static": _bool(backend_static),
        "backend_fast_targets": ",".join(ordered_fast),
        "backend_fast_required": _bool(bool(ordered_fast)),
        "backend_pr_targets": ",".join(ordered_pr),
        "backend_pr_required": _bool(bool(ordered_pr)),
        "tooling": _bool(tooling),
        "governance": _bool(governance),
    }


def _bool(value: bool) -> str:
    """将布尔值转换为 GitHub Actions 友好字符串。"""
    return "true" if value else "false"


def _write_github_output(path: Path, result: dict[str, str]) -> None:
    """写 GitHub Actions step output。"""
    with path.open("a", encoding="utf-8") as handle:
        for key, value in result.items():
            handle.write(f"{key}={value}\n")


def build_parser() -> argparse.ArgumentParser:
    """构建 CLI。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*")
    parser.add_argument("--file-list", type=Path)
    parser.add_argument("--github-output", type=Path)
    return parser


def main() -> int:
    """分类变更范围并输出结果。"""
    args = build_parser().parse_args()
    paths = list(args.paths)
    if args.file_list:
        paths.extend(args.file_list.read_text(encoding="utf-8").splitlines())

    result = classify(paths)
    for key, value in result.items():
        print(f"{key}={value}")

    if args.github_output:
        _write_github_output(args.github_output, result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
