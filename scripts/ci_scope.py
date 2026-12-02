"""按变更路径识别 Fast/PR Gate 所需的最小验证范围。"""

from __future__ import annotations

import argparse
from pathlib import Path

BACKEND_PREFIXES = (
    "src/configuration_service/",
    "deploy/",
    "src/contracts/",
    "src/core/",
    "src/collector/",
    "src/commander/",
    "src/cli/",
    "src/industrial_gateway/",
    "src/data_generator/",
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

FAST_TEST_ORDER = ("unit", "component", "contract")
# 只保留 _backend_pr_targets 能产生、且 ci_gate.PR_TARGETS 能消费的目标；
# 两张表必须保持一致，否则 PR Gate 会以 unknown targets 失败。
PR_TARGET_ORDER = (
    "integration-protocol",
    "integration-generator",
    "integration-gateway",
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
        "tests/data_generator/integration/",
    ):
        targets.add("integration-generator")

    if _starts(path, "src/industrial_gateway/", "tests/industrial_gateway/component/"):
        targets.add("integration-gateway")

    if (
        _starts(
            path,
            "src/core/infrastructure/runtime_config.py",
            "src/collector/infrastructure/adapters/inbound/grpc/",
            "src/commander/infrastructure/adapters/inbound/grpc/",
            "src/sink_service/infrastructure/current_service.py",
                "tests/collector/component/",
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
        "tests/current_configuration/",
        "deploy/",
        "tests/deploy/",
        "src/storage_service/",
        "tests/storage_service/integration/",
        "src/contracts/storage_service",
    ) or path in {
        "src/contracts/configuration.proto",
        "src/core/infrastructure/runtime_config.py",
        "tests/current_configuration/test_current_sqlite_grpc.py",
    }:
        targets.add("integration-storage")

    if _starts(
        path,
        "src/collector/application/",
    ) or path in {"src/collector/current_main.py", "src/collector/main.py"}:
        targets.add("system-acquisition")

    if _starts(
        path,
        "src/commander/application/",
    ) or path in {"src/commander/current_assembly.py", "src/commander/current_main.py"}:
        targets.add("system-command")

    if _starts(path, "tests/current_e2e/", "src/configuration_service/", "deploy/", "src/contracts/", "src/cli/"):
        targets.add("system-e2e")

    if _starts(path, "tests/current_configuration/", "src/configuration_service/", "src/contracts/", "src/cli/"):
        targets.add("integration-rpc")
        targets.add("system-e2e")

    return targets


def _backend_fast_tests(paths: list[str]) -> tuple[bool, set[str]]:
    """决定是否运行后端静态检查以及 Fast 测试层级。"""
    static_required = False
    targets: set[str] = set()

    for path in paths:
        if path == "src/core/infrastructure/runtime_config.py" or path.startswith("src/core/configuration/"):
            static_required = True
            targets.update({"unit", "contract"})
            continue

        if path in BACKEND_GLOBAL_FILES or path.startswith(BACKEND_PREFIXES):
            static_required = True
            targets.add("unit")
            continue

        if path.startswith("src/"):
            # 未知后端产品子树不得静默判为非产品；保守回退到 unit/component。
            static_required = True
            targets.update({"unit", "component"})
            continue

        if path.startswith("tests/"):
            # 测试按业务归属组织，层级只由 marker 表达，无法从变更路径推断
            # 单一层级；保守回退到三层 Fast 集合。system/soak/performance
            # 测试本身仍需 Ruff（static_required）。
            static_required = True
            if path.endswith(".py") and not path.startswith(
                ("tests/current_e2e/", "tests/fixtures/", "tests/support/")
            ):
                targets.update({"unit", "component", "contract"})

    return static_required, targets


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
