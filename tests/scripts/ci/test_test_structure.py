"""Structural guard must reject retired layouts and marker declarations."""

from __future__ import annotations

import importlib.util
from collections.abc import Iterable
from pathlib import Path
from types import ModuleType

import pytest

pytestmark = [pytest.mark.module, pytest.mark.functional]

ROOT = Path(__file__).resolve().parents[3]


def _checker() -> ModuleType:
    path = ROOT / "scripts" / "check_test_structure.py"
    spec = importlib.util.spec_from_file_location("windhub_test_structure", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _minimal_entry() -> str:
    return "import pytest\npytestmark = [pytest.mark.module, pytest.mark.functional]\n"


def _write_owner_entries(tests: Path, owners: Iterable[str]) -> None:
    for owner in sorted(owners):
        directory = tests / owner
        directory.mkdir(parents=True, exist_ok=True)
        (directory / f"test_{owner}_entry.py").write_text(_minimal_entry(), encoding="utf-8")


def test_current_test_tree_has_no_legacy_folders_or_markers() -> None:
    assert _checker().check_test_structure() == []


def test_rejects_legacy_layer_markers_and_src_directory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    checker = _checker()
    tests = tmp_path / "tests"
    (tests / "core").mkdir(parents=True)
    (tests / "core" / "test_legacy.py").write_text(
        "import pytest\npytestmark = pytest.mark.system\n",
        encoding="utf-8",
    )
    (tests / "src").mkdir()
    (tests / "src" / "test_hidden.py").write_text(
        "def test_not_hidden(): pass\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(checker, "TESTS", tests)
    violations = checker.check_test_structure()
    assert any("retired marker" in item for item in violations)
    assert any("retired test directory" in item for item in violations)


def test_accepts_functional_owner_and_scope_markers(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    checker = _checker()
    tests = tmp_path / "tests"
    (tests / "collector" / "publishing").mkdir(parents=True)
    (tests / "collector" / "publishing" / "test_batch.py").write_text(
        _minimal_entry(),
        encoding="utf-8",
    )
    _write_owner_entries(tests, checker.MODULE_TEST_OWNERS - {"collector"})
    monkeypatch.setattr(checker, "TESTS", tests)
    assert checker.check_test_structure() == []


@pytest.mark.parametrize("owner", sorted(_checker().MODULE_TEST_OWNERS))
def test_reports_module_without_dedicated_entrypoints(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    owner: str,
) -> None:
    checker = _checker()
    tests = tmp_path / "tests"
    _write_owner_entries(tests, checker.MODULE_TEST_OWNERS)
    for path in sorted((tests / owner).rglob("test_*.py")):
        path.unlink()
    monkeypatch.setattr(checker, "TESTS", tests)
    violations = checker.check_test_structure()
    missing = [item for item in violations if "no dedicated test entrypoints" in item]
    assert missing == [f"module has no dedicated test entrypoints: {owner}"]
