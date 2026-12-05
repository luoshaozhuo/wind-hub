"""merge_gate 受影响范围选择的确定性测试。

通过接管 _run_many 捕获计划执行的检查，不实际运行 pytest/npm。
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

pytestmark = pytest.mark.module

ROOT = Path(__file__).resolve().parents[3]
GATE = ROOT / "scripts" / "ci_gate.py"


def _load_gate(monkeypatch: pytest.MonkeyPatch) -> tuple[Any, list[tuple[str, list[str]]]]:
    spec = importlib.util.spec_from_file_location("wind_hub_ci_gate", GATE)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    captured: list[tuple[str, list[str]]] = []

    def _fake_run_many(
        commands: list[tuple[str, list[str]]],
    ) -> bool:
        captured.extend(commands)
        return True

    monkeypatch.setattr(module, "_run_many", _fake_run_many)
    return module, captured


def _selected_paths(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], *changed: str
) -> tuple[list[str], list[str], list[list[str]]]:
    module, captured = _load_gate(monkeypatch)
    assert module.merge_gate(list(changed))
    summary = json.loads(capsys.readouterr().out)
    return (
        summary["selected_tests"],
        [label for label, _ in captured],
        [command for _, command in captured],
    )


def test_markdown_only_runs_nothing(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    selected, labels, _ = _selected_paths(
        monkeypatch, capsys, "ai_shared/rules/routing.md", "README.md"
    )
    assert selected == []
    assert labels == []


def test_ads_driver_selects_protocol_and_recovery(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    selected, labels, commands = _selected_paths(
        monkeypatch, capsys, "src/core/infrastructure/protocol/ads/driver.py"
    )
    assert {
        "tests/core/protocol/ads",
        "tests/contracts/test_d10_matrix_contract.py",
    }.issubset(set(selected))
    assert "tests/system/network" not in selected
    assert {"ruff", "mypy", "import-linter", "affected-tests"}.issubset(set(labels))
    assert any("-m" in command for command in commands)


def test_modbus_driver_has_no_recovery(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    selected, _, _ = _selected_paths(
        monkeypatch, capsys, "src/core/infrastructure/protocol/modbus/driver.py"
    )
    assert "tests/core/protocol/modbus" in selected
    assert "tests/contracts/test_d10_matrix_contract.py" not in selected


def test_sink_uses_real_locations(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    selected, _, _ = _selected_paths(
        monkeypatch,
        capsys,
        "src/sink_service/infrastructure/adapters/outbound/realtime_adapters.py",
    )
    assert "tests/sink_service" in selected
    # 旧层级目录不得出现在选择结果中。
    assert not any(
        path.startswith(("tests/unit", "tests/component", "tests/integration")) for path in selected
    )


def test_grpc_does_not_shadow_subsystem_tests(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    collector, _, _ = _selected_paths(
        monkeypatch, capsys, "src/collector/infrastructure/adapters/inbound/grpc/service.py"
    )
    assert "tests/configuration_service" in collector
    assert "tests/collector" in collector

    commander, _, _ = _selected_paths(
        monkeypatch, capsys, "src/commander/infrastructure/adapters/inbound/grpc/service.py"
    )
    assert {"tests/configuration_service", "tests/commander"}.issubset(set(commander))


def test_collector_startup_selects_system_acquisition(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assembly, _, _ = _selected_paths(
        monkeypatch, capsys, "src/collector/main.py", "src/collector/main.py"
    )
    assert "tests/collector" in assembly
    assert "tests/contracts/test_d10_matrix_contract.py" in assembly


def test_commander_application_selects_system_command(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    selected, _, _ = _selected_paths(
        monkeypatch, capsys, "src/commander/application/service_lifecycle.py"
    )
    assert {"tests/commander", "tests/contracts/test_d10_matrix_contract.py"}.issubset(
        set(selected)
    )


def test_point_table_selects_config_layer(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    selected, _, _ = _selected_paths(
        monkeypatch, capsys, "src/core/infrastructure/runtime_config.py"
    )
    assert set(selected) == {"tests/configuration_service"}


def test_dependency_change_runs_broad_backend_tests(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    selected, labels, _ = _selected_paths(monkeypatch, capsys, "pyproject.toml")
    assert "tests/core" in selected
    # broad 选择包含 tests/contracts 目录；显式 D10 锚点被其父目录折叠，
    # 但 D10 分母守卫仍会被收集执行（目录覆盖该文件）。
    assert any(
        path in {"tests/contracts", "tests/contracts/test_d10_matrix_contract.py"}
        for path in selected
    )
    assert "mypy" in labels


def test_tooling_change_runs_compileall(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _, labels, _ = _selected_paths(monkeypatch, capsys, "scripts/ci_gate.py")
    assert "tooling-syntax" in labels


def test_changed_test_file_runs_itself(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    selected, _, _ = _selected_paths(
        monkeypatch,
        capsys,
        "tests/scripts/ci/test_ci_scope.py",
    )
    assert selected == ["tests/scripts/ci/test_ci_scope.py"]


def test_deleted_test_file_falls_back_to_existing_parent(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # 删除测试文件（含其父目录被一并删除）时不得把删除路径当作选择器漂移：
    # 回退到最近的现存祖先目录，同时保留生产文件自身的真实选择结果。
    selected, labels, _ = _selected_paths(
        monkeypatch,
        capsys,
        "src/sink_service/infrastructure/adapters/outbound/realtime_adapters.py",
        "tests/sink_service/test_removed_policy.py",
        "tests/sink_service/removed_pkg/test_removed_real.py",
    )
    assert "tests/sink_service" in selected
    assert "tests/sink_service/test_removed_policy.py" not in selected
    assert "affected-tests" in labels


def test_deleted_test_file_alone_selects_surrounding_suite(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    selected, _, _ = _selected_paths(
        monkeypatch,
        capsys,
        "tests/sink_service/test_removed_old_sink.py",
    )
    assert selected == ["tests/sink_service"]


def test_missing_candidate_path_fails_closed(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module, _ = _load_gate(monkeypatch)
    monkeypatch.setattr(module, "REPO_ROOT", ROOT / "no-such-repo-root")
    assert not module.merge_gate(["src/core/domain/point.py"])
    err = capsys.readouterr().err
    assert "selected test paths do not exist" in err


def test_overlapping_paths_collect_siblings_and_duplicate_module_names(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    module, captured = _load_gate(monkeypatch)
    monkeypatch.setattr(module, "REPO_ROOT", tmp_path)
    for package in ("first", "second"):
        directory = tmp_path / "tests" / package
        directory.mkdir(parents=True)
        (directory / "__init__.py").touch()
        # 受检命令带 functional 目标筛选，合成用例需自带目标 marker 才能入选。
        (directory / "test_same.py").write_text(
            "import pytest\n\n@pytest.mark.functional\ndef test_ok(): pass\n"
        )
    assert module.merge_gate(["tests/first/test_same.py", "tests/second/test_same.py"])
    command = next(command for label, command in captured if label == "affected-tests")
    result = subprocess.run(
        [sys.executable, *command[1:], "--collect-only"],
        cwd=tmp_path,
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "2 tests collected" in result.stdout


def test_data_generator_change_selects_its_suite_and_static_gates(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    selected, labels, _ = _selected_paths(
        monkeypatch, capsys, "src/data_generator/application/output_coordinator.py"
    )
    assert "tests/data_generator" in selected
    assert {"ruff", "mypy", "import-linter", "affected-tests"}.issubset(set(labels))


def test_dependency_change_selects_only_existing_backend_suites(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    selected, _, _ = _selected_paths(monkeypatch, capsys, "poetry.lock")
    assert "tests/data_generator" in selected
    assert "tests/contracts" in selected
    assert "tests/cross_module" in selected
    assert "tests/seahorse" not in selected
