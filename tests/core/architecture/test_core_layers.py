from __future__ import annotations

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.module

_CORE = Path(__file__).parents[3] / "src" / "core"
_FORBIDDEN_PACKAGES = {
    "wind_hub_core",
    "wind_hub_collector",
    "wind_hub_commander",
    "wind_hub_server",
    "wind_hub_ctl",
}


def _python_files(root: Path) -> tuple[Path, ...]:
    return tuple(sorted(root.rglob("*.py")))


def _import_roots(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    roots: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".", 1)[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            roots.add(node.module.split(".", 1)[0])
    return roots


def test_new_core_does_not_depend_on_legacy_or_process_packages() -> None:
    violations: list[str] = []
    for path in _python_files(_CORE):
        forbidden = _import_roots(path) & _FORBIDDEN_PACKAGES
        if forbidden:
            relative = path.relative_to(_CORE)
            violations.append(f"{relative}: {sorted(forbidden)}")

    assert violations == []


def test_application_port_modules_contain_interfaces_only() -> None:
    port_dir = _CORE / "application" / "port"
    violations: list[str] = []

    for path in _python_files(port_dir):
        if path.name == "__init__.py":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in tree.body:
            if not isinstance(node, ast.ClassDef):
                continue
            base_names: set[str] = set()
            for base in node.bases:
                # 允许 class X(Protocol) 与泛型 class X(Protocol[T]) 两种形态。
                if isinstance(base, ast.Name):
                    base_names.add(base.id)
                elif isinstance(base, ast.Subscript) and isinstance(base.value, ast.Name):
                    base_names.add(base.value.id)
            if "Protocol" not in base_names:
                violations.append(
                    f"{path.name}:{node.lineno} class {node.name} " "is not a typing.Protocol"
                )

    assert violations == []


def test_domain_does_not_depend_on_application_or_infrastructure() -> None:
    violations: list[str] = []

    for path in _python_files(_CORE / "domain"):
        tree = ast.parse(
            path.read_text(encoding="utf-8"),
            filename=str(path),
        )
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom) or node.module is None:
                continue
            if node.module.startswith(("core.application", "core.infrastructure")):
                violations.append(f"{path.name}:{node.lineno} imports {node.module}")

    assert violations == []


def test_domain_models_do_not_embed_adapter_specific_fields() -> None:
    forbidden_tokens = {
        "raw_type",
        "register_type",
        "word_order",
        "target_net_id",
        "index_group",
        "index_offset",
        "common_addr",
        "ioa",
    }
    violations: list[str] = []

    for name in ("device.py", "point.py", "value_objects.py"):
        path = _CORE / "domain" / name
        source = path.read_text(encoding="utf-8")
        for token in forbidden_tokens:
            if token in source:
                violations.append(f"{path.name}: contains '{token}'")

    assert violations == []


def test_point_does_not_define_protocol_specific_fields() -> None:
    path = _CORE / "domain" / "point.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    point_class = next(
        node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "Point"
    )
    field_names = {
        target.id
        for node in point_class.body
        if isinstance(node, ast.AnnAssign) and isinstance((target := node.target), ast.Name)
    }
    forbidden = {
        "address",
        "register_type",
        "word_order",
        "symbol",
        "index_group",
        "index_offset",
        "ioa",
        "type_id",
    }

    assert field_names & forbidden == set()
    assert "ext" in field_names


def test_domain_config_is_compact() -> None:
    """Shared Domain 配置收敛到独立 configuration 包；core.domain 不承载配置规则。"""
    config_dir = _CORE / "domain" / "config"

    assert not config_dir.exists()
    assert not (_CORE / "domain" / "validation.py").exists()


def test_core_has_no_process_config_adapters_or_use_cases() -> None:
    """配置加载、保存与事务编排由 configuration 包与各进程各自拥有。"""
    assert not (_CORE / "infrastructure" / "config" / "generic_yaml.py").exists()
    assert not (_CORE / "application" / "config").exists()
    assert not (_CORE / "application" / "config_usecase.py").exists()
    assert not (_CORE / "application" / "port" / "config.py").exists()


def test_application_does_not_own_config_domain_model() -> None:
    """Application 不重新承载配置领域模型。"""

    forbidden_names = {
        "CoreConfigDiff",
        "CoreConfigAssembly",
        "IndexDiff",
        "ProtocolOptions",
        "ProtocolOptionValue",
        "compute_core_config_diff",
        "freeze_protocol_options",
        "validate_core_config",
    }
    violations: list[str] = []

    for path in _python_files(_CORE / "application"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and node.name in forbidden_names:
                violations.append(f"{path.name}:{node.lineno} class {node.name}")
            elif isinstance(node, ast.FunctionDef) and node.name in forbidden_names:
                violations.append(f"{path.name}:{node.lineno} def {node.name}")

    assert violations == []


def test_infrastructure_imports_domain_config_from_domain() -> None:
    """Infrastructure 不得通过 Application 门面获取 Domain 配置类型。"""
    domain_names = {
        "CoreConfigDiff",
        "CoreConfigAssembly",
        "ProtocolOptions",
        "ProtocolOptionValue",
        "compute_core_config_diff",
        "validate_core_config",
    }
    violations: list[str] = []

    for path in _python_files(_CORE / "infrastructure"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom):
                continue
            if node.module != "core.application":
                continue
            imported = {alias.name for alias in node.names}
            leaked = imported & domain_names
            if leaked:
                relative = path.relative_to(_CORE)
                violations.append(
                    f"{relative}:{node.lineno} imports Domain config "
                    f"from core.application: {sorted(leaked)}"
                )

    assert violations == []
