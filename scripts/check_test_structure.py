"""Fail-fast guard for the frozen wind-hub functional test tree and markers."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"
OWNERS = frozenset(
    {
        "collector",
        "commander",
        "configuration_service",
        "contracts",
        "core",
        "cross_module",
        "data_generator",
        "e2e",
        "energy_manager",
        "fixtures",
        "industrial_gateway",
        "sink_service",
        "storage_service",
        "cli",
        "scripts",
        "support",
    }
)
ROOT_ARTIFACTS = frozenset(
    {
        ".d10_e2e_manifest.json",
        ".d10_e2e_tokens.json",
    }
)
LEGACY_DIRS = frozenset(
    {
        "src",
        "deploy",
        "tooling",
        "benchmarks",
        "contract",
        "current_e2e",
        "current_configuration",
        "unit",
        "component",
        "integration",
        "system",
    }
)
RETIRED_IMPORT_PREFIXES = (
    "tests.current_e2e",
    "tests.current_configuration",
    "tests.commander.component.conftest",
    "tests.industrial_gateway.integration.conftest",
    "tests.src",
    "tests.tooling",
    "tests.deploy",
)
LEGACY_LEVEL_MARKERS = frozenset(
    {
        "component",
        "contract",
        "integration",
        "system",
        "soak",
        "capacity",
        "end_to_end",
    }
)


def _legacy_marks(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    marks: set[str] = set()
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Attribute)
            and isinstance(node.value, ast.Attribute)
            and isinstance(node.value.value, ast.Name)
            and node.value.value.id == "pytest"
            and node.value.attr == "mark"
            and node.attr in LEGACY_LEVEL_MARKERS
        ):
            marks.add(node.attr)
    return marks


def check_test_structure() -> list[str]:
    """Check structure and active pytest mark expressions, not historical docs."""
    violations: list[str] = []
    if not TESTS.is_dir():
        return ["missing tests/ root"]
    for name in sorted(ROOT_ARTIFACTS):
        if (ROOT / name).exists():
            violations.append(f"obsolete root artifact: {name}")
    for path in sorted(TESTS.rglob("*")):
        relative = path.relative_to(TESTS)
        parts = relative.parts
        if "__pycache__" in parts or path.suffix in {".pyc", ".pyo"}:
            continue
        if any(part in LEGACY_DIRS or part.startswith("current_") for part in parts):
            if path.is_dir():
                violations.append(f"retired test directory: {relative}")
                continue
            if any(part in LEGACY_DIRS or part.startswith("current_") for part in parts[:-1]):
                violations.append(f"file in retired test directory: {relative}")
                continue
        if not path.is_file():
            continue
        if parts[0] not in OWNERS and parts[0] not in {
            "__init__.py",
            "conftest.py",
            "test.env.example",
        }:
            violations.append(f"unexpected test owner: {relative}")
        if path.suffix == ".py":
            module = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(module):
                imports: list[str] = []
                if isinstance(node, ast.Import):
                    imports = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module is not None:
                    imports = [node.module]
                if any(name.startswith(RETIRED_IMPORT_PREFIXES) for name in imports):
                    violations.append(f"retired test import: {relative}")
        if path.name.startswith("test_") and path.suffix == ".py":
            obsolete = _legacy_marks(path)
            if obsolete:
                violations.append(f"retired marker(s) {sorted(obsolete)}: {relative}")
    return violations


def main() -> int:
    violations = check_test_structure()
    if violations:
        for violation in violations:
            print(violation, file=sys.stderr)
        return 1
    count = len(tuple(TESTS.rglob("test_*.py")))
    print(f"Test structure PASS: {count} test files, canonical functional directories")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
