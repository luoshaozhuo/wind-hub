"""检查源码的依赖方向，行为、状态和事务另由独立评审逐项签署。"""

import ast
from importlib.util import resolve_name
from pathlib import Path

import pytest

pytestmark = [pytest.mark.module, pytest.mark.functional]
_ROOT = Path(__file__).resolve().parents[3] / "src"
_TECH = {
    "pyarrow",
    "grpc",
    "aiokafka",
    "fastapi",
    "starlette",
    "sqlite3",
    "subprocess",
    "nats",
    "redis",
    "taosws",
    "asyncpg",
    "google.protobuf",
}


def test_imports_include_function_local_and_relative_edges() -> None:
    modules = {d.name for d in _ROOT.iterdir() if (d / "__init__.py").exists()}
    violations = []
    for module in sorted(modules):
        for file in (_ROOT / module).rglob("*.py"):
            if "_pb2" in file.name:
                continue
            relative = file.relative_to(_ROOT)
            package = ".".join(relative.parts[:-1])
            layer = relative.parts[1]
            for node in ast.walk(ast.parse(file.read_text(encoding="utf8"))):
                if isinstance(node, ast.Import):
                    targets = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom):
                    base = resolve_name("." * node.level + (node.module or ""), package)
                    targets = [base + "." + alias.name for alias in node.names]
                else:
                    continue
                for name in targets:
                    root, _, rest = name.partition(".")
                    if (
                        root in modules - {"core", "contracts", module}
                        and not (
                            root == "deployment"
                            and module in {"cli", "web_server"}
                            and rest.split(".")[0]
                            not in {"application", "domain", "infrastructure"}
                        )
                        and not (
                            module == "web_server"
                            and (
                                name.startswith("configuration_service.offline.")
                                or name
                                in {
                                    "storage_service.unpack_quality_bitmap",
                                    "storage_service.PointQuality",
                                }
                            )
                        )
                    ):
                        violations.append((relative, node.lineno, name))
                    if layer not in {"application", "domain"}:
                        continue
                    if (
                        "_pb2" in name
                        or name.startswith(module + ".infrastructure.")
                        or layer == "domain"
                        and (
                            name.startswith(module + ".application.")
                            or any(name == t or name.startswith(t + ".") for t in _TECH)
                        )
                    ):
                        violations.append((relative, node.lineno, name))
    assert not violations, violations


def test_shared_evaluation_rules_have_no_runtime_adapter_dependency() -> None:
    tree = ast.parse((_ROOT / "evaluation_rules.py").read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            assert all(alias.name in {"typing", "math", "decimal"} for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.module == "contracts.evaluation_policy":
                assert all(alias.name == "EvaluationFields" for alias in node.names)
                assert any(
                    isinstance(parent, ast.If)
                    and isinstance(parent.test, ast.Name)
                    and parent.test.id == "TYPE_CHECKING"
                    and node in parent.body
                    for parent in ast.walk(tree)
                )
            else:
                assert node.module in {"__future__", "typing", "math", "decimal"}


def test_web_inner_rejections_use_business_reasons() -> None:
    for layer in ("application", "domain"):
        for file in (_ROOT / "web_server" / layer).rglob("*.py"):
            for node in ast.walk(ast.parse(file.read_text())):
                if isinstance(node, ast.Attribute):
                    assert node.attr != "status_code", file
                if (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Name)
                    and node.func.id in {"require", "RejectedError"}
                ):
                    index = int(node.func.id == "require")
                    if len(node.args) > index:
                        assert not isinstance(node.args[index], ast.Constant), file
