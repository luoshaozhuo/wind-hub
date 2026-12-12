"""Repo-wide test ownership and retired deployment-call contract regression."""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts import check_test_structure as check

pytestmark = [pytest.mark.module, pytest.mark.functional]


def test_every_module_suite_has_a_formal_test_file() -> None:
    for owner in sorted(check.MODULE_TEST_OWNERS):
        assert list((check.TESTS / owner).rglob("test_*.py")), owner


def test_retired_deployment_paths_and_apis_are_rejected(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = tmp_path
    tests = root / "tests"
    owner = tests / "core"
    owner.mkdir(parents=True)
    source = owner / "test_contract.py"
    bad_path = "deploy/" + "prepare_e2e_supply.py"
    source.write_text(f'OLD = "{bad_path}"\n\ndef test_example():\n    pass\n')
    monkeypatch.setattr(check, "ROOT", root)
    monkeypatch.setattr(check, "TESTS", tests)
    monkeypatch.setattr(check, "MODULE_TEST_OWNERS", frozenset({"core"}))
    violations = check.check_test_structure()
    assert any("retired reference" in item for item in violations)


def test_test_structure_ignores_pure_support_modules_but_requires_owners(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = tmp_path
    tests = root / "tests"
    (tests / "support").mkdir(parents=True)
    (tests / "support" / "helper.py").write_text("VALUE = 1\n")
    monkeypatch.setattr(check, "ROOT", root)
    monkeypatch.setattr(check, "TESTS", tests)
    monkeypatch.setattr(check, "MODULE_TEST_OWNERS", frozenset({"core"}))
    violations = check.check_test_structure()
    assert "module has no dedicated test entrypoints: core" in violations
